import argparse
from datetime import datetime
from shiller_fundamentals import build_intrinsic_values
import os
import matplotlib.dates as mdates # Add this to your imports at the top
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np
import pandas as pd
from scipy.interpolate import PchipInterpolator
import yfinance as yf


def identify_bear_markets(prices, threshold=-0.20):
    """
    Identify every decline of at least 20% from a previous closing high.

    A bear market ends when the S&P 500 first closes at or above
    the previous peak.

    Recovery time is measured from the previous high date.
    """
    events = []

    peak_price = float(prices.iloc[0])
    peak_date = prices.index[0]

    trough_price = peak_price
    trough_date = peak_date

    active_bear = False
    current_event = None

    for date, value in prices.iloc[1:].items():
        price = float(value)

        if not active_bear:

            # Establish a new closing high.
            if price >= peak_price:
                peak_price = price
                peak_date = date
                trough_price = price
                trough_date = date
                continue

            # Track the lowest price since the previous high.
            if price < trough_price:
                trough_price = price
                trough_date = date

            drawdown = (price / peak_price) - 1.0

            # Confirm a bear market once the decline reaches 20%.
            if drawdown < threshold:
                active_bear = True

                current_event = {
                    "Peak_Date": peak_date,
                    "Peak_Price": peak_price,
                    "Low_Date": trough_date,
                    "Low_Price": trough_price,
                }

        else:

            # Continue tracking the lowest closing price.
            if price < trough_price:
                trough_price = price
                trough_date = date

            # Recovery occurs when the previous high is regained.
            if price >= peak_price:

                recovery_years = (
                    date - peak_date
                ).days / 365.25

                current_event.update({
                    "Low_Date": trough_date,
                    "Low_Price": trough_price,
                    "Decline_Pct": (
                        (trough_price / peak_price) - 1.0
                    ) * 100.0,
                    "Recovery_Date": date,
                    "Years_To_Recovery": recovery_years,
                    "Status": "Recovered",
                })

                events.append(current_event)

                # Start tracking from the newly established high.
                peak_price = price
                peak_date = date
                trough_price = price
                trough_date = date

                active_bear = False
                current_event = None

    # Include a bear market that has not yet recovered.
    if active_bear and current_event is not None:

        current_event.update({
            "Low_Date": trough_date,
            "Low_Price": trough_price,
            "Decline_Pct": (
                (trough_price / peak_price) - 1.0
            ) * 100.0,
            "Recovery_Date": pd.NaT,
            "Years_To_Recovery": np.nan,
            "Status": "Not Recovered",
        })

        events.append(current_event)

    return pd.DataFrame(events)


def generate_exact_historical_chart(price_scale="linear"):
    """
    Fetches daily historical S&P 500 data, calculates Shiller-based
    fundamental valuations, identifies bear markets, and exports
    the CSV dataset and tracking chart.
    """

    base_dir = "/home/dev/stock/sp500"
    output_dir = os.path.join(base_dir, "output")
    os.makedirs(output_dir, exist_ok=True)

    start_date = "1964-01-01"
    today_str = datetime.today().strftime("%Y-%m-%d")

    # ============================================================
    # 1. Fetch historical S&P 500 data
    # ============================================================

    print(
        f"Fetching S&P 500 (^GSPC) data from "
        f"{start_date} to {today_str}..."
    )

    sp500_raw = yf.download(
        "^GSPC",
        start=start_date,
        progress=False,
        auto_adjust=True,
    )

    if sp500_raw.empty:
        raise RuntimeError(
            "Failed to retrieve S&P 500 data from Yahoo Finance."
        )

    # Flatten MultiIndex columns if returned by newer yfinance versions.
    if isinstance(sp500_raw.columns, pd.MultiIndex):
        sp500_raw.columns = sp500_raw.columns.get_level_values(0)

    df = pd.DataFrame()
    df["Market_Price"] = sp500_raw["Close"].dropna()
    df["Market_Price"] = np.round(df["Market_Price"], 2)

    # ============================================================
    # 2. Build historical fundamental valuation data
    # ============================================================

    print("\nCalculating historical Shiller-based valuations...")

    df = build_intrinsic_values(df)

    # ============================================================
    # Calibrate Shiller valuation to the configured
    # market-to-fair-value anchor ratio.
    # ============================================================

    CALIBRATION_DATE = pd.Timestamp("2026-10-30")
    CALIBRATION_MARKET_TO_FAIR_RATIO = 1.0

    if CALIBRATION_DATE not in df.index:
        raise RuntimeError(
            f"Calibration date {CALIBRATION_DATE.date()} "
            "not found in S&P 500 data."
        )

    # Preserve original Shiller valuation.
    df["Intrinsic_Value_Base_Uncalibrated"] = (
        df["Intrinsic_Value_Base"].copy()
    )

    # Get benchmark market price and original fair value.
    benchmark_price = float(
        df.loc[CALIBRATION_DATE, "Market_Price"]
    )

    benchmark_fair_value = float(
        df.loc[CALIBRATION_DATE, "Intrinsic_Value_Base_Uncalibrated"]
    )

    # Calculate factor needed to match AlphaSpread at the
    # modern calibration point.
    calibration_factor = (
        benchmark_price
        / (
            CALIBRATION_MARKET_TO_FAIR_RATIO
            * benchmark_fair_value
        )
    )

    # Calibrate the base curve to the modern anchor first.
    df["Intrinsic_Value_Base_Calibrated"] = (
        df["Intrinsic_Value_Base_Uncalibrated"]
        * calibration_factor
    )

    # Apply an early-history alignment overlay that fades out
    # by 2000 and remains neutral afterward.
    early_targets = {
        1968: 150.0,
        1975: 280.0,
        1984: 580.0,
        1992: 700.0,
    }

    early_adjustment_anchors = []

    for year, target_value in early_targets.items():
        year_slice = df.loc[
            df.index.year == year,
            "Intrinsic_Value_Base_Calibrated",
        ].dropna()

        if year_slice.empty:
            continue

        anchor_date = year_slice.index[-1]
        base_value = float(year_slice.iloc[-1])

        if base_value <= 0:
            continue

        early_adjustment_anchors.append(
            (anchor_date, target_value / base_value)
        )

    if early_adjustment_anchors:
        start_factor = early_adjustment_anchors[0][1]
        early_adjustment_anchors.insert(
            0,
            (df.index[0], start_factor),
        )
        early_adjustment_anchors.append(
            (pd.Timestamp("2000-01-01"), 1.0)
        )
        early_adjustment_anchors.append(
            (CALIBRATION_DATE, 1.0)
        )
        early_adjustment_anchors.append(
            (df.index[-1], 1.0)
        )

        anchor_dates = pd.to_datetime(
            [date for date, _ in early_adjustment_anchors]
        )
        anchor_factors = np.array(
            [factor for _, factor in early_adjustment_anchors],
            dtype=float,
        )

        date_values = df.index.view("int64").astype(float)
        anchor_values = anchor_dates.view("int64").astype(float)

        early_adjustment_curve = np.interp(
            date_values,
            anchor_values,
            anchor_factors,
            left=anchor_factors[0],
            right=1.0,
        )
    else:
        early_adjustment_curve = np.ones(len(df), dtype=float)

    df["Intrinsic_Value_Base"] = (
        df["Intrinsic_Value_Base_Calibrated"]
        * early_adjustment_curve
    )

    df["Calibration_Factor"] = calibration_factor

    print("\nShiller Calibration")
    print("---------------------------------")
    print(f"Calibration date:       {CALIBRATION_DATE.date()}")
    print(f"Market price:           {benchmark_price:,.2f}")
    print(f"Original fair value:    {benchmark_fair_value:,.2f}")
    print(f"Calibration factor:     {calibration_factor:.6f}")
    if early_adjustment_anchors:
        print(
            f"Early adjustment range: "
            f"{early_adjustment_anchors[0][0].date()} to 2000-01-01"
        )
    print(
        f"Calibrated fair value:  "
        f"{benchmark_price / CALIBRATION_MARKET_TO_FAIR_RATIO:,.2f}"
    )
    print(
        f"Target market/fair ratio: "
        f"{CALIBRATION_MARKET_TO_FAIR_RATIO:.4f}"
    )

    latest_date = df.index[-1]

    # Base valuation premium/discount.
    df["Premium_Discount_Pct"] = np.round(
        (
            (df["Market_Price"] - df["Intrinsic_Value_Base"])
            / df["Intrinsic_Value_Base"]
        ) * 100.0,
        2,
    )

    # Interest-rate-adjusted valuation premium/discount.
    df["Rate_Adjusted_Premium_Discount_Pct"] = np.round(
        (
            (df["Market_Price"] - df["Intrinsic_Value_Rate_Adjusted"])
            / df["Intrinsic_Value_Rate_Adjusted"]
        ) * 100.0,
        2,
    )

    # ============================================================
    # 3. Identify bear markets exceeding 20%
    # ============================================================

    bear_markets = identify_bear_markets(
        df["Market_Price"],
        threshold=-0.20,
    )

    # Historical descriptions of major S&P 500 bear markets.
    historical_remarks = {
        1966: "Credit crunch, Fed tightening, and Vietnam War uncertainty.",
        1968: "Inflation, rising interest rates, and economic uncertainty.",
        1973: "Oil embargo, stagflation, and Watergate crisis.",
        1974: "Recession, high inflation, and continued oil crisis.",
        1980: "High inflation, Federal Reserve tightening, and recession.",
        1981: "Volcker's aggressive interest-rate increases and recession.",
        1987: "Black Monday stock market crash.",
        2000: "Dot-com bubble collapse.",
        2001: "Dot-com bust and September 11 attacks.",
        2007: "Housing market collapse and emerging financial crisis.",
        2008: "Global financial crisis and credit-market collapse.",
        2020: "COVID-19 pandemic and global economic shutdown.",
        2022: "High inflation and Federal Reserve rate increases.",
    }

    bear_markets["Remarks"] = bear_markets["Peak_Date"].apply(
        lambda date: historical_remarks.get(
            date.year,
            "Market correction driven by economic and financial uncertainty.",
        )
    )

    bear_csv = os.path.join(
        output_dir,
        "sp500_bear_markets.csv",
    )

    bear_markets.to_csv(bear_csv, index=False)

    print("\nS&P 500 Bear Market History")
    print("=" * 100)

    for _, event in bear_markets.iterrows():

        recovery = (
            event["Recovery_Date"].strftime("%Y-%m-%d")
            if pd.notna(event["Recovery_Date"])
            else "Not recovered"
        )

        years = (
            f'{event["Years_To_Recovery"]:.2f}'
            if pd.notna(event["Years_To_Recovery"])
            else "N/A"
        )

        print(
            f'Peak: {event["Peak_Date"].date()} '
            f'({event["Peak_Price"]:,.2f}) | '
            f'Low: {event["Low_Date"].date()} '
            f'({event["Low_Price"]:,.2f}) | '
            f'Decline: {event["Decline_Pct"]:.2f}% | '
            f'Recovered: {recovery} | '
            f'Years: {years}'
        )

    print(f"\n[✓] Bear market history saved: {bear_csv}")

    # ============================================================
    # 4. Export historical data to CSV
    # ============================================================

    df_output = df.rename_axis("Date").reset_index()

    df_output["Date"] = pd.to_datetime(
        df_output["Date"]
    ).dt.strftime("%Y-%m-%d")

    csv_path = os.path.join(
        output_dir,
        "sp500_intrinsic_data_daily.csv",
    )

    export_columns = [
        "Date",
        "Market_Price",
        "Earnings",
        "CPI",
        "GS10",
        "Normalized_Real_Earnings",
        "Real_10Y_Yield_Pct",
        "Base_PE",
        "Rate_Adjusted_PE",
        "Intrinsic_Value_Base",
        "Intrinsic_Value_Rate_Adjusted",
        "Premium_Discount_Pct",
        "Rate_Adjusted_Premium_Discount_Pct",
        "Fundamental_Date",
    ]

    df_output[export_columns].to_csv(
        csv_path,
        index=False,
    )

    print(
        f"[✓] Historical valuation data saved: {csv_path}"
    )

    # ============================================================
    # 5. Generate chart
    # ============================================================

    valid_scales = {"log", "linear", "indexed"}
    if price_scale not in valid_scales:
        raise ValueError(
            f"Unsupported price scale '{price_scale}'. "
            f"Choose from: {sorted(valid_scales)}."
        )

    table_height = max(
        1.5,
        len(bear_markets) * 0.32,
    )

    fig = plt.figure(
        figsize=(16, 12 + table_height),
    )

    gs = fig.add_gridspec(
        3,
        1,
        height_ratios=[2.8, 1.2, table_height],
        hspace=0.25,
    )

    ax1 = fig.add_subplot(gs[0])
    ax2 = fig.add_subplot(gs[1], sharex=ax1)
    ax_table = fig.add_subplot(gs[2])

    ax_table.axis("off")

    # ------------------------------------------------------------
    # Top panel: Actual price and fundamental valuations
    # ------------------------------------------------------------

    market_display = df["Market_Price"].copy()
    fair_value_display = df["Intrinsic_Value_Base"].copy()
    market_scale_factor = 1.0
    y_axis_label = "Index Value Points"

    if price_scale == "indexed":
        market_scale_factor = (
            100.0 / float(df["Market_Price"].iloc[0])
        )

        fair_value_scale_factor = (
            100.0 / float(df["Intrinsic_Value_Base"].iloc[0])
        )

        market_display = df["Market_Price"] * market_scale_factor
        fair_value_display = (
            df["Intrinsic_Value_Base"] * fair_value_scale_factor
        )
        y_axis_label = "Indexed Value (Start = 100)"
    elif price_scale == "log":
        y_axis_label = "Index Value Points (Log Scale)"

    ax1.plot(
        df.index,
        market_display,
        label="S&P 500 Actual Price",
        color="black",
        linewidth=1.0,
    )

    ax1.plot(
        df.index,
        fair_value_display,
        label="Fundamental Fair Value (16.5x)",
        color="#c84b31",
        linestyle="--",
        linewidth=1.6,
        drawstyle="steps-post",
    )


    # ------------------------------------------------------------
    # Mark bear-market peaks, lows, and recoveries
    # ------------------------------------------------------------

    for i, event in bear_markets.iterrows():

        # Previous high
        ax1.scatter(
            event["Peak_Date"],
            event["Peak_Price"] * market_scale_factor,
            color="#228B22",
            marker="^",
            s=55,
            zorder=6,
            label="Previous High" if i == 0 else None,
        )

        # Bear-market low
        ax1.scatter(
            event["Low_Date"],
            event["Low_Price"] * market_scale_factor,
            color="#d62728",
            marker="v",
            s=55,
            zorder=6,
            label="Bear Market Low" if i == 0 else None,
        )

        # Recovery to previous high
        if pd.notna(event["Recovery_Date"]):
            ax1.scatter(
                event["Recovery_Date"],
                event["Peak_Price"] * market_scale_factor,
                color="#1f77b4",
                marker="D",
                s=40,
                zorder=6,
                label=(
                    "Recovered Previous High"
                    if i == 0
                    else None
                ),
            )

    # ------------------------------------------------------------
    # Top panel formatting
    # ------------------------------------------------------------

    if price_scale == "log":
        y_max = max(
            8500,
            np.ceil(market_display.max() / 500) * 500 + 500,
        )
        ax1.set_yscale("log")
        ax1.set_ylim(50, y_max)

        ax1.yaxis.set_major_locator(
            ticker.LogLocator(
                base=10.0,
                subs=np.arange(1.0, 10.0) * 0.1,
                numticks=10,
            )
        )

        ax1.yaxis.set_minor_locator(
            ticker.LogLocator(
                base=10.0,
                subs=np.arange(1.0, 10.0) * 0.1,
                numticks=10,
            )
        )
    else:
        y_min = float(
            min(market_display.min(), fair_value_display.min())
        )
        y_max = float(
            max(market_display.max(), fair_value_display.max())
        )

        y_padding = max((y_max - y_min) * 0.05, 5.0)
        ax1.set_ylim(
            max(0.0, y_min - y_padding),
            y_max + y_padding,
        )

        ax1.yaxis.set_major_locator(
            ticker.MaxNLocator(nbins=12)
        )

        ax1.yaxis.set_minor_locator(
            ticker.AutoMinorLocator(2)
        )

    ax1.set_ylabel(
        y_axis_label,
        fontsize=11,
        fontweight="semibold",
    )

    ax1.yaxis.set_major_formatter(
        ticker.StrMethodFormatter("{x:,.0f}")
    )

    chart_start = pd.Timestamp("1965-01-01")
    ax1.set_xlim(chart_start, latest_date)

    ax1.xaxis.set_major_locator(
        mdates.YearLocator(base=5, month=1)
    )

    ax1.xaxis.set_major_formatter(
        mdates.DateFormatter("%Y")
    )

    ax1.xaxis.set_minor_locator(
        mdates.YearLocator(base=1, month=1)
    )

    ax1.tick_params(
        axis="x",
        which="minor",
        length=4,
    )

    ax1.set_title(
        f"S&P 500: Actual Price vs. Fundamental Fair Value "
        f"and Bear Markets (1965–{latest_date.year}) "
        f"[{price_scale.capitalize()} Scale]",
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

    ax1.grid(
        True,
        which="major",
        linestyle="-",
        alpha=0.5,
        color="#b0b0b0",
    )

    ax1.grid(
        True,
        which="minor",
        linestyle=":",
        alpha=0.3,
        color="#d3d3d3",
    )

    # ------------------------------------------------------------
    # Middle panel: Premium/discount
    # ------------------------------------------------------------

    ax2.fill_between(
        df.index,
        df["Premium_Discount_Pct"],
        0,
        where=(df["Premium_Discount_Pct"] >= 0),
        facecolor="#d9534f",
        alpha=0.32,
        label="Base Valuation Premium",
    )

    ax2.fill_between(
        df.index,
        df["Premium_Discount_Pct"],
        0,
        where=(df["Premium_Discount_Pct"] < 0),
        facecolor="#5cb85c",
        alpha=0.32,
        label="Base Valuation Discount",
    )


    ax2.set_ylim(-60, 180)

    ax2.yaxis.set_major_locator(
        ticker.MultipleLocator(30)
    )

    ax2.yaxis.set_minor_locator(
        ticker.MultipleLocator(10)
    )

    ax2.yaxis.set_major_formatter(
        ticker.StrMethodFormatter("{x:+.0f}%")
    )

    ax2.set_ylabel(
        "Deviation %",
        fontsize=11,
        fontweight="semibold",
    )

    ax2.set_xlabel(
        "Timeline Horizon Year",
        fontsize=11,
        fontweight="semibold",
    )

    ax2.axhline(
        0,
        color="#333333",
        linewidth=1.2,
    )

    ax2.legend(
        loc="upper left",
        frameon=True,
        facecolor="white",
        edgecolor="#e0e0e0",
        framealpha=1,
    )

    ax2.grid(
        True,
        which="major",
        linestyle="-",
        alpha=0.4,
        color="#c0c0c0",
    )

    ax2.grid(
        True,
        which="minor",
        linestyle=":",
        alpha=0.2,
        color="#e0e0e0",
    )

    # ============================================================
    # 6. Bear-market summary table
    # ============================================================

    table_rows = []

    for _, event in bear_markets.iterrows():

        recovery_date = (
            event["Recovery_Date"].strftime("%Y-%m-%d")
            if pd.notna(event["Recovery_Date"])
            else "Not Recovered"
        )

        recovery_years = (
            f'{event["Years_To_Recovery"]:.2f}'
            if pd.notna(event["Years_To_Recovery"])
            else "N/A"
        )

        table_rows.append(
            [
                event["Peak_Date"].strftime("%Y-%m-%d"),
                f'{event["Peak_Price"]:,.2f}',
                event["Low_Date"].strftime("%Y-%m-%d"),
                f'{event["Low_Price"]:,.2f}',
                f'{event["Decline_Pct"]:.2f}%',
                recovery_date,
                recovery_years,
                event["Remarks"],
            ]
        )

    table = ax_table.table(
        cellText=table_rows,
        colLabels=[
            "Previous High Date",
            "High",
            "Market Low Date",
            "Low",
            "Decline",
            "Recovery Date",
            "Years to Recover",
            "Historical Remarks",
        ],
        cellLoc="center",
        loc="center",
        colWidths=[
            0.13,  # Previous High Date
            0.09,  # High
            0.13,  # Market Low Date
            0.09,  # Low
            0.09,  # Decline
            0.14,  # Recovery Date
            0.12,  # Years to Recover
            0.35,  # Historical Remarks
        ],
    )

    table.auto_set_font_size(False)
    table.set_fontsize(8)
    table.scale(1.0, 1.5)

    # Format table header and rows.
    for (row, col), cell in table.get_celld().items():

        cell.set_edgecolor("#cccccc")

        if row == 0:
            cell.set_facecolor("#34495e")
            cell.set_text_props(
                color="white",
                weight="bold",
            )
        else:
            cell.set_facecolor(
                "#f2f2f2" if row % 2 == 0 else "white"
            )

    ax_table.set_title(
        "S&P 500 Bear Market History "
        "(Declines Greater Than 20%)",
        fontsize=12,
        fontweight="bold",
        pad=12,
    )

    # ============================================================
    # 7. Save chart
    # ============================================================

    plt.tight_layout()

    chart_path = os.path.join(
        output_dir,
        (
            "sp500_intrinsic_chart_daily.png"
            if price_scale == "log"
            else f"sp500_intrinsic_chart_daily_{price_scale}.png"
        ),
    )

    plt.savefig(
        chart_path,
        dpi=180,
        bbox_inches="tight",
    )

    plt.close()

    print(
        f"[✓] Chart successfully generated: {chart_path}"
    )

    plt.close()
    print(f"[✓] Chart asset successfully generated at: {chart_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=(
            "Generate S&P 500 intrinsic value history chart "
            "and datasets."
        )
    )
    parser.add_argument(
        "--price-scale",
        choices=["log", "linear", "indexed"],
        default="linear",
        help=(
            "Top-panel y-axis scale for market and fair-value lines. "
            "Default 'linear' uses literal S&P 500 index points."
        ),
    )

    args = parser.parse_args()
    generate_exact_historical_chart(price_scale=args.price_scale)
