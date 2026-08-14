"""
Advanced Analytics + Risk Metrics — core functions
Day 5 deliverable support module for the Mutual Fund Analytics group project.

Loads real data from bluestock_mf.db (the Day 2 SQLite star schema: dim_fund,
dim_date, fact_nav, fact_transactions, fact_performance, fact_aum) — no
synthetic fallback for NAV/transactions, since the real DB is available.

One exception: `bluestock_mf.db` has no sector/portfolio-holdings fact table
(it was never part of the star schema — see data_dictionary.md), so Task 6
(Sector HHI) needs sector-weight data that doesn't exist anywhere in the
project. `synthetic_sector_weights()` generates a deterministic (seeded)
stand-in for equity-fund sector allocations so that task is still
completable end-to-end. This is clearly labeled everywhere it's used —
swap in real portfolio_holdings data if/when the team gets it.
"""

import os
import sqlite3
import numpy as np
import pandas as pd

RNG_SEED = 42
RF_ANNUAL = 0.065          # RBI repo rate proxy (same convention as Day 4)
TRADING_DAYS = 252
DB_CANDIDATES = ["bluestock_mf.db", "../bluestock_mf.db", "data/bluestock_mf.db"]

SECTORS = [
    "Financial Services", "IT", "Energy", "FMCG", "Healthcare",
    "Automobile", "Capital Goods", "Metals & Mining", "Telecom", "Construction",
]


def _find_db():
    for path in DB_CANDIDATES:
        if os.path.exists(path):
            return path
    raise FileNotFoundError(
        f"bluestock_mf.db not found in any of {DB_CANDIDATES}. "
        "Copy it next to this notebook/script before running."
    )


def load_data():
    """
    Returns:
      nav_df       : DataFrame, index=date, columns=amfi_code, values=NAV (forward-filled)
      fund_master  : DataFrame, index=amfi_code, columns from dim_fund
      tx           : DataFrame, raw fact_transactions joined to full_date
    """
    conn = sqlite3.connect(_find_db())
    fund_master = pd.read_sql("SELECT * FROM dim_fund", conn).set_index("amfi_code")

    nav_raw = pd.read_sql(
        "SELECT amfi_code, date_key, nav FROM fact_nav", conn
    )
    nav_raw["date_key"] = pd.to_datetime(nav_raw["date_key"])
    nav_df = nav_raw.pivot(index="date_key", columns="amfi_code", values="nav").sort_index()
    nav_df = nav_df.ffill()

    tx = pd.read_sql(
        """
        SELECT t.transaction_id, t.investor_id, t.amfi_code, t.date_key,
               t.transaction_type, t.amount, t.state, t.kyc_status
        FROM fact_transactions t
        """,
        conn,
    )
    tx["date_key"] = pd.to_datetime(tx["date_key"])
    conn.close()
    return nav_df, fund_master, tx


# ---------------------------------------------------------------------------
# Task 1 — Historical VaR / CVaR
# ---------------------------------------------------------------------------

def daily_returns(nav_df):
    return nav_df.pct_change().dropna(how="all")


def historical_var_cvar(ret_series, confidence=0.95):
    """
    Historical VaR: the `confidence` percentile cutoff of the daily return
    distribution (5th percentile for 95% confidence) — a negative number,
    the loss threshold. CVaR: mean of returns at/below that threshold (the
    expected loss given a breach). Both returned as decimals (e.g. -0.021 = -2.1%).
    """
    ret = ret_series.dropna()
    if len(ret) < 30:
        return np.nan, np.nan
    alpha = 1 - confidence
    var = np.percentile(ret, alpha * 100)
    cvar = ret[ret <= var].mean()
    return var, cvar


def var_cvar_table(nav_df, fund_master, confidence=0.95):
    ret_df = daily_returns(nav_df)
    rows = []
    for code in nav_df.columns:
        var, cvar = historical_var_cvar(ret_df[code], confidence)
        rows.append({
            "amfi_code": code,
            "scheme_name": fund_master.loc[code, "scheme_name"] if code in fund_master.index else np.nan,
            "category": fund_master.loc[code, "category"] if code in fund_master.index else np.nan,
            "risk_grade": fund_master.loc[code, "risk_grade"] if code in fund_master.index else np.nan,
            "VaR_95_daily_pct": round(var * 100, 3) if pd.notna(var) else np.nan,
            "CVaR_95_daily_pct": round(cvar * 100, 3) if pd.notna(cvar) else np.nan,
        })
    out = pd.DataFrame(rows).set_index("amfi_code")
    out = out.sort_values("VaR_95_daily_pct")  # most negative (riskiest) first
    return out


# ---------------------------------------------------------------------------
# Task 2 — Rolling 90-day Sharpe
# ---------------------------------------------------------------------------

def rolling_sharpe(ret_series, window=90, rf_annual=RF_ANNUAL):
    rf_daily = rf_annual / TRADING_DAYS
    excess = ret_series - rf_daily
    roll_mean = excess.rolling(window).mean()
    roll_std = ret_series.rolling(window).std()
    return (roll_mean / roll_std) * np.sqrt(TRADING_DAYS)


# ---------------------------------------------------------------------------
# Task 3 — Investor cohort analysis
# ---------------------------------------------------------------------------

def investor_cohorts(tx, fund_master):
    first_year = tx.groupby("investor_id")["date_key"].min().dt.year.rename("cohort_year")
    tx2 = tx.merge(first_year, on="investor_id")

    sip = tx2[tx2["transaction_type"] == "SIP"]
    avg_sip = sip.groupby("cohort_year")["amount"].mean().rename("avg_sip_amount")

    total_invested = (
        tx2[tx2["transaction_type"].isin(["SIP", "Lumpsum"])]
        .groupby("cohort_year")["amount"].sum()
        .rename("total_invested")
    )

    fund_counts = tx2.groupby(["cohort_year", "amfi_code"]).size().rename("n_tx").reset_index()
    top_fund_idx = fund_counts.loc[fund_counts.groupby("cohort_year")["n_tx"].idxmax()]
    top_fund_idx = top_fund_idx.set_index("cohort_year")
    top_fund_idx["top_fund_name"] = top_fund_idx["amfi_code"].map(
        fund_master["scheme_name"] if "scheme_name" in fund_master.columns else {}
    )

    n_investors = tx2.groupby("cohort_year")["investor_id"].nunique().rename("n_investors")

    out = pd.concat(
        [n_investors, avg_sip, total_invested, top_fund_idx[["amfi_code", "top_fund_name", "n_tx"]]],
        axis=1,
    )
    out = out.rename(columns={"amfi_code": "top_fund_amfi_code", "n_tx": "top_fund_tx_count"})
    out.index.name = "cohort_year"
    return out.sort_index()


# ---------------------------------------------------------------------------
# Task 4 — SIP continuity analysis
# ---------------------------------------------------------------------------

def sip_continuity(tx, min_sip_count=6, gap_threshold_days=35):
    sip = tx[tx["transaction_type"] == "SIP"].sort_values(["investor_id", "date_key"])
    counts = sip.groupby("investor_id").size()
    eligible = counts[counts >= min_sip_count].index

    rows = []
    for inv_id, grp in sip[sip["investor_id"].isin(eligible)].groupby("investor_id"):
        gaps = grp["date_key"].diff().dt.days.dropna()
        avg_gap = gaps.mean()
        max_gap = gaps.max()
        rows.append({
            "investor_id": inv_id,
            "sip_count": len(grp),
            "avg_gap_days": round(avg_gap, 1),
            "max_gap_days": int(max_gap),
            "at_risk": bool(max_gap > gap_threshold_days),
        })
    out = pd.DataFrame(rows)
    if len(out):
        out = out.sort_values("avg_gap_days", ascending=False)
    return out, int(counts.max()) if len(counts) else 0


# ---------------------------------------------------------------------------
# Task 5 — Fund recommender
# ---------------------------------------------------------------------------

RISK_APPETITE_MAP = {
    "Low": ["Low", "Low to Moderate"],
    "Moderate": ["Moderate", "Moderately High"],
    "High": ["High", "Very High"],
}


def sharpe_by_fund(nav_df, rf_annual=RF_ANNUAL):
    ret_df = daily_returns(nav_df)
    out = {}
    for code in nav_df.columns:
        r = ret_df[code].dropna()
        if r.std() == 0 or len(r) < 2:
            out[code] = np.nan
            continue
        rf_daily = rf_annual / TRADING_DAYS
        excess = r - rf_daily
        out[code] = (excess.mean() / r.std()) * np.sqrt(TRADING_DAYS)
    return pd.Series(out, name="sharpe_ratio")


def recommend_funds(risk_appetite, nav_df, fund_master, top_n=3):
    """
    risk_appetite: 'Low' | 'Moderate' | 'High'
    Returns top_n funds by Sharpe ratio within the matching SEBI risk_grade band.
    SEBI uses a 6-level riskometer (Low, Low to Moderate, Moderate, Moderately
    High, High, Very High); we map the caller's 3-level input onto adjacent
    pairs of that scale (see RISK_APPETITE_MAP).
    """
    if risk_appetite not in RISK_APPETITE_MAP:
        raise ValueError(f"risk_appetite must be one of {list(RISK_APPETITE_MAP)}")
    grades = RISK_APPETITE_MAP[risk_appetite]
    sharpe = sharpe_by_fund(nav_df)
    pool = fund_master[fund_master["risk_grade"].isin(grades)].copy()
    pool["sharpe_ratio"] = pool.index.map(sharpe)
    pool = pool.dropna(subset=["sharpe_ratio"]).sort_values("sharpe_ratio", ascending=False)
    cols = ["scheme_name", "fund_house", "category", "risk_grade", "sharpe_ratio"]
    return pool[cols].head(top_n)


# ---------------------------------------------------------------------------
# Task 6 — Sector HHI concentration (synthetic sector weights — see module docstring)
# ---------------------------------------------------------------------------

def synthetic_sector_weights(fund_master, seed=RNG_SEED):
    """
    Deterministic synthetic sector allocation for every Equity fund, since no
    portfolio_holdings/sector fact table exists in bluestock_mf.db or
    anywhere in the repo. Each equity fund gets a Dirichlet-drawn weight
    vector over SECTORS (sums to 1), seeded per-fund off `seed` + amfi_code
    so re-runs are reproducible.
    """
    equity = fund_master[fund_master["category"] == "Equity"]
    rows = {}
    for code in equity.index:
        rng = np.random.default_rng(seed + int(code))
        # Concentration alpha varies by sub_category so e.g. sector funds could
        # look more concentrated than diversified large-cap funds if desired;
        # kept uniform here since sub_category doesn't encode a sector tilt.
        alpha = rng.uniform(0.5, 2.0, size=len(SECTORS))
        weights = rng.dirichlet(alpha)
        rows[code] = weights
    return pd.DataFrame(rows, index=SECTORS).T  # index=amfi_code, columns=sectors


def sector_hhi(fund_master, seed=RNG_SEED):
    weights = synthetic_sector_weights(fund_master, seed)
    hhi = (weights ** 2).sum(axis=1).rename("HHI")
    out = fund_master.loc[hhi.index, ["scheme_name", "fund_house", "sub_category"]].copy()
    out["HHI"] = hhi
    out["concentration"] = pd.cut(
        out["HHI"], bins=[0, 0.15, 0.25, 1.0],
        labels=["Diversified", "Moderately Concentrated", "Highly Concentrated"],
    )
    return out.sort_values("HHI", ascending=False), weights
