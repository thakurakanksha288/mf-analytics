"""
Day 1 — Task 4 & 5: Fetch live NAV history from mfapi.in
=========================================================
Fetches historical NAV data for HDFC Top 100 Direct plus 5 key
benchmark schemes, parses the JSON response, and saves each as a
raw CSV under data/raw/.

API docs: https://www.mfapi.in/  (GET /mf/<scheme_code>)

Usage:
    python live_nav_fetch.py
"""

import json
import time
from pathlib import Path

import pandas as pd
import requests

RAW_DIR = Path(__file__).resolve().parent / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

BASE_URL = "https://api.mfapi.in/mf/{code}"

# scheme_code -> friendly name / output filename stem
SCHEMES = {
    "125497": "hdfc_top_100_direct",
    "119551": "sbi_bluechip",
    "120503": "icici_bluechip",
    "118632": "nippon_large_cap",
    "119092": "axis_bluechip",
    "120841": "kotak_bluechip",
}

REQUEST_TIMEOUT = 15  # seconds
RETRY_ATTEMPTS = 3
RETRY_BACKOFF = 2  # seconds, multiplied by attempt number


def fetch_scheme_nav(scheme_code: str) -> dict:
    """Fetch raw JSON payload for a single scheme code, with basic retry logic."""
    url = BASE_URL.format(code=scheme_code)
    last_err = None
    for attempt in range(1, RETRY_ATTEMPTS + 1):
        try:
            resp = requests.get(url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            return resp.json()
        except (requests.RequestException, json.JSONDecodeError) as err:
            last_err = err
            print(f"  [warn] attempt {attempt}/{RETRY_ATTEMPTS} failed for {scheme_code}: {err}")
            time.sleep(RETRY_BACKOFF * attempt)
    raise RuntimeError(f"Failed to fetch scheme {scheme_code} after {RETRY_ATTEMPTS} attempts") from last_err


def parse_nav_payload(payload: dict) -> pd.DataFrame:
    """Convert the mfapi.in JSON payload into a tidy DataFrame."""
    meta = payload.get("meta", {})
    data = payload.get("data", [])

    df = pd.DataFrame(data)
    if df.empty:
        return df

    # mfapi returns date as dd-mm-YYYY strings and nav as string
    df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y", errors="coerce")
    df["nav"] = pd.to_numeric(df["nav"], errors="coerce")
    df = df.sort_values("date").reset_index(drop=True)

    # attach metadata columns for traceability
    df["scheme_code"] = meta.get("scheme_code")
    df["scheme_name"] = meta.get("scheme_name")
    df["fund_house"] = meta.get("fund_house")
    df["scheme_type"] = meta.get("scheme_type")
    df["scheme_category"] = meta.get("scheme_category")

    return df[
        [
            "scheme_code",
            "scheme_name",
            "fund_house",
            "scheme_type",
            "scheme_category",
            "date",
            "nav",
        ]
    ]


def main():
    summary = []
    for code, name in SCHEMES.items():
        print(f"Fetching NAV for {name} (code {code}) ...")
        try:
            payload = fetch_scheme_nav(code)
        except RuntimeError as err:
            print(f"  [error] {err}")
            summary.append({"scheme_code": code, "name": name, "rows": 0, "status": "FAILED"})
            continue

        df = parse_nav_payload(payload)
        out_path = RAW_DIR / f"nav_{name}_{code}.csv"
        df.to_csv(out_path, index=False)

        print(f"  -> saved {len(df)} rows to {out_path.relative_to(Path.cwd()) if out_path.is_relative_to(Path.cwd()) else out_path}")
        summary.append({"scheme_code": code, "name": name, "rows": len(df), "status": "OK"})

        time.sleep(0.5)  # be polite to the free API

    print("\n=== Fetch summary ===")
    summary_df = pd.DataFrame(summary)
    print(summary_df.to_string(index=False))

    summary_path = RAW_DIR / "_nav_fetch_summary.csv"
    summary_df.to_csv(summary_path, index=False)
    print(f"\nSummary saved to {summary_path}")


if __name__ == "__main__":
    main()
