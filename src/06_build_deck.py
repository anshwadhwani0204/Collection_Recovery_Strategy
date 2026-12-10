"""STEP 6 - Build the client deck: deliverables/Collections_Strategy_Deck.pptx

Every number and chart is read from outputs/tables, so re-running the
pipeline refreshes the deck. Charts are native PowerPoint charts (editable).
Speaker notes on each slide tell you what to say.
"""
import pandas as pd
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from common import ROOT, TABLES

OUT = ROOT / "deliverables" / "Collections_Strategy_Deck.pptx"
NAVY, ORANGE, GREY = RGBColor(0x1B, 0x2A, 0x41), RGBColor(0xE8, 0x73, 0x1C), RGBColor(0x9A, 0xA5, 0xB1)
INK, MUTED, WHITE = RGBColor(0x1F, 0x29, 0x33), RGBColor(0x5F, 0x6B, 0x7A), RGBColor(0xFF, 0xFF, 0xFF)
TINT, BLUE = RGBColor(0xF1, 0xF4, 0xF8), RGBColor(0x1F, 0x4E, 0x79)
FONT = "Calibri"

t = {p.stem: pd.read_csv(p) for p in TABLES.glob("*.csv") if "tableau" not in p.stem}
h, ms = t["headline"].iloc[0], t["model_summary"].iloc[0]
strat, case, ab = t["strategy_comparison"], t["business_case"], t["ab_test_design"]
offer_pct = t["offer_by_pct"]
by_scen = case.pivot(index="scenario", columns="lever", values="net_gain_per_year")
LEVER_A, LEVER_B = by_scen.columns  # columns sort as "A: ...", "B: ..."
total_gain = by_scen.loc["base"].sum()
bci = t["business_case_inputs"].iloc[0]  # break-even points
dec = t["score_deciles"]
decile_ratio = dec["actual"].iloc[-1] / dec["actual"].iloc[0]


def m(x):
    return f"${x / 1e9:.1f}B" if x >= 1e9 else f"${x / 1e6:.1f}M"


prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


# ---- helpers ---------------------------------------------------------------------
def text(slide, x, y, w, h, runs, size=16, color=INK, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, name=None):
    """runs: a string, or list of paragraphs; a paragraph is a string or list of (text, opts)."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        box.name = name
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0)
    paras = runs if isinstance(runs, list) else [runs]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(6)
        for seg in (para if isinstance(para, list) else [(para, {})]):
            r = p.add_run()
            r.text = seg[0]
            o = seg[1]
            r.font.name = FONT
            r.font.size = Pt(o.get("size", size))
            r.font.bold = o.get("bold", bold)
            r.font.italic = o.get("italic", False)
            r.font.color.rgb = o.get("color", color)
    return box


def rect(slide, x, y, w, h, fill, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    s.line.fill.background()
    s.shadow.inherit = False
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = 0.08
    return s


def new_slide(title, notes, dark=False, kicker=None, size=30):
    s = prs.slides.add_slide(BLANK)
    bg = s.background.fill
    bg.solid()
    bg.fore_color.rgb = NAVY if dark else WHITE
    if kicker:
        text(s, 0.6, 0.35, 12, 0.4, kicker.upper(), size=12, bold=True, color=ORANGE)
    text(s, 0.6, 0.65, 12.1, 0.9, title, size=size, bold=True, color=WHITE if dark else NAVY)
    s.notes_slide.notes_text_frame.text = notes
    return s


def stat(slide, x, y, w, h, big, label, fill=TINT, big_color=NAVY, label_color=MUTED):
    rect(slide, x, y, w, h, fill)
    text(slide, x + 0.25, y + 0.2, w - 0.5, h * 0.5, big, size=36, bold=True, color=big_color)
    text(slide, x + 0.25, y + h * 0.55, w - 0.5, h * 0.42, label, size=14, color=label_color)


def numbered(slide, x, y, n, head, body, w=5.6, dark=False):
    c = rect(slide, x, y, 0.5, 0.5, ORANGE, MSO_SHAPE.OVAL)
    tf = c.text_frame
    tf.margin_left = tf.margin_right = 0
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER
    r = tf.paragraphs[0].add_run()
    r.text, r.font.size, r.font.bold, r.font.color.rgb, r.font.name = str(n), Pt(16), True, WHITE, FONT
    text(slide, x + 0.75, y - 0.02, w, 1.3,
         [[(head, {"bold": True, "size": 18})], body], size=15, color=WHITE if dark else INK)


def chart(slide, kind, x, y, w, h, cats, series, colors, fmt="0%", legend=False,
          labels=True, label_fmt=None, axis_max=None, gap=60, title=None, axis=False):
    cd = CategoryChartData()
    cd.categories = cats
    for name, vals in series.items():
        cd.add_series(name, vals)
    gf = slide.shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), cd)
    c = gf.chart
    c.font.name, c.font.size, c.font.color.rgb = FONT, Pt(13), MUTED
    c.has_legend = legend
    if legend:
        c.legend.position = XL_LEGEND_POSITION.TOP
        c.legend.include_in_layout = False
        c.legend.font.size = Pt(13)
    if title:
        c.has_title = True
        c.chart_title.text_frame.text = title
        c.chart_title.text_frame.paragraphs[0].runs[0].font.size = Pt(14)
        c.chart_title.text_frame.paragraphs[0].runs[0].font.bold = True
    else:
        c.has_title = False
    va = c.value_axis
    va.has_major_gridlines = False
    va.visible = axis
    va.tick_labels.font.size = Pt(12)
    va.tick_labels.number_format, va.tick_labels.number_format_is_linked = fmt, False
    if axis_max:
        va.maximum_scale = axis_max
    va.minimum_scale = 0
    c.category_axis.format.line.color.rgb = GREY
    c.category_axis.tick_labels.font.size = Pt(13)
    plot = c.plots[0]
    plot.gap_width = gap
    if len(series) > 1:
        plot.overlap = -10
    for s, col in zip(plot.series, colors):
        s.format.fill.solid()
        s.format.fill.fore_color.rgb = col
    if labels:
        plot.has_data_labels = True
        dl = plot.data_labels
        dl.number_format, dl.number_format_is_linked = label_fmt or fmt, False
        dl.position = XL_LABEL_POSITION.OUTSIDE_END
        dl.font.size, dl.font.bold, dl.font.color.rgb = Pt(13), True, INK
    return c


def table(slide, x, y, w, df, col_w, font=13):
    rows, cols = df.shape[0] + 1, df.shape[1]
    tb = slide.shapes.add_table(rows, cols, Inches(x), Inches(y), Inches(w), Inches(0.5 * rows)).table
    for j, cw in enumerate(col_w):
        tb.columns[j].width = Inches(cw)
    for i in range(rows):
        for j in range(cols):
            cell = tb.cell(i, j)
            cell.text = str(df.columns[j] if i == 0 else df.iat[i - 1, j])
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if i == 0 else (TINT if i % 2 else WHITE)
            cell.margin_left = cell.margin_right = Inches(0.1)
            for p in cell.text_frame.paragraphs:
                for r in p.runs:
                    r.font.name, r.font.size = FONT, Pt(font)
                    r.font.bold = i == 0
                    r.font.color.rgb = WHITE if i == 0 else INK
    return tb


# ---- 1. title ------------------------------------------------------------------------
s = new_slide("Recover more from written-off loans",
              "Open with the one-line problem: lenders write off billions and recover very "
              "little of it. This deck shows who to work, what to offer, and how to prove it "
              "with a pilot, using 2.26M real Lending Club loans.", dark=True, size=44)
text(s, 0.6, 1.75, 11, 1.2, "Who to work, what to offer, and how to prove it", size=24,
     color=GREY)
text(s, 0.6, 5.9, 11, 0.9, "Collections strategy case study  |  Lending Club loans 2007-2018 "
     "(2.26M loans, 184K written off)", size=15, color=GREY)
stat(s, 0.6, 3.2, 3.6, 1.9, m(h.dollars_written_off), "written off, mature loans",
     fill=BLUE, big_color=WHITE, label_color=WHITE)
stat(s, 4.45, 3.2, 3.6, 1.9, f"{h.recovery_rate * 100:.0f}¢", "recovered per $ today",
     fill=BLUE, big_color=WHITE, label_color=WHITE)
stat(s, 8.3, 3.2, 3.6, 1.9, f"+{m(total_gain)}", "estimated extra recovery per year",
     fill=ORANGE, big_color=WHITE, label_color=WHITE)

# ---- 2. executive summary --------------------------------------------------------------
s = new_slide("Settle more of the right accounts, and stop under-pricing the deals",
              "Pyramid principle: answer first. Three findings, two actions, one number. "
              "Stress that the $ figure is an estimate the pilot will confirm.",
              kicker="Executive summary")
settle, sale = ms.settle_rate, ms.sale_rate
numbered(s, 0.6, 1.9, 1, "Settling beats selling, about 3 to 1",
         f"Settled accounts return {settle * 100:.0f}¢ per $; sold debt returns {sale * 100:.0f}¢. "
         "Yet most written-off debt ends up sold.", w=7.2)
numbered(s, 0.6, 3.4, 2, "Work the right 20%, not the biggest balances",
         f"A model-ranked queue holds {strat.share_of_settlement_dollars[2]:.0%} of settlement $ "
         f"vs {strat.share_of_settlement_dollars[1]:.0%} for biggest-balance-first and "
         f"{strat.share_of_settlement_dollars[0]:.0%} at random.", w=7.2)
numbered(s, 0.6, 4.9, 3, "Never settle below 45% of the balance",
         f"Offers under 45% collect {offer_pct.cents_per_dollar[0] * 100:.0f}¢ per $; 45-55% "
         f"offers collect {offer_pct.cents_per_dollar[1] * 100:.0f}¢, in every loan grade. "
         f"Pays off if {bci.breakeven_accept:.0%}+ of borrowers still accept.", w=7.2)
rect(s, 9.0, 1.9, 3.7, 4.3, NAVY)
text(s, 9.3, 2.2, 3.1, 0.5, "ESTIMATED IMPACT", size=13, bold=True, color=ORANGE)
text(s, 9.3, 2.7, 3.1, 1.0, f"+{m(total_gain)}", size=44, bold=True, color=WHITE)
text(s, 9.3, 3.7, 3.1, 2.4, ["extra recovery per year at the same team size",
                             "To be confirmed by two pilots of ~2 months each"],
     size=15, color=WHITE)

# ---- 3. the problem --------------------------------------------------------------------
s = new_slide("The lender writes off $2B+ and gets back about 12 cents per dollar",
              "Size the prize before solving it. 'Mature' means written off 12+ months before "
              "the data ends, so each loan had time to be collected.", kicker="The problem")
cards = [(m(h.dollars_lent), "lent across 2.26M loans"),
         (m(h.dollars_written_off), f"written off on {h.loans_written_off / 1e3:.0f}K loans"),
         (f"{h.recovery_rate * 100:.0f}¢", "recovered per $ written off"),
         (f"{1 - h.share_with_any_recovery:.0%}", "of accounts return nothing at all")]
for i, (big, lab) in enumerate(cards):
    stat(s, 0.6 + i * 3.1, 2.0, 2.85, 2.0, big, lab)
rect(s, 0.6, 4.6, 12.15, 1.6, TINT)
text(s, 0.9, 4.75, 11.6, 1.4,
     [[("The question  ", {"bold": True, "color": ORANGE}),
       ("A collections team can only work about 1 in 5 written-off accounts. "
        "Which accounts should it work, and what should it offer, to recover more money "
        "with the same team?", {})]], size=18, anchor=MSO_ANCHOR.MIDDLE)

# ---- 4. where the money comes from ------------------------------------------------------
o = t["by_outcome"]
s = new_slide("Accounts that settle pay back 3-4x more than accounts that don't",
              "This is the key insight of the diagnosis. Settlement = the borrower agrees to pay "
              "a % of the debt to close it. Completed settlements return 47 cents; everything "
              "else 0-14 cents.", kicker="Diagnosis")
chart(s, XL_CHART_TYPE.BAR_CLUSTERED, 0.6, 1.7, 7.6, 5.2,
      list(o["outcome"].str[3:][::-1]), {"Cents per $": list(o["recovery_rate"][::-1])},
      [BLUE], label_fmt="0%", axis_max=0.6)
text(s, 8.7, 2.0, 4.0, 4.6,
     [[("What happened to each account", {"bold": True, "size": 18})],
      f"Settled & paid: {o.accounts[0]:,} accounts at {o.recovery_rate[0]:.0%} of balance",
      f"No settlement: {o.accounts[3]:,} accounts at {o.recovery_rate[3]:.0%}",
      f"Nothing recovered: {o.accounts[4]:,} accounts",
      [("So what: ", {"bold": True, "color": ORANGE}),
       ("every extra settlement is worth roughly 3x what selling the same debt brings.", {})]],
     size=15)

# ---- 5. selling is the default ------------------------------------------------------------
d = t["sale_rate_distribution"]
d = d[d["recovery_pct_bucket"] <= 45]
s = new_slide("Accounts that don't settle bunch at 10-15 cents: the debt is being sold",
              "Interpretation, stated as an inference: borrower repayments would be spread out; "
              "a tight cluster at 10-15 cents with almost nothing above 25 cents is what a bulk "
              "debt sale looks like.", kicker="Diagnosis")
c = chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 0.6, 1.7, 7.6, 5.2,
          [f"{int(b)}-{int(b) + 5}¢" for b in d["recovery_pct_bucket"]],
          {"Accounts": list(d["accounts"])}, [GREY], fmt="#,##0", gap=30)
pt = c.plots[0].series[0].points[int(d["accounts"].values.argmax())]
pt.format.fill.solid()
pt.format.fill.fore_color.rgb = ORANGE
text(s, 8.7, 2.0, 4.0, 4.6,
     [[("Recovered per $ on non-settled accounts", {"bold": True, "size": 18})],
      f"{d.accounts.max():,} accounts land in one 5-cent band (10-15¢)",
      "Almost none recover more than 25¢",
      [("So what: ", {"bold": True, "color": ORANGE}),
       (f"selling caps recovery at ~{sale * 100:.0f}¢. Keep the accounts most likely to "
        "settle and work them first.", {})]], size=15)

# ---- 6. approach --------------------------------------------------------------------------
s = new_slide("Three questions, answered with data, then tested in a pilot",
              "Walk the structure: who, what, prove. Mention tools: SQL (SQLite) for "
              "diagnosis, Python + XGBoost for scoring, Excel for the business case, "
              "Streamlit dashboard.", kicker="Approach")
steps = [("1  WHO to work", "Score every written-off account on its chance to settle x balance. "
          "Rank and fill the team's capacity from the top.",
          "XGBoost + logistic regression, trained on 2014-16, tested on 2017-18"),
         ("2  WHAT to offer", "Compare settlement terms on money actually collected, not on "
          "how many deals 'complete'.", "15K settlement deals whose term had fully ended"),
         ("3  PROVE it", "Size the gain, then run two A/B tests before rolling out.",
          "Business case with live Excel model + sample-size maths")]
for i, (head, body, how) in enumerate(steps):
    x = 0.6 + i * 4.2
    rect(s, x, 2.0, 3.8, 4.3, TINT)
    text(s, x + 0.3, 2.25, 3.2, 0.6, head, size=20, bold=True, color=NAVY)
    text(s, x + 0.3, 2.95, 3.2, 1.9, body, size=16)
    text(s, x + 0.3, 4.95, 3.2, 1.2, how, size=13, color=MUTED)
    if i < 2:
        arrow = rect(s, x + 3.85, 3.95, 0.3, 0.4, ORANGE, MSO_SHAPE.RIGHT_ARROW)

# ---- 7. who to work -------------------------------------------------------------------------
s = new_slide(f"The model's queue holds "
              f"{strat.share_of_settlement_dollars[2] / strat.share_of_settlement_dollars[0]:.0f}x "
              "the settlement $ of random picks",
              "Validation is out-of-time: trained on 2014-16 write-offs, tested on 2017-18. Be "
              "honest: AUC is only 0.60 because application data says little about whether "
              "someone will settle. Most of the lift comes from combining probability with "
              "balance. Engagement data (calls, replies, promises to pay) is the missing signal.",
              kicker="1. Who to work")
chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 0.6, 1.9, 7.2, 5.0,
      ["Random", "Biggest balance first", "Model"],
      {"Share of settlement $ in queue": list(strat["share_of_settlement_dollars"])},
      [GREY], axis_max=0.5, gap=70)
c = s.shapes[-1].chart
for i, col in enumerate([GREY, BLUE, ORANGE]):
    p = c.plots[0].series[0].points[i]
    p.format.fill.solid()
    p.format.fill.fore_color.rgb = col
text(s, 0.6, 1.6, 7, 0.4, "% of all settlement dollars inside the worked queue (2017-18 test)",
     size=13, color=MUTED)
stat(s, 8.4, 1.9, 4.3, 1.55, f"{decile_ratio:.1f}x", "top-scored 10% settle this much more "
     "often than the bottom 10%")
stat(s, 8.4, 3.65, 4.3, 1.55, f"{ms.auc_xgboost:.2f}", "AUC (0.5 = coin flip). Modest, so "
     "pair the score with balance")
stat(s, 8.4, 5.4, 4.3, 1.55, f"{strat.settlers_found[2]:,}",
     f"settlers found in a {strat.accounts_worked[2] / 1e3:.0f}K-account queue")

# ---- 8. drivers ------------------------------------------------------------------------------
fi = t["feature_importance"].set_axis(["feature", "importance"], axis=1).head(8)[::-1]
nice = {"balance_at_chargeoff": "Balance written off", "funded_amnt": "Original loan size",
        "addr_state": "Borrower's state", "int_rate": "Interest rate", "fico": "FICO score",
        "installment": "Monthly instalment", "log_income": "Annual income",
        "grade_num": "Loan grade", "tot_cur_bal": "Total current debt", "purpose": "Loan purpose",
        "home_ownership": "Home ownership", "revol_util": "Card utilisation",
        "term_months": "Loan term", "dti": "Debt-to-income", "mort_acc": "Mortgage accounts",
        "credit_age_years": "Credit history length", "revol_bal": "Card balance",
        "loan_to_income": "Loan / income", "emp_years": "Years employed",
        "verification_status": "Income verified?", "total_acc": "Total accounts",
        "open_acc": "Open accounts", "inq_last_6mths": "Recent credit enquiries",
        "pub_rec": "Public records (e.g. judgments)", "delinq_2yrs": "Past delinquencies",
        "pub_rec_bankruptcies": "Past bankruptcies", "application_type": "Joint application?"}
s = new_slide("State, loan grade and debt size drive the settlement score",
              "Feature importance from XGBoost (share of predictive gain). State matters, likely "
              "because debt-settlement companies are more active in some states. Only data "
              "known on the day of write-off is used, to avoid leaking the answer.",
              kicker="1. Who to work")
chart(s, XL_CHART_TYPE.BAR_CLUSTERED, 0.6, 1.7, 7.6, 5.3,
      [nice.get(f, f) for f in fi["feature"]], {"Importance": list(fi["importance"])}, [BLUE],
      label_fmt="0%", gap=50)
text(s, 8.7, 2.0, 4.0, 4.8,
     [[("How to read this", {"bold": True, "size": 18})],
      "Share of the model's predictive power that comes from each fact about the borrower.",
      "Payment-history fields were left out on purpose: for settled loans they can include "
      "settlement payments, which would leak the answer.",
      [("Next: ", {"bold": True, "color": ORANGE}),
       ("add engagement signals (calls answered, promises to pay) to sharpen the score.", {})]],
     size=15)

# ---- 9. plan length --------------------------------------------------------------------------
pl = t["offer_by_plan_length"]
s = new_slide("Long payment plans break more often, yet collect the same 41 cents per dollar",
              "This is the 'I was wrong at first' story: completion rate suggested capping plans "
              "at 6 months. Measuring dollars instead showed broken long plans had already paid "
              "a lot. Lesson: choose the KPI that is money, not a proxy.",
              kicker="2. What to offer")
chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 0.6, 1.7, 7.6, 5.3, list(pl["plan_length"].str[3:]),
      {"% of deals paid in full": list(pl["completion_rate"] * 100),
       "Cents collected per $ owed": list(pl["cents_per_dollar"] * 100)}, [GREY, ORANGE],
      legend=True, axis_max=105, gap=80, label_fmt='0"%"')
c = s.shapes[-1].chart
cents = c.plots[0].series[1].data_labels  # own labels for the cents series
cents.show_value = True
cents.number_format, cents.number_format_is_linked = '0"¢"', False
cents.position = XL_LABEL_POSITION.OUTSIDE_END
cents.font.size, cents.font.bold, cents.font.color.rgb = Pt(13), True, ORANGE
text(s, 8.7, 2.0, 4.0, 4.8,
     [[("Completion rate is the wrong KPI", {"bold": True, "size": 18})],
      f"Short plans complete {pl.completion_rate[1]:.0%} of the time; plans of 13+ months "
      f"only {pl.completion_rate[3]:.0%}.",
      "But dollars collected per $ owed are flat at ~41 cents.",
      [("So what: ", {"bold": True, "color": ORANGE}),
       ("offer flexible plan lengths freely. They help borrowers say yes and cost nothing.",
        {})]], size=15)

# ---- 10. offer size ---------------------------------------------------------------------------
g = t["offer_by_pct_and_grade"].pivot(index="grade", columns="offer_band",
                                       values="cents_per_dollar")
s = new_slide("Settling below 45% leaves about 7 cents per dollar on the table",
              "Asking for more lowers completion slightly but collects more money. The pattern "
              "holds inside every grade, so it is not just riskier borrowers getting lower "
              "offers. Caveat: we only see accepted offers, which is why the pilot measures "
              "acceptance too.", kicker="2. What to offer")
chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 0.6, 1.7, 8.0, 5.3, list(g.index),
      {c[3:]: list(g[c] * 100) for c in g.columns}, [GREY, BLUE, ORANGE], legend=True,
      labels=False, gap=60, fmt='0"¢"', axis=True)
text(s, 0.6, 1.45, 8, 0.4, "Cents collected per $ owed, by loan grade and offer size",
     size=13, color=MUTED)
stat(s, 9.0, 1.9, 3.7, 1.6, f"{offer_pct.cents_per_dollar[0] * 100:.0f}¢",
     "per $ when the offer is below 45%")
stat(s, 9.0, 3.7, 3.7, 1.6, f"{offer_pct.cents_per_dollar[1] * 100:.0f}¢",
     "per $ at 45-55%, the recommended band")
stat(s, 9.0, 5.5, 3.7, 1.4, f"{offer_pct.completion_rate[0]:.0%} vs "
     f"{offer_pct.completion_rate[1]:.0%}", "completion: barely changes", big_color=MUTED)

# ---- 11. playbook --------------------------------------------------------------------------------
pb = t["playbook"]
s = new_slide("A simple three-tier playbook the collections team can run tomorrow",
              "Tiers come straight from the model ranking. Tier 3 is still sold, so the "
              "lender keeps its sale income on the accounts least likely to settle.",
              kicker="Recommendation")
tbl = pd.DataFrame({
    "Tier": ["1  Work now", "2  Digital offer", "3  Sell"],
    "Accounts / yr": [f"{a / 1.25 / 1e3:.0f}K" for a in pb["accounts"]],
    "Avg balance": [f"${b / 1e3:.1f}K" for b in pb["avg_balance"]],
    "Settle rate": [f"{r:.0%}" for r in pb["actual_settle_rate"]],
    "Action": list(pb["channel"]),
    "Offer": list(pb["offer"]),
})
table(s, 0.6, 1.9, 12.15, tbl, [1.8, 1.4, 1.4, 1.2, 3.4, 2.95], font=14)
rect(s, 0.6, 5.4, 12.15, 1.2, TINT)
text(s, 0.9, 5.5, 11.6, 1.0,
     [[("Guardrails  ", {"bold": True, "color": ORANGE}),
       ("Re-score accounts every month. Follow debt-collection rules on contact frequency and "
        "disclosures (e.g. FDCPA / Reg F in the US). Keep a 10% hold-out group so the gain "
        "can always be measured.", {})]], size=15, anchor=MSO_ANCHOR.MIDDLE)

# ---- 12. business case ------------------------------------------------------------------------
SCEN = ["cautious", "base", "optimistic"]
s = new_slide(f"Worth about {m(total_gain)} a year with the same team",
              "Each lever rests on one number the pilot will measure. Lever A: how much outreach "
              "lifts settlement (it pays for itself above a ~4% lift). Lever B: how many "
              "borrowers still accept a 45%+ offer. Those who refuse get sold at ~14 cents "
              "instead, so below ~75% acceptance the floor loses money. Open the Excel model to "
              "change any yellow assumption live.", kicker="Business case")
chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 0.6, 1.95, 7.6, 4.55,
      [f"{name} ({m(by_scen.loc[k].sum())})"
       for name, k in zip(["Cautious", "Base case", "Optimistic"], SCEN)],
      {"A: Work the top-20% queue": list(by_scen.loc[SCEN, LEVER_A] / 1e6),
       "B: 45% offer floor": list(by_scen.loc[SCEN, LEVER_B] / 1e6)},
      [BLUE, ORANGE], fmt='"$"0.0"M"', legend=True, axis_max=6, gap=60)
text(s, 0.6, 1.5, 7.6, 0.4, "Net gain per year by lever, $M (scenario total in brackets)",
     size=13, color=MUTED)
text(s, 0.6, 6.6, 7.6, 0.6, "Cautious: outreach lifts settlements +10% and 80% of borrowers "
     "still accept the higher offer. Base: +25%, 90%. Optimistic: +50%, 100%.", size=12,
     color=MUTED)
stat(s, 8.6, 1.95, 4.1, 1.5, m(by_scen.loc["base", LEVER_A]),
     f"Lever A, base: +25% lift (break-even {bci.breakeven_lift:.0%})")
stat(s, 8.6, 3.65, 4.1, 1.5, m(by_scen.loc["base", LEVER_B]),
     f"Lever B, base: 90% accept (break-even {bci.breakeven_accept:.0%})")
stat(s, 8.6, 5.35, 4.1, 1.5, m(total_gain), "Total per year, base case", fill=NAVY,
     big_color=WHITE, label_color=WHITE)

# ---- 13. pilot ---------------------------------------------------------------------------------
s = new_slide("Prove it with two A/B tests before rolling out",
              "Sample sizes use 5% significance and 80% power. Test A's hold-out is drawn from "
              "the SAME top-20% queue, so it measures the effect of outreach, not of the "
              "ranking. Test B's metric includes borrowers who refuse, so a higher floor can't "
              "look good just by losing deals.", kicker="Prove it")
for i, r in ab.iterrows():
    x = 0.6 + i * 6.2
    rect(s, x, 1.9, 5.9, 4.8, TINT)
    text(s, x + 0.35, 2.1, 5.2, 0.6, r["test"], size=19, bold=True, color=NAVY)
    text(s, x + 0.35, 2.85, 5.2, 2.4,
         [[("Design  ", {"bold": True}), (r["design"], {})],
          [("Metric  ", {"bold": True}), (r["metric"], {})],
          [("Detect  ", {"bold": True}),
           (f"{r['baseline']:.0%} to {r['target']:.0%}" if i == 0 else
            f"{r['baseline'] * 100:.0f}¢ to {r['target'] * 100:.0f}¢ per $", {})],
          [("Break-even  ", {"bold": True}), (r["break_even"], {})]], size=15)
    text(s, x + 0.35, 5.25, 2.6, 1.3,
         [[(f"{r['accounts_per_arm']:,.0f}", {"bold": True, "size": 32, "color": ORANGE})],
          "accounts per group"], size=13, color=MUTED)
    text(s, x + 3.0, 5.25, 2.6, 1.3,
         [[(f"~{r['months_to_fill']:.0f} month{'s' if round(r['months_to_fill']) != 1 else ''}", {"bold": True, "size": 32, "color": ORANGE})],
          "of volume to fill"], size=13, color=MUTED)

# ---- 14. risks & next steps ------------------------------------------------------------------
s = new_slide("What could be wrong, and what we would do next",
              "Close by showing judgment: name the limits yourself before the interviewer does. "
              "Then the 90-day plan.", dark=True, kicker="Risks and next steps")
risks = [("Sale prices are inferred", "The data has no 'sold' flag; the 10-15¢ cluster is "
          "strong evidence, but should be confirmed with the client's sale records."),
         ("Offers were not random", "Borrowers negotiate their terms and refused offers are "
          f"never seen. The 45% floor only pays if {bci.breakeven_accept:.0%}+ still accept; "
          "the A/B test settles it."),
         ("The score is modest", "AUC 0.60 from application data. Adding engagement and "
          "conversation data is the biggest upgrade available.")]
for i, (head, body) in enumerate(risks):
    numbered(s, 0.6, 1.9 + i * 1.6, i + 1, head, body, w=5.4, dark=True)
rect(s, 7.4, 1.9, 5.35, 4.7, BLUE)
text(s, 7.7, 2.1, 4.8, 0.5, "NEXT 90 DAYS", size=13, bold=True, color=ORANGE)
text(s, 7.7, 2.6, 4.8, 3.9,
     [[("Weeks 1-2  ", {"bold": True}), ("confirm sale prices and offer rules with the client; "
                                         "set up hold-out groups", {})],
      [("Weeks 3-10  ", {"bold": True}), ("run both pilots; track settlement rate and cents "
                                          "per $ weekly", {})],
      [("Weeks 11-12  ", {"bold": True}), ("read results, roll out the winning rules, "
                                           "re-train the score with engagement data", {})]],
     size=16, color=WHITE)

prs.save(OUT)
print(f"Saved {OUT.relative_to(ROOT)} ({len(prs.slides)} slides)")
