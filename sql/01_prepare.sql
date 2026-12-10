-- =====================================================================
-- STEP 1: PREPARE DATA  (SQLite)
-- Input  : raw_loans    the raw CSV (data/raw/accepted_2007_to_2018Q4.csv),
--                       loaded as plain text by src/01_prepare.py, with
--                       dates already turned from 'Dec-2015' into '2015-12-01'
-- Output : portfolio    every loan, a few columns
--          charged_off  only the bad loans (~270k), with the fields we analyse
-- Both tables live in data/processed/loans.db
-- Run with : python src/01_prepare.py
-- =====================================================================

-- Whole book: used only for context ("how big is the bad-debt problem?")
CREATE TABLE portfolio AS
SELECT
    loan_status,
    issue_d                              AS issue_date,
    CAST(funded_amnt     AS REAL)        AS funded_amnt,
    CAST(total_rec_prncp AS REAL)        AS total_rec_prncp,
    CAST(recoveries      AS REAL)        AS recoveries
FROM raw_loans
WHERE loan_amnt IS NOT NULL;             -- skips 2 footer/summary rows

-- Charged-off loans = money the lender has written off and now tries to recover.
CREATE TABLE charged_off AS
WITH base AS (
    SELECT
        id,
        CAST(funded_amnt AS REAL)                                AS funded_amnt,
        CAST(term AS INTEGER)                                    AS term_months,  -- ' 36 months' -> 36
        CAST(int_rate AS REAL)                                   AS int_rate,
        CAST(installment AS REAL)                                AS installment,
        grade,
        sub_grade,
        CASE WHEN emp_length IS NULL OR emp_length = 'n/a' THEN NULL
             WHEN emp_length LIKE '<%' THEN 0                                     -- '< 1 year'
             ELSE CAST(emp_length AS INTEGER) END                AS emp_years,    -- '10+ years' -> 10
        home_ownership,
        CAST(annual_inc AS REAL)                                 AS annual_inc,
        verification_status,
        purpose,
        addr_state,
        CAST(dti AS REAL)                                        AS dti,
        CAST(delinq_2yrs AS REAL)                                AS delinq_2yrs,
        (CAST(fico_range_low AS REAL) + CAST(fico_range_high AS REAL)) / 2 AS fico,
        CAST(inq_last_6mths AS REAL)                             AS inq_last_6mths,
        CAST(open_acc AS REAL)                                   AS open_acc,
        CAST(pub_rec AS REAL)                                    AS pub_rec,
        CAST(revol_bal AS REAL)                                  AS revol_bal,
        CAST(revol_util AS REAL)                                 AS revol_util,
        CAST(total_acc AS REAL)                                  AS total_acc,
        CAST(mort_acc AS REAL)                                   AS mort_acc,
        CAST(pub_rec_bankruptcies AS REAL)                       AS pub_rec_bankruptcies,
        CAST(tot_cur_bal AS REAL)                                AS tot_cur_bal,
        application_type,
        issue_d                                                  AS issue_date,
        earliest_cr_line                                         AS earliest_cr_date,
        last_pymnt_d                                             AS last_pymnt_date,
        CAST(last_pymnt_amnt AS REAL)                            AS last_pymnt_amnt,
        CAST(total_pymnt AS REAL)                                AS total_pymnt,
        CAST(total_rec_prncp AS REAL)                            AS total_rec_prncp,
        CAST(total_rec_late_fee AS REAL)                         AS total_rec_late_fee,
        CAST(recoveries AS REAL)                                 AS recoveries,
        CAST(collection_recovery_fee AS REAL)                    AS collection_recovery_fee,
        -- settlement fields: these are OUTCOMES (what happened after write-off)
        debt_settlement_flag,
        settlement_status,
        settlement_date,
        CAST(settlement_amount AS REAL)                          AS settlement_amount,
        CAST(settlement_percentage AS REAL)                      AS settlement_pct,
        CAST(settlement_term AS REAL)                            AS settlement_term
    FROM raw_loans
    WHERE loan_status IN ('Charged Off',
                          'Does not meet the credit policy. Status:Charged Off')
),
derived AS (
    SELECT
        *,
        funded_amnt - total_rec_prncp                            AS balance_at_chargeoff,
        -- Whole months between two dates (every date is the 1st of a month):
        -- (year * 12 + month) of the later date minus the same for the earlier one.
        COALESCE((strftime('%Y', last_pymnt_date) * 12 + strftime('%m', last_pymnt_date))
               - (strftime('%Y', issue_date) * 12 + strftime('%m', issue_date)), 0) AS months_paid,
        ((strftime('%Y', issue_date) * 12 + strftime('%m', issue_date))
         - (strftime('%Y', earliest_cr_date) * 12 + strftime('%m', earliest_cr_date))) / 12.0
                                                                 AS credit_age_years,
        -- Lending Club writes a loan off ~150 days after the last payment.
        date(COALESCE(last_pymnt_date, issue_date), '+5 months') AS chargeoff_date
    FROM base
)
SELECT
    *,
    recoveries / NULLIF(balance_at_chargeoff, 0)                 AS recovery_rate,
    months_paid * 1.0 / term_months                              AS pct_term_paid  -- * 1.0, or SQLite does 7 / 12 = 0
FROM derived
WHERE balance_at_chargeoff > 0;

DROP TABLE raw_loans;   -- the raw text copy has done its job
VACUUM;                 -- give its disk space back
