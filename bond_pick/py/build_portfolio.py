
#!/usr/bin/env python3

import re
import math
from pathlib import Path

import pandas as pd


# ============================================================
# PATHS
# ============================================================

BASE_DIR = Path("/home/dev/stock/bond_pick")

INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output"

SETTINGS_FILE = INPUT_DIR / "settings.csv"
STRATEGY_FILE = INPUT_DIR / "bond_strategy.csv"
EXISTING_FILE = INPUT_DIR / "existing_bonds.csv"

TAXABLE_FILE = OUTPUT_DIR / "bond_rankings_taxable.csv"
IRA_FILE = OUTPUT_DIR / "bond_rankings_ira.csv"


# ============================================================
# EXISTING TREASURY MARKET VALUES
#
# Values supplied from the Schwab account snapshot.
# Treasury Bills and the early January 2027 Treasury Notes
# have been removed from existing_bonds.csv.
# ============================================================

TREASURY_MARKET_VALUES = {
    "91282CJG7": 36140.62,
    "91282CMC2": 98722.65,
    "91282CJA0": 49886.72,
    "91282CLQ2": 49673.83,
    "91282CQQ7": 135183.75,
}


# ============================================================
# PARENT COMPANY NORMALIZATION
# ============================================================

PARENT_GROUPS = {
    "Goldman Sachs Group": [
        "THE GOLDMAN SACHS GR",
        "GOLDMAN SACHS GROUP",
    ],
    "JPMorgan Chase": [
        "JPMORGAN CHASE & CO.",
        "JPMORGAN CHASE FINL",
    ],
    "Deutsche Bank": [
        "DEUTSCHE BANK AKTIEN",
        "DEUTSCHE BANK AG",
    ],
    "Wells Fargo": [
        "WELLS FARGO & CO",
        "WELLS FARGO BANK",
    ],
    "Citigroup": [
        "CITIGROUP INC.",
        "CITIGROUP GLOBAL",
    ],
    "Berkshire Hathaway": [
        "BNSF CORP",
    ],
    "Duke Energy": [
        "DUKE ENERGY INDIANA",
    ],
    "British American Tobacco": [
        "R.J. REYNOLDS TOBACC",
        "R.J. REYNOLDS TOBACCO",
    ],
    "Apollo Global Management": [
        "ATHENE HOLDING",
    ],
    "The Coca-Cola Company": [
        "COCA-COLA REFRESHMEN",
        "COCA-COLA REFRESHMENTS",
    ],
    "The Walt Disney Company": [
        "21ST CENTURY FOX AME",
        "21ST CENTURY FOX AMERICA",
    ],
}


# ============================================================
# GENERAL FUNCTIONS
# ============================================================

def read_settings():
    df = pd.read_csv(SETTINGS_FILE, dtype=str)

    return {
        str(row["setting"]).strip(): str(row["value"]).strip()
        for _, row in df.iterrows()
    }


def number(value, default=0.0):
    try:
        result = float(value)
        if math.isfinite(result):
            return result
    except (TypeError, ValueError):
        pass

    return default


def parse_years(value):
    return {
        int(x.strip())
        for x in value.split(",")
        if x.strip()
    }


def extract_issuer(description):
    description = str(description).strip()

    match = re.search(
        r"\s+\d+(?:\.\d+)?%",
        description
    )

    if match:
        return description[:match.start()].strip().rstrip(",")

    return "REVIEW"


def normalize_parent(issuer):
    issuer_upper = str(issuer).upper()

    for parent, names in PARENT_GROUPS.items():
        for name in names:
            if name in issuer_upper:
                return parent

    return issuer


def account_type(account):
    if "ROLLOVER_IRA" in str(account).upper():
        return "ira"

    return "taxable"


# ============================================================
# EXISTING TREASURY HOLDINGS
# ============================================================

def load_existing_treasuries():
    df = pd.read_csv(
        EXISTING_FILE,
        dtype={"Symbol": str}
    )

    df["Symbol"] = df["Symbol"].astype(str).str.strip()

    if "Market_Value" in df.columns:
        df["Market_Value"] = pd.to_numeric(
            df["Market_Value"],
            errors="coerce"
        )
    else:
        df["Market_Value"] = df["Symbol"].map(
            TREASURY_MARKET_VALUES
        )

    missing = df[df["Market_Value"].isna()]

    if not missing.empty:
        symbols = missing["Symbol"].tolist()

        raise ValueError(
            "Missing market values for existing Treasury CUSIPs: "
            + ", ".join(symbols)
        )

    df["Account_Type"] = df["Account"].apply(account_type)

    totals = (
        df.groupby("Account_Type")["Market_Value"]
        .sum()
        .to_dict()
    )

    return df, totals


# ============================================================
# CORPORATE CANDIDATE PREPARATION
# ============================================================

def load_candidates(filename, target_years, min_rating):
    df = pd.read_csv(filename)

    df["CUSIP"] = df["CUSIP"].astype(str).str.strip()
    df["Description"] = df["Description"].fillna("").astype(str)

    numeric_columns = [
        "Maturity_Year",
        "Price_Num",
        "Qty_Num",
        "Min_Num",
        "Max_Num",
        "Accrued Interest_Num",
        "Effective_Yield",
        "Yield_Source_Priority",
        "Taxable_Score",
        "IRA_Score",
        "Taxable_Rank",
        "IRA_Rank",
    ]

    for col in numeric_columns:
        if col in df.columns:
            df[col] = pd.to_numeric(
                df[col],
                errors="coerce"
            )

    df["Maturity_Year"] = df["Maturity_Year"].fillna(0).astype(int)

    # Keep only requested maturity years.
    df = df[df["Maturity_Year"].isin(target_years)].copy()

    # Minimum credit quality.
    rating_order = {
        "AAA": 1,
        "AA": 2,
        "A": 3,
        "BBB+": 4,
    }

    minimum_order = rating_order.get(min_rating, 4)

    df = df[
        df["Rating_Bucket"].map(rating_order).fillna(99)
        <= minimum_order
    ].copy()

    # Exclude structured and step-up securities.
    descriptions = df["Description"].str.upper()

    rates_linked = descriptions.str.contains(
        "RATES LINKED NOTE",
        regex=False
    )

    step_bonds = descriptions.str.contains(
        r"\bSTEP\b",
        regex=True
    )

    excluded = df[rates_linked | step_bonds].copy()

    if not excluded.empty:
        excluded["Rejected_Reason"] = "STEP or Rates-Linked Note"

    df = df[~(rates_linked | step_bonds)].copy()

    # Require valid price, yield, rating, and callable classification.
    df = df[
        (df["Price_Num"] > 0)
        & (df["Effective_Yield"] > 0)
        & (df["Rating_Bucket"].isin(
            ["AAA", "AA", "A", "BBB+"]
        ))
        & (df["Call_Type"].isin(
            ["Non-Callable", "Make-Whole", "Optional/Other"]
        ))
    ].copy()

    df["Issuer"] = df["Description"].apply(extract_issuer)

    df["Parent_Company"] = df["Issuer"].apply(
        normalize_parent
    )

    df = df[df["Issuer"] != "REVIEW"].copy()

    # Remove duplicate CUSIPs.
    df = df.sort_values(
        ["Yield_Source_Priority", "Taxable_Score"],
        ascending=[True, False]
    )

    df = df.drop_duplicates(
        subset=["CUSIP"],
        keep="first"
    )

    return df, excluded


# ============================================================
# STRATEGY CATEGORY MATCHING
# ============================================================

def category_candidates(df, strategy_row):
    rating_filter = str(
        strategy_row["rating_filter"]
    ).strip().upper()

    non_callable = str(
        strategy_row["non_callable"]
    ).strip().lower()

    result = df.copy()

    if rating_filter in ["AAA", "AA", "A", "BBB+"]:
        result = result[
            result["Rating_Bucket"] == rating_filter
        ]

    elif rating_filter == "AAA-A":
        # This is the callable AAA through A sleeve.
        # Non-callable AAA, AA, and A bonds are handled
        # by their individual strategy categories.
        result = result[
            result["Rating_Bucket"].isin(["AAA", "AA", "A"])
            & (result["Call_Type"] != "Non-Callable")
        ]

    if non_callable == "yes":
        result = result[
            result["Call_Type"] == "Non-Callable"
        ]

    elif rating_filter in ["AAA", "AA"] and non_callable == "no":
        result = result[
            result["Call_Type"].isin([
                "Non-Callable",
                "Make-Whole"
            ])
        ]

    return result.copy()


# ============================================================
# BOND PURCHASE COST
# ============================================================

def cost_per_1000(row):
    price = number(row["Price_Num"])

    qty = number(row.get("Qty_Num", 0))

    accrued = number(
        row.get("Accrued Interest_Num", 0)
    )

    accrued_per_unit = accrued / qty if qty > 0 else 0

    return (1000 * price / 100) + accrued_per_unit


# ============================================================
# PORTFOLIO SELECTION
# ============================================================

def build_account_portfolio(
    account_name,
    account_type_name,
    available_funds,
    existing_treasury,
    candidates,
    strategy,
    issuer_limit_pct,
    prefer_non_callable,
    maturity_face_by_year,
    maturity_targets,
    global_face_tracker,
    global_face_target,
):
    allocation_base = available_funds + existing_treasury

    issuer_limit = (
        available_funds * issuer_limit_pct / 100
    )

    portfolio = []
    summary = []
    rejected = []

    issuer_exposure = {}
    parent_exposure = {}

    total_new_corporate = 0.0

    pct_column = (
        "taxable_pct"
        if account_type_name == "taxable"
        else "rollover_ira_pct"
    )

    score_column = (
        "Taxable_Score"
        if account_type_name == "taxable"
        else "IRA_Score"
    )

    rank_column = (
        "Taxable_Rank"
        if account_type_name == "taxable"
        else "IRA_Rank"
    )

    # Existing Treasury target.
    for _, strategy_row in strategy.iterrows():

        category = str(
            strategy_row["bond_category"]
        ).strip()

        allocation_pct = number(
            strategy_row[pct_column]
        )

        target_amount = (
            allocation_base * allocation_pct / 100
        )

        if category == "UST":
            additional_ust = max(
                0,
                target_amount - existing_treasury
            )

            summary.append({
                "Account": account_name,
                "Category": category,
                "Target_Pct": allocation_pct,
                "Target_Amount": target_amount,
                "Existing_Treasury": existing_treasury,
                "New_Purchases": 0,
                "Unfilled_Amount": additional_ust,
                "Status": "Additional Treasury candidates required"
            })

            continue

        if category == "Cash":
            summary.append({
                "Account": account_name,
                "Category": category,
                "Target_Pct": allocation_pct,
                "Target_Amount": target_amount,
                "Existing_Treasury": 0,
                "New_Purchases": 0,
                "Unfilled_Amount": target_amount,
                "Status": "Cash reserve"
            })

            continue

        category_target = target_amount
        category_purchased = 0.0

        pool = category_candidates(
            candidates,
            strategy_row
        )

        pool["Selection_Score"] = pd.to_numeric(
            pool[score_column],
            errors="coerce"
        )

        pool["Selection_Rank"] = pd.to_numeric(
            pool[rank_column],
            errors="coerce"
        )

        pool["NonCallable_Priority"] = (
            pool["Call_Type"] != "Non-Callable"
        ).astype(int)

        # Re-sort after every purchase because the combined
        # maturity-year deficits change as bonds are selected.
        while not pool.empty:

            remaining_target = (
                category_target - category_purchased
            )

            remaining_global_face = (
                global_face_target
                - global_face_tracker["total"]
            )

            if remaining_target <= 0 or remaining_global_face < 1000:
                break

            pool = pool.copy()

            pool["Maturity_Deficit"] = (
                pool["Maturity_Year"].apply(
                    lambda year: (
                        maturity_targets.get(year, 0)
                        - maturity_face_by_year.get(year, 0)
                    )
                )
            )

            # Do not purchase more bonds in years that have
            # already reached their target.
            pool = pool[
                pool["Maturity_Deficit"] > 0
            ].copy()

            if pool.empty:
                break

            pool = pool.sort_values(
                [
                    "Maturity_Deficit",
                    "Selection_Score",
                    "Yield_Source_Priority",
                    "NonCallable_Priority",
                    "Selection_Rank",
                ],
                ascending=[False, False, True, True, True]
            )

            bond = pool.iloc[0]
            pool = pool.iloc[1:].copy()

            issuer = bond["Issuer"]
            parent = bond["Parent_Company"]

            issuer_used = issuer_exposure.get(
                issuer, 0
            )

            parent_used = parent_exposure.get(
                parent, 0
            )

            issuer_remaining = (
                issuer_limit - issuer_used
            )

            parent_remaining = (
                issuer_limit - parent_used
            )

            available_capital = remaining_target

            issuer_units = max(
                0,
                int(issuer_remaining // 1000)
            )

            parent_units = max(
                0,
                int(parent_remaining // 1000)
            )

            unit_cost = cost_per_1000(bond)

            if unit_cost <= 0:
                rejected.append({
                    "Account": account_name,
                    "Category": category,
                    "CUSIP": bond["CUSIP"],
                    "Description": bond["Description"],
                    "Rejected_Reason": "Invalid purchase cost",
                })
                continue

            minimum_units = max(
                1,
                int(number(bond.get("Min_Num", 1), 1))
            )

            maximum_units = number(
                bond.get("Max_Num", 0)
            )

            available_units = number(
                bond.get("Qty_Num", 0)
            )

            if available_units <= 0:
                available_units = maximum_units

            if maximum_units > 0:
                available_units = min(
                    available_units,
                    maximum_units
                )

            maximum_units = int(available_units)

            if maximum_units < minimum_units:
                rejected.append({
                    "Account": account_name,
                    "Category": category,
                    "CUSIP": bond["CUSIP"],
                    "Description": bond["Description"],
                    "Rejected_Reason": "Available quantity below minimum",
                })
                continue

            affordable_units = int(
                available_capital // unit_cost
            )

            # Bond face value is purchased in $1,000 units.
            # Ceiling permits the closest $1,000 increment
            # when the annual target falls between increments.
            maturity_deficit = (
                maturity_targets[bond["Maturity_Year"]]
                - maturity_face_by_year.get(
                    bond["Maturity_Year"], 0
                )
            )

            maturity_units = math.ceil(
                maturity_deficit / 1000
            )

            global_units = int(
                remaining_global_face // 1000
            )

            purchase_units = min(
                maximum_units,
                affordable_units,
                maturity_units,
                global_units,
                issuer_units,
                parent_units,
            )

            if purchase_units < minimum_units:
                rejected.append({
                    "Account": account_name,
                    "Category": category,
                    "CUSIP": bond["CUSIP"],
                    "Description": bond["Description"],
                    "Rejected_Reason": (
                        "Issuer limit, category budget, "
                        "or maturity target below minimum purchase"
                    ),
                })
                continue

            purchase_cost = purchase_units * unit_cost
            face_value = purchase_units * 1000
            maturity_year = int(bond["Maturity_Year"])

            portfolio.append({
                "Account": account_name,
                "Account_Type": account_type_name,
                "Category": category,
                "CUSIP": bond["CUSIP"],
                "Description": bond["Description"],
                "Issuer": issuer,
                "Parent_Company": parent,
                "Rating": bond["Rating"],
                "Rating_Bucket": bond["Rating_Bucket"],
                "Call_Type": bond["Call_Type"],
                "Yield_Source": bond["Yield_Source"],
                "Maturity_Year": maturity_year,
                "Effective_Yield": bond["Effective_Yield"],
                "Selection_Score": bond[score_column],
                "Selection_Rank": bond[rank_column],
                "Price": bond["Price_Num"],
                "Purchase_Units": purchase_units,
                "Face_Value": face_value,
                "Cost_Per_1000": unit_cost,
                "Estimated_Purchase_Cost": purchase_cost,
            })

            issuer_exposure[issuer] = (
                issuer_used + face_value
            )

            parent_exposure[parent] = (
                parent_used + face_value
            )
            
            category_purchased += purchase_cost
            total_new_corporate += purchase_cost

            # Shared combined portfolio maturity tracking.
            maturity_face_by_year[maturity_year] = (
                maturity_face_by_year.get(maturity_year, 0)
                + face_value
            )

            global_face_tracker["total"] += face_value

        category_unfilled = max(
            0,
            category_target - category_purchased
        )

        summary.append({
            "Account": account_name,
            "Category": category,
            "Target_Pct": allocation_pct,
            "Target_Amount": category_target,
            "Existing_Treasury": 0,
            "New_Purchases": category_purchased,
            "Unfilled_Amount": category_unfilled,
            "Status": (
                "Fully allocated"
                if category_unfilled < 1
                else "Partially allocated"
            )
        })

    return (
        portfolio,
        summary,
        rejected,
        issuer_exposure,
        parent_exposure,
        total_new_corporate,
    )


# ============================================================
# MAIN
# ============================================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    settings = read_settings()

    taxable_funds = number(
        settings["taxable_avail_funds"]
    )

    ira_funds = number(
        settings["non_tax_account"]
    )

    ira_name = settings.get(
        "non_tax_account_name",
        "Traditional Rollover IRA"
    )

    target_years = parse_years(
        settings["target_maturity_years"]
    )

    corporate_face_target = number(
        settings.get("corporate_face_target", 695000),
        695000
    )

    if not target_years:
        raise ValueError("No target maturity years configured.")

    annual_maturity_target = (
        corporate_face_target / len(target_years)
    )

    maturity_targets = {
        year: annual_maturity_target
        for year in target_years
    }

    # Shared across taxable and IRA selections.
    maturity_face_by_year = {
        year: 0
        for year in target_years
    }

    global_face_tracker = {"total": 0}

    min_rating = settings.get(
        "min_credit_rating",
        "BBB+"
    )

    issuer_limit_pct = number(
        settings["max_single_corporate_issuer_pct"],
        5
    )

    prefer_non_callable = (
        settings.get(
            "prefer_non_callable",
            "yes"
        ).lower() == "yes"
    )

    strategy = pd.read_csv(
        STRATEGY_FILE
    )

    existing, existing_totals = load_existing_treasuries()

    taxable_existing = existing_totals.get(
        "taxable", 0
    )

    ira_existing = existing_totals.get(
        "ira", 0
    )

    taxable_candidates, taxable_excluded = load_candidates(
        TAXABLE_FILE,
        target_years,
        min_rating
    )

    ira_candidates, ira_excluded = load_candidates(
        IRA_FILE,
        target_years,
        min_rating
    )

    print("=" * 65)
    print(" CORPORATE BOND PORTFOLIO BUILDER")
    print("=" * 65)

    print(f"Taxable funds:              ${taxable_funds:,.2f}")
    print(f"IRA funds:                  ${ira_funds:,.2f}")
    print(f"Existing taxable Treasuries:${taxable_existing:,.2f}")
    print(f"Existing IRA Treasuries:    ${ira_existing:,.2f}")
    print(f"Taxable allocation base:    ${taxable_funds + taxable_existing:,.2f}")
    print(f"IRA allocation base:        ${ira_funds + ira_existing:,.2f}")
    print(f"Issuer/parent limit:        {issuer_limit_pct:.2f}%")
    print(f"Target maturity years:      {sorted(target_years)}")

    # TAXABLE PORTFOLIO
    taxable_results = build_account_portfolio(
        "Taxable",
        "taxable",
        taxable_funds,
        taxable_existing,
        taxable_candidates,
        strategy,
        issuer_limit_pct,
        prefer_non_callable,
        maturity_face_by_year,
        maturity_targets,
        global_face_tracker,
        corporate_face_target,
    )

    # IRA PORTFOLIO
    ira_results = build_account_portfolio(
        ira_name,
        "ira",
        ira_funds,
        ira_existing,
        ira_candidates,
        strategy,
        issuer_limit_pct,
        prefer_non_callable,
        maturity_face_by_year,
        maturity_targets,
        global_face_tracker,
        corporate_face_target,
    )

    taxable_portfolio = taxable_results[0]
    taxable_summary = taxable_results[1]
    taxable_rejected = taxable_results[2]

    ira_portfolio = ira_results[0]
    ira_summary = ira_results[1]
    ira_rejected = ira_results[2]

    # SAVE ACCOUNT PORTFOLIOS
    pd.DataFrame(taxable_portfolio).to_csv(
        OUTPUT_DIR / "portfolio_taxable.csv",
        index=False
    )

    pd.DataFrame(ira_portfolio).to_csv(
        OUTPUT_DIR / "portfolio_ira.csv",
        index=False
    )

    # SAVE SUMMARY
    summary = pd.DataFrame(
        taxable_summary + ira_summary
    )

    summary.to_csv(
        OUTPUT_DIR / "portfolio_summary.csv",
        index=False
    )

    # SAVE REJECTED CANDIDATES
    rejected = pd.DataFrame(
        taxable_rejected + ira_rejected
    )

    rejected.to_csv(
        OUTPUT_DIR / "portfolio_rejected_candidates.csv",
        index=False
    )

    # ISSUER / PARENT CONCENTRATION
    all_portfolios = pd.DataFrame(
        taxable_portfolio + ira_portfolio
    )

    if not all_portfolios.empty:

        issuer_report = (
            all_portfolios.groupby(
                [
                    "Account",
                    "Account_Type",
                    "Parent_Company",
                    "Issuer",
                ],
                as_index=False
            )
            .agg(
                Bond_Count=("CUSIP", "count"),
                Face_Value=("Face_Value", "sum"),
                Invested_Amount=(
                    "Estimated_Purchase_Cost",
                    "sum"
                ),
            )
        )

        # COMBINED MATURITY TARGET REPORT
        combined_maturities = (
            all_portfolios.groupby("Maturity_Year")["Face_Value"]
            .sum()
        )

        maturity_target_report = pd.DataFrame({
            "Maturity_Year": sorted(target_years)
        })

        maturity_target_report["Target_Face_Value"] = (
            annual_maturity_target
        )

        maturity_target_report["Actual_Face_Value"] = (
            maturity_target_report["Maturity_Year"]
            .map(combined_maturities)
            .fillna(0)
        )

        maturity_target_report["Variance"] = (
            maturity_target_report["Actual_Face_Value"]
            - maturity_target_report["Target_Face_Value"]
        )

        maturity_target_report["Status"] = (
            maturity_target_report["Variance"].apply(
                lambda x: (
                    "Above target" if x > 0
                    else "Below target" if x < 0
                    else "On target"
                )
            )
        )

        maturity_target_report.to_csv(
            OUTPUT_DIR / "portfolio_maturity_targets.csv",
            index=False
        )

        issuer_report.to_csv(
            OUTPUT_DIR / "portfolio_issuer_concentration.csv",
            index=False
        )

        # MATURITY LADDER
        maturity_report = (
            all_portfolios.groupby(
                [
                    "Account",
                    "Account_Type",
                    "Maturity_Year",
                ],
                as_index=False
            )
            .agg(
                Bond_Count=("CUSIP", "count"),
                Face_Value=("Face_Value", "sum"),
                Invested_Amount=(
                    "Estimated_Purchase_Cost",
                    "sum"
                ),
                Average_Yield=("Effective_Yield", "mean"),
            )
        )

        maturity_report.to_csv(
            OUTPUT_DIR / "portfolio_maturity_ladder.csv",
            index=False
        )

    else:
        pd.DataFrame().to_csv(
            OUTPUT_DIR / "portfolio_issuer_concentration.csv",
            index=False
        )

        pd.DataFrame().to_csv(
            OUTPUT_DIR / "portfolio_maturity_ladder.csv",
            index=False
        )

        pd.DataFrame().to_csv(
            OUTPUT_DIR / "portfolio_maturity_targets.csv",
            index=False
        )

    # EXISTING TREASURY REPORT
    existing.to_csv(
        OUTPUT_DIR / "portfolio_existing_treasuries.csv",
        index=False
    )

    # EXCLUDED STRUCTURED / STEP CANDIDATES
    excluded = pd.concat(
        [taxable_excluded, ira_excluded],
        ignore_index=True
    )

    excluded.to_csv(
        OUTPUT_DIR / "portfolio_structured_exclusions.csv",
        index=False
    )

    # FINAL TOTALS
    taxable_corporate = taxable_results[5]
    ira_corporate = ira_results[5]

    taxable_base = taxable_funds + taxable_existing
    ira_base = ira_funds + ira_existing

    taxable_ust_target = taxable_base * 0.42
    ira_ust_target = ira_base * 0.41

    taxable_ust_gap = max(
        0,
        taxable_ust_target - taxable_existing
    )

    ira_ust_gap = max(
        0,
        ira_ust_target - ira_existing
    )

    print()
    print("-" * 65)
    print("PORTFOLIO RESULTS")
    print("-" * 65)

    print(
        f"Taxable corporate purchases: ${taxable_corporate:,.2f}"
    )

    print(
        f"IRA corporate purchases:     ${ira_corporate:,.2f}"
    )

    print(
        f"Taxable additional UST target: ${taxable_ust_gap:,.2f}"
    )

    print(
        f"IRA additional UST target:     ${ira_ust_gap:,.2f}"
    )

    print(
        f"Combined corporate face target: ${corporate_face_target:,.2f}"
    )

    print(
        f"Annual maturity target:         ${annual_maturity_target:,.2f}"
    )

    print()
    print("Output files saved in:")
    print(OUTPUT_DIR)

    print("=" * 65)


if __name__ == "__main__":
    main()
