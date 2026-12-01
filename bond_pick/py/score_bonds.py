
#!/usr/bin/env python3

import os
import sys
import pandas as pd
import numpy as np

ROOT_DIR = "/home/dev/stock/bond_pick"
INPUT_FILE = f"{ROOT_DIR}/output/bonds_combined.csv"
OUTPUT_DIR = f"{ROOT_DIR}/output"

TARGET_YEARS = [2032, 2033, 2034, 2035, 2037, 2038, 2039, 2040]

AAA_A_RATINGS = [
    "AAA",
    "AA+", "AA", "AA-",
    "A+", "A", "A-",
]

BBB_RATINGS = ["BBB+"]

RATING_SCORES = {
    "AAA": 100,
    "AA+": 97,
    "AA": 94,
    "AA-": 91,
    "A+": 87,
    "A": 84,
    "A-": 81,
    "BBB+": 76,
}

RATING_BUCKETS = {
    "AAA": "AAA",
    "AA+": "AA",
    "AA": "AA",
    "AA-": "AA",
    "A+": "A",
    "A": "A",
    "A-": "A",
    "BBB+": "BBB+",
}

# Core non-callable investment-grade bonds.
CORE_TAXABLE = {
    "yield": 25,
    "credit": 35,
    "call": 20,
    "maturity": 20,
}

CORE_IRA = {
    "yield": 45,
    "credit": 25,
    "call": 15,
    "maturity": 15,
}

# Callable AAA-A bonds.
CALLABLE_TAXABLE = {
    "yield": 50,
    "credit": 25,
    "call": 15,
    "maturity": 10,
}

CALLABLE_IRA = {
    "yield": 55,
    "credit": 25,
    "call": 10,
    "maturity": 10,
}

# BBB+ bonds.
BBB_TAXABLE = {
    "yield": 30,
    "credit": 40,
    "call": 15,
    "maturity": 15,
}

BBB_IRA = {
    "yield": 40,
    "credit": 35,
    "call": 15,
    "maturity": 10,
}


def normalize_rating(value):
    if pd.isna(value):
        return ""

    rating = str(value).strip().upper().replace(" ", "")

    if rating in ("NR", "N/A", "NA", "--", ""):
        return ""

    return rating


def numeric_column(df, column):
    if column not in df.columns:
        df[column] = np.nan

    df[column] = pd.to_numeric(
        df[column].astype(str).str.replace(",", "", regex=False),
        errors="coerce"
    )


def get_callable_status(value):
    value = str(value).strip().lower()

    if value in ("yes", "y", "true"):
        return True

    if value in ("no", "n", "false"):
        return False

    return None


def identify_call_type(row):
    if row["Callable_Status"] is False:
        return "Non-Callable"

    if row["Callable_Status"] is None:
        return "Unknown"

    description = str(row["Description"]).lower()

    if "make whole" in description:
        return "Make-Whole"

    return "Optional/Other"


def calculate_effective_yield(row):
    ytm = row["YTM_Num"]
    ytw = row["YTW1_Num"]
    call_type = row["Call_Type"]

    # Non-callable: use YTM.
    if call_type == "Non-Callable":
        if pd.notna(ytm):
            return ytm, "YTM"

        return np.nan, "Missing YTM"

    # Make-whole: prefer YTW, otherwise use YTM
    # as a separately identified screening yield.
    if call_type == "Make-Whole":
        if pd.notna(ytw):
            return ytw, "YTW"

        if pd.notna(ytm):
            return ytm, "YTM - Make-Whole (YTW unavailable)"

        return np.nan, "Missing YTW and YTM"

    # Ordinary callable: require YTW.
    if call_type == "Optional/Other":
        if pd.notna(ytw):
            return ytw, "YTW"

        return np.nan, "Missing YTW"

    return np.nan, "Unknown call status"


def calculate_weighted_score(row, weights):
    return (
        row["Yield_Score"] * weights["yield"] / 100
        + row["Credit_Score"] * weights["credit"] / 100
        + row["Call_Score"] * weights["call"] / 100
        + row["Maturity_Fit_Score"] * weights["maturity"] / 100
    )



def score_group(df, taxable_weights, ira_weights):

    df = df.copy()

    # Relative yield comparison settings.
    MIN_PEERS = 5
    PRIMARY_WINDOW = 2
    FALLBACK_WINDOW = 3
    SCORE_POINTS_PER_PERCENT = 20

    # Initialize diagnostic columns.
    df["Yield_Score"] = 50.0
    df["Peer_Median_Yield"] = np.nan
    df["Yield_Advantage"] = np.nan
    df["Yield_Peer_Count"] = 0
    df["Yield_Comparison_Window"] = ""
    df["Yield_Comparison_Status"] = ""

    # Calculate relative yield score for each bond.
    for index, row in df.iterrows():

        rating_bucket = row["Rating_Bucket"]
        call_type = row["Call_Type"]
        maturity = row["Maturity_Year"]
        bond_yield = row["Effective_Yield"]
        yield_source = row["Yield_Source"]

        # Compare bonds with the same rating bucket
        # and callable classification.
        peers = df[
            (df["Rating_Bucket"] == rating_bucket)
            & (df["Call_Type"] == call_type)
            & (df["Yield_Source"] == yield_source)
            & df["Effective_Yield"].notna()
        ].copy()

        # First comparison: within two maturity years.
        nearby = peers[
            (peers["Maturity_Year"] >= maturity - PRIMARY_WINDOW)
            & (peers["Maturity_Year"] <= maturity + PRIMARY_WINDOW)
        ]

        comparison_window = "Plus/minus 2 years"

        # Expand to three years if sample is too small.
        if len(nearby) < MIN_PEERS:

            nearby = peers[
                (peers["Maturity_Year"] >= maturity - FALLBACK_WINDOW)
                & (peers["Maturity_Year"] <= maturity + FALLBACK_WINDOW)
            ]

            comparison_window = "Plus/minus 3 years"

        # If still too few, use all maturities in the
        # same rating and callable classification.
        if len(nearby) < MIN_PEERS:

            nearby = peers.copy()

            comparison_window = "All maturities"

        peer_count = len(nearby)
        peer_median = nearby["Effective_Yield"].median()

        # Record comparison diagnostics.
        df.at[index, "Peer_Median_Yield"] = peer_median
        df.at[index, "Yield_Peer_Count"] = peer_count
        df.at[index, "Yield_Comparison_Window"] = comparison_window

        # One bond is not a meaningful peer comparison.
        if peer_count == 1:

            yield_score = 50.0
            yield_advantage = 0.0
            comparison_status = "Insufficient peers"

        else:

            # Yield advantage in percentage points.
            yield_advantage = bond_yield - peer_median

            # Convert relative yield advantage to 0-100.
            yield_score = (
                50
                + yield_advantage * SCORE_POINTS_PER_PERCENT
            )

            yield_score = float(
                np.clip(yield_score, 0, 100)
            )

            if peer_count < MIN_PEERS:
                comparison_status = "Limited peers"
            else:
                comparison_status = "Sufficient peers"

        df.at[index, "Yield_Advantage"] = yield_advantage
        df.at[index, "Yield_Score"] = yield_score
        df.at[index, "Yield_Comparison_Status"] = comparison_status

    # Give bonds with reported YTW priority over YTM fallback.
    df["Yield_Source_Priority"] = np.where(
        df["Yield_Source"] == "YTW",
        1,
        2
    )

    # Calculate taxable scores.
    df["Taxable_Score"] = df.apply(
        lambda row: calculate_weighted_score(
            row, taxable_weights
        ),
        axis=1
    )

    # Calculate IRA scores.
    df["IRA_Score"] = df.apply(
        lambda row: calculate_weighted_score(
            row, ira_weights
        ),
        axis=1
    )

    # Calculate taxable ranks using yield-source priority first.
    taxable_order = df.sort_values(
        ["Maturity_Year", "Yield_Source_Priority", "Taxable_Score"],
        ascending=[True, True, False]
    )

    df["Taxable_Rank"] = (
        taxable_order.groupby("Maturity_Year").cumcount() + 1
    )

    # Calculate IRA ranks using yield-source priority first.
    ira_order = df.sort_values(
        ["Maturity_Year", "Yield_Source_Priority", "IRA_Score"],
        ascending=[True, True, False]
    )

    df["IRA_Rank"] = (
        ira_order.groupby("Maturity_Year").cumcount() + 1
    )

    return df


def prepare_bonds():
    if not os.path.exists(INPUT_FILE):
        raise FileNotFoundError(
            f"Missing input file: {INPUT_FILE}\n"
            "Run bond_pick.py first."
        )

    df = pd.read_csv(
        INPUT_FILE,
        dtype=str,
        keep_default_na=False
    )

    required = [
        "CUSIP",
        "Description",
        "S&P Rating",
        "Callable",
        "Maturity_Year",
        "Price_Num",
        "YTM_Num",
        "YTW1_Num",
    ]

    missing = [
        column for column in required
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            "Missing required columns: " + ", ".join(missing)
        )

    for column in [
        "Price_Num",
        "YTM_Num",
        "YTW1_Num",
        "Maturity_Year",
    ]:
        numeric_column(df, column)

    df["Rating"] = df["S&P Rating"].apply(normalize_rating)

    df["Rating_Bucket"] = df["Rating"].map(
        RATING_BUCKETS
    )

    df["Credit_Score"] = df["Rating"].map(
        RATING_SCORES
    )

    df["Callable_Status"] = df["Callable"].apply(
        get_callable_status
    )

    df["Call_Type"] = df.apply(
        identify_call_type,
        axis=1
    )

    df["Effective_Yield"], df["Yield_Source"] = zip(
        *df.apply(calculate_effective_yield, axis=1)
    )

    df["Call_Score"] = df["Call_Type"].map({
        "Non-Callable": 100,
        "Make-Whole": 80,
        "Optional/Other": 40,
        "Unknown": 50,
    }).fillna(50)

    df["Maturity_Year"] = df[
        "Maturity_Year"
    ].astype("Int64")

    df["Maturity_Fit_Score"] = np.where(
        df["Maturity_Year"].isin(TARGET_YEARS),
        100,
        0
    )

    return df


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    print("=" * 65)
    print("Corporate Bond Scoring")
    print("=" * 65)

    df = prepare_bonds()

    # Only requested maturity years.
    filtered = df[
        df["Maturity_Year"].isin(TARGET_YEARS)
    ].copy()

    # Eligibility checks.
    filtered["Rating_Eligible"] = (
        filtered["Rating"].isin(RATING_SCORES.keys())
    )

    filtered["Price_Valid"] = (
        filtered["Price_Num"].notna()
        & (filtered["Price_Num"] > 0)
    )

    filtered["Yield_Valid"] = (
        filtered["Effective_Yield"].notna()
    )

    filtered["Call_Status_Valid"] = (
        filtered["Callable_Status"].notna()
    )

    filtered["Rankable"] = (
        filtered["Rating_Eligible"]
        & filtered["Price_Valid"]
        & filtered["Yield_Valid"]
        & filtered["Call_Status_Valid"]
    )

    # Explain why a bond is not ranked.
    filtered["Rank_Reason"] = ""

    filtered.loc[
        ~filtered["Rating_Eligible"],
        "Rank_Reason"
    ] += "Missing or below-minimum rating; "

    filtered.loc[
        ~filtered["Price_Valid"],
        "Rank_Reason"
    ] += "Invalid price; "

    filtered.loc[
        ~filtered["Yield_Valid"],
        "Rank_Reason"
    ] += "Missing required yield; "

    filtered.loc[
        ~filtered["Call_Status_Valid"],
        "Rank_Reason"
    ] += "Unknown callable status; "

    rankable = filtered[
        filtered["Rankable"]
    ].copy()

    # --------------------------------------------------
    # 1. AAA-A NON-CALLABLE
    # --------------------------------------------------

    aaa_a_noncallable = rankable[
        rankable["Rating"].isin(AAA_A_RATINGS)
        & (rankable["Call_Type"] == "Non-Callable")
    ].copy()

    aaa_a_noncallable["Selection_Sleeve"] = (
        "AAA-A Non-Callable"
    )

    aaa_a_noncallable = score_group(
        aaa_a_noncallable,
        CORE_TAXABLE,
        CORE_IRA
    )

    # --------------------------------------------------
    # 2. AAA-A MAKE-WHOLE
    # --------------------------------------------------

    aaa_a_makewhole = rankable[
        rankable["Rating"].isin(AAA_A_RATINGS)
        & (rankable["Call_Type"] == "Make-Whole")
    ].copy()

    aaa_a_makewhole["Selection_Sleeve"] = (
        "AAA-A Make-Whole"
    )

    aaa_a_makewhole = score_group(
        aaa_a_makewhole,
        CALLABLE_TAXABLE,
        CALLABLE_IRA
    )

    # --------------------------------------------------
    # 3. AAA-A ORDINARY CALLABLE
    # --------------------------------------------------

    aaa_a_optional = rankable[
        rankable["Rating"].isin(AAA_A_RATINGS)
        & (rankable["Call_Type"] == "Optional/Other")
    ].copy()

    aaa_a_optional["Selection_Sleeve"] = (
        "AAA-A Optional Callable"
    )

    aaa_a_optional = score_group(
        aaa_a_optional,
        CALLABLE_TAXABLE,
        CALLABLE_IRA
    )

    # --------------------------------------------------
    # 4. BBB+ NON-CALLABLE
    # --------------------------------------------------

    bbb_noncallable = rankable[
        rankable["Rating"].isin(BBB_RATINGS)
        & (rankable["Call_Type"] == "Non-Callable")
    ].copy()

    bbb_noncallable["Selection_Sleeve"] = (
        "BBB+ Non-Callable"
    )

    bbb_noncallable = score_group(
        bbb_noncallable,
        BBB_TAXABLE,
        BBB_IRA
    )

    # --------------------------------------------------
    # 5. BBB+ MAKE-WHOLE
    # --------------------------------------------------

    bbb_makewhole = rankable[
        rankable["Rating"].isin(BBB_RATINGS)
        & (rankable["Call_Type"] == "Make-Whole")
    ].copy()

    bbb_makewhole["Selection_Sleeve"] = (
        "BBB+ Make-Whole"
    )

    bbb_makewhole = score_group(
        bbb_makewhole,
        BBB_TAXABLE,
        BBB_IRA
    )

    # --------------------------------------------------
    # 6. BBB+ ORDINARY CALLABLE
    # --------------------------------------------------

    bbb_optional = rankable[
        rankable["Rating"].isin(BBB_RATINGS)
        & (rankable["Call_Type"] == "Optional/Other")
    ].copy()

    bbb_optional["Selection_Sleeve"] = (
        "BBB+ Optional Callable"
    )

    bbb_optional = score_group(
        bbb_optional,
        BBB_TAXABLE,
        BBB_IRA
    )

    # --------------------------------------------------
    # COMBINE THE SIX RANKING GROUPS
    # --------------------------------------------------

    groups = {
        "aaa_a_noncallable": (
            aaa_a_noncallable,
            "bond_rankings_aaa_a_noncallable.csv"
        ),
        "aaa_a_makewhole": (
            aaa_a_makewhole,
            "bond_rankings_aaa_a_makewhole.csv"
        ),
        "aaa_a_optional": (
            aaa_a_optional,
            "bond_rankings_aaa_a_optional_callable.csv"
        ),
        "bbb_noncallable": (
            bbb_noncallable,
            "bond_rankings_bbbplus_noncallable.csv"
        ),
        "bbb_makewhole": (
            bbb_makewhole,
            "bond_rankings_bbbplus_makewhole.csv"
        ),
        "bbb_optional": (
            bbb_optional,
            "bond_rankings_bbbplus_optional_callable.csv"
        ),
    }

    all_groups = []

    for name, (group, filename) in groups.items():
        group.to_csv(
            f"{OUTPUT_DIR}/{filename}",
            index=False
        )

        all_groups.append(group)

    combined = pd.concat(
        all_groups,
        ignore_index=True
    )

    # Combined taxable and IRA rankings.
    taxable = combined.sort_values(
        [
            "Selection_Sleeve",
            "Maturity_Year",
            "Yield_Source_Priority",
            "Taxable_Score",
        ],
        ascending=[True, True, True, False]
    )

    ira = combined.sort_values(
        [
            "Selection_Sleeve",
            "Maturity_Year",
            "Yield_Source_Priority",
            "IRA_Score",
        ],
        ascending=[True, True, True, False]
    )

    taxable.to_csv(
        f"{OUTPUT_DIR}/bond_rankings_taxable.csv",
        index=False
    )

    ira.to_csv(
        f"{OUTPUT_DIR}/bond_rankings_ira.csv",
        index=False
    )

    # Full screening file.
    filtered.to_csv(
        f"{OUTPUT_DIR}/bonds_filtered.csv",
        index=False
    )

    # Excluded bonds for further review.
    excluded = filtered[
        ~filtered["Rankable"]
    ].copy()

    excluded.to_csv(
        f"{OUTPUT_DIR}/bonds_excluded_review.csv",
        index=False
    )

    # --------------------------------------------------
    # SUMMARY
    # --------------------------------------------------

    print()
    print("Six investment sleeves:")
    print("-" * 55)

    total_ranked = 0

    for name, (group, filename) in groups.items():
        count = len(group)
        total_ranked += count

        label = (
            group["Selection_Sleeve"].iloc[0]
            if count else name
        )

        print(f"{label}: {count:,}")

    print("-" * 55)
    print(f"Total ranked: {total_ranked:,}")
    print(f"Rankable: {len(rankable):,}")
    print(f"Excluded for review: {len(excluded):,}")

    print()
    print("Make-whole yield sources:")

    makewhole = pd.concat(
        [aaa_a_makewhole, bbb_makewhole],
        ignore_index=True
    )

    if not makewhole.empty:
        print(
            makewhole["Yield_Source"]
            .value_counts()
            .to_string()
        )

    print()
    print("Excluded bonds by reason:")

    if not excluded.empty:
        print(
            excluded["Rank_Reason"]
            .value_counts()
            .to_string()
        )

    print()
    print("Output files:")

    for name, (group, filename) in groups.items():
        print(f"  {OUTPUT_DIR}/{filename}")

    print(f"  {OUTPUT_DIR}/bond_rankings_taxable.csv")
    print(f"  {OUTPUT_DIR}/bond_rankings_ira.csv")
    print(f"  {OUTPUT_DIR}/bonds_filtered.csv")
    print(f"  {OUTPUT_DIR}/bonds_excluded_review.csv")

    print()
    print("Scoring complete.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\nERROR: {exc}")
        sys.exit(1)
