"""
Day 2 — Task 2: Clean investor_transactions.csv
    - standardise transaction_type values (SIP / Lumpsum / Redemption)
    - validate amount > 0
    - fix date formats (mixed -> ISO datetime)
    - check KYC status enum values (Verified / Pending / Rejected)
"""
import pandas as pd
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
OUT = Path(__file__).resolve().parent.parent / "data" / "processed"
REPORTS = Path(__file__).resolve().parent.parent / "reports"
OUT.mkdir(parents=True, exist_ok=True)
REPORTS.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(RAW / "investor_transactions.csv")
raw_rows = len(df)

# Remove exact duplicate rows
df = df.drop_duplicates()

# Fix mixed date formats -> proper datetime (dayfirst default per Indian data,
# but disambiguate month>12 as US-style m/d/Y as generated)
def parse_txn_date(val):
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%m/%d/%Y"):
        try:
            return pd.to_datetime(val, format=fmt)
        except (ValueError, TypeError):
            continue
    return pd.NaT

df["date"] = df["date"].apply(parse_txn_date)
unparsed_dates = df["date"].isna().sum()
df = df.dropna(subset=["date"])

# Standardise transaction_type
TYPE_MAP = {
    "sip": "SIP", "sip".upper(): "SIP", "systematic investment plan": "SIP",
    "lumpsum": "Lumpsum", "lump sum": "Lumpsum", "one-time": "Lumpsum",
    "redemption": "Redemption", "redeem": "Redemption",
}
df["transaction_type_clean"] = (
    df["transaction_type"].astype(str).str.strip().str.lower().map(TYPE_MAP)
)
unmapped_types = df["transaction_type_clean"].isna().sum()
df = df.dropna(subset=["transaction_type_clean"])
df["transaction_type"] = df["transaction_type_clean"]
df = df.drop(columns=["transaction_type_clean"])

# Validate amount > 0
df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
invalid_amount = ((df["amount"] <= 0) | df["amount"].isna()).sum()
df = df[df["amount"] > 0]

# Standardise KYC status enum
KYC_VALID = {"verified", "pending", "rejected"}
df["kyc_status_clean"] = df["kyc_status"].astype(str).str.strip().str.lower()
df["kyc_status_clean"] = df["kyc_status_clean"].where(df["kyc_status_clean"].isin(KYC_VALID))
invalid_kyc = df["kyc_status_clean"].isna().sum()
# Business rule: unknown/blank/N/A KYC status -> "Unknown" (not dropped, since
# a transaction record itself is still valid; KYC just needs flagging)
df["kyc_status"] = df["kyc_status_clean"].fillna("Unknown").str.title()
df = df.drop(columns=["kyc_status_clean"])

# amfi_code -> numeric
df["amfi_code"] = pd.to_numeric(df["amfi_code"], errors="coerce")
df = df.dropna(subset=["amfi_code"])
df["amfi_code"] = df["amfi_code"].astype(int)

df["state"] = df["state"].astype(str).str.strip().str.title()
df["investor_id"] = df["investor_id"].astype(str).str.strip()
df["transaction_id"] = df["transaction_id"].astype(str).str.strip()

# Remove duplicate transaction_ids (keep first)
dup_txn_ids = df.duplicated(subset=["transaction_id"]).sum()
df = df.drop_duplicates(subset=["transaction_id"], keep="first")

df = df.sort_values(["date", "transaction_id"]).reset_index(drop=True)
df.to_csv(OUT / "investor_transactions_clean.csv", index=False)

summary = (
    f"investor_transactions cleaning summary\n"
    f"  raw rows read:              {raw_rows}\n"
    f"  unparseable dates dropped:   {unparsed_dates}\n"
    f"  unmapped transaction_type dropped: {unmapped_types}\n"
    f"  invalid amount (<=0) dropped: {invalid_amount}\n"
    f"  invalid/blank KYC status recoded to 'Unknown': {invalid_kyc}\n"
    f"  duplicate transaction_id dropped: {dup_txn_ids}\n"
    f"  final rows: {len(df)}\n"
)
print(summary)
(REPORTS / "investor_transactions_cleaning_summary.txt").write_text(summary)
