"""
Fund Performance Analytics - core functions
Day 4 deliverable support module for the Mutual Fund Analytics group project.

Data source priority:
  1. If bluestock_mf.db (the Day 2 SQLite star schema) is found on disk, load real
     NAV history from it (fact_nav + dim_fund).
  2. Otherwise, fall back to a deterministic synthetic dataset for 40 schemes plus
     Nifty 50 / Nifty 100 benchmark series, so the notebook always runs end-to-end.

Swap in the real DB later by placing bluestock_mf.db next to this notebook -- no
other code changes needed.
"""

import os
import sqlite3
import numpy as np
import pandas as pd
from scipy import stats

RNG_SEED = 42
RF_ANNUAL = 0.065          # RBI repo rate proxy
TRADING_DAYS = 252
DB_CANDIDATES = ["bluestock_mf.db", "../bluestock_mf.db", "data/bluestock_mf.db"]

FUND_HOUSES = [
    "HDFC", "SBI", "ICICI Pru", "Nippon India", "Axis", "Kotak", "Mirae Asset",
    "UTI", "Aditya Birla SL", "DSP", "Franklin Templeton", "Tata", "Canara Robeco",
    "PGIM India", "Invesco India", "Edelweiss", "Motilal Oswal", "Quant", "PPFAS",
    "Bandhan"
]
CATEGORIES = ["Large Cap", "Mid Cap", "Small Cap", "Flexi Cap", "ELSS", "Large & Mid Cap"]


def _find_db():
    for path in DB_CANDIDATES:
        if os.path.exists(path):
            return path
    return None


def load_data(start="2021-08-01", end="2026-07-31"):
    """
    Returns:
      nav_df       : DataFrame, index=date, columns=scheme_code, values=NAV
      fund_master  : DataFrame, index=scheme_code, columns=[scheme_name, fund_house, category, expense_ratio]
      bench_df     : DataFrame, index=date, columns=[nifty50, nifty100]
      source       : 'real' or 'synthetic'
    """
    db_path = _find_db()
    if db_path:
        try:
            return _load_from_db(db_path)
        except Exception as e:
            print(f"Found {db_path} but couldn't load it cleanly ({e}). Falling back to synthetic data.")
    return _load_synthetic(start, end)


def _load_from_db(db_path):
    conn = sqlite3.connect(db_path)
    fund_master = pd.read_sql("SELECT * FROM dim_fund", conn).set_index("scheme_code")
    nav_raw = pd.read_sql("SELECT scheme_code, nav_date, nav FROM fact_nav", conn)
    conn.close()
    nav_raw["nav_date"] = pd.to_datetime(nav_raw["nav_date"])
    nav_df = nav_raw.pivot(index="nav_date", columns="scheme_code", values="nav").sort_index()
    nav_df = nav_df.ffill()
    # Benchmark expected as two of the scheme_codes flagged in fund_master, or separate table.
    # Adjust this block once the real schema/benchmark table is confirmed with the team.
    bench_df = pd.DataFrame(index=nav_df.index)
    if "nifty50" in nav_df.columns and "nifty100" in nav_df.columns:
        bench_df["nifty50"] = nav_df.pop("nifty50")
        bench_df["nifty100"] = nav_df.pop("nifty100")
    else:
        raise ValueError("Benchmark columns not found in DB - update loader to match actual schema.")
    return nav_df, fund_master, bench_df, "real"


def _load_synthetic(start, end):
    rng = np.random.default_rng(RNG_SEED)
    dates = pd.bdate_range(start=start, end=end)
    n_days = len(dates)

    # --- benchmarks: correlated geometric brownian motion, Nifty100 slightly less volatile ---
    mkt_drift = 0.11 / TRADING_DAYS
    mkt_vol = 0.14 / np.sqrt(TRADING_DAYS)
    mkt_shock = rng.normal(mkt_drift, mkt_vol, n_days)
    nifty50 = 18000 * np.cumprod(1 + mkt_shock)

    n100_idio = rng.normal(0, 0.03 / np.sqrt(TRADING_DAYS), n_days)
    n100_shock = 0.97 * mkt_shock + n100_idio + 0.15 * mkt_drift / TRADING_DAYS
    nifty100 = 18500 * np.cumprod(1 + n100_shock)

    bench_df = pd.DataFrame({"nifty50": nifty50, "nifty100": nifty100}, index=dates)
    bench_ret = bench_df["nifty100"].pct_change()

    # --- 40 synthetic schemes ---
    scheme_codes = [f"SCH{100000 + i}" for i in range(40)]
    fund_rows = []
    nav_data = {}

    for i, code in enumerate(scheme_codes):
        house = FUND_HOUSES[i % len(FUND_HOUSES)]
        cat = CATEGORIES[i % len(CATEGORIES)]
        beta = rng.uniform(0.75, 1.25)
        alpha_annual = rng.normal(0.01, 0.02)          # skill/luck component
        idio_vol = rng.uniform(0.06, 0.16) / np.sqrt(TRADING_DAYS)
        expense_ratio = round(rng.uniform(0.4, 2.25), 2)

        idio_shock = rng.normal(0, idio_vol, n_days)
        idio_shock[0] = 0
        fund_ret = beta * bench_ret.fillna(0).values + (alpha_annual / TRADING_DAYS) + idio_shock
        base_nav = rng.uniform(15, 120)
        nav_series = base_nav * np.cumprod(1 + fund_ret)
        nav_data[code] = nav_series

        fund_rows.append({
            "scheme_code": code,
            "scheme_name": f"{house} {cat} Fund",
            "fund_house": house,
            "category": cat,
            "expense_ratio": expense_ratio,
            "true_beta": round(beta, 3),          # kept for sanity-checking only
            "true_alpha_annual": round(alpha_annual, 4),
        })

    nav_df = pd.DataFrame(nav_data, index=dates)
    fund_master = pd.DataFrame(fund_rows).set_index("scheme_code")
    return nav_df, fund_master, bench_df, "synthetic"


# ---------------------------------------------------------------------------
# Metric functions
# ---------------------------------------------------------------------------

def daily_returns(nav_df):
    return nav_df.pct_change().dropna(how="all")


def cagr(nav_series, years):
    """CAGR over the trailing `years` using available NAV history (uses actual n = calendar days/365.25)."""
    s = nav_series.dropna()
    end_date = s.index.max()
    start_date = end_date - pd.DateOffset(years=years)
    s_window = s[s.index >= start_date]
    if len(s_window) < 2:
        return np.nan
    nav_start = s_window.iloc[0]
    nav_end = s_window.iloc[-1]
    n = (s_window.index[-1] - s_window.index[0]).days / 365.25
    if n <= 0 or nav_start <= 0:
        return np.nan
    return (nav_end / nav_start) ** (1 / n) - 1


def cagr_table(nav_df):
    rows = []
    for col in nav_df.columns:
        rows.append({
            "scheme_code": col,
            "CAGR_1yr": cagr(nav_df[col], 1),
            "CAGR_3yr": cagr(nav_df[col], 3),
            "CAGR_5yr": cagr(nav_df[col], 5),
        })
    return pd.DataFrame(rows).set_index("scheme_code")


def sharpe_ratio(ret_series, rf_annual=RF_ANNUAL):
    ret = ret_series.dropna()
    if ret.std() == 0 or len(ret) < 2:
        return np.nan
    rf_daily = rf_annual / TRADING_DAYS
    excess = ret - rf_daily
    return (excess.mean() / ret.std()) * np.sqrt(TRADING_DAYS)


def sortino_ratio(ret_series, rf_annual=RF_ANNUAL):
    ret = ret_series.dropna()
    rf_daily = rf_annual / TRADING_DAYS
    excess = ret - rf_daily
    downside = excess[excess < 0]
    downside_std = downside.std()
    if downside_std == 0 or np.isnan(downside_std) or len(ret) < 2:
        return np.nan
    return (excess.mean() / downside_std) * np.sqrt(TRADING_DAYS)


def alpha_beta(fund_ret, bench_ret):
    """OLS via scipy.stats.linregress. Returns annualized alpha, beta, r_value, p_value."""
    df = pd.concat([fund_ret, bench_ret], axis=1, join="inner").dropna()
    if len(df) < 30:
        return np.nan, np.nan, np.nan, np.nan
    slope, intercept, r_value, p_value, std_err = stats.linregress(df.iloc[:, 1], df.iloc[:, 0])
    alpha_annualized = intercept * TRADING_DAYS
    return alpha_annualized, slope, r_value, p_value


def max_drawdown(nav_series):
    """Returns (max_drawdown, peak_date, trough_date)."""
    s = nav_series.dropna()
    running_max = s.cummax()
    dd = s / running_max - 1
    trough_date = dd.idxmin()
    mdd = dd.min()
    peak_date = s[:trough_date].idxmax()
    return mdd, peak_date, trough_date


def tracking_error(fund_ret, bench_ret):
    df = pd.concat([fund_ret, bench_ret], axis=1, join="inner").dropna()
    diff = df.iloc[:, 0] - df.iloc[:, 1]
    return diff.std() * np.sqrt(TRADING_DAYS)


def build_scorecard(cagr_df, sharpe_s, alpha_s, expense_s, mdd_s):
    """
    Composite 0-100 scorecard:
      30% x 3yr return rank + 25% x Sharpe rank + 20% x Alpha rank
      + 15% x expense ratio rank (inverse) + 10% x max DD rank (inverse)
    Ranks are percentile ranks in [0,100], higher = better in every component
    (expense ratio and drawdown are inverted since lower is better).
    """
    df = pd.DataFrame({
        "CAGR_3yr": cagr_df["CAGR_3yr"],
        "Sharpe": sharpe_s,
        "Alpha": alpha_s,
        "ExpenseRatio": expense_s,
        "MaxDrawdown": mdd_s,   # negative numbers; less negative = better
    })

    rank_return = df["CAGR_3yr"].rank(pct=True) * 100
    rank_sharpe = df["Sharpe"].rank(pct=True) * 100
    rank_alpha = df["Alpha"].rank(pct=True) * 100
    rank_expense = df["ExpenseRatio"].rank(pct=True, ascending=False) * 100   # lower expense -> higher rank
    rank_dd = df["MaxDrawdown"].rank(pct=True) * 100                          # less negative (closer to 0) -> higher pct rank naturally

    score = (0.30 * rank_return + 0.25 * rank_sharpe + 0.20 * rank_alpha
             + 0.15 * rank_expense + 0.10 * rank_dd)

    out = df.copy()
    out["rank_return_pct"] = rank_return
    out["rank_sharpe_pct"] = rank_sharpe
    out["rank_alpha_pct"] = rank_alpha
    out["rank_expense_pct"] = rank_expense
    out["rank_maxdd_pct"] = rank_dd
    out["Scorecard"] = score.round(2)
    out = out.sort_values("Scorecard", ascending=False)
    out.insert(0, "Overall_Rank", range(1, len(out) + 1))
    return out
