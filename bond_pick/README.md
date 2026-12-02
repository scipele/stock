# Bond Portfolio Analysis

## Overview

This project screens corporate bonds, builds taxable and Traditional Rollover IRA portfolios, and analyzes the interest-rate duration of the selected corporate bonds.

All programs use the same project directory and Python virtual environment.

## Project Location

```text
/home/dev/stock/bond_pick
```

### Directory Structure

```text
bond_pick/
│
├── input/
│   ├── settings.csv
│   └── bond_strategy.csv
│
├── py/
│   ├── score_bonds.py
│   ├── build_portfolio.py
│   └── analyze_duration.py
│
├── script/
│   └── run_all.sh
│
├── output/
│
└── README.md
```

## Running the Programs

Run the complete process with:

```bash
cd /home/dev/stock/bond_pick/script
./run_all.sh
```

The runner executes the programs in this order:

1. `score_bonds.py` — screens and scores the available bonds.
2. `build_portfolio.py` — constructs the taxable and IRA portfolios using the configured allocation strategy and issuer limits.
3. `analyze_duration.py` — calculates estimated duration and interest-rate sensitivity for the selected corporate bonds.

The runner uses:

```text
/home/dev/py/.venv/bin/python
```

It stops if a program encounters an error. It also checks that all three Python programs exist before starting.

## Portfolio Strategy

The portfolio builder uses the settings and strategy files in the `input` directory.

Key parameters include:

- Target maturity years: 2032, 2033, 2034, 2035, 2037, 2038, 2039, and 2040
- Minimum credit rating: BBB+
- Maximum issuer and parent-company exposure: 5% per account
- Preference for non-callable bonds

The maturity target is distributed across the eight selected maturity years. The issuer and parent-company limits are applied separately to each account.

Existing retained Treasury holdings are included in the portfolio builder's allocation calculations.

## Output Files

The programs write results to:

```text
/home/dev/stock/bond_pick/output
```

### Portfolio Builder Reports

| File | Description |
|---|---|
| `portfolio_taxable.csv` | Selected taxable corporate bonds |
| `portfolio_ira.csv` | Selected IRA corporate bonds |
| `portfolio_summary.csv` | Portfolio allocation summary |
| `portfolio_rejected_candidates.csv` | Candidates not selected |
| `portfolio_issuer_concentration.csv` | Issuer and parent-company exposure |
| `portfolio_maturity_ladder.csv` | Maturity distribution |
| `portfolio_existing_treasuries.csv` | Retained Treasury holdings |
| `portfolio_structured_exclusions.csv` | Structured bond exclusions |
| `portfolio_maturity_targets.csv` | Maturity target comparison |

### Duration Reports

| File | Description |
|---|---|
| `duration_by_bond.csv` | Duration and interest-rate sensitivity by corporate bond |
| `duration_summary.csv` | Duration results summarized by account |

## Duration Analysis Notes

The current duration analysis is an estimate based on:

- Semiannual coupon payments
- Yield to maturity or the selected effective yield
- Cash flows modeled through maturity
- Parallel interest-rate changes of 0.5% and 1.0%

Callable bonds are modeled to maturity rather than using an option-adjusted or call-adjusted duration. The results should therefore be treated as estimates, not precise price forecasts.

The current duration reports cover the selected corporate bonds. They do not include the retained Treasury holdings in a combined duration calculation.

## Important

- Do not change the input settings or strategy files unless you intend to change the portfolio allocation.
- Review the portfolio and concentration reports before making trades.
- The portfolio builder does not have to use every available dollar if doing so would violate issuer or parent-company limits.
- Duration estimates are not guarantees of actual market-price changes.
