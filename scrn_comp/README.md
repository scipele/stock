# Stock Screener Comparison

A C++ and Python project for consolidating, normalizing, scoring, and comparing stock-screening results from multiple screeners.

The workflow takes exported screener data, converts it into a consistent dataset, calculates component and overall scores, and generates an interactive HTML screener with individual company detail pages.

## Project Workflow

1. **Input consolidation** – organize the exported screener data into a common input dataset.
2. **C++ parsing and scoring** – parse and normalize company data, calculate component scores, and calculate the overall low-dividend and high-dividend scores.
3. **Python reporting** – read the cleaned CSV and generate the interactive results page and individual company reports.

```text
Screener exports
      |
      v
input/screener_data.csv
      |
      v
C++ parser and scoring
      |
      v
output/clean_screener_data.csv
      |
      v
Python HTML report generator
      |
      +----> output/screener_results.html
      |
      +----> output/company_pages/<exchange>_<ticker>.html
```

## Directory Structure

```text
scrn_comp/
├── cpp/
│   ├── bin/
│   │   └── parse_screener_data
│   └── src/
│       └── parse_screener_data.cpp
├── input/
│   ├── screener_data.csv
│   └── scoring_basis.csv
├── output/
│   ├── clean_screener_data.csv
│   ├── company_pages/
│   │   ├── nasdaq_adbe.html
│   │   └── nasdaq_adea.html
│   └── screener_results.html
├── py/
│   └── create_report.py
├── script/
│   └── run_scrn_comp.sh
└── README.md
```

- `input/` – consolidated source screener data.
- `cpp/src/` – C++ parser and scoring implementation.
- `cpp/bin/` – compiled C++ executable.
- `output/` – cleaned/scored CSV and generated HTML reports.
- `py/` – Python HTML report generator.
- `script/` – project runner.

Generated output files can be recreated by running the project workflow.

## Screener Input Files

Original screener exports use a consistent filename convention. Each filename identifies the version and the filters used to produce that screener.

The scoring parser also reads a scoring-basis file:

- `input/scoring_basis.csv` – component-weight definitions for both overall scoring algorithms.

### Filename convention

```text
v##_typ_siz_moat_div_addn
│   │   │   │    │   └── Additional criteria
│   │   │   │    └────── Dividend filter
│   │   └─────────────── Economic moat filter
│   └─────────────────── Market-cap size filter
└─────────────────────── Screener version and type
```

| Part | Meaning | Examples |
|---|---|---|
| `v##` | Sequential version number | `v01`, `v02`, etc. |
| `typ` | Screener type | `ratio`, `score`, `defen`, `loDiv`, `hiDiv` |
| `siz` | Market-cap filter | `smlS`, `medS`, `lrgS`, `anyS` |
| `moat` | Economic moat filter | `widM`, `narM`, `anyM` |
| `div` | Dividend filter | `lowDv`, `higDv`, `anyDv` |
| `addn` | Additional criteria | `roe`, `prof_solv`, `def`, or `-` |

### Market-cap reference ranges

| Code | Market capitalization |
|---|---:|
| `smlS` | $300 million–$2 billion |
| `medS` | $2 billion–$10 billion |
| `lrgS` | Greater than $10 billion |
| `anyS` | Any market capitalization |

### Current screener definitions

| Version | Filename | Purpose / selection criteria |
|---|---|---|
| v01 | `v01_ratio_smlS_anyM_anyDv` | Mid-cap companies with good financial ratios |
| v02 | `v02_ratio_medS_anyM_anyDv` | Small-cap companies with good financial ratios |
| v03 | `v03_ratio_lrgS_anyM_anyDv` | Large-cap companies with good financial ratios |
| v04 | `v04_divid_anyS_anyM_lowDv_roe` | Low-dividend compounders for a taxable account; emphasis on ROE/ROIC |
| v05 | `v05_score_anyS_widM_anyDv_high_prof_solv` | Wide-moat companies with high profitability and solvency |
| v06 | `v06_score_anyS_widM_lowDv_roe` | Wide-moat, low-dividend companies with high ROE |
| v07 | `v07_proft_anyS_narM_anyDv_solv` | Narrow-moat companies with high profitability and solvency |
| v08 | `v08_defen_anyS_widM_anyDv` | Defensive-sector / low-beta stocks with wide moats |
| v09 | `v09_divid_anyS_anyM_higDv_roe` | High-dividend compounders |

**Naming note:** The supplied descriptions for v01 and v02 appear reversed relative to their filename size codes (`smlS` and `medS`). The descriptions are retained above as supplied; confirm which version is intended to represent small-cap versus mid-cap.

## Standardized Data Fields

The parser maps the screener's source labels to consistent field names so records from different screeners can be processed in the same way.

| Source field | Standard field |
|---|---|
| Company | `company` |
| Ticker (for example `NASDAQ:MSFT`) | `stock_exchange` + `ticker` |
| Market Cap | `market_cap` |
| Last Price | `last_price` |
| Price Change | `price_change` |
| Mispricing | `mispricing` |
| P/E | `p_e_current` |
| P/E 1-Y Forward | `p_e_forward` |
| Solvency Score | `solvency_score` |
| Debt to Equity | `debt_to_equity` |
| Current Ratio | `current_ratio` |
| Profitability Score | `profitability_score` |
| ROE | `roe` |
| ROIC | `roic` |
| Net Margin | `net_margin_current` |
| Net Margin 3Y Average | `net_margin_3yr_avg` |
| FCF Margin | `fcf_margin` |
| EPS (Diluted) 1-Y Est. CAGR | `eps_diluted_1yr` |
| EPS (Diluted) 3-Y CAGR | `eps_diluted_3yr` |
| Share Buyback Yield | `share_buyback_yield` |
| Dividend Yield | `dividend_yield` |
| Economic Moat | `economic_moat` |

The parser also tracks the screener or screeners in which each company appears.

### Parsing and normalization considerations

Source screener exports can vary in their line layout and may contain blank fields or `N/A` values. The parser is designed to handle those variations while keeping fields aligned.

- Company and ticker identify each record.
- Price change may appear separately from the tab-delimited metric data.
- Percentage-style mispricing is converted to a numeric value. For example, `+40% undervalued` is represented as `-40`.
- Missing or unavailable values must not cause later fields to shift into the wrong columns.
- Field names are standardized before scoring and report generation.

## Scoring System

The C++ program calculates individual component scores and two overall scoring algorithms.

### Scoring components

The current component scores cover:

- Debt to equity
- Solvency
- Current ratio
- Profitability
- Return on equity (ROE)
- Return on invested capital (ROIC)
- Net margin
- Free cash flow (FCF) margin
- Mispricing
- EPS growth
- Dividend yield
- Share buyback yield
- Economic moat

The component scores are included in the cleaned CSV alongside the underlying company metrics.

### Economic moat scoring

| Economic moat | Score |
|---|---:|
| None, blank, or unrecognized | 0 |
| Narrow | 60 |
| Wide | 100 |

### Missing scoring components

A missing scoring component is assigned **zero**. Its weight is not redistributed to the other components. This is intentional: incomplete data should be treated conservatively rather than allowing a company to receive a higher overall score because information is missing.

### Overall scoring algorithms

The project calculates two overall scores:

- **Score LowDiv** – the low-dividend scoring algorithm.
- **Score HighDiv** – the high-dividend scoring algorithm.

Both scores are written to the cleaned CSV and displayed in the company detail reports. The exact component weights and formulas are defined in the C++ source code.

### Scoring basis CSV (exact contract)

Overall score weights are loaded once at startup from `input/scoring_basis.csv`.

The parser enforces an exact schema and fails fast if it does not match.

Required header (exactly):

```csv
src_categ,low_div,high_div
```

Required category rows in this exact order (first column, exact values):

1. `wt_debt_to_equity`
2. `wt_solvency`
3. `wt_current_ratio`
4. `wt_profitability`
5. `wt_roe`
6. `wt_roic`
7. `wt_net_margin`
8. `wt_fcf_margin`
9. `wt_mispricing`
10. `wt_eps_growth`
11. `wt_dividend_yield`
12. `wt_buyback_yield`
13. `wt_economic_moat`

Validation behavior:

- Header must match exactly (`src_categ,low_div,high_div`).
- Category names must match exactly, including order.
- Extra rows, missing rows, malformed rows, or non-numeric low/high values cause a runtime failure.
- Category/header comparisons are strict; extra spaces or case changes are treated as mismatches.

## HTML Reports

The Python report generator reads `output/clean_screener_data.csv` and creates the HTML output.

### Main screener results

The generated `output/screener_results.html` page contains an interactive table with:

- Sortable columns.
- Global search.
- Individual column filters.
- Adjustable page length.
- Fixed headers.
- Horizontal and vertical scrolling.
- Copy, CSV, Excel, and print export buttons.
- Clickable ticker symbols linking to each company's detail page.

### Individual company detail pages

A separate page is generated for each company in `output/company_pages/`. Filenames use the lowercase exchange and ticker, for example `nasdaq_adbe.html`.

Company data is organized into the following sections:

- Company Overview
- Valuation
- Financial Strength
- Profitability
- Growth
- Shareholder Returns
- Economic Moat
- Overall Scores

Where a component score is available, it is displayed beside its related metric. Score badges use color to make stronger and weaker component scores easier to distinguish. Each page includes a link back to the main screener.

## Running the Project

Run the complete project workflow with:

```bash
/home/dev/stock/scrn_comp/script/run_scrn_comp.sh
```

The runner performs the following steps and stops immediately if a command fails (`set -euo pipefail`):

1. Sets the project, executable, CSV, HTML, and Python virtual-environment paths.
2. Creates the project working directory if necessary and changes into it.
3. Rebuilds `cpp/bin/parse_screener_data` from `cpp/src/parse_screener_data.cpp`.
4. Runs `cpp/bin/parse_screener_data`.
5. Checks that `output/clean_screener_data.csv` exists and contains at least one data row.
6. Deletes previously generated HTML files in `output/company_pages/*.html`.
7. Runs `py/create_report.py` using the Python interpreter in `/home/dev/py/.venv`.
8. Opens `output/screener_results.html` with `xdg-open`.
9. If the script is launched in an interactive terminal window, it waits for Enter before closing.

The runner passes the CSV and HTML paths to the Python script as its first and second command-line arguments:

```bash
"$VENV/bin/python" "$PY_SCRIPT" "$CSV_NAME" "$HTML_NAME"
```

**Important:** The Python report generator must read those command-line arguments for them to control its input and output paths. The earlier version of `create_report.py` supplied with this project used hard-coded `CSV_PATH` and `OUT_PATH` values instead. If those hard-coded paths are still in the current script, update the Python script to use the arguments or remove the arguments from the runner so the two scripts agree.

C++ source and executable:

```text
cpp/src/parse_screener_data.cpp
cpp/bin/parse_screener_data
```

### Dependencies

- C++ compiler for building the parser.
- Python 3.
- pandas.
- Internet access when viewing the interactive table, because its DataTables libraries are loaded from public CDNs.

## Generated Output

| Output | Description |
|---|---|
| `output/clean_screener_data.csv` | Normalized company data, component scores, and overall scores |
| `output/screener_results.html` | Interactive company comparison table |
| `output/company_pages/<exchange>_<ticker>.html` | Individual company detail report |

## Project Location

Current development path:

```text
/home/dev/stock/scrn_comp
```