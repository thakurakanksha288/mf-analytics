# Data Dictionary — Bluestock MF Analytics

**Database:** `bluestock_mf.db` (SQLite)
**Schema type:** Star schema — 2 dimensions (`dim_fund`, `dim_date`), 4 fact tables
**Source references:** Cleaned from `data/raw/*.csv` (see `reports/*_cleaning_summary.txt` for cleaning logs) into `data/processed/*.csv`, then loaded via `scripts/07_load_sqlite.py`.

---

## dim_fund
One row per mutual fund scheme. Source: `fund_master.csv` → `fund_master_clean.csv`.

| Column | Type | Business Definition |
|---|---|---|
| `amfi_code` | INTEGER (PK) | AMFI-assigned unique scheme code; natural key for the fund across all fact tables. |
| `scheme_name` | TEXT | Full marketing name of the scheme, incl. plan variant. |
| `fund_house` | TEXT | Asset Management Company (AMC) that manages the fund, e.g. HDFC, SBI. |
| `category` | TEXT | Broad SEBI classification: Equity, Debt, or Hybrid. |
| `sub_category` | TEXT | Fine-grained classification within category, e.g. Large Cap, Liquid, Aggressive Hybrid. |
| `risk_grade` | TEXT | SEBI riskometer grade: Low, Low to Moderate, Moderate, Moderately High, High, Very High. |
| `launch_date` | DATE | Date the scheme was first launched / opened for subscription. |
| `plan_type` | TEXT | Direct (no distributor commission) or Regular (via distributor). |

## dim_date
Conformed date dimension shared by all fact tables. Built programmatically in `scripts/07_load_sqlite.py` from the union of dates observed across NAV, transaction, performance, and AUM data.

| Column | Type | Business Definition |
|---|---|---|
| `date_key` | TEXT (PK) | `'YYYY-MM-DD'` string, join key used by all fact tables. |
| `full_date` | DATE | The calendar date. |
| `year` | INTEGER | Calendar year. |
| `quarter` | INTEGER | Calendar quarter (1-4). |
| `month` | INTEGER | Calendar month (1-12). |
| `month_name` | TEXT | Full month name, e.g. "January". |
| `day` | INTEGER | Day of month. |
| `day_of_week` | INTEGER | 0 = Monday ... 6 = Sunday. |
| `day_name` | TEXT | Full weekday name. |
| `is_weekend` | INTEGER | 1 if Saturday/Sunday, else 0. |
| `year_month` | TEXT | `'YYYY-MM'` convenience key for monthly aggregation. |

## fact_nav
Grain: one row per (fund, calendar day). Source: `nav_history.csv` → `nav_history_clean.csv`.

| Column | Type | Business Definition |
|---|---|---|
| `nav_id` | INTEGER (PK, autoincrement) | Surrogate key. |
| `amfi_code` | INTEGER (FK → dim_fund) | Fund the NAV belongs to. |
| `date_key` | TEXT (FK → dim_date) | Calendar date of the NAV. |
| `nav` | REAL | Net Asset Value per unit, in ₹. Weekend/holiday gaps are forward-filled from the last published business-day NAV. Constrained `> 0`. |

**Cleaning notes:** dates parsed from mixed formats; duplicate (fund, date) rows collapsed keeping the latest value; non-positive NAVs dropped before gap-filling; full daily calendar reconstructed per fund via forward-fill.

## fact_transactions
Grain: one row per transaction. Source: `investor_transactions.csv` → `investor_transactions_clean.csv`.

| Column | Type | Business Definition |
|---|---|---|
| `transaction_id` | TEXT (PK) | Unique transaction identifier. |
| `investor_id` | TEXT | Unique investor/folio identifier. |
| `amfi_code` | INTEGER (FK → dim_fund) | Fund the transaction was made in. |
| `date_key` | TEXT (FK → dim_date) | Date the transaction was executed. |
| `transaction_type` | TEXT | Standardised to one of: `SIP`, `Lumpsum`, `Redemption` (raw values like "sip", "one-time", "REDEEM" were normalised). |
| `amount` | REAL | Transaction amount in ₹. Constrained `> 0`. |
| `state` | TEXT | Indian state of the investor (for geographic breakdowns). |
| `kyc_status` | TEXT | One of `Verified`, `Pending`, `Rejected`, `Unknown`. `Unknown` is assigned where raw KYC status was blank/invalid rather than dropping the transaction. |

**Cleaning notes:** mixed date formats parsed (`YYYY-MM-DD`, `DD-MM-YYYY`, `DD/MM/YYYY`, `MM/DD/YYYY`); transaction_type values case/phrase-normalised via mapping table; non-positive amounts dropped; invalid KYC enum values recoded to `Unknown` rather than dropped, since the transaction itself remains valid data.

## fact_performance
Grain: one row per (fund, as-of date) trailing-return snapshot. Source: `scheme_performance.csv` → `scheme_performance_clean.csv`.

| Column | Type | Business Definition |
|---|---|---|
| `performance_id` | INTEGER (PK, autoincrement) | Surrogate key. |
| `amfi_code` | INTEGER (FK → dim_fund) | Fund the snapshot belongs to. |
| `date_key` | TEXT (FK → dim_date) | As-of date of the return figures. |
| `return_1y` | REAL | Trailing 1-year return, % (nullable — non-numeric raw values coerced to NULL). |
| `return_3y` | REAL | Trailing 3-year annualised return, %. |
| `return_5y` | REAL | Trailing 5-year annualised return, %. |
| `expense_ratio` | REAL | Total Expense Ratio (TER), % of AUM charged annually. |
| `expense_ratio_valid` | INTEGER | 1 if `expense_ratio` falls within the SEBI-typical band 0.1%–2.5%, else 0 (flagged, not dropped). |
| `anomaly_flag` | INTEGER | 1 if any return value is implausibly large (>100% for 1Y, >60% annualised for 3Y/5Y), else 0. |

**Cleaning notes:** non-numeric return/expense values (e.g. `"NA"`, `"--"`, `"n/a"`) coerced to NULL rather than dropping the whole fund row; anomalies and out-of-range expense ratios are **flagged**, not deleted, so analysts can choose to include/exclude them.

## fact_aum
Grain: one row per (fund, month). Source: `aum_history.csv` → `aum_history_clean.csv`.

| Column | Type | Business Definition |
|---|---|---|
| `aum_id` | INTEGER (PK, autoincrement) | Surrogate key. |
| `amfi_code` | INTEGER (FK → dim_fund) | Fund the AUM figure belongs to. |
| `date_key` | TEXT (FK → dim_date) | First-of-month date the AUM snapshot represents. |
| `aum_cr` | REAL | Assets Under Management, in ₹ Crore. Constrained `> 0`. |

---

## Data Lineage Summary

```
data/raw/*.csv  (synthetic source data, mirrors Day-1 provided datasets)
      │
      ▼  scripts/0{2..6}_clean_*.py   (parsing, dedup, validation, enum standardisation)
      │
data/processed/*_clean.csv
      │
      ▼  scripts/07_load_sqlite.py   (SQLAlchemy create_engine + to_sql, row-count verified)
      │
bluestock_mf.db  (star schema: dim_fund, dim_date, fact_nav, fact_transactions,
                   fact_performance, fact_aum)
      │
      ▼  sql/queries.sql
15 analytical queries (AUM rankings, NAV trends, SIP YoY growth, geographic
breakdowns, expense-ratio screens, volatility, anomaly review, etc.)
```

## Known Data Quality Notes
- **Note on synthetic data:** the original Day-1 raw CSVs (from Google Drive) were not accessible in this environment, so realistic synthetic data was generated with the same schema and deliberately injected messiness (duplicates, missing calendar days, mixed date formats, bad enums, out-of-range values) to exercise every cleaning step described in the Day 2 brief. Swap in the real raw CSVs under `data/raw/` and re-run `scripts/02` through `scripts/07` to reproduce this pipeline on real data.
- Full cleaning logs (row counts in/out at each step) are in `reports/*_cleaning_summary.txt`.
