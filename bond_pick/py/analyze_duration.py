
#!/usr/bin/env python3

from pathlib import Path
import pandas as pd
import numpy as np

BASE_DIR = Path("/home/dev/stock/bond_pick")
OUTPUT_DIR = BASE_DIR / "output"

SETTLEMENT_DATE = pd.Timestamp.today().normalize()
PAYMENTS_PER_YEAR = 2

ACCOUNTS = {
    "Taxable": {
        "portfolio": OUTPUT_DIR / "portfolio_taxable.csv",
        "ranking": OUTPUT_DIR / "bond_rankings_taxable.csv",
    },
    "IRA": {
        "portfolio": OUTPUT_DIR / "portfolio_ira.csv",
        "ranking": OUTPUT_DIR / "bond_rankings_ira.csv",
    },
}


def build_cashflows(maturity_date, coupon_rate):
    """Build assumed semiannual coupon cash flows per $100 face."""

    maturity_date = pd.Timestamp(maturity_date)
    payment_dates = []
    payment_date = maturity_date

    while payment_date > SETTLEMENT_DATE:
        payment_dates.append(payment_date)
        payment_date -= pd.DateOffset(months=6)

    payment_dates.reverse()

    cashflows = []

    for payment_date in payment_dates:
        amount = coupon_rate / PAYMENTS_PER_YEAR

        if payment_date == maturity_date:
            amount += 100.0

        cashflows.append((payment_date, amount))

    return cashflows


def calculate_duration(cashflows, yield_rate):
    """Calculate duration and repriced values at shocked yields."""

    if not cashflows or yield_rate <= -1:
        return None

    periodic_yield = yield_rate / PAYMENTS_PER_YEAR

    if periodic_yield <= -1:
        return None

    present_values = []
    times = []

    for payment_date, amount in cashflows:
        years = (
            payment_date - SETTLEMENT_DATE
        ).days / 365.25

        periods = years * PAYMENTS_PER_YEAR

        pv = amount / (
            (1 + periodic_yield) ** periods
        )

        present_values.append(pv)
        times.append(years)

    modeled_price = sum(present_values)

    if modeled_price <= 0:
        return None

    macaulay = sum(
        pv * years
        for pv, years in zip(present_values, times)
    ) / modeled_price

    modified = macaulay / (1 + periodic_yield)

    def reprice(shocked_yield):
        periodic = shocked_yield / PAYMENTS_PER_YEAR

        if periodic <= -1:
            return np.nan

        total = 0.0

        for payment_date, amount in cashflows:
            years = (
                payment_date - SETTLEMENT_DATE
            ).days / 365.25

            periods = years * PAYMENTS_PER_YEAR

            total += amount / (
                (1 + periodic) ** periods
            )

        return total

    results = {
        "Macaulay_Duration": macaulay,
        "Modified_Duration": modified,
        "Modeled_Price": modeled_price,
    }

    for shock in [0.005, 0.01]:
        higher_price = reprice(yield_rate + shock)
        lower_price = reprice(yield_rate - shock)

        label = int(shock * 10000)

        results[f"Price_Change_Up_{label}bp_Pct"] = (
            higher_price / modeled_price - 1
        ) * 100

        results[f"Price_Change_Down_{label}bp_Pct"] = (
            lower_price / modeled_price - 1
        ) * 100

    return results


def load_account(account, paths):
    portfolio = pd.read_csv(paths["portfolio"])
    rankings = pd.read_csv(paths["ranking"])

    detail_columns = [
        "CUSIP",
        "Coupon_Num",
        "Maturity_Date",
        "Price_Num",
    ]

    details = rankings[detail_columns].copy()

    if details["CUSIP"].duplicated().any():
        raise ValueError(
            f"Duplicate CUSIPs in {paths['ranking']}"
        )

    df = portfolio.merge(
        details,
        on="CUSIP",
        how="left",
        validate="many_to_one",
    )

    required = [
        "Coupon_Num",
        "Maturity_Date",
        "Price_Num",
        "Effective_Yield",
        "Face_Value",
    ]

    for column in required:
        if df[column].isna().any():
            raise ValueError(
                f"{account}: missing data in {column}"
            )

    df["Maturity_Date"] = pd.to_datetime(
        df["Maturity_Date"],
        errors="coerce",
    )

    numeric_columns = [
        "Coupon_Num",
        "Price_Num",
        "Effective_Yield",
        "Face_Value",
    ]

    for column in numeric_columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce",
        )

    if df[required].isna().any().any():
        raise ValueError(
            f"{account}: invalid numeric or date data"
        )

    # Portfolio yields and coupons are expressed as percentages.
    df["Yield_Decimal"] = df["Effective_Yield"] / 100.0

    return df


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    bond_results = []

    for account, paths in ACCOUNTS.items():
        df = load_account(account, paths)

        for _, row in df.iterrows():
            cashflows = build_cashflows(
                row["Maturity_Date"],
                row["Coupon_Num"],
            )

            duration = calculate_duration(
                cashflows,
                row["Yield_Decimal"],
            )

            if duration is None:
                print(
                    f"WARNING: Could not calculate {row['CUSIP']}"
                )
                continue

            call_type = row["Call_Type"]

            if call_type == "Optional/Other":
                call_note = (
                    "Maturity-based estimate; "
                    "call-adjusted duration needed"
                )
            elif call_type == "Make-Whole":
                call_note = (
                    "Maturity-based estimate; "
                    "verify make-whole terms"
                )
            else:
                call_note = "Maturity-based estimate"

            if "YTM - Make-Whole" in str(row["Yield_Source"]):
                call_note += (
                    "; YTM fallback, not reported YTW"
                )

            bond_results.append({
                "Account": account,
                "CUSIP": row["CUSIP"],
                "Description": row["Description"],
                "Rating_Bucket": row["Rating_Bucket"],
                "Call_Type": call_type,
                "Yield_Source": row["Yield_Source"],
                "Coupon_Pct": row["Coupon_Num"],
                "Effective_Yield_Pct": row["Effective_Yield"],
                "Maturity_Date": row["Maturity_Date"].date(),
                "Face_Value": row["Face_Value"],
                "Quoted_Price": row["Price_Num"],
                **duration,
                "Call_Risk_Note": call_note,
            })

    bonds = pd.DataFrame(bond_results)

    if bonds.empty:
        raise ValueError("No duration results generated")

    bonds.to_csv(
        OUTPUT_DIR / "duration_by_bond.csv",
        index=False,
    )

    grouping_columns = [
        ["Account"],
        ["Account", "Rating_Bucket"],
        ["Account", "Call_Type"],
        ["Account", "Rating_Bucket", "Call_Type"],
    ]

    weighted_fields = [
        "Effective_Yield_Pct",
        "Macaulay_Duration",
        "Modified_Duration",
        "Price_Change_Up_50bp_Pct",
        "Price_Change_Down_50bp_Pct",
        "Price_Change_Up_100bp_Pct",
        "Price_Change_Down_100bp_Pct",
    ]

    summaries = []

    for columns in grouping_columns:
        for keys, group in bonds.groupby(
            columns,
            dropna=False,
        ):
            if not isinstance(keys, tuple):
                keys = (keys,)

            face_total = group["Face_Value"].sum()

            record = dict(zip(columns, keys))
            record["Face_Value"] = face_total
            record["Bond_Count"] = len(group)

            for field in weighted_fields:
                record[field] = (
                    group[field] * group["Face_Value"]
                ).sum() / face_total

            summaries.append(record)

    summary = pd.DataFrame(summaries)

    summary.to_csv(
        OUTPUT_DIR / "duration_summary.csv",
        index=False,
    )

    overall = summary[
        summary["Rating_Bucket"].isna()
        & summary["Call_Type"].isna()
    ]

    print("\nDURATION ANALYSIS COMPLETE")
    print("=" * 65)
    print("Settlement date:", SETTLEMENT_DATE.date())
    print("Corporate bonds analyzed:", len(bonds))
    print(
        "Total corporate face value:",
        f"${bonds['Face_Value'].sum():,.0f}",
    )

    print("\nOVERALL ACCOUNT RESULTS")
    print("-" * 65)

    print(
        overall[
            [
                "Account",
                "Face_Value",
                "Bond_Count",
                "Macaulay_Duration",
                "Modified_Duration",
                "Price_Change_Up_100bp_Pct",
                "Price_Change_Down_100bp_Pct",
            ]
        ].to_string(index=False)
    )

    print("\nCreated:")
    print(OUTPUT_DIR / "duration_by_bond.csv")
    print(OUTPUT_DIR / "duration_summary.csv")


if __name__ == "__main__":
    main()
