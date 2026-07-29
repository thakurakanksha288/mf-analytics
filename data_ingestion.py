"""
Day 1 — Tasks 3, 6 & 7: Load, explore and validate the provided datasets
=========================================================================
1. Loads every CSV found in data/raw/ with Pandas.
2. Prints .shape, .dtypes and .head() for each, and flags basic anomalies
   (nulls, duplicate rows, mixed types).
3. Explores the fund master file specifically: unique fund houses,
   categories, sub-categories, risk grades, and the AMFI scheme-code
   structure.
4. Cross-checks that every AMFI scheme code in fund_master also appears
   in nav_history, and writes a short data-quality summary to
   reports/day1_data_quality_summary.txt

Expected files in data/raw/ (rename to match if yours differ):
    fund_master.csv        -> scheme_code, fund_house, category, sub_category, risk_grade, ...
    nav_history.csv        -> scheme_code, date, nav, ...
    (+ 8 other supporting CSVs, e.g. returns, aum, benchmark, holdings, etc.)

Usage:
    python data_ingestion.py
"""

from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
REPORTS_DIR = BASE_DIR / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

# If your fund-master / nav-history files use different names, update these.
FUND_MASTER_CANDIDATES = ["fund_master.csv", "scheme_master.csv"]
NAV_HISTORY_CANDIDATES = ["nav_history.csv", "nav.csv"]

SCHEME_CODE_COL_CANDIDATES = ["scheme_code", "amfi_code", "code"]


def find_file(candidates, directory=RAW_DIR):
    for name in candidates:
        p = directory / name
        if p.exists():
            return p
    return None


def load_all_csvs(directory=RAW_DIR) -> dict:
    """Load every CSV in `directory` into a dict of {filename: DataFrame}."""
    csv_paths = sorted(directory.glob("*.csv"))
    if not csv_paths:
        print(f"[warn] No CSV files found in {directory}. "
              f"Drop your 10 provided datasets there before running this script.")
        return {}

    frames = {}
    for path in csv_paths:
        try:
            df = pd.read_csv(path)
        except Exception as err:
            print(f"[error] Could not read {path.name}: {err}")
            continue
        frames[path.name] = df
    return frames


def profile_dataframe(name: str, df: pd.DataFrame) -> dict:
    """Print shape/dtypes/head and return an anomaly summary dict."""
    print(f"\n{'=' * 70}\n{name}\n{'=' * 70}")
    print(f"shape: {df.shape}")
    print("\ndtypes:")
    print(df.dtypes)
    print("\nhead():")
    print(df.head())

    null_counts = df.isnull().sum()
    cols_with_nulls = null_counts[null_counts > 0]
    dup_rows = df.duplicated().sum()

    anomalies = []
    if not cols_with_nulls.empty:
        anomalies.append(f"nulls in columns: {dict(cols_with_nulls)}")
    if dup_rows > 0:
        anomalies.append(f"{dup_rows} duplicate rows")
    if df.empty:
        anomalies.append("dataframe is empty")

    if anomalies:
        print("\n[anomalies]")
        for a in anomalies:
            print(f"  - {a}")
    else:
        print("\n[anomalies] none detected")

    return {
        "file": name,
        "rows": df.shape[0],
        "cols": df.shape[1],
        "duplicate_rows": int(dup_rows),
        "columns_with_nulls": list(cols_with_nulls.index),
        "anomalies": anomalies,
    }


def explore_fund_master(df: pd.DataFrame) -> dict:
    print(f"\n{'=' * 70}\nFund Master Exploration\n{'=' * 70}")

    def unique_or_missing(col_candidates):
        for col in col_candidates:
            if col in df.columns:
                vals = sorted(df[col].dropna().unique().tolist())
                print(f"\n{col} ({len(vals)} unique):")
                for v in vals:
                    print(f"  - {v}")
                return col, vals
        print(f"\n[warn] none of {col_candidates} found in fund_master columns: {list(df.columns)}")
        return None, []

    fund_house_col, fund_houses = unique_or_missing(["fund_house", "amc", "amc_name"])
    category_col, categories = unique_or_missing(["category", "scheme_category"])
    sub_category_col, sub_categories = unique_or_missing(["sub_category", "sub_type"])
    risk_grade_col, risk_grades = unique_or_missing(["risk_grade", "riskometer", "risk_level"])

    scheme_code_col = next((c for c in SCHEME_CODE_COL_CANDIDATES if c in df.columns), None)
    if scheme_code_col:
        codes = df[scheme_code_col].dropna()
        print(f"\nAMFI scheme code column: '{scheme_code_col}'")
        print(f"  count: {len(codes)}, unique: {codes.nunique()}")
        print(f"  dtype: {codes.dtype}, sample: {codes.head(5).tolist()}")
        print("  Structure note: AMFI scheme codes are numeric IDs (typically 5-6 digits) "
              "assigned per scheme by AMFI; they are stable identifiers used to join "
              "master data to NAV history, portfolio, and returns files.")
    else:
        print(f"\n[warn] no scheme-code-like column found among {SCHEME_CODE_COL_CANDIDATES}")

    return {
        "fund_house_col": fund_house_col,
        "n_fund_houses": len(fund_houses),
        "category_col": category_col,
        "n_categories": len(categories),
        "sub_category_col": sub_category_col,
        "n_sub_categories": len(sub_categories),
        "risk_grade_col": risk_grade_col,
        "risk_grades": risk_grades,
        "scheme_code_col": scheme_code_col,
    }


def validate_amfi_codes(fund_master: pd.DataFrame, nav_history: pd.DataFrame) -> dict:
    print(f"\n{'=' * 70}\nAMFI Code Validation: fund_master vs nav_history\n{'=' * 70}")

    fm_code_col = next((c for c in SCHEME_CODE_COL_CANDIDATES if c in fund_master.columns), None)
    nh_code_col = next((c for c in SCHEME_CODE_COL_CANDIDATES if c in nav_history.columns), None)

    if not fm_code_col or not nh_code_col:
        msg = (f"[warn] Could not identify scheme-code columns "
               f"(fund_master='{fm_code_col}', nav_history='{nh_code_col}'). Skipping validation.")
        print(msg)
        return {"status": "skipped", "reason": msg}

    fm_codes = set(fund_master[fm_code_col].dropna().astype(str))
    nh_codes = set(nav_history[nh_code_col].dropna().astype(str))

    missing_in_nav = sorted(fm_codes - nh_codes)
    extra_in_nav = sorted(nh_codes - fm_codes)

    print(f"fund_master unique codes: {len(fm_codes)}")
    print(f"nav_history unique codes: {len(nh_codes)}")
    print(f"codes in fund_master missing from nav_history: {len(missing_in_nav)}")
    if missing_in_nav:
        print(f"  e.g. {missing_in_nav[:10]}")
    print(f"codes in nav_history not present in fund_master: {len(extra_in_nav)}")
    if extra_in_nav:
        print(f"  e.g. {extra_in_nav[:10]}")

    return {
        "status": "ok" if not missing_in_nav else "issues_found",
        "fund_master_codes": len(fm_codes),
        "nav_history_codes": len(nh_codes),
        "missing_in_nav": missing_in_nav,
        "extra_in_nav": extra_in_nav,
    }


def write_summary_report(profiles: list, fund_master_summary: dict, validation: dict):
    path = REPORTS_DIR / "day1_data_quality_summary.txt"
    lines = ["DAY 1 — DATA QUALITY SUMMARY", "=" * 40, ""]

    lines.append(f"Datasets loaded: {len(profiles)}")
    for p in profiles:
        lines.append(f"\n- {p['file']}")
        lines.append(f"    rows={p['rows']}, cols={p['cols']}, duplicate_rows={p['duplicate_rows']}")
        if p["columns_with_nulls"]:
            lines.append(f"    columns with nulls: {p['columns_with_nulls']}")
        else:
            lines.append("    no null columns detected")

    lines.append("\nFund Master")
    lines.append("-" * 20)
    if fund_master_summary:
        lines.append(f"fund houses: {fund_master_summary.get('n_fund_houses')}")
        lines.append(f"categories: {fund_master_summary.get('n_categories')}")
        lines.append(f"sub-categories: {fund_master_summary.get('n_sub_categories')}")
        lines.append(f"risk grades: {fund_master_summary.get('risk_grades')}")
    else:
        lines.append("fund_master.csv not found — place it in data/raw/")

    lines.append("\nAMFI Code Validation (fund_master -> nav_history)")
    lines.append("-" * 20)
    if validation.get("status") == "skipped":
        lines.append(validation["reason"])
    elif validation:
        lines.append(f"fund_master unique codes: {validation['fund_master_codes']}")
        lines.append(f"nav_history unique codes: {validation['nav_history_codes']}")
        lines.append(f"missing from nav_history: {len(validation['missing_in_nav'])}")
        if validation["missing_in_nav"]:
            lines.append(f"  -> {validation['missing_in_nav']}")
        lines.append(f"present in nav_history but not fund_master: {len(validation['extra_in_nav'])}")

    path.write_text("\n".join(lines))
    print(f"\nData quality summary written to {path}")


def main():
    frames = load_all_csvs()
    if not frames:
        return

    profiles = [profile_dataframe(name, df) for name, df in frames.items()]

    fm_path_name = None
    for cand in FUND_MASTER_CANDIDATES:
        if cand in frames:
            fm_path_name = cand
            break
    nh_path_name = None
    for cand in NAV_HISTORY_CANDIDATES:
        if cand in frames:
            nh_path_name = cand
            break

    fund_master_summary = {}
    if fm_path_name:
        fund_master_summary = explore_fund_master(frames[fm_path_name])
    else:
        print(f"\n[warn] fund master file not found (looked for {FUND_MASTER_CANDIDATES}). "
              f"Rename your file or update FUND_MASTER_CANDIDATES in this script.")

    validation = {}
    if fm_path_name and nh_path_name:
        validation = validate_amfi_codes(frames[fm_path_name], frames[nh_path_name])
    else:
        print(f"\n[warn] Skipping AMFI code validation — need both a fund master "
              f"({FUND_MASTER_CANDIDATES}) and nav history ({NAV_HISTORY_CANDIDATES}) file.")

    write_summary_report(profiles, fund_master_summary, validation)


if __name__ == "__main__":
    main()
