"""Day 2 — Clean fund_master.csv (feeds dim_fund)."""
import pandas as pd
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
OUT = Path(__file__).resolve().parent.parent / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(RAW / "fund_master.csv")

before = len(df)
df["amfi_code"] = pd.to_numeric(df["amfi_code"], errors="coerce")
df = df.dropna(subset=["amfi_code"])
df["amfi_code"] = df["amfi_code"].astype(int)

df["launch_date"] = pd.to_datetime(df["launch_date"], errors="coerce")

for col in ["scheme_name", "fund_house", "category", "sub_category", "risk_grade", "plan_type"]:
    df[col] = df[col].astype(str).str.strip()

df = df.drop_duplicates(subset=["amfi_code"])
after = len(df)

df.to_csv(OUT / "fund_master_clean.csv", index=False)
print(f"fund_master: {before} -> {after} rows after cleaning")
