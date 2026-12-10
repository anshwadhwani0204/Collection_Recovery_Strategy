"""STEP 2 - Diagnose: size the bad-debt problem and find where the money is.

Runs every query in sql/02_diagnose.sql, saves each result as a CSV in
outputs/tables/ and draws the charts used in the deck.
"""
import re
import sqlite3

import matplotlib.pyplot as plt
import pandas as pd

from common import BLUE, DB, GREY, ORANGE, ROOT, TABLES, money, save_chart

TABLES.mkdir(parents=True, exist_ok=True)
con = sqlite3.connect(DB)

# ---- run each "-- name: x" block of the SQL file ---------------------------
sql = (ROOT / "sql" / "02_diagnose.sql").read_text()
results = {}
for name, query in re.findall(r"-- name: (\w+)\n(.*?)(?=\n-- name:|\Z)", sql, re.S):
    if name == "setup":
        con.executescript(query)
        continue
    df = pd.read_sql(query, con)
    df.to_csv(TABLES / f"{name}.csv", index=False)
    results[name] = df

h = results["headline"].iloc[0]
print("THE PROBLEM")
print(f"  Loans in book          : {h.loans_in_book:,.0f}  ({money(h.dollars_lent)} lent)")
print(f"  Written off (mature)   : {h.loans_written_off:,.0f} loans, {money(h.dollars_written_off)}")
print(f"  Recovered so far       : {money(h.dollars_recovered)}  = {h.recovery_rate:.1%} of what was written off")
print(f"  Accounts paying anything: {h.share_with_any_recovery:.0%}")


# ---- charts -----------------------------------------------------------------
def segment_chart(df, col, title, name):
    """Bars = $ written off per segment, line = recovery rate."""
    fig, ax = plt.subplots()
    ax.bar(df[col], df["written_off"] / 1e6, color=GREY, label="$ written off (M)")
    ax.set_ylabel("$ written off (millions)")
    ax2 = ax.twinx()
    ax2.plot(df[col], df["recovery_rate"] * 100, color=ORANGE, marker="o", lw=2.5,
             label="Recovery rate %")
    ax2.set_ylabel("Recovery rate (%)", color=ORANGE)
    ax2.set_ylim(0, max(df["recovery_rate"] * 100) * 1.3)
    ax2.spines["top"].set_visible(False)
    for x, y in zip(df[col], df["recovery_rate"] * 100):
        ax2.annotate(f"{y:.1f}%", (x, y), textcoords="offset points", xytext=(0, 8),
                     ha="center", color=ORANGE, fontweight="bold")
    ax.set_title(title)
    ax.tick_params(axis="x", rotation=0)
    save_chart(fig, name)


segment_chart(results["by_grade"], "grade",
              "Recovery rate by loan grade (A = safest, G = riskiest)", "04_by_grade")
segment_chart(results["by_balance_band"], "balance_band",
              "Recovery rate by size of written-off balance", "05_by_balance")
segment_chart(results["by_income_band"], "income_band",
              "Recovery rate by borrower income", "06_by_income")

# THE KEY CHART: settlements recover 3-4x more than everything else
df = results["by_outcome"]
labels = df["outcome"].str[3:]
fig, ax = plt.subplots()
colors = [BLUE, BLUE, GREY, GREY, GREY]
bars = ax.barh(labels[::-1], df["recovery_rate"][::-1] * 100, color=colors[::-1])
for b, (_, r) in zip(bars, df[::-1].iterrows()):
    ax.text(b.get_width() + 0.8, b.get_y() + b.get_height() / 2,
            f"{r.recovery_rate:.0%}  ({r.accounts:,.0f} accounts, {money(r.written_off)} written off)",
            va="center", fontsize=10)
ax.set_xlim(0, df["recovery_rate"].max() * 100 * 1.9)
ax.set_xlabel("Cents recovered per $1 written off")
ax.set_title("Accounts that settle pay back far more than accounts that don't")
save_chart(fig, "02_by_outcome")

# Recovery of non-settled accounts bunches at 10-20 cents -> debt sales
df = results["sale_rate_distribution"]
df = df[df["recovery_pct_bucket"] <= 50]
fig, ax = plt.subplots()
ax.bar(df["recovery_pct_bucket"] + 2.5, df["accounts"], width=4.5, color=GREY)
peak = df.loc[df["accounts"].idxmax()]
ax.bar(peak.recovery_pct_bucket + 2.5, peak.accounts, width=4.5, color=ORANGE)
ax.set_xlabel("Cents recovered per $1 written off (non-settled accounts)")
ax.set_ylabel("Number of accounts")
ax.set_title("Non-settled accounts bunch at 10-15 cents: typical of a bulk debt sale")
save_chart(fig, "03_sale_price_pattern")

# Recovery over time since write-off
df = results["recovery_by_age"]
fig, ax = plt.subplots()
ax.plot(df["months_since_writeoff"], df["recovery_rate"] * 100, color=BLUE, marker="o", lw=2.5)
ax.axvline(12, color=ORANGE, ls="--")
ax.text(13, df["recovery_rate"].min() * 100, "  analysis only uses loans\n  written off 12+ months ago", color=ORANGE)
ax.set_xlabel("Months since the loan was written off")
ax.set_ylabel("Recovery rate (%)")
ax.set_title("Recovery reaches its normal level ~12 months after write-off")
save_chart(fig, "01_recovery_by_age")

o = results["by_outcome"].set_index("outcome")
print(f"  Settled & paid recover : {o.loc['1) Settled & paid', 'recovery_rate']:.0%} of balance")
print(f"  No settlement recover  : {o.loc['4) No settlement', 'recovery_rate']:.0%} of balance")
print(f"\nSaved {len(results)} tables to outputs/tables and 6 charts to outputs/charts")
