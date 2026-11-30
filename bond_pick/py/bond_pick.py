
#!/usr/bin/env python3

"""
Bond Portfolio Selection
Step 2: Input validation, Schwab CSV consolidation,
duplicate auditing, and portfolio setup.
"""

import re
import sys
from pathlib import Path

import pandas as pd


# ============================================================
# DIRECTORIES
# ============================================================

ROOT_DIR = Path("/home/dev/stock/bond_pick")
INPUT_DIR = ROOT_DIR / "input"
OUTPUT_DIR = ROOT_DIR / "output"

DOWNLOAD_DIR = Path("/home/ts/Downloads")

COMBINED_FILE = OUTPUT_DIR / "bonds_combined.csv"
DUPLICATES_FILE = OUTPUT_DIR / "bonds_duplicates.csv"

SETTINGS_FILE = INPUT_DIR / "settings.csv"
STRATEGY_FILE = INPUT_DIR / "bond_strategy.csv"
EXISTING_FILE = INPUT_DIR / "existing_bonds.csv"

FILE_PATTERN = "68174871 Corporates Details*.CSV"


# ============================================================
# SCHWAB CSV COLUMNS
# ============================================================

EXPECTED_COLUMNS = [
    "Action",
    "S&P Rating",
    "Moody's Rating",
    "Description",
    "Coupon",
    "Maturity",
    "Callable",
    "Quote",
    "Qty",
    "Price",
    "Min",
    "Max",
    "YTM",
    "YTW1",
    "Accrued Interest",
    "Estimated Total",
]

NUMERIC_COLUMNS = [
    "Coupon",
    "Qty",
    "Price",
    "Min",
    "Max",
    "YTM",
    "YTW1",
    "Accrued Interest",
    "Estimated Total",
]

EXISTING_COLUMNS = [
    "Account",
    "Symbol",
    "Description",
    "Face",
    "Coupon_pct",
    "Settle_Date",
    "Maturity",
    "Years_to_Mat",
    "Purchase_Price",
    "Cost_Basis",
    "YTM_pct",
    "CAGR_pct",
    "Yld_and_Princ",
]


# ============================================================
# HELPERS
# ============================================================

def get_file_sort_key(path):

    match = re.search(r"\((\d+)\)", path.stem)

    if match:
        return int(match.group(1)) + 1

    return 0


def extract_cusip(description):

    matches = re.findall(
        r",\s*([0-9A-Z]{9})(?=\s*(?:,|$))",
        str(description).upper()
    )

    return matches[0] if matches else ""


def clean_number(value):

    if pd.isna(value):
        return float("nan")

    value = str(value).strip()

    if value.upper() in ("", "--", "-", "N/A"):
        return float("nan")

    value = (
        value.replace("$", "")
        .replace(",", "")
        .replace("%", "")
        .strip()
    )

    try:
        return float(value)
    except ValueError:
        return float("nan")


def read_settings():

    if not SETTINGS_FILE.exists():
        raise FileNotFoundError(SETTINGS_FILE)

    df = pd.read_csv(
        SETTINGS_FILE,
        dtype=str,
        keep_default_na=False
    )

    settings = dict(zip(df["setting"], df["value"]))

    required = [
        "taxable_avail_funds",
        "non_tax_account",
        "non_tax_account_name",
        "target_maturity_years",
    ]

    for key in required:
        if key not in settings:
            raise ValueError(f"Missing setting: {key}")

    settings["taxable_avail_funds"] = float(
        settings["taxable_avail_funds"]
    )

    settings["non_tax_account"] = float(
        settings["non_tax_account"]
    )

    return settings


def validate_strategy():

    if not STRATEGY_FILE.exists():
        raise FileNotFoundError(STRATEGY_FILE)

    df = pd.read_csv(
        STRATEGY_FILE,
        keep_default_na=False
    )

    required = [
        "bond_category",
        "taxable_pct",
        "rollover_ira_pct",
        "rating_filter",
        "non_callable",
    ]

    for col in required:
        if col not in df.columns:
            raise ValueError(
                f"Missing strategy column: {col}"
            )

    df["taxable_pct"] = pd.to_numeric(
        df["taxable_pct"],
        errors="raise"
    )

    df["rollover_ira_pct"] = pd.to_numeric(
        df["rollover_ira_pct"],
        errors="raise"
    )

    taxable_total = df["taxable_pct"].sum()
    ira_total = df["rollover_ira_pct"].sum()

    if abs(taxable_total - 100) > 0.01:
        raise ValueError(
            f"Taxable strategy totals {taxable_total}%, not 100%."
        )

    if abs(ira_total - 100) > 0.01:
        raise ValueError(
            f"Rollover IRA strategy totals {ira_total}%, not 100%."
        )

    return df


def read_existing_bonds():

    if not EXISTING_FILE.exists():
        raise FileNotFoundError(EXISTING_FILE)

    df = pd.read_csv(
        EXISTING_FILE,
        dtype=str,
        keep_default_na=False
    )

    missing = [
        col for col in EXISTING_COLUMNS
        if col not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Existing bonds file missing columns: {missing}"
        )

    return df


# ============================================================
# READ SCHWAB EXPORT
# ============================================================

def read_bond_file(file_path):

    print(f"Reading: {file_path.name}")

    # index_col=False is important because Schwab exports
    # include a trailing empty field on data rows.

    df = pd.read_csv(
        file_path,
        dtype=str,
        keep_default_na=False,
        encoding="utf-8-sig",
        index_col=False
    )

    df.columns = df.columns.str.strip()

    # Remove any empty unnamed columns.
    df = df.loc[
        :,
        ~df.columns.str.match(r"^Unnamed")
    ]

    missing = [
        col for col in EXPECTED_COLUMNS
        if col not in df.columns
    ]

    if missing:
        raise ValueError(
            f"{file_path.name}: Missing columns {missing}"
        )

    df = df[EXPECTED_COLUMNS].copy()

    # Preserve source information.
    df["Source_File"] = file_path.name
    df["Source_Row"] = range(2, len(df) + 2)

    # Extract CUSIP.
    df["CUSIP"] = df["Description"].apply(
        extract_cusip
    )

    # Numeric analysis fields.
    for col in NUMERIC_COLUMNS:

        df[col + "_Num"] = df[col].apply(
            clean_number
        )

    # Standardize maturity.
    df["Maturity_Date"] = pd.to_datetime(
        df["Maturity"],
        errors="coerce"
    )

    df["Maturity_Year"] = (
        df["Maturity_Date"].dt.year
    )

    return df


# ============================================================
# DUPLICATE AUDIT
# ============================================================

def audit_duplicates(df):

    duplicated = df[
        df.duplicated(
            subset=["CUSIP"],
            keep=False
        )
    ].copy()

    if duplicated.empty:
        return duplicated

    comparison_columns = [
        "Price_Num",
        "YTM_Num",
        "YTW1_Num",
    ]

    duplicated["Duplicate_Count"] = (
        duplicated.groupby("CUSIP")["CUSIP"]
        .transform("size")
    )

    differences = {}

    for cusip, group in duplicated.groupby("CUSIP"):

        changed = any(
            group[col].dropna().nunique() > 1
            for col in comparison_columns
        )

        differences[cusip] = changed

    duplicated["Quote_Differs"] = (
        duplicated["CUSIP"]
        .map(differences)
    )

    return duplicated


# ============================================================
# MAIN PROGRAM
# ============================================================

def main():

    print("=" * 65)
    print("BOND PORTFOLIO SELECTION")
    print("Step 2 - Portfolio Inputs and Bond Consolidation")
    print("=" * 65)

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # --------------------------------------------------------
    # LOAD INPUTS
    # --------------------------------------------------------

    print("\nLoading investment settings...")

    settings = read_settings()

    strategy = validate_strategy()

    existing = read_existing_bonds()

    taxable = settings["taxable_avail_funds"]
    ira = settings["non_tax_account"]

    print(f"Taxable funds: ${taxable:,.2f}")
    print(f"Traditional Rollover IRA: ${ira:,.2f}")
    print(f"Total new investment capital: ${taxable + ira:,.2f}")

    print(f"Existing bond positions: {len(existing)}")

    print("\nStrategy allocation validation:")
    print(
        f"Taxable: {strategy['taxable_pct'].sum():.2f}%"
    )
    print(
        f"Rollover IRA: {strategy['rollover_ira_pct'].sum():.2f}%"
    )

    # --------------------------------------------------------
    # FIND SCHWAB FILES
    # --------------------------------------------------------

    files = sorted(
        DOWNLOAD_DIR.glob(FILE_PATTERN),
        key=get_file_sort_key
    )

    if not files:
        raise FileNotFoundError(
            f"No Schwab CSV files found in {DOWNLOAD_DIR}"
        )

    print(f"\nSchwab files found: {len(files)}")

    frames = []

    for file_path in files:

        df = read_bond_file(file_path)

        print(f"  Bonds found: {len(df):,}")

        frames.append(df)

    # --------------------------------------------------------
    # COMBINE
    # --------------------------------------------------------

    combined = pd.concat(
        frames,
        ignore_index=True
    )

    original_count = len(combined)

    missing_cusips = combined["CUSIP"].eq("")

    missing_count = int(missing_cusips.sum())

    combined = combined.loc[
        ~missing_cusips
    ].copy()

    # --------------------------------------------------------
    # DUPLICATE AUDIT
    # --------------------------------------------------------

    duplicates = audit_duplicates(combined)

    duplicate_count = int(
        combined.duplicated(
            subset=["CUSIP"]
        ).sum()
    )

    # Keep first occurrence in file order.
    # All duplicates remain available in the audit file.

    unique = combined.drop_duplicates(
        subset=["CUSIP"],
        keep="first"
    ).copy()

    unique["_SortDate"] = pd.to_datetime(
        unique["Maturity"],
        errors="coerce"
    )

    unique = unique.sort_values(
        ["_SortDate", "CUSIP"],
        na_position="last"
    )

    unique = unique.drop(
        columns=["_SortDate"]
    )

    # --------------------------------------------------------
    # SAVE OUTPUT
    # --------------------------------------------------------

    unique.to_csv(
        COMBINED_FILE,
        index=False
    )

    duplicates.to_csv(
        DUPLICATES_FILE,
        index=False
    )

    # --------------------------------------------------------
    # SUMMARY
    # --------------------------------------------------------

    print("\n" + "=" * 65)
    print("CONSOLIDATION SUMMARY")
    print("=" * 65)

    print(f"Files processed:       {len(files):>8,}")
    print(f"Original bond rows:    {original_count:>8,}")
    print(f"Missing CUSIPs:        {missing_count:>8,}")
    print(f"Duplicate CUSIPs:      {duplicate_count:>8,}")
    print(f"Unique bonds retained: {len(unique):>8,}")

    differing = (
        int(
            duplicates.loc[
                duplicates["Quote_Differs"] == True,
                "CUSIP"
            ].nunique()
        )
        if not duplicates.empty
        else 0
    )

    print(f"Duplicates with differing quotes: {differing:>8,}")

    print("\nMaturity distribution:")

    print(
        unique["Maturity_Year"]
        .value_counts()
        .sort_index()
        .to_string()
    )

    print("\nTarget maturity coverage:")

    targets = [
        int(x.strip())
        for x in settings["target_maturity_years"].split(",")
    ]

    for year in targets:

        count = int(
            (unique["Maturity_Year"] == year).sum()
        )

        print(f"  {year}: {count:,} bonds")

    print("\nOutput files:")
    print(COMBINED_FILE)
    print(DUPLICATES_FILE)

    print("\nStep 2 completed successfully.")


if __name__ == "__main__":

    try:
        main()

    except Exception as exc:

        print(f"\nERROR: {exc}")
        sys.exit(1)
