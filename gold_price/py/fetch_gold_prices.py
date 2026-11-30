#!/usr/bin/env python3
"""
Fetch historical daily gold prices (USD per troy ounce) and save to CSV.

Data source: Yahoo Finance (COMEX Gold Futures continuous contract: GC=F)
Coverage: Multi-decade daily history available; script defaults to past 10 years.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import yfinance as yf

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
TICKER = "GC=F"
DEFAULT_YEARS = 10

# Project paths (relative to this script's location)
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent  # .../gold_price
OUTPUT_DIR = PROJECT_ROOT / "output"


def fetch_gold_prices(years: int = DEFAULT_YEARS) -> pd.DataFrame:
    """
    Download daily gold price series and return a DataFrame filtered to the
    requested lookback period.
    """
    print(f"Downloading daily gold price data for {TICKER} via Yahoo Finance...")

    # Calculate cutoff date (N years ago from today)
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    cutoff = today - timedelta(days=years * 365.25)
    start_str = cutoff.strftime("%Y-%m-%d")

    # Fetch daily historical data
    df = yf.download(TICKER, start=start_str, interval="1d", progress=False)

    if df.empty:
        raise ValueError(f"No data returned from Yahoo Finance for ticker '{TICKER}'.")

    # Flatten MultiIndex columns if returned by newer versions of yfinance
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    df = df.reset_index()

    # Standardize column names to match your original schema
    df = df.rename(columns={"Date": "date", "Close": "gold_price_usd_per_oz"})
    df = df[["date", "gold_price_usd_per_oz"]].dropna()

    # Ensure timezone-naive datetime and sort chronologically
    df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None)
    filtered = (
        df[df["date"] >= cutoff]
        .sort_values("date")
        .reset_index(drop=True)
    )

    # Format date as YYYY-MM-DD and round prices cleanly
    filtered["date"] = filtered["date"].dt.strftime("%Y-%m-%d")
    filtered["gold_price_usd_per_oz"] = filtered["gold_price_usd_per_oz"].round(2)

    print(
        f"Retrieved {len(filtered)} daily observations "
        f"(from {filtered['date'].iloc[0]} to {filtered['date'].iloc[-1]})"
    )
    return filtered


def save_csv(df: pd.DataFrame, output_path: Path) -> None:
    """Write DataFrame to CSV, creating parent directories if needed."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    print(f"Saved → {output_path}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fetch daily gold prices and save as CSV."
    )
    parser.add_argument(
        "-y",
        "--years",
        type=int,
        default=DEFAULT_YEARS,
        help=f"Number of years of history to keep (default: {DEFAULT_YEARS})",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=str,
        default=None,
        help="Output CSV path (default: output/gold_prices_daily_YYYYMMDD.csv)",
    )
    args = parser.parse_args()

    try:
        df = fetch_gold_prices(years=args.years)
    except Exception as exc:
        print(f"ERROR: failed to download or process data: {exc}", file=sys.stderr)
        return 1

    if args.output:
        out_path = Path(args.output)
    else:
        stamp = datetime.now().strftime("%Y%m%d")
        out_path = OUTPUT_DIR / f"gold_prices_daily_{stamp}.csv"

    save_csv(df, out_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
