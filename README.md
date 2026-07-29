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
