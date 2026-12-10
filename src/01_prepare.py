"""STEP 1 - Load the 1.7 GB raw CSV into a SQLite database and clean it with SQL.

SQLite cannot read a CSV file by itself, so pandas streams the columns we need
into a table called raw_loans, as plain text. All the cleaning then happens in
sql/01_prepare.sql, which builds the two tables every later step uses:
portfolio and charged_off, both in data/processed/loans.db.
"""
import sqlite3

import pandas as pd

from common import DB, PROCESSED, ROOT

RAW = ROOT / "data" / "raw" / "accepted_2007_to_2018Q4.csv"
# The raw columns sql/01_prepare.sql uses (the file has 151)
COLUMNS = ["id", "loan_amnt", "funded_amnt", "term", "int_rate", "installment", "grade",
           "sub_grade", "emp_length", "home_ownership", "annual_inc", "verification_status",
           "issue_d", "loan_status", "purpose", "addr_state", "dti", "delinq_2yrs",
           "earliest_cr_line", "fico_range_low", "fico_range_high", "inq_last_6mths", "open_acc",
           "pub_rec", "revol_bal", "revol_util", "total_acc", "total_pymnt", "total_rec_prncp",
           "total_rec_late_fee", "recoveries", "collection_recovery_fee", "last_pymnt_d",
           "last_pymnt_amnt", "application_type", "tot_cur_bal", "mort_acc",
           "pub_rec_bankruptcies", "debt_settlement_flag", "settlement_status", "settlement_date",
           "settlement_amount", "settlement_percentage", "settlement_term"]
DATES = ["issue_d", "earliest_cr_line", "last_pymnt_d", "settlement_date"]

PROCESSED.mkdir(parents=True, exist_ok=True)
DB.unlink(missing_ok=True)  # rebuild from scratch on every run
con = sqlite3.connect(DB)

# Only empty cells count as missing (by default pandas would also turn text like "n/a" into NaN)
for chunk in pd.read_csv(RAW, usecols=COLUMNS, dtype=str, keep_default_na=False,
                         na_values=[""], chunksize=100_000):
    for c in DATES:  # 'Dec-2015' -> '2015-12-01', the format SQLite's date functions read
        chunk[c] = pd.to_datetime(chunk[c], format="%b-%Y", errors="coerce").dt.strftime("%Y-%m-%d")
    chunk.to_sql("raw_loans", con, if_exists="append", index=False)

con.executescript((ROOT / "sql" / "01_prepare.sql").read_text())
for table in ("portfolio", "charged_off"):
    rows = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    print(f"{table:12s} {rows:>10,} rows")
print(f"Saved {DB.relative_to(ROOT)}")
