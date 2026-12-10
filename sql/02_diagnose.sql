-- =====================================================================
-- STEP 2: DIAGNOSE - how big is the problem and where is the money?
-- Each block starts with "-- name: <table>" ; src/02_diagnose.py runs
-- every block and saves the result to outputs/tables/<table>.csv
--
-- "mature" = loans written off at least 12 months before the data ends,
-- so they had a fair chance to be recovered. Recovery % is only judged
-- on those.
--
-- SQLite note: a comparison such as (recoveries > 0) gives 1 or 0, so
-- AVG(recoveries > 0) is the share of accounts where it is true.
-- =====================================================================

-- name: setup
CREATE TEMP VIEW mature AS
SELECT * FROM charged_off
WHERE chargeoff_date <= date('2019-03-01', '-12 months');

-- name: headline
SELECT
    (SELECT COUNT(*)          FROM portfolio)                           AS loans_in_book,
    (SELECT SUM(funded_amnt)  FROM portfolio)                           AS dollars_lent,
    COUNT(*)                                                            AS loans_written_off,
    SUM(balance_at_chargeoff)                                           AS dollars_written_off,
    SUM(recoveries)                                                     AS dollars_recovered,
    SUM(recoveries) / SUM(balance_at_chargeoff)                         AS recovery_rate,
    SUM(collection_recovery_fee)                                        AS agency_fees_paid,
    AVG(recoveries > 0)                                                 AS share_with_any_recovery
FROM mature;

-- name: recovery_by_age
-- Recovery keeps growing after write-off, then flattens: justifies the 12-month window.
-- Whole months from write-off to March 2019 (the end of the data). Both sides are
-- whole numbers, so "/ 6 * 6" rounds down into 6-month buckets: 0, 6, 12, ...
SELECT
    ((2019 * 12 + 3) - (strftime('%Y', chargeoff_date) * 12 + strftime('%m', chargeoff_date)))
        / 6 * 6                                                         AS months_since_writeoff,
    COUNT(*)                                                            AS accounts,
    SUM(recoveries) / SUM(balance_at_chargeoff)                         AS recovery_rate
FROM charged_off
WHERE chargeoff_date <= '2019-03-01'
GROUP BY 1 HAVING COUNT(*) > 1000 ORDER BY 1;

-- name: by_grade
SELECT grade,
       COUNT(*)                                        AS accounts,
       SUM(balance_at_chargeoff)                       AS written_off,
       SUM(recoveries)                                 AS recovered,
       SUM(recoveries) / SUM(balance_at_chargeoff)     AS recovery_rate,
       AVG(recoveries > 0)                             AS share_paying
FROM mature GROUP BY 1 ORDER BY 1;

-- name: by_outcome
-- THE KEY INSIGHT: what happened to each written-off account?
SELECT CASE WHEN debt_settlement_flag = 'Y' AND settlement_status = 'COMPLETE' THEN '1) Settled & paid'
            WHEN debt_settlement_flag = 'Y' AND settlement_status = 'ACTIVE'   THEN '2) Settled, paying'
            WHEN debt_settlement_flag = 'Y' AND settlement_status = 'BROKEN'   THEN '3) Settled, broke deal'
            WHEN recoveries > 0                                                THEN '4) No settlement'
            ELSE                                                                    '5) Nothing recovered' END AS outcome,
       COUNT(*)                                        AS accounts,
       SUM(balance_at_chargeoff)                       AS written_off,
       SUM(recoveries)                                 AS recovered,
       SUM(recoveries) / SUM(balance_at_chargeoff)     AS recovery_rate
FROM mature GROUP BY 1 ORDER BY 1;

-- name: sale_rate_distribution
-- Accounts that did NOT settle: recovery bunches at 10-20 cents per $ and almost
-- never goes above 25 cents. That is the signature of debt sold in bulk to a
-- debt buyer, not of borrowers paying back.
-- CAST(... AS INTEGER) drops the decimals: 0.137 * 20 = 2.74 -> 2 -> the 10-15% bucket.
SELECT CAST(recovery_rate * 20 AS INTEGER) * 5         AS recovery_pct_bucket,
       COUNT(*)                                        AS accounts
FROM mature
WHERE COALESCE(debt_settlement_flag, 'N') = 'N' AND recoveries > 0 AND recovery_rate < 1
GROUP BY 1 ORDER BY 1;

-- name: by_balance_band
SELECT CASE WHEN balance_at_chargeoff < 5000  THEN '1) <$5K'
            WHEN balance_at_chargeoff < 10000 THEN '2) $5-10K'
            WHEN balance_at_chargeoff < 20000 THEN '3) $10-20K'
            ELSE                                   '4) $20K+' END AS balance_band,
       COUNT(*)                                        AS accounts,
       SUM(balance_at_chargeoff)                       AS written_off,
       SUM(recoveries)                                 AS recovered,
       SUM(recoveries) / SUM(balance_at_chargeoff)     AS recovery_rate,
       AVG(recoveries > 0)                             AS share_paying
FROM mature GROUP BY 1 ORDER BY 1;

-- name: by_income_band
SELECT CASE WHEN annual_inc < 40000  THEN '1) <$40K'
            WHEN annual_inc < 65000  THEN '2) $40-65K'
            WHEN annual_inc < 100000 THEN '3) $65-100K'
            ELSE                          '4) $100K+' END AS income_band,
       COUNT(*)                                        AS accounts,
       SUM(balance_at_chargeoff)                       AS written_off,
       SUM(recoveries)                                 AS recovered,
       SUM(recoveries) / SUM(balance_at_chargeoff)     AS recovery_rate,
       AVG(recoveries > 0)                             AS share_paying
FROM mature GROUP BY 1 ORDER BY 1;

-- name: by_home_ownership
SELECT home_ownership,
       COUNT(*)                                        AS accounts,
       SUM(balance_at_chargeoff)                       AS written_off,
       SUM(recoveries) / SUM(balance_at_chargeoff)     AS recovery_rate,
       AVG(recoveries > 0)                             AS share_paying
FROM mature GROUP BY 1 HAVING COUNT(*) > 500 ORDER BY written_off DESC;

-- name: by_purpose
SELECT purpose,
       COUNT(*)                                        AS accounts,
       SUM(balance_at_chargeoff)                       AS written_off,
       SUM(recoveries) / SUM(balance_at_chargeoff)     AS recovery_rate,
       AVG(recoveries > 0)                             AS share_paying
FROM mature GROUP BY 1 HAVING COUNT(*) > 1000 ORDER BY written_off DESC;

-- name: by_state_top10
SELECT addr_state,
       COUNT(*)                                        AS accounts,
       SUM(balance_at_chargeoff)                       AS written_off,
       SUM(recoveries) / SUM(balance_at_chargeoff)     AS recovery_rate
FROM mature GROUP BY 1 ORDER BY written_off DESC LIMIT 10;
