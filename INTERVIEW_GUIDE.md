# How to talk about this project

## The 30-second version (for "tell me about yourself" or "walk me through a project")

> "I picked a problem close to what Prodigal works on: debt collections. Using 2.26 million
> real Lending Club loans, I looked at $2.1 billion of written-off debt where the lender
> was recovering only 12 cents per dollar. I found that accounts that settle pay back about
> three times more than debt that gets sold. So I built a model to decide **which** accounts
> a limited team should work, and analysed **what** settlement offer collects the most. The
> main surprise was that offers below 45% of the balance leave about 7 cents per dollar on
> the table. I sized it at roughly $3 million a year and designed two A/B tests to prove it
> before rollout."

## The 2-minute version (follow the deck)

1. **Situation.** A consumer lender has written off $2.1B. It recovers 12¢ per $, and 22% of accounts return nothing.
2. **Complication.** The team can only work about 1 in 5 accounts. Most debt that doesn't settle is sold for 10–15¢. A completed settlement brings 47¢.
3. **Question.** Which accounts should the team work, and what should it offer, to recover more with the same team?
4. **Who.** I scored every account on its chance to settle × balance, using only facts known on the day of write-off, trained on 2014–16 and tested on 2017–18. The ranked queue captures 39% of settlement dollars with 20% of the effort, against 20% at random.
5. **What.** Two findings:
   - Plan length doesn't matter for money. Long plans break more often but collect the same 41¢.
   - Offer size does. Asking for 45–55% instead of under 45% collects 7¢ more per $, in every grade.
6. **Impact and proof.** About $3.2M a year in the base case, with a range of $0.9M–$6.5M depending on what the pilots find. Two A/B tests with about 1,400 and 700 accounts per group, each taking 1–2 months, each with a break-even pass mark.
7. **Risks.** Debt sales are inferred, offers weren't random, and the score is modest. I'd confirm the first with the client and fix the other two with the pilot and engagement data.

## The story that makes you memorable

**"I was wrong at first, and the data told me."** Completion rates showed short payment plans finish 90% of the time and long ones only 68%. My first recommendation was "cap plans at 6 months". When I measured **dollars collected** instead, every plan length collected the same 41 cents, because broken long plans had already paid a lot before breaking. So I dropped that recommendation and found the real lever: offer size.

This shows the two things a consulting interviewer wants to see: you pick the KPI that is actually money, and you change your mind when the evidence says so.

## How it maps to the Prodigal job description

| JD says | What you did |
|---|---|
| **Diagnose:** find where the biggest opportunity lies | Sized $2.1B written off and found settle vs sell is the gap (47¢ vs 13¢) |
| **Strategize:** turn ambiguity into a clear strategy | Turned "recover more" into three questions: who, what, prove |
| **Deploy:** idea to live execution | Three-tier playbook with channel and offer per tier, plus guardrails |
| **Drive results:** experiment, iterate | Two A/B tests with sample sizes, hold-out groups and a 90-day plan |
| **Advise:** trusted advisor to leadership | 14-slide CXO deck, live Excel business case, dashboard |
| Excel, Python, SQL, BI tools | SQL (SQLite), Python/XGBoost, Excel with live formulas, Streamlit (and a Tableau-ready CSV) |

## Questions you will probably get, and good answers

**Q: Your AUC is only 0.60. Isn't the model weak?**
Yes, and I say so on the slide. Application data (income, FICO, loan purpose) says little about whether someone will settle years later. Two things still make it useful. First, the decision isn't the probability alone: it's probability × balance, and that ranking beats every simple rule. Second, the top-scored 10% settle 3.6× more often than the bottom 10%. The biggest upgrade would be engagement data such as calls answered, replies and promises to pay. That is exactly the kind of signal conversation-level AI captures.

**Q: How do you know the debt was sold?**
I don't know it for certain, so I call it an inference. Real borrower repayments would be spread out. Here, non-settled accounts bunch at 10–15¢ and almost none go above 25¢. That is what a bulk sale at a portfolio price looks like. First step with a real client: confirm with their sale records.

**Q: How did you avoid data leakage?**
Two ways. I used only fields known on the day of write-off. I dropped last-payment fields because for about a quarter of settled loans the "last payment" came after the settlement date. And I validated out-of-time: trained on 2014–16, tested on 2017–18, which is how the model would really be used.

**Q: Isn't "higher offers collect more" just selection bias? Maybe better borrowers got higher offers.**
Good challenge. I checked inside each loan grade, and the pattern holds in all seven. That rules out the obvious confounder but not every one. We also never see offers that were *refused*. That's why Test B randomises the floor and measures cents per $ across **everyone offered**, including people who say no.

**Q: Why XGBoost?**
It handles missing values and non-linear effects (state, loan purpose) with little tuning. I also built a logistic regression as a simple benchmark. It scored almost the same, which tells me the limit is the data, not the algorithm. In a client setting I might ship the logistic version because it's easier to explain to compliance.

**Q: How did you size the A/B tests?**
Standard two-sample formula at 5% significance and 80% power. Test A: detect a settlement-rate change from 16% to 21%, about 1,400 accounts per group. Test B: detect +3¢ per $ (from 35¢), about 670 per group. Both fill in 1–2 months at this lender's volume. Each also has a break-even pass mark: Test A needs a lift above ~4% to pay for the outreach, and Test B needs at least 75% of borrowers to still accept the higher offer.

**Q: What's the weakest assumption in your $3.2M?**
Two numbers nobody knows until the pilot runs, so the deck shows each as a range with a break-even point.
- **Lever A** depends on how much outreach lifts settlement. It pays for itself above a ~4% lift. The base case assumes 25%, worth $2.2M.
- **Lever B** depends on how many borrowers still accept a 45%+ offer. Anyone who refuses gets sold at ~14¢ instead of paying ~35¢, so below 75% acceptance the floor actually *loses* money. The base case assumes 90%, worth $0.9M.

That's why each pilot has a clear pass mark: a lift above 4%, and acceptance above 75%.

**Q: What would you do with more time?**
1. Add time-to-recovery, because cash now is worth more than cash in 18 months.
2. Test channels (call vs SMS vs email) and contact timing.
3. Model "will they complete the deal?" separately from "will they settle?" to flag deals at risk early.
4. Add compliance constraints (contact frequency limits under Reg F) into the queue.

**Q: How does this connect to Prodigal?**
Prodigal's agents decide *who to reach, when, and what to offer*. That is the same decision this project makes with spreadsheets and a model. My project's main limit is missing engagement data, and conversation intelligence supplies exactly that.

## Numbers to remember

- **2.26M** loans, **$34B** lent, **$2.1B** written off (184K loans), **12¢** recovered per $
- **47¢** per $ when a settlement is paid in full, **13¢** when not settled
- Queue at 20% capacity: **39%** of settlement $ (model) vs **35%** (biggest balance) vs **20%** (random)
- Plan length: completion **90% → 68%**, but **41¢** collected for every length
- Offer size: **35¢** below 45%, **42¢** at 45–55%
- Impact: **~$3.2M / year** in the base case (Lever A $2.2M + Lever B $0.9M); range $0.9M–$6.5M
- Break-even: Lever A at a **4%** lift, Lever B at **75%** of borrowers accepting
- A/B tests: **~1,400** and **~670** accounts per group
