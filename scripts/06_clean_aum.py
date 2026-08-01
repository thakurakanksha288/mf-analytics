"""Day 2 — Clean aum_history.csv (feeds fact_aum)."""
import pandas as pd
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
OUT = Path(__file__).resolve().parent.parent / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(RAW / "aum_history.csv")
before = len(df)

df = df.drop_duplicates()
df["amfi_code"] = pd.to_numeric(df["amfi_code"], errors="coerce")
df["month"] = pd.to_datetime(df["month"], errors="coerce")
df["aum_cr"] = pd.to_numeric(df["aum_cr"], errors="coerce")
df = df.dropna(subset=["amfi_code", "month", "aum_cr"])
df["amfi_code"] = df["amfi_code"].astype(int)
df = df[df["aum_cr"] > 0]
df = df.drop_duplicates(subset=["amfi_code", "month"], keep="last")
df = df.sort_values(["amfi_code", "month"]).reset_index(drop=True)

df.to_csv(OUT / "aum_history_clean.csv", index=False)
print(f"aum_history: {before} -> {len(df)} rows after cleaning")
