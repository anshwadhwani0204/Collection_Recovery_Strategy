# Recovering More From Written-Off Loans

A consulting-style case study on **2.26 million real Lending Club loans (2007–2018)**.
A lender writes off $2.1B of bad loans and gets back only about **12 cents per dollar**.
With a collections team that can work just 1 in 5 accounts, how can it recover more?

The project answers three questions, in the order a consultant would:

| | Question | Answer |
|---|---|---|
| 1 | **Who** should the team work? | Rank accounts by *chance to settle × balance*. The top-20% queue holds **39%** of all settlement dollars, against 20% for a random queue and 35% for "biggest balance first". |
| 2 | **What** should we offer? | **Never settle below 45% of the balance.** Those offers collect 35¢ per $; offers at 45–55% collect 42¢, in every loan grade. This pays off as long as 75%+ of borrowers still accept the higher offer. Plan length doesn't change dollars collected, so offer it flexibly. |
| 3 | How do we **prove** it? | Two A/B tests, about 1,400 and 700 accounts per group, each taking 1–2 months of volume, each with a break-even pass mark. |

**Estimated impact: about +$3.2M a year with the same team** in the base case. The range is $0.9M to $6.5M, depending on two numbers the pilots will measure.

---

## What I found

1. **Settling beats selling, about 3 to 1.** Settled accounts return 37¢ per $ (47¢ when the deal is paid in full). Accounts that don't settle bunch tightly at 10–15¢ with almost nothing above 25¢, which looks like a bulk debt sale. *(This is an inference, flagged as a risk below.)*
2. **Prioritisation matters, but the model is modest.** XGBoost scores settlement with AUC 0.60 on unseen 2017–18 data, about the same as a simple logistic regression. Application data says little about whether someone will settle. Combining the score with balance still beats every simple rule, and the top-scored 10% settle **3.6×** more often than the bottom 10%.
3. **Completion rate is the wrong KPI.** Short payment plans complete 90% of the time and 13+ month plans only 68%. Yet *both collect the same 41¢ per dollar*, because broken long plans had already paid a lot. I first planned to recommend shorter plans; measuring dollars changed the answer.
4. **Low offers leave money on the table.** Asking for 45–55% instead of under 45% lowers completion slightly (87% → 83%) but collects 7¢ more per $. This holds inside every grade, A through G. The catch: a borrower who refuses the higher offer gets sold for ~14¢ instead of paying ~35¢, so the 45% floor only pays off if at least **75%** of borrowers still accept.

## Recommendations

| Tier | Accounts / yr | Action | Offer |
|---|---|---|---|
| 1. Work now (top 20%) | ~15K | Agent call within 30 days, then SMS/email | Settle at 45–55%, flexible plan length |
| 2. Digital offer (next 30%) | ~22K | Automated SMS + email with self-serve link | Settle at 45–55%, flexible plan length |
| 3. Sell (bottom 50%) | ~37K | No outreach, include in next debt sale | n/a |

Net gain per year. Each lever depends on one number that nobody knows until the pilot runs, so each is shown as a range with its break-even point:

| Lever | Cautious | **Base case** | Optimistic | Break-even |
|---|---|---|---|---|
| A. Work the top-20% queue before selling | $0.6M (+10% lift) | **$2.2M** (+25% lift) | $4.9M (+50% lift) | 4% lift |
| B. 45% floor on settlement offers | $0.3M (80% accept) | **$0.9M** (90% accept) | $1.5M (100% accept) | 75% accept |
| **Total** | $0.9M | **≈ $3.2M** | $6.5M | |

---

## Project structure

```
Collections_Recovery_Project/
├── README.md                  <- you are here
├── INTERVIEW_GUIDE.md         <- how to pitch this in 30 seconds / 2 minutes + likely questions
├── run_all.sh                 <- runs the whole pipeline (about 1 minute)
├── requirements.txt
├── sql/
│   ├── 01_prepare.sql         <- raw CSV -> clean SQLite tables
│   └── 02_diagnose.sql        <- every "where is the money?" query
├── src/
│   ├── common.py              <- paths, chart style, business assumptions
│   ├── 01_prepare.py          <- STEP 1  clean the data
│   ├── 02_diagnose.py         <- STEP 2  size the problem (charts 01-06)
│   ├── 03_prioritize.py       <- STEP 3  settlement model + who to work (charts 07-10)
│   ├── 04_offer_and_test.py   <- STEP 4  offer design, business case, A/B sizing (charts 11-13)
│   ├── 05_build_excel.py      <- STEP 5  Excel workbook with live business-case formulas
│   └── 06_build_deck.py       <- STEP 6  14-slide client deck with speaker notes
├── dashboard/app.py           <- interactive Streamlit dashboard
├── outputs/
│   ├── charts/                <- 13 PNG charts, numbered in story order
│   └── tables/                <- every result as CSV (scored_accounts_for_tableau.csv for Tableau)
├── deliverables/
│   ├── Collections_Strategy_Deck.pptx
│   └── Collections_Analysis.xlsx
└── data/
    ├── raw/                   <- accepted_2007_to_2018Q4.csv (1.7 GB, not for sharing)
    └── processed/             <- loans.db, the SQLite database made by step 1
```

**Suggested reading order:** this README → the deck → `outputs/charts/` in number order → the `src/` scripts (each one opens with a plain-English docstring saying what it does and why).

## How to run

```bash
pip install -r requirements.txt
```

```bash
./run_all.sh
```

```bash
streamlit run dashboard/app.py
```

To run your own SQL, open the database that step 1 builds (or open the same file in DB Browser for SQLite):

```bash
sqlite3 data/processed/loans.db
```

```sql
SELECT grade, COUNT(*) AS accounts,
       ROUND(SUM(recoveries) / SUM(balance_at_chargeoff), 3) AS cents_per_dollar
FROM charged_off
GROUP BY grade;
```

It holds three tables: `portfolio` (all 2.26M loans), `charged_off` (the 269K written-off loans) and `scored_accounts` (the 2017-18 accounts with their score and tier).

All business assumptions (team capacity 20%, $30 cost per account worked, 12-month recovery window) live at the top of `src/common.py`. Change one and re-run to see the effect. In the Excel workbook the yellow cells on the *Business Case* sheet do the same live.

**Tableau:** load `outputs/tables/scored_accounts_for_tableau.csv` into Tableau Public. It has one row per account with its tier, score and outcome.

## Method notes

- **Population:** loans with status *Charged Off*. Recovery is only judged on loans written off ≥12 months before the data ends (March 2019), so each one had time to be collected.
- **No leakage:** the model only uses facts known on the day of write-off. Payment-history fields such as `last_pymnt_amnt` are excluded because, for settled loans, they can contain settlement payments.
- **Out-of-time validation:** trained on 2014–2016 write-offs, tested on 2017 to March 2018. This mirrors scoring next year's write-offs.
- **Fair offer comparison:** only settlement deals whose agreed term had fully ended are used. Otherwise long plans would look worse just because they hadn't finished yet.
- **KPI = cents collected per $ owed**, not completion rate (see finding 3).

## Honest limitations

- **Debt sales are inferred.** The dataset has no "sold" flag. The tight 10–15¢ cluster is strong evidence but would need confirming with the lender.
- **Offers weren't randomised.** Borrowers negotiate their terms. Within-grade checks help, but only the A/B test proves cause and effect. We also never see offers that were *refused*. That matters: the 45% floor loses money if fewer than 75% of borrowers still accept, so Test B measures cents per $ across everyone offered, refusals included.
- **The score is modest (AUC 0.60).** The settlement rate also doubled between training and test years (6.8% → 13.8%) as the programme grew, so predicted probabilities run low. The *ranking* still holds. In production, re-score monthly and add engagement data (calls answered, replies, promises to pay).

## Data

Lending Club accepted loans 2007–2018Q4 (`accepted_2007_to_2018Q4.csv`). The original is on [Kaggle](https://www.kaggle.com/datasets/wordsforthewise/lending-club); this copy was downloaded from a CC0 mirror on [Hugging Face](https://huggingface.co/datasets/codesignal/lending-club-loan-accepted).

Tools: SQL (SQLite), Python (pandas, scikit-learn, XGBoost, matplotlib, plotly), Streamlit, Excel (openpyxl), PowerPoint (python-pptx).
