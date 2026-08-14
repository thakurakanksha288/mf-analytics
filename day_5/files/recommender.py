"""
recommender.py — Simple fund recommender (Day 5 deliverable)

Input:  risk appetite — 'Low' | 'Moderate' | 'High'
Output: top 3 funds by Sharpe ratio within the matching SEBI risk_grade band,
        printed as a table.

SEBI's riskometer uses a 6-level scale (Low, Low to Moderate, Moderate,
Moderately High, High, Very High). The 3-level input is mapped onto
adjacent pairs of that scale:
    Low      -> Low, Low to Moderate
    Moderate -> Moderate, Moderately High
    High     -> High, Very High

Usage:
    python recommender.py Low
    python recommender.py Moderate
    python recommender.py High
    python recommender.py            # prompts interactively
"""

import sys
from analytics_core2 import load_data, recommend_funds, RISK_APPETITE_MAP


def main():
    if len(sys.argv) > 1:
        risk_appetite = sys.argv[1].strip().title()
    else:
        risk_appetite = input(
            f"Enter risk appetite {list(RISK_APPETITE_MAP.keys())}: "
        ).strip().title()

    if risk_appetite not in RISK_APPETITE_MAP:
        print(f"Invalid input '{risk_appetite}'. Choose one of {list(RISK_APPETITE_MAP.keys())}.")
        sys.exit(1)

    nav_df, fund_master, _ = load_data()
    result = recommend_funds(risk_appetite, nav_df, fund_master, top_n=3)

    print(f"\nTop 3 recommended funds for '{risk_appetite}' risk appetite "
          f"(risk_grade in {RISK_APPETITE_MAP[risk_appetite]}):\n")
    if result.empty:
        print("No funds with a computable Sharpe ratio found in this risk band.")
    else:
        display = result.copy()
        display["sharpe_ratio"] = display["sharpe_ratio"].round(3)
        print(display.to_string(index=True))


if __name__ == "__main__":
    main()
