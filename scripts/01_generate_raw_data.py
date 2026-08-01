"""
Day 2 — Step 0: Generate synthetic RAW data (mirrors the 'provided datasets'
Day 1 expected in data/raw/). Source CSVs were not available from Drive/GitHub
in this environment, so realistic synthetic data is generated here, WITH
deliberate messiness (dupes, holiday gaps, bad enums, out-of-range values,
mixed date formats) so the Day 2 cleaning steps have real work to do.

Outputs (data/raw/):
    fund_master.csv
    nav_history.csv
    investor_transactions.csv
    scheme_performance.csv
    aum_history.csv
"""
import numpy as np
import pandas as pd
from pathlib import Path
import random

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

rng = np.random.default_rng(42)
random.seed(42)

FUND_HOUSES = ["HDFC", "SBI", "ICICI Prudential", "Nippon India", "Axis",
               "Kotak", "Aditya Birla Sun Life", "UTI", "DSP", "Franklin Templeton"]
CATEGORIES = {
    "Equity": ["Large Cap", "Mid Cap", "Small Cap", "Flexi Cap", "ELSS"],
    "Debt": ["Liquid", "Short Duration", "Corporate Bond", "Gilt"],
    "Hybrid": ["Aggressive Hybrid", "Balanced Advantage", "Conservative Hybrid"],
}
RISK_GRADES = ["Low", "Low to Moderate", "Moderate", "Moderately High", "High", "Very High"]
STATES = ["Maharashtra", "Delhi", "Karnataka", "Tamil Nadu", "Punjab", "Gujarat",
          "Uttar Pradesh", "West Bengal", "Telangana", "Rajasthan"]

N_FUNDS = 35
START_DATE = pd.Timestamp("2023-01-01")
END_DATE = pd.Timestamp("2025-12-31")

# ---------------------------------------------------------------- fund_master
amfi_codes = rng.choice(range(100000, 160000), size=N_FUNDS, replace=False)
funds = []
for i, code in enumerate(sorted(amfi_codes)):
    cat = random.choice(list(CATEGORIES.keys()))
    sub = random.choice(CATEGORIES[cat])
    house = random.choice(FUND_HOUSES)
    scheme_name = f"{house} {sub} Fund" + (" Direct Growth" if i % 2 == 0 else " Regular Growth")
    launch_date = START_DATE - pd.Timedelta(days=int(rng.integers(200, 4000)))
    funds.append({
        "amfi_code": code,
        "scheme_name": scheme_name,
        "fund_house": house,
        "category": cat,
        "sub_category": sub,
        "risk_grade": random.choice(RISK_GRADES),
        "launch_date": launch_date.strftime("%Y-%m-%d"),
        "plan_type": "Direct" if i % 2 == 0 else "Regular",
    })
fund_master = pd.DataFrame(funds)
fund_master.to_csv(RAW / "fund_master.csv", index=False)

# ---------------------------------------------------------------- nav_history
# Business days only (mimics real published NAV -> weekends/holidays absent in raw)
bdays = pd.bdate_range(START_DATE, END_DATE)
nav_rows = []
for code in fund_master["amfi_code"]:
    base_nav = rng.uniform(10, 200)
    nav = base_nav
    for d in bdays:
        drift = rng.normal(0.0003, 0.008)
        nav = max(nav * (1 + drift), 1)
        # randomly drop ~3% of days to simulate missing raw data (on top of the
        # weekends/holidays that are naturally absent from a business-day calendar)
        if rng.random() < 0.03:
            continue
        nav_rows.append({"amfi_code": code, "date": d.strftime("%Y-%m-%d"), "nav": round(nav, 4)})

nav_history = pd.DataFrame(nav_rows)

# inject messiness: duplicate rows
dupes = nav_history.sample(frac=0.01, random_state=1)
nav_history = pd.concat([nav_history, dupes], ignore_index=True)

# inject messiness: a few bad/negative/zero NAVs
bad_idx = nav_history.sample(frac=0.002, random_state=2).index
nav_history.loc[bad_idx, "nav"] = nav_history.loc[bad_idx, "nav"] * -1

# inject messiness: mixed date formats for a slice of rows
mixed_idx = nav_history.sample(frac=0.02, random_state=3).index
def messy_date(d):
    dt = pd.Timestamp(d)
    fmt = random.choice(["%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"])
    return dt.strftime(fmt)
nav_history.loc[mixed_idx, "date"] = nav_history.loc[mixed_idx, "date"].apply(messy_date)

nav_history = nav_history.sample(frac=1.0, random_state=4).reset_index(drop=True)  # shuffle order
nav_history.to_csv(RAW / "nav_history.csv", index=False)

# ---------------------------------------------------------------- investor_transactions
TXN_TYPES_MESSY = ["SIP", "sip", "Sip", "SYSTEMATIC INVESTMENT PLAN",
                    "Lumpsum", "lumpsum", "LUMP SUM", "one-time",
                    "Redemption", "redemption", "REDEEM", "Redeem"]
KYC_VALID = ["Verified", "Pending", "Rejected"]
KYC_MESSY = KYC_VALID + ["verified", "VERIFIED", "pending ", "N/A", "", "Not Available"]

N_TXNS = 6000
txn_rows = []
for i in range(N_TXNS):
    code = random.choice(fund_master["amfi_code"].tolist())
    d = random.choice(bdays)
    fmt = random.choice(["%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%m/%d/%Y"])
    amount = round(float(rng.lognormal(mean=8.5, sigma=1.0)), 2)
    if rng.random() < 0.01:
        amount = -abs(amount)  # bad data: negative amount
    txn_rows.append({
        "transaction_id": f"TXN{100000+i}",
        "investor_id": f"INV{rng.integers(1000, 5000)}",
        "amfi_code": code,
        "date": d.strftime(fmt),
        "transaction_type": random.choice(TXN_TYPES_MESSY),
        "amount": amount,
        "state": random.choice(STATES),
        "kyc_status": random.choice(KYC_MESSY),
    })
investor_transactions = pd.DataFrame(txn_rows)
# duplicate a few rows
investor_transactions = pd.concat(
    [investor_transactions, investor_transactions.sample(frac=0.005, random_state=5)],
    ignore_index=True
)
investor_transactions.to_csv(RAW / "investor_transactions.csv", index=False)

# ---------------------------------------------------------------- scheme_performance
perf_rows = []
for code in fund_master["amfi_code"]:
    expense_ratio = round(float(rng.uniform(0.05, 3.0)), 2)  # deliberately includes out-of-range values
    perf_rows.append({
        "amfi_code": code,
        "as_of_date": END_DATE.strftime("%Y-%m-%d"),
        "return_1y": round(float(rng.normal(12, 8)), 2),
        "return_3y": round(float(rng.normal(14, 6)), 2),
        "return_5y": round(float(rng.normal(13, 5)), 2),
        "expense_ratio": expense_ratio,
    })
# inject a couple of non-numeric anomalies (raw data glitches)
scheme_performance = pd.DataFrame(perf_rows)
scheme_performance["return_1y"] = scheme_performance["return_1y"].astype(object)
scheme_performance["return_3y"] = scheme_performance["return_3y"].astype(object)
scheme_performance["expense_ratio"] = scheme_performance["expense_ratio"].astype(object)
glitch_idx = scheme_performance.sample(n=3, random_state=6).index
scheme_performance.loc[glitch_idx[0], "return_1y"] = "NA"
scheme_performance.loc[glitch_idx[1], "return_3y"] = "--"
scheme_performance.loc[glitch_idx[2], "expense_ratio"] = "n/a"
scheme_performance.to_csv(RAW / "scheme_performance.csv", index=False)

# ---------------------------------------------------------------- aum_history (monthly, for fact_aum)
months = pd.date_range(START_DATE, END_DATE, freq="MS")
aum_rows = []
for code in fund_master["amfi_code"]:
    base_aum = rng.uniform(500, 25000)  # in Rs Crore
    aum = base_aum
    for m in months:
        aum = max(aum * (1 + rng.normal(0.01, 0.05)), 10)
        aum_rows.append({"amfi_code": code, "month": m.strftime("%Y-%m-%d"), "aum_cr": round(aum, 2)})
aum_history = pd.DataFrame(aum_rows)
aum_history.to_csv(RAW / "aum_history.csv", index=False)

print("Raw synthetic datasets written to", RAW)
for f in sorted(RAW.glob("*.csv")):
    print(" -", f.name, len(pd.read_csv(f)), "rows")
