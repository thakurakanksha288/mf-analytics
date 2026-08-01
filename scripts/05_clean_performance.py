"""
Day 2 — Task 3: Clean scheme_performance.csv
    - validate all return values are numeric
    - flag anomalies (extreme/implausible returns)
    - check expense_ratio range (0.1% - 2.5%)
"""
import pandas as pd
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
OUT = Path(__file__).resolve().parent.parent / "data" / "processed"
REPORTS = Path(__file__).resolve().parent.parent / "reports"
OUT.mkdir(parents=True, exist_ok=True)
REPORTS.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(RAW / "scheme_performance.csv")
raw_rows = len(df)

df["amfi_code"] = pd.to_numeric(df["amfi_code"], errors="coerce")
df = df.dropna(subset=["amfi_code"])
df["amfi_code"] = df["amfi_code"].astype(int)

df["as_of_date"] = pd.to_datetime(df["as_of_date"], errors="coerce")

# Validate returns are numeric; non-numeric (e.g. "NA", "--") -> NaN, row flagged
return_cols = ["return_1y", "return_3y", "return_5y"]
non_numeric_counts = {}
for col in return_cols:
    numeric = pd.to_numeric(df[col], errors="coerce")
    non_numeric_counts[col] = int((numeric.isna() & df[col].notna()).sum())
    df[col] = numeric

df["expense_ratio"] = pd.to_numeric(df["expense_ratio"], errors="coerce")
non_numeric_expense = int(df["expense_ratio"].isna().sum())

# Drop rows where every return value AND expense_ratio failed to parse (junk rows)
all_null = df[return_cols + ["expense_ratio"]].isna().all(axis=1)
df = df[~all_null].copy()

# Flag anomalies: implausible return magnitudes (e.g. beyond +/- 100% for 1y,
# or beyond +/- 60% annualised for 3y/5y) — flagged, not silently dropped
df["anomaly_flag"] = False
df.loc[df["return_1y"].abs() > 100, "anomaly_flag"] = True
df.loc[df["return_3y"].abs() > 60, "anomaly_flag"] = True
df.loc[df["return_5y"].abs() > 60, "anomaly_flag"] = True

# expense_ratio must fall within SEBI-style band 0.1% - 2.5%; flag out-of-range
# rather than dropping the fund (record is still informative)
df["expense_ratio_valid"] = df["expense_ratio"].between(0.1, 2.5)
n_out_of_range = int((~df["expense_ratio_valid"]).sum())

df = df.sort_values("amfi_code").reset_index(drop=True)
df.to_csv(OUT / "scheme_performance_clean.csv", index=False)

summary_lines = [
    "scheme_performance cleaning summary",
    f"  raw rows read: {raw_rows}",
    f"  junk rows dropped (all return/expense fields non-numeric): {int(all_null.sum())}",
]
for col, cnt in non_numeric_counts.items():
    summary_lines.append(f"  non-numeric values coerced to NaN in {col}: {cnt}")
summary_lines.append(f"  non-numeric expense_ratio values coerced to NaN: {non_numeric_expense}")
summary_lines.append(f"  rows flagged as return anomalies: {int(df['anomaly_flag'].sum())}")
summary_lines.append(f"  rows with expense_ratio outside 0.1%-2.5% band (flagged): {n_out_of_range}")
summary_lines.append(f"  final rows: {len(df)}")
summary = "\n".join(summary_lines) + "\n"
print(summary)
(REPORTS / "scheme_performance_cleaning_summary.txt").write_text(summary)
