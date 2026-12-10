"""STEP 4 - What should we offer, what is it worth, and how do we prove it?

1. Offer design: which settlement terms bring in the most money?
   Only deals whose agreed term had fully ended before the data snapshot are
   used; otherwise long plans would look worse simply because they have not
   had time to finish.
   The KPI is CENTS COLLECTED PER $ OWED, not "% of deals completed".
   Completion rate turns out to be misleading (see chart 11).
2. Playbook: one action per tier of accounts from step 3.
3. Business case: $ impact of each lever, with stated assumptions.
4. A/B test design: how many accounts a pilot needs to prove each lever.
"""
import sqlite3
from statistics import NormalDist

import matplotlib.pyplot as plt
import pandas as pd

from common import (BLUE, COST_PER_ACCOUNT, DB, GREY, ORANGE, TABLES, money,
                    save_chart)

con = sqlite3.connect(DB)
PCT_BAND = """CASE WHEN settlement_pct < 45 THEN '1) Below 45%'
                   WHEN settlement_pct < 55 THEN '2) 45-55%'
                   ELSE                          '3) 55% or more' END"""
con.execute(f"""
    CREATE TEMP VIEW deals AS
    SELECT *,
           settlement_status = 'COMPLETE' AS completed,
           CASE WHEN settlement_term <= 1  THEN '1) Lump sum'
                WHEN settlement_term <= 6  THEN '2) 2-6 months'
                WHEN settlement_term <= 12 THEN '3) 7-12 months'
                ELSE                            '4) 13+ months' END AS plan_length,
           {PCT_BAND} AS offer_band
    FROM charged_off
    WHERE debt_settlement_flag = 'Y'
      AND settlement_pct BETWEEN 10 AND 100
      AND date(settlement_date, '+' || CAST(max(settlement_term, 1) AS INTEGER) || ' months')
          <= '2019-03-01'                        -- outcome fully observed
""")

# ---- 1. offer design ------------------------------------------------------------
by_term = pd.read_sql("""
    SELECT plan_length, COUNT(*) AS deals, AVG(completed) AS completion_rate,
           SUM(recoveries) / SUM(balance_at_chargeoff) AS cents_per_dollar
    FROM deals GROUP BY 1 ORDER BY 1""", con)
by_offer = pd.read_sql("""
    SELECT offer_band, COUNT(*) AS deals, AVG(completed) AS completion_rate,
           SUM(recoveries) / SUM(balance_at_chargeoff) AS cents_per_dollar
    FROM deals GROUP BY 1 ORDER BY 1""", con)
# Robustness: does "higher ask = more money" hold inside every loan grade?
by_offer_grade = pd.read_sql("""
    SELECT grade, offer_band, COUNT(*) AS deals, AVG(completed) AS completion_rate,
           SUM(recoveries) / SUM(balance_at_chargeoff) AS cents_per_dollar
    FROM deals GROUP BY 1, 2 ORDER BY 1, 2""", con)
for name, t in [("offer_by_plan_length", by_term), ("offer_by_pct", by_offer),
                ("offer_by_pct_and_grade", by_offer_grade)]:
    t.to_csv(TABLES / f"{name}.csv", index=False)

fmt = {"completion_rate": "{:.0%}".format, "cents_per_dollar": "{:.2f}".format}
print("OFFER DESIGN (deals whose term had fully ended)")
print(by_term.to_string(index=False, formatters=fmt))
print()
print(by_offer.to_string(index=False, formatters=fmt))

# ---- 2. playbook ---------------------------------------------------------------
scored = pd.read_sql("SELECT * FROM scored_accounts", con)
actions = {
    "1 - Work now (top 20%)": ("Agent call within 30 days of write-off, then SMS/email",
                               "Settle at 45-55% of balance; flexible plan length"),
    "2 - Digital offer (next 30%)": ("Automated SMS + email with self-serve payment link",
                                     "Settle at 45-55% of balance; flexible plan length"),
    "3 - Sell (bottom 50%)": ("No outreach; include in next debt sale",
                              "None (sale brings ~14 cents per $)"),
}
playbook = (scored.groupby("tier", observed=True)
            .agg(accounts=("id", "size"), avg_balance=("balance_at_chargeoff", "mean"),
                 total_balance=("balance_at_chargeoff", "sum"),
                 predicted_settle_rate=("p_settle", "mean"),
                 actual_settle_rate=("settled", "mean"))
            .reset_index())
playbook["channel"] = playbook["tier"].map(lambda t: actions[t][0])
playbook["offer"] = playbook["tier"].map(lambda t: actions[t][1])
playbook.to_csv(TABLES / "playbook.csv", index=False)

# ---- 3. business case (per year) ----------------------------------------------------
ms = pd.read_csv(TABLES / "model_summary.csv").iloc[0]
SETTLE_RATE, SALE_RATE = ms["settle_rate"], ms["sale_rate"]
queue = scored[scored["tier"].str.startswith("1")]
accounts_per_year = len(queue) / (15 / 12)  # test set covers Jan 2017 - Mar 2018

# Lever A: proactive outreach lifts the settlement rate of the top-20% queue.
# The size of the lift is unknown until the pilot runs, so show a range.
SCENARIOS = ("cautious", "base", "optimistic")
case = []
value_per_settlement = queue["balance_at_chargeoff"].mean() * (SETTLE_RATE - SALE_RATE)
for scenario, lift in zip(SCENARIOS, (0.10, 0.25, 0.50)):
    extra = accounts_per_year * queue["settled"].mean() * lift
    gross = extra * value_per_settlement
    cost = accounts_per_year * COST_PER_ACCOUNT
    case.append({"lever": "A: Work the model's top 20% before selling", "scenario": scenario,
                 "assumption": f"outreach lifts settlement rate by {lift:.0%}",
                 "gross_gain": gross, "cost": cost, "net_gain_per_year": gross - cost})
# Smallest lift at which the extra settlements pay for working the whole queue
breakeven_lift = COST_PER_ACCOUNT / (queue["settled"].mean() * value_per_settlement)

# Lever B: never settle below 45% of the balance. Applied to one recent year (2018) of
# below-45% deals. Two groups of borrowers:
#   - those who ACCEPT the higher offer pay ~7 cents more per $ (gap measured INSIDE each
#     grade, so it is not just "better borrowers got higher offers")
#   - those who REFUSE it are sold instead: they drop from ~35 cents to the ~14 cent sale price
# Nobody knows the acceptance rate until the pilot runs, so show a range and the break-even.
gap = (by_offer_grade.pivot(index="grade", columns="offer_band", values="cents_per_dollar")
       .eval("`2) 45-55%` - `1) Below 45%`").rename("gap").reset_index())
low_2018 = pd.read_sql("""
    SELECT grade, COUNT(*) AS deals, SUM(balance_at_chargeoff) AS balance
    FROM charged_off
    WHERE debt_settlement_flag = 'Y' AND settlement_pct < 45 AND strftime('%Y', settlement_date) = '2018'
    GROUP BY 1""", con).merge(gap, on="grade")
low_balance = low_2018["balance"].sum()
GAIN_IF_ACCEPT = (low_2018["balance"] * low_2018["gap"]).sum() / low_balance  # cents per $
LOSS_IF_REFUSE = by_offer.loc[0, "cents_per_dollar"] - SALE_RATE               # cents per $


def lever_b(accept):
    return low_balance * (accept * GAIN_IF_ACCEPT - (1 - accept) * LOSS_IF_REFUSE)


breakeven_accept = LOSS_IF_REFUSE / (GAIN_IF_ACCEPT + LOSS_IF_REFUSE)
assert abs(lever_b(breakeven_accept)) < 1, "Lever B must be exactly zero at break-even"
assert lever_b(1.0) > lever_b(0.9) > lever_b(0.8), "more acceptance must mean more money"
for scenario, accept in zip(SCENARIOS, (0.80, 0.90, 1.00)):
    case.append({"lever": "B: Floor settlement offers at 45% of balance", "scenario": scenario,
                 "assumption": f"{accept:.0%} of borrowers still accept the higher offer",
                 "gross_gain": lever_b(accept), "cost": 0.0,
                 "net_gain_per_year": lever_b(accept)})

# inputs the Excel model needs to rebuild both levers with live formulas
pd.DataFrame([{"queue_accounts_per_year": accounts_per_year,
               "queue_settle_rate": queue["settled"].mean(),
               "queue_avg_balance": queue["balance_at_chargeoff"].mean(),
               "settle_recovery_rate": SETTLE_RATE, "sale_recovery_rate": SALE_RATE,
               "cost_per_account": COST_PER_ACCOUNT,
               "breakeven_lift": breakeven_lift,
               "low_offer_deals_per_year": low_2018["deals"].sum(),
               "low_offer_balance_per_year": low_balance,
               "cents_today_on_low_offers": by_offer.loc[0, "cents_per_dollar"],
               "cents_gap_low_vs_mid": GAIN_IF_ACCEPT,
               "breakeven_accept": breakeven_accept}]
             ).to_csv(TABLES / "business_case_inputs.csv", index=False)
case = pd.DataFrame(case)
case.to_csv(TABLES / "business_case.csv", index=False)
print("\nBUSINESS CASE (per year)")
for _, r in case.iterrows():
    print(f"  {r.lever:45s} {r.scenario:10s} {r.assumption:50s} net {money(r.net_gain_per_year)}")
base = case[case["scenario"] == "base"]["net_gain_per_year"].sum()
print(f"  TOTAL, base case: {money(base)} per year")
print(f"  Break-even: Lever A needs a {breakeven_lift:.1%} lift; "
      f"Lever B needs {breakeven_accept:.0%} of borrowers to still accept")

# ---- 4. A/B test sizing --------------------------------------------------------
z = NormalDist().inv_cdf
Z = z(0.975) + z(0.80)  # 5% significance (two-sided), 80% power


def n_rate(p0, p1):
    """Accounts per arm to detect a change in a rate from p0 to p1."""
    return int(Z ** 2 * (p0 * (1 - p0) + p1 * (1 - p1)) / (p1 - p0) ** 2) + 1


def n_mean(sd, delta):
    """Accounts per arm to detect a change of `delta` in an average."""
    return int(2 * Z ** 2 * sd ** 2 / delta ** 2) + 1


p_queue = queue["settled"].mean()
cents = pd.read_sql("SELECT recoveries / balance_at_chargeoff AS cents FROM deals", con)["cents"]
sd_cents = cents.std()  # SQLite has no STDDEV function, so pandas does this one
offers_per_year = con.execute("""SELECT COUNT(*) FROM charged_off
    WHERE debt_settlement_flag = 'Y' AND strftime('%Y', settlement_date) = '2018'""").fetchone()[0]
tests = pd.DataFrame([
    {"test": "A: Proactive outreach vs today's process",
     "design": "Split the top-20% queue 50/50 at random; hold-out group follows today's process",
     "metric": "Settlement rate within 6 months",
     "baseline": p_queue, "target": p_queue * 1.25,
     "accounts_per_arm": n_rate(p_queue, p_queue * 1.25),
     "monthly_volume": accounts_per_year / 12,
     "break_even": f"Outreach pays for itself above a {breakeven_lift:.0%} lift"},
    {"test": "B: 45% offer floor vs today's pricing",
     "design": "Randomly assign each borrower who asks to settle to floor / no floor",
     "metric": "Cents collected per $ owed (includes borrowers who refuse the offer)",
     "baseline": by_offer.loc[0, "cents_per_dollar"], "target": by_offer.loc[0, "cents_per_dollar"] + 0.03,
     "accounts_per_arm": n_mean(sd_cents, 0.03),
     "monthly_volume": offers_per_year / 12,
     "break_even": f"{breakeven_accept:.0%}+ of borrowers must still accept the offer"},
])
tests["months_to_fill"] = 2 * tests["accounts_per_arm"] / tests["monthly_volume"]
tests.to_csv(TABLES / "ab_test_design.csv", index=False)
print("\nA/B TESTS (5% significance, 80% power)")
for _, t in tests.iterrows():
    print(f"  {t.test}: {t.baseline:.2f} -> {t.target:.2f}, {t.accounts_per_arm:,} accounts per "
          f"arm (~{t.months_to_fill:.1f} months of volume)")

# ---- charts --------------------------------------------------------------------
def paired_bars(df, label_col, title, name, xlabel):
    fig, ax = plt.subplots()
    x = range(len(df))
    ax.bar([i - 0.2 for i in x], df["completion_rate"] * 100, width=0.4, color=GREY,
           label="% of deals paid in full")
    ax.bar([i + 0.2 for i in x], df["cents_per_dollar"] * 100, width=0.4, color=ORANGE,
           label="Cents collected per $ owed")
    for i, r in enumerate(df.itertuples()):
        ax.text(i - 0.2, r.completion_rate * 100 + 1, f"{r.completion_rate:.0%}", ha="center")
        ax.text(i + 0.2, r.cents_per_dollar * 100 + 1, f"{r.cents_per_dollar * 100:.0f}¢",
                ha="center", fontweight="bold", color=ORANGE)
    ax.set_xticks(list(x), df[label_col].str[3:])
    ax.set_ylim(0, 105)
    ax.set_xlabel(xlabel)
    ax.set_title(title)
    ax.legend(loc="upper right")
    save_chart(fig, name)


paired_bars(by_term, "plan_length", "Long plans break more often, yet collect the same 41¢",
            "11_plan_length", "Settlement plan length")
paired_bars(by_offer, "offer_band", "Asking for more lowers completion but collects more $",
            "12_offer_pct", "Settlement offer (% of balance)")

fig, ax = plt.subplots()
piv = by_offer_grade.pivot(index="grade", columns="offer_band", values="cents_per_dollar") * 100
for (col, color), off in zip(zip(piv.columns, [GREY, BLUE, ORANGE]), (-0.27, 0, 0.27)):
    ax.bar([i + off for i in range(len(piv))], piv[col], width=0.27, color=color, label=col[3:])
ax.set_xticks(range(len(piv)), piv.index)
ax.set_xlabel("Loan grade")
ax.set_ylabel("Cents collected per $ owed")
ax.set_title("In every grade, low offers leave money on the table")
ax.legend(title="Offer", loc="upper left", ncol=3)
ax.set_ylim(0, piv.values.max() * 1.25)
save_chart(fig, "13_offer_pct_by_grade")
print("\nSaved 6 tables and 3 charts")
