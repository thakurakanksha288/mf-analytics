"""
Day 2 — Task 5: Load all cleaned datasets into SQLite via SQLAlchemy.
Builds dim_date from the observed date range, loads dim_fund and all fact
tables, and verifies row counts against the source (cleaned) CSVs.
"""
import pandas as pd
from pathlib import Path
from sqlalchemy import create_engine, text

BASE = Path(__file__).resolve().parent.parent
PROCESSED = BASE / "data" / "processed"
SQL_DIR = BASE / "sql"
DB_PATH = BASE / "bluestock_mf.db"

if DB_PATH.exists():
    DB_PATH.unlink()

engine = create_engine(f"sqlite:///{DB_PATH}")

# ---------------------------------------------------------------- apply schema
with engine.begin() as conn:
    schema_sql = (SQL_DIR / "schema.sql").read_text()
    for stmt in schema_sql.split(";"):
        stmt = stmt.strip()
        if stmt:
            conn.execute(text(stmt))

# ---------------------------------------------------------------- load sources
fund_master = pd.read_csv(PROCESSED / "fund_master_clean.csv")
nav = pd.read_csv(PROCESSED / "nav_history_clean.csv", parse_dates=["date"])
txn = pd.read_csv(PROCESSED / "investor_transactions_clean.csv", parse_dates=["date"])
perf = pd.read_csv(PROCESSED / "scheme_performance_clean.csv", parse_dates=["as_of_date"])
aum = pd.read_csv(PROCESSED / "aum_history_clean.csv", parse_dates=["month"])

# ---------------------------------------------------------------- dim_date
all_dates = pd.concat([
    nav["date"], txn["date"], perf["as_of_date"], aum["month"]
]).dropna().dt.normalize().unique()
dim_date = pd.DataFrame({"full_date": pd.to_datetime(sorted(all_dates))})
dim_date["date_key"] = dim_date["full_date"].dt.strftime("%Y-%m-%d")
dim_date["year"] = dim_date["full_date"].dt.year
dim_date["quarter"] = dim_date["full_date"].dt.quarter
dim_date["month"] = dim_date["full_date"].dt.month
dim_date["month_name"] = dim_date["full_date"].dt.month_name()
dim_date["day"] = dim_date["full_date"].dt.day
dim_date["day_of_week"] = dim_date["full_date"].dt.dayofweek
dim_date["day_name"] = dim_date["full_date"].dt.day_name()
dim_date["is_weekend"] = dim_date["day_of_week"].isin([5, 6]).astype(int)
dim_date["year_month"] = dim_date["full_date"].dt.strftime("%Y-%m")
dim_date = dim_date[["date_key", "full_date", "year", "quarter", "month",
                     "month_name", "day", "day_of_week", "day_name",
                     "is_weekend", "year_month"]]

# ---------------------------------------------------------------- dim_fund
dim_fund = fund_master.rename(columns={})[
    ["amfi_code", "scheme_name", "fund_house", "category", "sub_category",
     "risk_grade", "launch_date", "plan_type"]
]

# ---------------------------------------------------------------- fact_nav
fact_nav = nav.copy()
fact_nav["date_key"] = fact_nav["date"].dt.strftime("%Y-%m-%d")
fact_nav = fact_nav[["amfi_code", "date_key", "nav"]]

# ---------------------------------------------------------------- fact_transactions
fact_txn = txn.copy()
fact_txn["date_key"] = fact_txn["date"].dt.strftime("%Y-%m-%d")
fact_txn = fact_txn[["transaction_id", "investor_id", "amfi_code", "date_key",
                      "transaction_type", "amount", "state", "kyc_status"]]

# ---------------------------------------------------------------- fact_performance
fact_perf = perf.copy()
fact_perf["date_key"] = fact_perf["as_of_date"].dt.strftime("%Y-%m-%d")
fact_perf["expense_ratio_valid"] = fact_perf["expense_ratio_valid"].astype(int)
fact_perf["anomaly_flag"] = fact_perf["anomaly_flag"].astype(int)
fact_perf = fact_perf[["amfi_code", "date_key", "return_1y", "return_3y",
                        "return_5y", "expense_ratio", "expense_ratio_valid",
                        "anomaly_flag"]]

# ---------------------------------------------------------------- fact_aum
fact_aum = aum.copy()
fact_aum["date_key"] = fact_aum["month"].dt.strftime("%Y-%m-%d")
fact_aum = fact_aum[["amfi_code", "date_key", "aum_cr"]]

# ---------------------------------------------------------------- write to SQLite
with engine.begin() as conn:
    dim_date.to_sql("dim_date", conn, if_exists="append", index=False)
    dim_fund.to_sql("dim_fund", conn, if_exists="append", index=False)
    fact_nav.to_sql("fact_nav", conn, if_exists="append", index=False)
    fact_txn.to_sql("fact_transactions", conn, if_exists="append", index=False)
    fact_perf.to_sql("fact_performance", conn, if_exists="append", index=False)
    fact_aum.to_sql("fact_aum", conn, if_exists="append", index=False)

# ---------------------------------------------------------------- verify row counts
print(f"{'table':<22}{'source_csv_rows':<18}{'loaded_db_rows':<16}match")
checks = [
    ("dim_fund", len(dim_fund), "dim_fund"),
    ("fact_nav", len(fact_nav), "fact_nav"),
    ("fact_transactions", len(fact_txn), "fact_transactions"),
    ("fact_performance", len(fact_perf), "fact_performance"),
    ("fact_aum", len(fact_aum), "fact_aum"),
    ("dim_date", len(dim_date), "dim_date"),
]
all_match = True
with engine.connect() as conn:
    for label, src_count, table in checks:
        db_count = conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()
        match = db_count == src_count
        all_match &= match
        print(f"{label:<22}{src_count:<18}{db_count:<16}{'OK' if match else 'MISMATCH'}")

print("\nAll row counts match source CSVs." if all_match else "\nROW COUNT MISMATCH DETECTED.")
print(f"\nSQLite DB written to: {DB_PATH}")
