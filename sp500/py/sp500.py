from datetime import datetime
import os
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np
import pandas as pd
from scipy.interpolate import PchipInterpolator
import yfinance as yf


def generate_exact_historical_chart():
    """Fetches real daily historical S&P 500 data from 1995 through the current date
    using Yahoo Finance, calculates an adaptive intrinsic value baseline, and
    exports both the CSV dataset and tracking chart.
    """
    base_dir = "/home/dev/stock/sp500"
    output_dir = os.path.join(base_dir, "output")
    os.makedirs(output_dir, exist_ok=True)

    start_date = "1995-01-01"
    today_str = datetime.today().strftime("%Y-%m-%d")

    # 1. Fetch actual historical S&P 500 data (^GSPC)
    print(f"Fetching S&P 500 (^GSPC) data from {start_date} to {today_str}...")
    sp500_raw = yf.download(
        "^GSPC", start=start_date, progress=False, auto_adjust=True
    )

    if sp500_raw.empty:
        raise RuntimeError(
            "Failed to retrieve S&P 500 data from Yahoo Finance."
        )

    # Flatten MultiIndex columns if returned by newer versions of yfinance
    if isinstance(sp500_raw.columns, pd.MultiIndex):
        sp500_raw.columns = sp500_raw.columns.get_level_values(0)

    # ---- CHANGE 1: Use daily closes instead of weekly Friday closes ----
    df = pd.DataFrame()
    df["Market_Price"] = sp500_raw["Close"].dropna()
    df["Market_Price"] = np.round(df["Market_Price"], 2)

    anchor_date = df.index[0]
    latest_date = df.index[-1]
    latest_price = df["Market_Price"].iloc[-1]

    # 2. Calculate dynamic adaptive fundamental baseline metrics using 1D nodes
    intrinsic_nodes = {
        "1995-01-06": 435.00,
        "2000-03-24": 842.00,  # ~81% Bubble Premium
        "2002-10-11": 910.00,
        "2007-10-12": 1440.00,
        "2009-03-06": 985.00,  # Deep capitulation discount
        "2012-11-16": 1220.00,  # Post-crisis earnings baseline
        "2016-02-12": 1610.00,  # 2015-2016 corporate earnings plateau
        "2020-02-14": 2550.00,
        "2020-03-20": 2560.00,
        "2022-01-03": 3350.00,
        "2022-10-14": 3650.00,
        "2024-01-05": 4300.00,
        "2026-10-23": 5380.00,
    }

    # Extend baseline automatically if current date exceeds the last hardcoded node
    last_node_date = pd.Timestamp("2026-10-23")
    if latest_date > last_node_date:
        years_elapsed = (latest_date - last_node_date).days / 365.25
        # Project baseline forward at ~7.5% annualized historical earnings growth
        projected_baseline = round(5380.00 * (1.075**years_elapsed), 2)
        intrinsic_nodes[latest_date.strftime("%Y-%m-%d")] = projected_baseline

    node_dates = pd.to_datetime(list(intrinsic_nodes.keys()))
    node_values = list(intrinsic_nodes.values())

    # ---- CHANGE 2: Use day offsets instead of week offsets ----
    node_offsets = [(d - anchor_date).days for d in node_dates]
    target_offsets = [(d - anchor_date).days for d in df.index]

    pchip_intrinsic = PchipInterpolator(node_offsets, node_values)
    df["Intrinsic_Value"] = np.round(pchip_intrinsic(target_offsets), 2)

    # ---- CHANGE 3: Roughly equivalent smoothing window (≈6 months of trading days) ----
    # Original was 26 weeks. 26 weeks ≈ 130 trading days.
    df["Intrinsic_Value"] = np.round(
        df["Intrinsic_Value"].rolling(window=130, min_periods=1, center=True).mean(),
        2,
    )
    df["Premium_Discount_Pct"] = np.round(
        ((df["Market_Price"] - df["Intrinsic_Value"]) / df["Intrinsic_Value"])
        * 100.0,
        2,
    )

    # 3. Save the output CSV spreadsheet file
    df_output = df.reset_index().rename(columns={"Date": "Date", "index": "Date"})
    df_output.columns = [
        "Date" if c in ["index", "Date"] else c for c in df_output.columns
    ]
    df_output["Date"] = pd.to_datetime(df_output["Date"]).dt.strftime("%Y-%m-%d")

    csv_path = os.path.join(output_dir, "sp500_intrinsic_data_daily.csv")  # optional rename
    df_output[
        ["Date", "Market_Price", "Intrinsic_Value", "Premium_Discount_Pct"]
    ].to_csv(csv_path, index=False)
    print(f"[✓] Real S&P 500 daily data spreadsheet saved: {csv_path}")

    # 4. Generate high-precision linear layout tracking chart canvas
    fig, (ax1, ax2) = plt.subplots(
        2,
        1,
        figsize=(15, 11),
        sharex=True,
        gridspec_kw={"height_ratios": [2.8, 1.2]},
    )

    # Top Panel: Actual Linear Format Price Tracking
    ax1.plot(
        df.index,
        df["Market_Price"],
        label="Actual S&P 500 Daily Closing Price",          # updated label
        color="#1a5f7a",
        linewidth=0.9,                                       # slightly thinner for daily density
        alpha=0.85,
    )
    ax1.plot(
        df.index,
        df["Intrinsic_Value"],
        label="Adaptive Intrinsic Baseline",
        color="#c84b31",
        linestyle="--",
        linewidth=1.6,
    )

    # Dynamically set Y-axis upper limit to fit the highest recorded value comfortably
    y_max = max(8500, np.ceil(df["Market_Price"].max() / 500) * 500 + 500)
    ax1.set_yscale("linear")
    ax1.set_ylim(0, y_max)
    ax1.yaxis.set_major_locator(ticker.MultipleLocator(500))
    ax1.yaxis.set_minor_locator(ticker.MultipleLocator(100))
    ax1.yaxis.set_major_formatter(ticker.StrMethodFormatter("{x:,.0f}"))
    ax1.set_ylabel(
        "Index Value Points (Linear Scale)", fontsize=11, fontweight="semibold"
    )
    ax1.set_title(
        f"S&P 500 Index: Actual Realized Price vs. Adaptive Intrinsic Baseline (1995–{latest_date.year})",
        fontsize=13,
        fontweight="bold",
        pad=12,
    )
    ax1.legend(
        loc="upper left",
        frameon=True,
        facecolor="white",
        edgecolor="#e0e0e0",
        framealpha=1,
    )
    ax1.grid(True, which="major", linestyle="-", alpha=0.5, color="#b0b0b0")
    ax1.grid(True, which="minor", linestyle=":", alpha=0.3, color="#d3d3d3")

    # Helper to find nearest daily date & actual price for annotations
    def get_nearest_point(target_str):
        nearest_idx = df.index.get_indexer(
            [pd.Timestamp(target_str)], method="nearest"
        )[0]
        dt = df.index[nearest_idx]
        val = df["Market_Price"].iloc[nearest_idx]
        return dt, val

    dt_2000, val_2000 = get_nearest_point("2000-03-24")
    dt_2009, val_2009 = get_nearest_point("2009-03-06")

    # Annotate using datetime coordinates for X and actual prices for Y
    ax1.annotate(
        f"Mar 2000 Peak\n({val_2000:,.2f})",
        xy=(dt_2000, val_2000),
        xytext=(dt_2000 - pd.Timedelta(days=420), val_2000 + 1200),
        arrowprops=dict(facecolor="black", arrowstyle="->", lw=1.0),
    )
    ax1.annotate(
        f"Mar 2009 Bottom\n({val_2009:,.2f})",
        xy=(dt_2009, val_2009),
        xytext=(dt_2009 - pd.Timedelta(days=350), val_2009 + 1200),
        arrowprops=dict(facecolor="black", arrowstyle="->", lw=1.0),
    )
    ax1.annotate(
        f"Latest ({latest_date.strftime('%b %d, %Y')})\n({latest_price:,.2f})",
        xy=(latest_date, latest_price),
        xytext=(latest_date - pd.Timedelta(days=770), latest_price - 600),
        arrowprops=dict(facecolor="red", edgecolor="red", arrowstyle="->", lw=1.2),
    )

    # Bottom Panel: Deviation Tracker
    ax2.fill_between(
        df.index,
        df["Premium_Discount_Pct"],
        0,
        where=(df["Premium_Discount_Pct"] >= 0),
        facecolor="#d9534f",
        alpha=0.32,
        label="Valuation Premium",
    )
    ax2.fill_between(
        df.index,
        df["Premium_Discount_Pct"],
        0,
        where=(df["Premium_Discount_Pct"] < 0),
        facecolor="#5cb85c",
        alpha=0.32,
        label="Margin of Safety Discount",
    )
    ax2.set_ylim(-60, 180)
    ax2.yaxis.set_major_locator(ticker.MultipleLocator(30))
    ax2.yaxis.set_minor_locator(ticker.MultipleLocator(10))
    ax2.yaxis.set_major_formatter(ticker.StrMethodFormatter("{x:+.0f}%"))
    ax2.set_ylabel("Deviation %", fontsize=11, fontweight="semibold")
    ax2.set_xlabel("Timeline Horizon Year", fontsize=11, fontweight="semibold")
    ax2.axhline(0, color="#333333", linewidth=1.2)
    ax2.legend(
        loc="upper right",
        frameon=True,
        facecolor="white",
        edgecolor="#e0e0e0",
        framealpha=1,
    )
    ax2.grid(True, which="major", linestyle="-", alpha=0.4, color="#c0c0c0")
    ax2.grid(True, which="minor", linestyle=":", alpha=0.2, color="#e0e0e0")

    plt.tight_layout()
    chart_path = os.path.join(output_dir, "sp500_intrinsic_chart_daily.png")  # optional rename
    plt.savefig(chart_path, dpi=180, bbox_inches="tight")
    plt.close()
    print(f"[✓] Chart asset successfully generated at: {chart_path}")


if __name__ == "__main__":
    generate_exact_historical_chart()