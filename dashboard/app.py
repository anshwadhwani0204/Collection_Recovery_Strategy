"""Interactive dashboard.  Run from the project folder:

    streamlit run dashboard/app.py

Move the sliders to see how capacity, cost and outreach lift change the result.
"""
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
T = ROOT / "outputs" / "tables"
NAVY, ORANGE, GREY = "#1f4e79", "#e8731c", "#9aa5b1"

st.set_page_config(page_title="Collections Recovery Strategy", layout="wide")


@st.cache_data
def load():
    con = sqlite3.connect(ROOT / "data" / "processed" / "loans.db")
    scored = pd.read_sql("SELECT * FROM scored_accounts", con)
    tables = {p.stem: pd.read_csv(p) for p in T.glob("*.csv") if "tableau" not in p.stem}
    return scored, tables


scored, t = load()
h = t["headline"].iloc[0]
ms = t["model_summary"].iloc[0]

st.title("Recovering more from written-off loans")
st.caption("Lending Club, 2.26M loans (2007-2018). Who to work, what to offer, and what it's worth.")

c = st.columns(4)
c[0].metric("Written off (mature loans)", f"${h.dollars_written_off / 1e9:.1f}B",
            f"{h.loans_written_off:,.0f} loans", delta_color="off")
c[1].metric("Recovered so far", f"{h.recovery_rate:.0%}", "cents per $ written off",
            delta_color="off")
c[2].metric("When a borrower settles", f"{ms.settle_rate:.0%}", "cents per $", delta_color="off")
c[3].metric("When the debt is sold", f"{ms.sale_rate:.0%}", "cents per $", delta_color="off")

# ---- sidebar assumptions -------------------------------------------------------------
st.sidebar.header("Assumptions")
capacity = st.sidebar.slider("Team capacity (% of accounts worked)", 5, 50, 20, 5) / 100
cost = st.sidebar.slider("Cost to work one account ($)", 0, 150, 30, 10)
lift = st.sidebar.slider("Lift in settlement rate from outreach", 0, 100, 25, 5) / 100
accept = st.sidebar.slider("Borrowers who still accept a 45%+ offer (%)", 50, 100, 90, 5) / 100
st.sidebar.caption("Lift and acceptance are unknown until the pilot runs. Try a range.")

# ---- 1. who to work ----------------------------------------------------------------
st.header("1. Who should we work?")
settle_dollars = scored["recoveries"].where(scored["settled"] == 1, 0)
total = settle_dollars.sum()
n = int(len(scored) * capacity)
rng = np.random.default_rng(0)
orders = {
    "Model (expected value)": scored["extra_value"].sort_values(ascending=False).index,
    "Biggest balance first": scored["balance_at_chargeoff"].sort_values(ascending=False).index,
    "Random": rng.permutation(scored.index),
}
left, right = st.columns([3, 2])
fig = go.Figure()
x = np.arange(1, len(scored) + 1) / len(scored) * 100
for (name, idx), color in zip(orders.items(), [ORANGE, NAVY, GREY]):
    y = settle_dollars.loc[idx].cumsum().values / total * 100
    fig.add_trace(go.Scatter(x=x[::200], y=y[::200], name=name, line=dict(color=color, width=3)))
fig.add_vline(x=capacity * 100, line_dash="dash")
fig.update_layout(xaxis_title="% of accounts worked", yaxis_title="% of settlement $ captured",
                  height=380, margin=dict(t=10), legend=dict(x=0.6, y=0.1))
left.plotly_chart(fig, use_container_width=True)
captured = {k: settle_dollars.loc[idx[:n]].sum() / total for k, idx in orders.items()}
right.subheader(f"Working {capacity:.0%} of accounts captures")
for k, v in captured.items():
    right.metric(k, f"{v:.0%}", "of settlement dollars", delta_color="off")
right.caption(f"Model AUC on unseen 2017-18 data: {ms.auc_xgboost:.2f}. Application data "
              "alone predicts settlement only weakly; engagement data would sharpen it.")

# ---- 2. what to offer ------------------------------------------------------------------
st.header("2. What should we offer?")
a, b = st.columns(2)
for col, name, label, title in [
        (a, "offer_by_plan_length", "plan_length", "Plan length: completion misleads, $ are flat"),
        (b, "offer_by_pct", "offer_band", "Offer size: asking for more collects more")]:
    df = t[name].assign(label=lambda d: d[label].str[3:])
    fig = go.Figure([
        go.Bar(x=df["label"], y=df["completion_rate"] * 100, name="% paid in full", marker_color=GREY),
        go.Bar(x=df["label"], y=df["cents_per_dollar"] * 100, name="Cents per $ owed",
               marker_color=ORANGE, text=(df["cents_per_dollar"] * 100).round().astype(int).astype(str) + "¢"),
    ])
    fig.update_layout(title=title, barmode="group", height=340, margin=dict(t=40))
    col.plotly_chart(fig, use_container_width=True)

# ---- 3. playbook & business case ----------------------------------------------------------
st.header("3. Playbook and business case")
pb = t["playbook"][["tier", "accounts", "avg_balance", "actual_settle_rate", "channel", "offer"]]
st.dataframe(pb.style.format({"accounts": "{:,.0f}", "avg_balance": "${:,.0f}",
                              "actual_settle_rate": "{:.0%}"}), hide_index=True,
             use_container_width=True)

x = t["business_case_inputs"].iloc[0]
queue = scored.loc[orders["Model (expected value)"][:n]]
per_year = len(queue) / (15 / 12)
gain_a = (per_year * queue["settled"].mean() * lift * queue["balance_at_chargeoff"].mean()
          * (ms.settle_rate - ms.sale_rate) - per_year * cost)
# Borrowers who accept pay the extra cents; those who refuse are sold at the sale price.
gain_b = x.low_offer_balance_per_year * (
    accept * x.cents_gap_low_vs_mid - (1 - accept) * (x.cents_today_on_low_offers - ms.sale_rate))
def usd_m(v):  # -1_300_000 -> "-$1.3M / yr"
    return f"{'-' if round(v / 1e6, 1) < 0 else ''}${abs(v) / 1e6:,.1f}M / yr"


k = st.columns(3)
k[0].metric("Lever A: work the queue", usd_m(gain_a))
k[1].metric("Lever B: 45% offer floor", usd_m(gain_b))
k[2].metric("Total", usd_m(gain_a + gain_b))
st.caption(f"Break-even: Lever A needs a lift of about {x.breakeven_lift:.0%} (at $30 per account); "
           f"Lever B loses money if fewer than {x.breakeven_accept:.0%} of borrowers still accept.")

st.subheader("Pilot design (A/B tests)")
st.dataframe(t["ab_test_design"][["test", "design", "metric", "accounts_per_arm", "months_to_fill",
                                  "break_even"]]
             .style.format({"accounts_per_arm": "{:,.0f}", "months_to_fill": "{:.1f}"}),
             hide_index=True, use_container_width=True)

with st.expander("Explore the scored accounts"):
    tier = st.selectbox("Tier", sorted(scored["tier"].astype(str).unique()))
    sub = scored[scored["tier"].astype(str) == tier]
    st.plotly_chart(px.histogram(sub, x="grade", color_discrete_sequence=[NAVY],
                                 category_orders={"grade": list("ABCDEFG")}, height=300),
                    use_container_width=True)
    st.dataframe(sub.head(200), use_container_width=True)
