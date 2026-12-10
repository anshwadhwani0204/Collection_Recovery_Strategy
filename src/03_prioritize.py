"""STEP 3 - Who should we work? Score every written-off account.

Business question
    Collectors can only work ~20% of written-off accounts. Everything else is
    sold to a debt buyer for ~10-13 cents per $. Which accounts are worth
    keeping and offering a settlement to?

Approach
    1. Model "Will this borrower settle?"  (XGBoost, plus a simple logistic
       regression as an easy-to-explain benchmark)
    2. Expected extra $ from working an account instead of selling it:
         P(settle) x balance x (settlement recovery rate - sale price)
    3. Rank accounts by that number and compare three ways of filling the
       20% queue: random, biggest balance first, and the model.

Validation is "out of time": train on loans written off 2014-2016, test on
loans written off 2017 to early 2018, exactly like using it on next year's
write-offs.
"""
import sqlite3

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier

from common import (BLUE, CAPACITY_SHARE, DB, GREY, ORANGE, TABLES,
                    money, save_chart)

con = sqlite3.connect(DB)

# ---- data ---------------------------------------------------------------------
df = pd.read_sql("""
    SELECT *, debt_settlement_flag = 'Y' AS settled
    FROM charged_off
    WHERE chargeoff_date BETWEEN '2014-01-01' AND '2018-03-01'
""", con)
df["log_income"] = np.log1p(df["annual_inc"])
df["grade_num"] = df["grade"].map({g: i for i, g in enumerate("ABCDEFG", 1)})
df["loan_to_income"] = df["funded_amnt"] / df["annual_inc"].clip(lower=1000)

# Only facts known on the day of write-off. Payment-history fields such as
# last_pymnt_amnt are left out on purpose: for settled loans they can include
# settlement payments, which would leak the answer into the model.
NUMERIC = ["balance_at_chargeoff", "funded_amnt", "term_months", "int_rate", "installment",
           "grade_num", "emp_years", "log_income", "loan_to_income", "dti", "fico",
           "delinq_2yrs", "inq_last_6mths", "open_acc", "pub_rec", "revol_bal",
           "revol_util", "total_acc", "mort_acc", "pub_rec_bankruptcies", "tot_cur_bal",
           "credit_age_years"]
CATEGORICAL = ["home_ownership", "verification_status", "purpose", "application_type", "addr_state"]
FEATURES = NUMERIC + CATEGORICAL

train = df[df["chargeoff_date"] < "2017-01-01"].copy()
test = df[df["chargeoff_date"] >= "2017-01-01"].copy()
print(f"Train: {len(train):,} accounts written off 2014-2016  (settle rate {train.settled.mean():.1%})")
print(f"Test : {len(test):,} accounts written off 2017-Mar 2018 (settle rate {test.settled.mean():.1%})")

# ---- model 1: logistic regression (simple benchmark) -----------------------------
prep = ColumnTransformer([
    ("num", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), NUMERIC),
    ("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=200), CATEGORICAL),
])
logit = make_pipeline(prep, LogisticRegression(max_iter=2000))
logit.fit(train[FEATURES], train["settled"])
auc_logit = roc_auc_score(test["settled"], logit.predict_proba(test[FEATURES])[:, 1])

# ---- model 2: XGBoost (main model) -------------------------------------------------
for c in CATEGORICAL:
    df[c] = df[c].astype("category")
    train[c] = pd.Categorical(train[c], categories=df[c].cat.categories)
    test[c] = pd.Categorical(test[c], categories=df[c].cat.categories)

xgb = XGBClassifier(n_estimators=400, max_depth=5, learning_rate=0.05, subsample=0.8,
                    colsample_bytree=0.8, enable_categorical=True, tree_method="hist",
                    eval_metric="auc", random_state=42)
xgb.fit(train[FEATURES], train["settled"])
test["p_settle"] = xgb.predict_proba(test[FEATURES])[:, 1]
auc_xgb = roc_auc_score(test["settled"], test["p_settle"])
print(f"\nModel quality on unseen 2017-18 accounts (AUC, 0.5 = coin flip, 1.0 = perfect)")
print(f"  Logistic regression : {auc_logit:.3f}")
print(f"  XGBoost             : {auc_xgb:.3f}")

# ---- expected value of working vs selling ---------------------------------------
# Measured on the TRAINING years only, then applied to the test year.
settlers = train[train["settled"] == 1]
SETTLE_RATE = settlers["recoveries"].sum() / settlers["balance_at_chargeoff"].sum()
non_settlers = train[(train["settled"] == 0) & (train["recoveries"] > 0)]
SALE_RATE = non_settlers["recoveries"].sum() / non_settlers["balance_at_chargeoff"].sum()
print(f"\nSettled accounts recover {SETTLE_RATE:.0%} of balance; sold accounts {SALE_RATE:.0%}")

test["extra_value"] = test["p_settle"] * test["balance_at_chargeoff"] * (SETTLE_RATE - SALE_RATE)

# ---- compare three ways to fill the queue -----------------------------------------
n_work = int(len(test) * CAPACITY_SHARE)
settle_dollars = test["recoveries"].where(test["settled"] == 1, 0)  # actual $ from settlers
total_settle_dollars = settle_dollars.sum()

rng = np.random.default_rng(42)
queues = {
    "Random (no prioritisation)": rng.permutation(test.index)[:n_work],
    "Biggest balance first": test["balance_at_chargeoff"].nlargest(n_work).index,
    "Model: highest expected value": test["extra_value"].nlargest(n_work).index,
}
rows = []
for name, idx in queues.items():
    q = test.loc[idx]
    rows.append({
        "strategy": name,
        "accounts_worked": len(q),
        "settlers_found": int(q["settled"].sum()),
        "share_of_all_settlers": q["settled"].sum() / test["settled"].sum(),
        "settlement_dollars_in_queue": settle_dollars.loc[idx].sum(),
        "share_of_settlement_dollars": settle_dollars.loc[idx].sum() / total_settle_dollars,
        "settle_rate_in_queue": q["settled"].mean(),
    })
strategies = pd.DataFrame(rows)
strategies.to_csv(TABLES / "strategy_comparison.csv", index=False)
print(f"\nFilling a queue of {n_work:,} accounts ({CAPACITY_SHARE:.0%} capacity):")
print(strategies[["strategy", "settle_rate_in_queue", "share_of_all_settlers",
                  "share_of_settlement_dollars"]].to_string(index=False,
      formatters={c: "{:.0%}".format for c in ["settle_rate_in_queue", "share_of_all_settlers",
                                                "share_of_settlement_dollars"]}))

# ---- what drives settlement? ---------------------------------------------------------
imp = (pd.Series(xgb.get_booster().get_score(importance_type="gain"))
       .reindex(FEATURES).fillna(0).sort_values(ascending=False))
(imp / imp.sum()).rename("importance").to_csv(TABLES / "feature_importance.csv")

# ---- save scored accounts (used by step 4, the dashboard and Tableau) ----------------
test["queue_rank"] = test["extra_value"].rank(ascending=False, method="first").astype(int)
test["tier"] = pd.cut(test["queue_rank"] / len(test), [0, 0.2, 0.5, 1.0],
                      labels=["1 - Work now (top 20%)", "2 - Digital offer (next 30%)",
                              "3 - Sell (bottom 50%)"])
keep = ["id", "grade", "purpose", "addr_state", "home_ownership", "annual_inc", "fico",
        "balance_at_chargeoff", "chargeoff_date", "p_settle", "extra_value", "queue_rank",
        "tier", "settled", "settlement_status", "recoveries"]
test[keep].to_sql("scored_accounts", con, if_exists="replace", index=False)
test[keep].to_csv(TABLES / "scored_accounts_for_tableau.csv", index=False)
pd.DataFrame([{"auc_logistic": auc_logit, "auc_xgboost": auc_xgb, "settle_rate": SETTLE_RATE,
               "sale_rate": SALE_RATE, "test_accounts": len(test), "queue_size": n_work}]
             ).to_csv(TABLES / "model_summary.csv", index=False)

# ---- charts -------------------------------------------------------------------------
# Gains curve: % of settlement $ captured vs % of accounts worked
order_model = test["extra_value"].sort_values(ascending=False).index
order_balance = test["balance_at_chargeoff"].sort_values(ascending=False).index
x = np.arange(1, len(test) + 1) / len(test) * 100
fig, ax = plt.subplots()
ax.plot(x, settle_dollars.loc[order_model].cumsum() / total_settle_dollars * 100,
        color=ORANGE, lw=2.5, label="Model (expected value)")
ax.plot(x, settle_dollars.loc[order_balance].cumsum() / total_settle_dollars * 100,
        color=BLUE, lw=2, label="Biggest balance first")
ax.plot([0, 100], [0, 100], color=GREY, ls=":", label="Random")
ax.axvline(CAPACITY_SHARE * 100, color="black", lw=1, ls="--")
m = strategies.iloc[2]["share_of_settlement_dollars"] * 100
ax.annotate(f"Working {CAPACITY_SHARE:.0%} of accounts\nreaches {m:.0f}% of settlement $",
            (CAPACITY_SHARE * 100, m), xytext=(35, m - 25), fontweight="bold", color=ORANGE,
            arrowprops=dict(arrowstyle="->", color=ORANGE))
ax.set_xlabel("% of written-off accounts worked (2017-18 test set)")
ax.set_ylabel("% of all settlement dollars captured")
ax.set_title("Model queue holds 2x the settlement $ of a random queue")
ax.legend(loc="lower right")
save_chart(fig, "07_gains_curve")

# Strategy bar chart
fig, ax = plt.subplots()
vals = strategies["share_of_settlement_dollars"] * 100
bars = ax.bar(["Random", "Biggest\nbalance first", "Model"], vals, color=[GREY, BLUE, ORANGE])
for b, v, d in zip(bars, vals, strategies["settlement_dollars_in_queue"]):
    ax.text(b.get_x() + b.get_width() / 2, v + 1, f"{v:.0f}%\n({money(d)})", ha="center",
            fontweight="bold")
ax.set_ylim(0, vals.max() * 1.3)
ax.set_ylabel("% of settlement $ inside the worked queue")
ax.set_title(f"Same team, same {CAPACITY_SHARE:.0%} capacity, very different results")
save_chart(fig, "08_strategy_comparison")

# Top drivers
top = (imp / imp.sum()).head(10)[::-1]
nice = {"balance_at_chargeoff": "Balance written off", "funded_amnt": "Original loan size",
        "term_months": "Loan term (36/60 mo)", "int_rate": "Interest rate",
        "installment": "Monthly instalment", "grade_num": "Loan grade",
        "emp_years": "Years employed", "log_income": "Annual income",
        "loan_to_income": "Loan / income", "dti": "Debt-to-income", "fico": "FICO score",
        "delinq_2yrs": "Past delinquencies", "inq_last_6mths": "Recent credit enquiries",
        "open_acc": "Open accounts", "pub_rec": "Public records", "revol_bal": "Card balance",
        "revol_util": "Card utilisation", "total_acc": "Total accounts",
        "mort_acc": "Mortgage accounts", "pub_rec_bankruptcies": "Past bankruptcies",
        "tot_cur_bal": "Total current debt", "credit_age_years": "Credit history (years)",
        "home_ownership": "Home ownership", "verification_status": "Income verified?",
        "purpose": "Loan purpose", "application_type": "Joint application?",
        "addr_state": "Borrower state"}
fig, ax = plt.subplots()
ax.barh([nice[i] for i in top.index], top.values * 100, color=BLUE)
ax.set_xlabel("Share of model's predictive power (%)")
ax.set_title("What predicts that a borrower will settle?")
save_chart(fig, "09_drivers")

# Calibration by decile: does a higher score really mean more settlement?
test["decile"] = pd.qcut(test["p_settle"].rank(method="first"), 10, labels=range(1, 11))
dec = test.groupby("decile", observed=True).agg(predicted=("p_settle", "mean"),
                                                actual=("settled", "mean")).reset_index()
dec.to_csv(TABLES / "score_deciles.csv", index=False)
fig, ax = plt.subplots()
ax.bar(dec["decile"].astype(int) - 0.2, dec["predicted"] * 100, width=0.4, color=GREY,
       label="Predicted")
ax.bar(dec["decile"].astype(int) + 0.2, dec["actual"] * 100, width=0.4, color=ORANGE,
       label="Actual")
ax.set_xticks(range(1, 11))
ax.set_xlabel("Score decile (1 = least likely to settle, 10 = most likely)")
ax.set_ylabel("Settlement rate (%)")
ax.set_title("Top-scored accounts settle 3.6x more often than bottom-scored")
ax.legend()
save_chart(fig, "10_score_deciles")
print("\nSaved scored accounts, 4 tables and 4 charts")
