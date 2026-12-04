
import io
import re
import html
from urllib.parse import urljoin

import numpy as np
import pandas as pd
import requests


# ============================================================
# VALUATION MODEL ASSUMPTIONS
# ============================================================

NORMALIZATION_MONTHS = 120

BASE_PE_ANCHORS = [
    ("1964-01-01", 14.0),
    ("1970-01-01", 13.0),
    ("1980-01-01", 9.5),
    ("1990-01-01", 14.0),
    ("2000-01-01", 24.0),
    ("2010-01-01", 17.0),
    ("2020-01-01", 22.0),
    ("2026-01-01", 20.0),
]
EQUITY_RISK_PREMIUM = 0.035

MIN_RATE_ADJUSTED_PE = 8.0
MAX_RATE_ADJUSTED_PE = 30.0

SHILLER_PAGE = "https://shillerdata.com/"
YALE_PAGE = "https://www.econ.yale.edu/~shiller/data.htm"

USER_AGENT = "Mozilla/5.0 (compatible; SP500HistoricalAnalysis/1.0)"


def build_base_pe_series(index):
    """
    Create a smooth, decade-aware base P/E regime curve.

    The anchor points are interpolated across time so the
    intrinsic-value curve transitions gradually between decades.
    """

    anchor_dates = pd.to_datetime(
        [date for date, _ in BASE_PE_ANCHORS]
    )

    anchor_values = np.array(
        [value for _, value in BASE_PE_ANCHORS],
        dtype=float,
    )

    x = anchor_dates.view("int64").astype(float)
    xi = index.view("int64").astype(float)

    interpolated = np.interp(
        xi,
        x,
        anchor_values,
        left=anchor_values[0],
        right=anchor_values[-1],
    )

    return pd.Series(
        interpolated,
        index=index,
        dtype=float,
    )


def download_shiller_data():
    """
    Download the current Shiller historical stock market
    spreadsheet. Discover the spreadsheet URL from the
    official data page rather than hardcoding a changing URL.
    """

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})

    for page_url in [SHILLER_PAGE, YALE_PAGE]:

        try:
            response = session.get(page_url, timeout=30)
            response.raise_for_status()

            links = re.findall(
                r'''href=["']([^"']*ie_data\.xls[^"']*)["']''',
                response.text,
                flags=re.IGNORECASE,
            )

            for link in links:

                download_url = urljoin(page_url, html.unescape(link))

                try:
                    data_response = session.get(
                        download_url,
                        timeout=60,
                    )
                    data_response.raise_for_status()

                    if data_response.content[:8].startswith(
                        bytes.fromhex("D0CF11E0A1B11AE1")
                    ):
                        print(
                            f"Downloaded Shiller data: {download_url}"
                        )
                        return data_response.content

                except requests.RequestException:
                    continue

        except requests.RequestException:
            continue

    raise RuntimeError(
        "Unable to locate or download Shiller ie_data.xls. "
        "Check the official Shiller data page."
    )


def parse_shiller_date(value):
    """Convert Shiller YYYY.MM dates into monthly timestamps."""

    if pd.isna(value):
        return pd.NaT

    if isinstance(value, (pd.Timestamp,)):
        return pd.Timestamp(value.year, value.month, 1)

    try:
        number = float(value)
        year = int(number)
        month = int(round((number - year) * 100))

        if 1 <= month <= 12:
            return pd.Timestamp(year, month, 1)

    except (ValueError, TypeError):
        pass

    return pd.to_datetime(value, errors="coerce")


def load_shiller_dataframe(file_bytes):
    """
    Read the Shiller Data worksheet and identify columns
    using their header names.
    """

    raw = pd.read_excel(
        io.BytesIO(file_bytes),
        sheet_name="Data",
        header=None,
        engine="xlrd",
    )

    header_row = None

    for i in range(min(30, len(raw))):

        values = [
            str(v).strip().lower()
            for v in raw.iloc[i].values
        ]

        joined = " ".join(values)

        if (
            "date" in values
            and "earnings" in joined
            and "cpi" in joined
        ):
            header_row = i
            break

    if header_row is None:
        raise RuntimeError(
            "Could not locate the Shiller spreadsheet headers."
        )

    headers = (
        raw.iloc[header_row]
        .astype(str)
        .str.strip()
        .str.lower()
    )
    
    print("\nDEBUG: Shiller headers")
    for i, name in enumerate(headers):
        print(f"{i}: {repr(name)}")

    # Shiller spreadsheet column positions
    date_col = 0
    earnings_col = 3       # E = nominal earnings
    cpi_col = 4             # CPI

    # Locate the long-term Treasury interest rate column.
    rate_col = None

    rate_aliases = [
        "long interest rate",
        "long interest rate gs10",
        "gs10",
        "interest rate",
    ]

    for alias in rate_aliases:
        for i, name in enumerate(headers):

            normalized = " ".join(
                re.sub(r"[^a-z0-9]+", " ", name.lower()).split()
            )

            if alias in normalized:
                rate_col = i
                print(
                    f"Shiller interest rate column: "
                    f"{headers[i]} (column {i})"
                )
                break

        if rate_col is not None:
            break

    if rate_col is None:
        print("\nAvailable Shiller columns:")
        for i, name in enumerate(headers):
            print(f"  {i}: {name}")

        raise RuntimeError(
            "Could not identify the 10-year Treasury interest rate column."
        )

    print("\nShiller column selection:")
    print(f"Header row: {header_row}")
    print(f"Date column: {date_col} - {raw.iloc[header_row, date_col]}")
    print(f"Earnings column: {earnings_col} - {raw.iloc[header_row, earnings_col]}")
    print(f"CPI column: {cpi_col} - {raw.iloc[header_row, cpi_col]}")
    print(f"Rate column: {rate_col} - {raw.iloc[header_row, rate_col]}")

    print("\nFirst 10 raw earnings and CPI values:")
    print(raw.iloc[header_row + 1:header_row + 11, [earnings_col, cpi_col]])

    data = raw.iloc[header_row + 1:].copy()

    result = pd.DataFrame({
        "Date": data.iloc[:, date_col].apply(parse_shiller_date),
        "Earnings": pd.to_numeric(
            data.iloc[:, earnings_col],
            errors="coerce",
        ),
        "CPI": pd.to_numeric(
            data.iloc[:, cpi_col],
            errors="coerce",
        ),
        "GS10": pd.to_numeric(
            data.iloc[:, rate_col],
            errors="coerce",
        ),
    })

    result = result.dropna(
        subset=["Date", "Earnings", "CPI"]
    )

    result = result[
        (result["Earnings"] > 0)
        & (result["CPI"] > 0)
    ]

    result = result.sort_values("Date")
    result = result.drop_duplicates("Date", keep="last")
    result = result.set_index("Date")
    
    print("\nShiller earnings and CPI around selected years:")
    for year in [1964, 1974, 1980, 1990, 2000, 2010, 2020, 2026]:
        sample = result.loc[
            (result.index.year == year)
        ]
        if not sample.empty:
            print(f"\n{year}:")
            print(sample[["Earnings", "CPI"]].head(3).to_string())

    return result


def calculate_intrinsic_values(monthly):
    """
    Calculate two historical intrinsic-value estimates.

    Model 1:
        Ten-year normalized earnings x fixed P/E.

    Model 2:
        Ten-year normalized earnings x interest-rate-
        adjusted P/E.
    """

    df = monthly.copy()

    # Convert earnings into inflation-adjusted units.
    df["Real_Earnings"] = (
        df["Earnings"] / df["CPI"]
    )

    # Ten-year trailing average of real earnings.
    df["Normalized_Real_Earnings"] = (
        df["Real_Earnings"]
        .rolling(
            window=NORMALIZATION_MONTHS,
            min_periods=NORMALIZATION_MONTHS,
        )
        .mean()
    )

    # Estimate trailing twelve-month inflation.
    df["Inflation_12M_Pct"] = (
        df["CPI"].pct_change(12) * 100.0
    )

    # Approximate real Treasury yield using the Fisher equation.
    df["Real_10Y_Yield_Pct"] = (
        (
            (1.0 + df["GS10"] / 100.0)
            /
            (1.0 + df["Inflation_12M_Pct"] / 100.0)
        ) - 1.0
    ) * 100.0

    # Required real earnings yield.
    required_yield = (
        df["Real_10Y_Yield_Pct"] / 100.0
        + EQUITY_RISK_PREMIUM
    )

    # Convert required earnings yield into a P/E multiple.
    # Bound the multiple to prevent extreme estimates.
    df["Rate_Adjusted_PE"] = (
        1.0 / required_yield.where(required_yield > 0)
    ).clip(
        lower=MIN_RATE_ADJUSTED_PE,
        upper=MAX_RATE_ADJUSTED_PE,
    )

    # If the required yield is zero or negative,
    # use the maximum permitted P/E.
    df.loc[
        required_yield <= 0,
        "Rate_Adjusted_PE",
    ] = MAX_RATE_ADJUSTED_PE

    df["Base_PE"] = build_base_pe_series(df.index)

    # Convert normalized real earnings back to
    # the nominal index units applicable at each date.
    normalized_nominal_earnings = (
        df["Normalized_Real_Earnings"] * df["CPI"]
    )

    # Model 1: Fixed historical valuation multiple.
    df["Intrinsic_Value_Base"] = (
        normalized_nominal_earnings * df["Base_PE"]
    )

    # Model 2: Interest-rate-adjusted valuation multiple.
    df["Intrinsic_Value_Rate_Adjusted"] = (
        normalized_nominal_earnings
        * df["Rate_Adjusted_PE"]
    )

    return df


def build_intrinsic_values(daily_prices):
    """
    Download Shiller fundamentals, calculate historical
    intrinsic values, and merge them into daily S&P data.

    Monthly fundamentals are assigned to month-end and
    forward-filled. This avoids using a monthly observation
    before that month's observation period has ended.
    """

    print("Downloading historical Shiller fundamentals...")

    file_bytes = download_shiller_data()

    monthly = load_shiller_dataframe(file_bytes)

    monthly = calculate_intrinsic_values(monthly)

    # Assign observations to month-end.
    monthly.index = (
        monthly.index + pd.offsets.MonthEnd(0)
    )

    monthly["Fundamental_Date"] = monthly.index

    columns = [
        "Earnings",
        "CPI",
        "GS10",
        "Normalized_Real_Earnings",
        "Inflation_12M_Pct",
        "Real_10Y_Yield_Pct",
        "Base_PE",
        "Rate_Adjusted_PE",
        "Intrinsic_Value_Base",
        "Intrinsic_Value_Rate_Adjusted",
        "Fundamental_Date",
    ]

    monthly = monthly[columns]

    # Merge monthly observations into the daily price series.
    combined_index = (
        monthly.index.union(daily_prices.index)
        .sort_values()
    )

    daily_fundamentals = (
        monthly.reindex(combined_index)
        .ffill()
        .reindex(daily_prices.index)
    )

    result = daily_prices.copy()

    for column in columns:
        result[column] = daily_fundamentals[column]

    # Keep the existing column name for compatibility
    # with the rest of your charting program.
    result["Intrinsic_Value"] = (
        result["Intrinsic_Value_Base"]
    )

    print(
        f"Shiller data range: "
        f"{monthly.index.min().date()} to "
        f"{monthly.index.max().date()}"
    )

    print(
        f"Latest fundamental observation: "
        f"{result['Fundamental_Date'].iloc[-1]}"
    )

    return result
