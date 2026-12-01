
import pandas as pd
import re
from pathlib import Path

# ------------------------------------------------------------
# Paths
# ------------------------------------------------------------

BASE_DIR = Path("/home/dev/stock/bond_pick")

INPUT_FILE = BASE_DIR / "output" / "bonds_combined.csv"
OUTPUT_FILE = BASE_DIR / "output" / "issuer_concentration.csv"

PARENT_OUTPUT_FILE = BASE_DIR / "output" / "parent_concentration.csv"

# ------------------------------------------------------------
# S&P rating order for determining highest/lowest rating
# Lower number = better credit rating
# ------------------------------------------------------------

RATING_ORDER = {
    "AAA": 1,
    "AA+": 2,
    "AA": 3,
    "AA-": 4,
    "A+": 5,
    "A": 6,
    "A-": 7,
    "BBB+": 8,
    "BBB": 9,
    "BBB-": 10,
    "BB+": 11,
    "BB": 12,
    "BB-": 13,
    "B+": 14,
    "B": 15,
    "B-": 16,
    "CCC+": 17,
    "CCC": 18,
    "CCC-": 19,
    "CC": 20,
    "C": 21,
    "D": 22
}

# ------------------------------------------------------------
# Issuer extraction
# ------------------------------------------------------------

def extract_issuer(description):
    description = str(description).strip()

    # Standard corporate bonds
    match = re.search(r"\s+\d+(?:\.\d+)?%", description)
    if match:
        return description[:match.start()].strip().rstrip(",")

    # STEP bonds
    match = re.search(r"\s+STEP\b", description, re.IGNORECASE)
    if match:
        return description[:match.start()].strip().rstrip(",")

    # Rates-linked notes
    match = re.search(
        r"\s+Rates Linked Note\b",
        description,
        re.IGNORECASE
    )
    if match:
        return description[:match.start()].strip().rstrip(",")

    return "REVIEW"



def normalize_issuer(issuer):
    normalized = str(issuer).strip().upper()

    # Goldman Sachs naming variations
    if "GOLDMAN SACHS" in normalized:
        return "Goldman Sachs Group"

    return str(issuer).strip()


def assign_parent_company(issuer):
    normalized = str(issuer).strip().upper()

    parent_map = {
        "THE GOLDMAN SACHS GR": "Goldman Sachs Group",
        "GOLDMAN SACHS GROUP": "Goldman Sachs Group",

        "JPMORGAN CHASE & CO.": "JPMorgan Chase",
        "JPMORGAN CHASE FINL": "JPMorgan Chase",

        "DEUTSCHE BANK AKTIEN": "Deutsche Bank",
        "DEUTSCHE BANK AG - N": "Deutsche Bank",

        "WELLS FARGO & CO": "Wells Fargo",
        "WELLS FARGO BANK, NT": "Wells Fargo",

        "CITIGROUP INC.": "Citigroup",
        "CITIGROUP GLOBAL MAR": "Citigroup"
    }

    return parent_map.get(normalized, normalize_issuer(issuer))


# ------------------------------------------------------------
# Bond classification
# ------------------------------------------------------------

def classify_bond(description):
    description = str(description).upper()

    if "RATES LINKED NOTE" in description:
        return "Rates-Linked Note"

    if re.search(r"\bSTEP\b", description):
        return "STEP"

    return "Ordinary"


# ------------------------------------------------------------
# Rating helpers
# ------------------------------------------------------------

def normalize_rating(rating):
    rating = str(rating).strip().upper()

    if rating in ("", "NAN", "NONE", "NR", "N/R"):
        return ""

    return rating


def rating_extreme(ratings, highest=True):
    valid = [
        normalize_rating(r)
        for r in ratings
        if normalize_rating(r) in RATING_ORDER
    ]

    if not valid:
        return ""

    if highest:
        return min(valid, key=lambda x: RATING_ORDER[x])

    return max(valid, key=lambda x: RATING_ORDER[x])


# ------------------------------------------------------------
# Main program
# ------------------------------------------------------------

def main():

    print("=" * 65)
    print("ISSUER CONCENTRATION REPORT")
    print("=" * 65)

    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Input file not found: {INPUT_FILE}")

    df = pd.read_csv(
        INPUT_FILE,
        dtype=str,
        keep_default_na=False
    )

    print(f"\nInput bonds: {len(df):,}")

    # Extract and classify issuers
    df["Issuer"] = df["Description"].apply(extract_issuer)

    df["Normalized_Issuer"] = (
        df["Issuer"].apply(normalize_issuer)
    )

    df["Parent_Company"] = (
        df["Issuer"].apply(assign_parent_company)
    )

    df["Bond_Type"] = df["Description"].apply(classify_bond)

    # Numeric conversion
    numeric_columns = {
        "YTM_Num": "YTM",
        "YTW1_Num": "YTW",
        "Price_Num": "Price",
        "Maturity_Year": "Maturity_Year"
    }

    for source, destination in numeric_columns.items():
        if source in df.columns:
            df[destination] = pd.to_numeric(
                df[source],
                errors="coerce"
            )
        elif destination in df.columns:
            df[destination] = pd.to_numeric(
                df[destination],
                errors="coerce"
            )
        else:
            df[destination] = pd.NA

    # Normalize S&P ratings
    df["S&P Rating"] = df["S&P Rating"].apply(normalize_rating)

    # --------------------------------------------------------
    # Build issuer summary
    # --------------------------------------------------------

    records = []

    for issuer, group in df.groupby("Issuer", sort=False):

        ratings = group["S&P Rating"]

        record = {
            "Issuer": issuer,

            "Normalized_Issuer": group["Normalized_Issuer"].iloc[0],

            "Parent_Company": group["Parent_Company"].iloc[0],

            "Total_Bonds": len(group),

            "Ordinary_Bond_Count": (
                group["Bond_Type"] == "Ordinary"
            ).sum(),

            "STEP_Bond_Count": (
                group["Bond_Type"] == "STEP"
            ).sum(),

            "Rates_Linked_Note_Count": (
                group["Bond_Type"] == "Rates-Linked Note"
            ).sum(),

            "Highest_SP_Rating": rating_extreme(
                ratings,
                highest=True
            ),

            "Lowest_SP_Rating": rating_extreme(
                ratings,
                highest=False
            ),

            "Average_YTM": group["YTM"].mean(),

            "Average_YTW": group["YTW"].mean(),

            "Average_Price": group["Price"].mean(),

            "Min_Maturity_Year": group["Maturity_Year"].min(),

            "Max_Maturity_Year": group["Maturity_Year"].max()
        }

        # Maturity-year distribution
        maturity_counts = group["Maturity_Year"].value_counts()

        for year in sorted(
            df["Maturity_Year"].dropna().unique()
        ):
            year = int(year)
            record[f"Maturity_{year}"] = int(
                maturity_counts.get(year, 0)
            )

        records.append(record)

    report = pd.DataFrame(records)

    # Sort by largest issuer exposure first
    report = report.sort_values(
        ["Total_Bonds", "Issuer"],
        ascending=[False, True]
    )

    # --------------------------------------------------------
    # Build parent-company summary
    # --------------------------------------------------------

    parent_records = []

    for parent, group in df.groupby("Parent_Company", sort=False):

        ratings = group["S&P Rating"]

        record = {
            "Parent_Company": parent,

            "Unique_Issuers": group["Issuer"].nunique(),

            "Total_Bonds": len(group),

            "Ordinary_Bond_Count": (
                group["Bond_Type"] == "Ordinary"
            ).sum(),

            "STEP_Bond_Count": (
                group["Bond_Type"] == "STEP"
            ).sum(),

            "Rates_Linked_Note_Count": (
                group["Bond_Type"] == "Rates-Linked Note"
            ).sum(),

            "Highest_SP_Rating": rating_extreme(
                ratings,
                highest=True
            ),

            "Lowest_SP_Rating": rating_extreme(
                ratings,
                highest=False
            ),

            "Average_YTM": group["YTM"].mean(),

            "Average_YTW": group["YTW"].mean(),

            "Average_Price": group["Price"].mean(),

            "Min_Maturity_Year": group["Maturity_Year"].min(),

            "Max_Maturity_Year": group["Maturity_Year"].max()
        }

        # Maturity-year distribution
        maturity_counts = group["Maturity_Year"].value_counts()

        for year in sorted(
            df["Maturity_Year"].dropna().unique()
        ):
            year = int(year)
            record[f"Maturity_{year}"] = int(
                maturity_counts.get(year, 0)
            )

        parent_records.append(record)

    parent_report = pd.DataFrame(parent_records)

    parent_report = parent_report.sort_values(
        ["Total_Bonds", "Parent_Company"],
        ascending=[False, True]
    )
    # --------------------------------------------------------
    # Save reports
    # --------------------------------------------------------

    report.to_csv(
        OUTPUT_FILE,
        index=False,
        float_format="%.3f"
    )

    parent_report.to_csv(
        PARENT_OUTPUT_FILE,
        index=False,
        float_format="%.3f"
    )

    # --------------------------------------------------------
    # Console summary
    # --------------------------------------------------------

    print("\nBond classification:")
    print(df["Bond_Type"].value_counts().to_string())

    print(f"\nUnique issuers: {df['Issuer'].nunique():,}")

    print("\nTop 20 issuers:")
    print(
        report[
            ["Issuer", "Total_Bonds", "Ordinary_Bond_Count",
             "STEP_Bond_Count", "Rates_Linked_Note_Count"]
        ].head(20).to_string(index=False)
    )

    print(f"\nReport saved to:\n{OUTPUT_FILE}")

    print("\nIssuer report completed.")


if __name__ == "__main__":
    main()
