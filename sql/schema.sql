-- ============================================================================
-- Bluestock MF Analytics — Star Schema (SQLite)
-- Day 2: Data cleaning + SQLite DB load
-- ============================================================================
-- Grain:
--   dim_fund         : one row per mutual fund scheme (amfi_code)
--   dim_date         : one row per calendar date (shared conformed date dim)
--   fact_nav         : one row per (fund, date) — daily NAV
--   fact_transactions: one row per investor transaction
--   fact_performance : one row per (fund, as_of_date) trailing-return snapshot
--   fact_aum         : one row per (fund, month) — monthly AUM in Rs Crore
-- ============================================================================

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS fact_aum;
DROP TABLE IF EXISTS fact_performance;
DROP TABLE IF EXISTS fact_transactions;
DROP TABLE IF EXISTS fact_nav;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS dim_fund;

-- ----------------------------------------------------------------------------
-- DIMENSION: dim_fund
-- ----------------------------------------------------------------------------
CREATE TABLE dim_fund (
    amfi_code       INTEGER PRIMARY KEY,   -- AMFI scheme code (natural key)
    scheme_name     TEXT    NOT NULL,
    fund_house      TEXT    NOT NULL,
    category        TEXT    NOT NULL,      -- Equity / Debt / Hybrid
    sub_category    TEXT    NOT NULL,      -- Large Cap, Liquid, etc.
    risk_grade      TEXT,                  -- Low ... Very High
    launch_date     DATE,
    plan_type       TEXT                   -- Direct / Regular
);

-- ----------------------------------------------------------------------------
-- DIMENSION: dim_date (conformed date dimension, shared by all fact tables)
-- ----------------------------------------------------------------------------
CREATE TABLE dim_date (
    date_key        TEXT PRIMARY KEY,      -- 'YYYY-MM-DD'
    full_date       DATE NOT NULL,
    year            INTEGER NOT NULL,
    quarter         INTEGER NOT NULL,
    month           INTEGER NOT NULL,
    month_name      TEXT NOT NULL,
    day             INTEGER NOT NULL,
    day_of_week     INTEGER NOT NULL,      -- 0=Monday ... 6=Sunday
    day_name        TEXT NOT NULL,
    is_weekend      INTEGER NOT NULL,      -- 0/1
    year_month      TEXT NOT NULL          -- 'YYYY-MM' convenience key
);

-- ----------------------------------------------------------------------------
-- FACT: fact_nav — daily NAV per fund (grain: amfi_code + date)
-- ----------------------------------------------------------------------------
CREATE TABLE fact_nav (
    nav_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    amfi_code       INTEGER NOT NULL,
    date_key        TEXT    NOT NULL,
    nav             REAL    NOT NULL CHECK (nav > 0),
    FOREIGN KEY (amfi_code) REFERENCES dim_fund (amfi_code),
    FOREIGN KEY (date_key)  REFERENCES dim_date (date_key),
    UNIQUE (amfi_code, date_key)
);
CREATE INDEX idx_fact_nav_fund_date ON fact_nav (amfi_code, date_key);

-- ----------------------------------------------------------------------------
-- FACT: fact_transactions — grain: one row per transaction_id
-- ----------------------------------------------------------------------------
CREATE TABLE fact_transactions (
    transaction_id      TEXT PRIMARY KEY,
    investor_id         TEXT    NOT NULL,
    amfi_code           INTEGER NOT NULL,
    date_key            TEXT    NOT NULL,
    transaction_type    TEXT    NOT NULL CHECK (transaction_type IN ('SIP', 'Lumpsum', 'Redemption')),
    amount              REAL    NOT NULL CHECK (amount > 0),
    state               TEXT,
    kyc_status          TEXT    NOT NULL CHECK (kyc_status IN ('Verified', 'Pending', 'Rejected', 'Unknown')),
    FOREIGN KEY (amfi_code) REFERENCES dim_fund (amfi_code),
    FOREIGN KEY (date_key)  REFERENCES dim_date (date_key)
);
CREATE INDEX idx_fact_txn_fund_date ON fact_transactions (amfi_code, date_key);
CREATE INDEX idx_fact_txn_state ON fact_transactions (state);

-- ----------------------------------------------------------------------------
-- FACT: fact_performance — grain: one row per (amfi_code, as_of_date)
-- ----------------------------------------------------------------------------
CREATE TABLE fact_performance (
    performance_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    amfi_code           INTEGER NOT NULL,
    date_key            TEXT    NOT NULL,
    return_1y           REAL,
    return_3y           REAL,
    return_5y           REAL,
    expense_ratio       REAL,
    expense_ratio_valid INTEGER NOT NULL DEFAULT 1,  -- 0/1 flag: within 0.1%-2.5% band
    anomaly_flag        INTEGER NOT NULL DEFAULT 0,  -- 0/1 flag: implausible return
    FOREIGN KEY (amfi_code) REFERENCES dim_fund (amfi_code),
    FOREIGN KEY (date_key)  REFERENCES dim_date (date_key),
    UNIQUE (amfi_code, date_key)
);
CREATE INDEX idx_fact_perf_fund ON fact_performance (amfi_code);

-- ----------------------------------------------------------------------------
-- FACT: fact_aum — grain: one row per (amfi_code, month)
-- ----------------------------------------------------------------------------
CREATE TABLE fact_aum (
    aum_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    amfi_code       INTEGER NOT NULL,
    date_key        TEXT    NOT NULL,   -- first-of-month date, joins dim_date
    aum_cr          REAL    NOT NULL CHECK (aum_cr > 0),
    FOREIGN KEY (amfi_code) REFERENCES dim_fund (amfi_code),
    FOREIGN KEY (date_key)  REFERENCES dim_date (date_key),
    UNIQUE (amfi_code, date_key)
);
CREATE INDEX idx_fact_aum_fund_date ON fact_aum (amfi_code, date_key);
