"""STEP 5 - Excel workbook for the client.

deliverables/Collections_Analysis.xlsx
  - Business Case : yellow cells are assumptions; every result is a live
                    Excel formula, so you can change an assumption in the room
  - one sheet per analysis table from steps 2-4
"""
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from common import ROOT, TABLES

OUT = ROOT / "deliverables" / "Collections_Analysis.xlsx"
OUT.parent.mkdir(exist_ok=True)
NAVY = "1B2A41"
HEAD = Font(bold=True, color="FFFFFF")
HEAD_FILL = PatternFill("solid", fgColor=NAVY)
INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")
BOLD = Font(bold=True)
USD, PCT, NUM = '"$"#,##0', "0.0%", "#,##0"

wb = Workbook()

# ---- Business Case sheet (live formulas) -------------------------------------------
ws = wb.active
ws.title = "Business Case"
x = pd.read_csv(TABLES / "business_case_inputs.csv").iloc[0]
ws["A1"] = "Collections business case: change the yellow cells and everything updates"
ws["A1"].font = Font(bold=True, size=14)

rows = [
    ("LEVER A: work the model's top-20% queue before selling", None, None),
    ("Accounts in the queue per year", x.queue_accounts_per_year, NUM),
    ("Today's settlement rate in the queue", x.queue_settle_rate, PCT),
    ("Average balance in the queue", x.queue_avg_balance, USD),
    ("Cents recovered per $ when an account settles", x.settle_recovery_rate, PCT),
    ("Cents recovered per $ when an account is sold", x.sale_recovery_rate, PCT),
    ("Cost to work one account ($)", x.cost_per_account, USD),
    ("Lift in settlement rate from proactive outreach", 0.25, PCT),
    ("Extra settlements per year", "=B3*B4*B9", NUM),
    ("Gross extra recovery", "=B10*B5*(B6-B7)", USD),
    ("Cost of working the queue", "=B3*B8", USD),
    ("NET GAIN PER YEAR (Lever A)", "=B11-B12", USD),
    ("Break-even lift (outreach just pays for itself)", "=B8/(B4*B5*(B6-B7))", PCT),
    (None, None, None),
    ("LEVER B: never settle below 45% of balance", None, None),
    ("Low offers (<45%) per year (for reference)", x.low_offer_deals_per_year, NUM),
    ("Balance on those offers ($)", x.low_offer_balance_per_year, USD),
    ("Cents per $ collected today on those offers", x.cents_today_on_low_offers, PCT),
    ("Extra cents per $ if the borrower accepts 45-55% (same grade)", x.cents_gap_low_vs_mid, PCT),
    ("Share of borrowers who still accept the higher offer", 0.90, PCT),
    ("Gain from borrowers who accept", "=B18*B21*B20", USD),
    ("Loss from borrowers who refuse (sold at the price in B7)", "=B18*(1-B21)*(B19-B7)", USD),
    ("NET GAIN PER YEAR (Lever B)", "=B22-B23", USD),
    ("Break-even acceptance (below this, the floor loses money)", "=(B19-B7)/(B20+B19-B7)", PCT),
    (None, None, None),
    ("TOTAL NET GAIN PER YEAR", "=B13+B24", USD),
]
inputs = {3, 4, 5, 6, 7, 8, 9, 18, 19, 20, 21}
for i, (label, value, fmt) in enumerate(rows, start=2):
    ws.cell(i, 1, label)
    if value is not None:
        c = ws.cell(i, 2, value)
        c.number_format = fmt
        if i in inputs:
            c.fill = INPUT_FILL
    if label and label.startswith(("LEVER", "NET", "TOTAL")):
        ws.cell(i, 1).font = BOLD
        ws.cell(i, 2).font = BOLD
    if label and label.startswith("Break-even"):
        ws.cell(i, 1).font = ws.cell(i, 2).font = Font(italic=True)
ws["D9"] = "Unknown until the pilot runs: try 10%, 25%, 50%"
ws["D21"] = "Unknown until the pilot runs: try 80%, 90%, 100%"
ws.column_dimensions["A"].width = 60
ws.column_dimensions["B"].width = 16

# ---- one sheet per table ----------------------------------------------------------------
sheets = {
    "Headline": "headline", "By Outcome": "by_outcome", "By Grade": "by_grade",
    "By Balance": "by_balance_band", "By Income": "by_income_band",
    "By Purpose": "by_purpose", "Top States": "by_state_top10",
    "Strategy Comparison": "strategy_comparison", "Model Drivers": "feature_importance",
    "Score Deciles": "score_deciles", "Offer - Plan Length": "offer_by_plan_length",
    "Offer - % of Balance": "offer_by_pct", "Offer - % by Grade": "offer_by_pct_and_grade",
    "Playbook": "playbook", "AB Test Design": "ab_test_design",
}
for title, name in sheets.items():
    df = pd.read_csv(TABLES / f"{name}.csv")
    ws = wb.create_sheet(title)
    ws.append([c.replace("_", " ").capitalize() for c in df.columns])
    for row in df.itertuples(index=False):
        ws.append(list(row))
    for j, col in enumerate(df.columns, start=1):
        head = ws.cell(1, j)
        head.font, head.fill = HEAD, HEAD_FILL
        head.alignment = Alignment(wrap_text=True, vertical="center")
        fmt = (NUM if col.startswith(("loans", "accounts", "deals", "settlers", "decile"))
               else PCT if any(k in col for k in ("rate", "share", "pct", "importance", "cents",
                                              "predicted", "actual", "baseline", "target"))
               else USD if any(k in col for k in ("written", "recovered", "dollars", "balance",
                                                   "fees", "lent", "gain", "cost"))
               else NUM)
        for r in range(2, ws.max_row + 1):
            if isinstance(ws.cell(r, j).value, (int, float)):
                ws.cell(r, j).number_format = fmt
        width = max(len(str(col)), *(len(str(v)) for v in df[col].head(50))) + 2
        ws.column_dimensions[get_column_letter(j)].width = min(width, 60)
    ws.freeze_panes = "A2"

wb.save(OUT)
print(f"Saved {OUT.relative_to(ROOT)} ({len(wb.sheetnames)} sheets)")
