"""
Day 2 — Task 1: Clean nav_history.csv
    - parse dates to datetime (handles mixed formats)
    - sort by amfi_code + date
    - forward-fill missing NAV for holidays/weekends (reindex to a full daily
      calendar per fund, then ffill)
    - remove duplicates
    - validate NAV > 0 (drop/flag negative or zero NAVs before ffill so they
      don't pollute the forward fill)
"""
import pandas as pd
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
OUT = Path(__file__).resolve().parent.parent / "data" / "processed"
REPORTS = Path(__file__).resolve().parent.parent / "reports"
OUT.mkdir(parents=True, exist_ok=True)
REPORTS.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(RAW / "nav_history.csv")
raw_rows = len(df)

# 1. Remove exact duplicate rows first
df = df.drop_duplicates()

# 2. Parse dates -> datetime, tolerating mixed formats (YYYY-MM-DD, DD-MM-YYYY,
#    DD/MM/YYYY, YYYY/MM/DD). Use dayfirst heuristics via format inference.
def parse_mixed_date(val):
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return pd.to_datetime(val, format=fmt)
        except (ValueError, TypeError):
            continue
    return pd.NaT

df["date"] = df["date"].apply(parse_mixed_date)
unparsed = df["date"].isna().sum()
df = df.dropna(subset=["date"])

# 3. amfi_code -> numeric
df["amfi_code"] = pd.to_numeric(df["amfi_code"], errors="coerce")
df = df.dropna(subset=["amfi_code"])
df["amfi_code"] = df["amfi_code"].astype(int)

# 4. NAV validation: must be > 0
df["nav"] = pd.to_numeric(df["nav"], errors="coerce")
invalid_nav = (df["nav"] <= 0) | df["nav"].isna()
n_invalid = int(invalid_nav.sum())
df = df.loc[~invalid_nav].copy()

# 5. Remove duplicate (amfi_code, date) pairs, keeping the last observed value
df = df.sort_values(["amfi_code", "date"])
dup_key = df.duplicated(subset=["amfi_code", "date"], keep="last").sum()
df = df.drop_duplicates(subset=["amfi_code", "date"], keep="last")

# 6. Forward-fill missing NAV for holidays/weekends per fund: reindex each
#    fund's series onto a full daily calendar spanning its observed range.
filled_frames = []
gaps_filled_total = 0
for code, g in df.groupby("amfi_code"):
    g = g.set_index("date").sort_index()
    full_range = pd.date_range(g.index.min(), g.index.max(), freq="D")
    g_full = g.reindex(full_range)
    gaps_filled_total += int(g_full["nav"].isna().sum())
    g_full["nav"] = g_full["nav"].ffill()
    g_full["amfi_code"] = code
    g_full = g_full.reset_index().rename(columns={"index": "date"})
    filled_frames.append(g_full[["amfi_code", "date", "nav"]])

nav_clean = pd.concat(filled_frames, ignore_index=True)
nav_clean = nav_clean.sort_values(["amfi_code", "date"]).reset_index(drop=True)

# Final sanity check
assert (nav_clean["nav"] > 0).all(), "Non-positive NAV survived cleaning!"
assert nav_clean.duplicated(subset=["amfi_code", "date"]).sum() == 0

nav_clean.to_csv(OUT / "nav_history_clean.csv", index=False)

summary = (
    f"nav_history cleaning summary\n"
    f"  raw rows read:            {raw_rows}\n"
    f"  unparseable dates dropped: {unparsed}\n"
    f"  invalid NAV (<=0) dropped: {n_invalid}\n"
    f"  duplicate (fund,date) rows dropped: {dup_key}\n"
    f"  calendar gaps forward-filled (holidays/weekends): {gaps_filled_total}\n"
    f"  final rows (daily, per fund, gap-filled): {len(nav_clean)}\n"
)
print(summary)
(REPORTS / "nav_history_cleaning_summary.txt").write_text(summary)
