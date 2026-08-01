# Mutual Fund Analytics Project

## Day 1 — Project Setup + Data Ingestion (ETL)

### Folder structure
```
data/raw/        # raw CSVs (provided datasets + fetched NAV data)
data/processed/  # cleaned / transformed data
notebooks/       # Jupyter notebooks
sql/             # SQL scripts
dashboard/       # dashboard app code
reports/         # generated reports, e.g. data quality summaries
```

### Setup
```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Scripts
- **`data_ingestion.py`** — loads every CSV in `data/raw/`, prints `.shape`,
  `.dtypes`, `.head()`, flags anomalies (nulls, duplicates), explores the
  fund master (fund houses, categories, sub-categories, risk grades),
  validates that every AMFI scheme code in `fund_master` exists in
  `nav_history`, and writes `reports/day1_data_quality_summary.txt`.
- **`live_nav_fetch.py`** — pulls live/historical NAV data from
  [mfapi.in](https://www.mfapi.in/) for HDFC Top 100 Direct (125497) plus
  5 benchmark schemes (SBI Bluechip, ICICI Bluechip, Nippon Large Cap,
  Axis Bluechip, Kotak Bluechip), and saves each as a raw CSV.

### Before you run `data_ingestion.py`
Drop your 10 provided CSV datasets into `data/raw/`. The script auto-detects
a fund master file (`fund_master.csv` or `scheme_master.csv`) and a NAV
history file (`nav_history.csv` or `nav.csv`) — rename yours to match, or
edit the `*_CANDIDATES` lists at the top of the script.

### Run
```bash
python live_nav_fetch.py
python data_ingestion.py
```

### AMFI scheme codes
AMFI (Association of Mutual Funds in India) assigns a unique numeric scheme
code to every mutual fund scheme in India. These codes are the join key
across fund master, NAV history, portfolio holdings, and returns data —
e.g. HDFC Top 100 Direct Growth = `125497`.

---

## Day 2 — Data Cleaning + SQLite Star Schema

> **Note:** the real Day-1 raw CSVs (from Google Drive) weren't accessible in
> the build environment, so `scripts/01_generate_raw_data.py` generates
> realistic synthetic data with the same schema — deliberately messy
> (duplicates, missing calendar days, mixed date formats, bad enums,
> out-of-range values) so every cleaning rule below has real work to do.
> **To use your real data:** drop your actual CSVs into `data/raw/` with the
> same filenames (`fund_master.csv`, `nav_history.csv`,
> `investor_transactions.csv`, `scheme_performance.csv`, `aum_history.csv`)
> and just skip step `01` when re-running the pipeline below.

### Pipeline
```bash
python scripts/01_generate_raw_data.py     # (skip if using your own real CSVs)
python scripts/02_clean_fund_master.py
python scripts/03_clean_nav_history.py
python scripts/04_clean_transactions.py
python scripts/05_clean_performance.py
python scripts/06_clean_aum.py
python scripts/07_load_sqlite.py           # builds bluestock_mf.db, verifies row counts
```

### What each cleaning script does
| Script | Cleans | Key rules |
|---|---|---|
| `03_clean_nav_history.py` | `nav_history.csv` | parses mixed date formats → datetime; sorts by `amfi_code`+`date`; forward-fills NAV across weekends/holidays (full daily calendar per fund); drops duplicate (fund, date) rows; validates `nav > 0` |
| `04_clean_transactions.py` | `investor_transactions.csv` | standardises `transaction_type` → `SIP`/`Lumpsum`/`Redemption`; validates `amount > 0`; fixes mixed date formats; validates KYC enum → `Verified`/`Pending`/`Rejected`/`Unknown` |
| `05_clean_performance.py` | `scheme_performance.csv` | coerces return columns to numeric (bad values → NULL); flags anomalous returns; flags `expense_ratio` outside 0.1%–2.5% |
| `02_clean_fund_master.py` / `06_clean_aum.py` | `fund_master.csv` / `aum_history.csv` | dedup, type coercion, dropped nulls |

Cleaning logs (rows in/out at each step) are written to `reports/*_cleaning_summary.txt`.

### Star schema (`sql/schema.sql`)
```
dim_fund ─┐                       ┌─ fact_nav
          ├── dim_date ───────────┼─ fact_transactions
          │                      ├─ fact_performance
          └──────────────────────┴─ fact_aum
```
- **`dim_fund`** — one row per scheme (`amfi_code` PK)
- **`dim_date`** — conformed date dimension shared by every fact table
- **`fact_nav`** — daily NAV per fund
- **`fact_transactions`** — one row per investor transaction
- **`fact_performance`** — trailing-return snapshots per fund
- **`fact_aum`** — monthly AUM per fund

Full column-level definitions are in **`data_dictionary.md`**.

### Analytical queries (`sql/queries.sql`)
15 queries covering: top 5 funds by AUM, average NAV per month, SIP YoY
growth, transactions by state, funds with expense ratio < 1%, top-return
funds, category-wise AUM, redemption rate by fund house, KYC distribution,
monthly SIP/Lumpsum/Redemption trend, NAV volatility ranking, anomaly review,
top investors by amount invested, fund-house market share, and risk-grade
return/expense comparison.

### Deliverables
```
data/processed/*.csv     # 5 cleaned CSVs (fund_master, nav_history,
                         # investor_transactions, scheme_performance, aum_history)
bluestock_mf.db          # loaded SQLite star schema
sql/schema.sql           # DDL
sql/queries.sql          # 15 analytical queries
data_dictionary.md        # full column-level documentation
reports/*_cleaning_summary.txt  # cleaning audit logs
```
