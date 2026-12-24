#!/usr/bin/env python3
"""Generate a self-contained interactive HTML table from the screener CSV."""

import pandas as pd
from pathlib import Path

CSV_PATH = Path("/home/dev/stock/scrn_comp/output/clean_screener_data.csv")
OUT_PATH = Path("/home/dev/stock/scrn_comp/output/screener_results.html")

df = pd.read_csv(CSV_PATH)

# Cleaner column display names
display_names = {
    "screener_index_str": "Screeners",
    "Company": "Company",
    "Stock_Exchange": "Exchange",
    "Ticker": "Ticker",
    "Market_Cap": "Mkt Cap",
    "Last_Price": "Price",
    "Currency": "Ccy",
    "Price_Change": "Chg %",
    "Mispricing": "Misprice %",
    "PE_Current": "PE",
    "PE_Forward": "Fwd PE",
    "Solvency_Score": "Solvency",
    "Debt_To_Equity": "D/E",
    "Current_Ratio": "Curr Ratio",
    "Profitability_Score": "Profit Score",
    "ROE": "ROE %",
    "ROIC": "ROIC %",
    "Net_Margin_Current": "Net Mgn %",
    "Net_Margin_3yr_Avg": "Net Mgn 3y %",
    "FCF_Margin": "FCF Mgn %",
    "EPS_Diluted_1yr": "EPS 1y %",
    "EPS_Diluted_3yr": "EPS 3y %",
    "Share_Buyback_Yield": "Buyback %",
    "Dividend_Yield": "Div Yield %",
    "Economic_Moat": "Moat",
    "scr_debt_to_equity": "Scr D/E",
    "scr_solvency": "Scr Solvency",
    "scr_current_ratio": "Scr Curr",
    "scr_profitability": "Scr Profit",
    "scr_roe": "Scr ROE",
    "scr_roic": "Scr ROIC",
    "scr_net_margin": "Scr NetMgn",
    "scr_fcf_margin": "Scr FCF",
    "scr_mispricing": "Scr Misprice",
    "scr_eps_growth": "Scr EPS Gr",
    "scr_dividend_yield": "Scr Div",
    "scr_buyback_yield": "Scr Buyback",
    "scr_economic_moat": "Scr Moat",
    "scoring_algoritm_low_div": "Score LowDiv",
    "scoring_algoritm_high_div": "Score HighDiv",
}

df = df.rename(columns=display_names)

# ---------------------------------------------------------
# Individual company report generation
# ---------------------------------------------------------

import html
import re

DETAIL_DIR = OUT_PATH.parent / "company_pages"
DETAIL_DIR.mkdir(parents=True, exist_ok=True)

def clean_text(value):
    if pd.isna(value):
        return ""
    return str(value).strip()


def build_company_slug(exchange, ticker):
    exchange_value = clean_text(exchange)
    ticker_value = clean_text(ticker)
    slug_source = f"{exchange_value}_{ticker_value}" if exchange_value else ticker_value
    return re.sub(r"[^A-Za-z0-9_-]", "_", slug_source).lower()


def score_color(score):
    """Convert a 0-100 score into a red-to-green color."""
    try:
        score = max(0, min(100, float(score)))
    except (ValueError, TypeError):
        return "#555555"

    hue = score * 1.2
    return f"hsl({hue:.0f}, 75%, 40%)"


def format_value(value):
    if pd.isna(value):
        return ""

    return html.escape(str(value))


def score_badge(value):
    if pd.isna(value):
        return ""

    try:
        score = float(value)
    except (ValueError, TypeError):
        return ""

    color = score_color(score)

    return (
        f'<span class="score-badge" '
        f'style="background:{color}">'
        f'{score:.1f}</span>'
    )

def generate_company_report(row):
    exchange = clean_text(row.get("Exchange", ""))
    ticker = clean_text(row["Ticker"])
    company = clean_text(row["Company"])
    safe_ticker = build_company_slug(exchange, ticker)

    # Organize company information and its related score together.
    sections = {
        "Company Overview": [
            ("Exchange", None),
            ("Market Cap", None),
            ("Price", None),
            ("Ccy", None),
            ("Chg %", None),
        ],
        "Valuation": [
            ("Misprice %", "Scr Misprice"),
            ("PE", None),
            ("Fwd PE", None),
        ],
        "Financial Strength": [
            ("D/E", "Scr D/E"),
            ("Curr Ratio", "Scr Curr"),
            ("Solvency", "Scr Solvency"),
        ],
        "Profitability": [
            ("Profit Score", "Scr Profit"),
            ("ROE %", "Scr ROE"),
            ("ROIC %", "Scr ROIC"),
            ("Net Mgn %", "Scr NetMgn"),
            ("Net Mgn 3y %", None),
            ("FCF Mgn %", "Scr FCF"),
        ],
        "Growth": [
            ("EPS 1y %", "Scr EPS Gr"),
            ("EPS 3y %", "See Above"),
        ],
        "Shareholder Returns": [
            ("Buyback %", "Scr Buyback"),
            ("Div Yield %", "Scr Div"),
        ],
        "Economic Moat": [
            ("Moat", "Scr Moat"),
        ],
    }

    # Build company information tables in two fixed columns.
    left_report = ""
    right_report = ""
    left_sections = {"Company Overview", "Valuation", "Financial Strength"}

    for section, fields in sections.items():
        section_report = f"<h2>{section}</h2>"
        section_report += """
            <table class="detail-table">
                <thead>
                    <tr>
                        <th>Metric</th>
                        <th>Value</th>
                        <th class="score-column">Score</th>
                    </tr>
                </thead>
                <tbody>
        """

        for column, score_column in fields:
            if column not in row.index:
                continue

            value = format_value(row[column])
            score = (
                "See Above" if score_column == "See Above"
                else score_badge(row[score_column])
                if score_column and score_column in row.index
                else ""
            )

            section_report += f"""
                <tr>
                    <td>{html.escape(column)}</td>
                    <td>{value}</td>
                    <td class="score-column">{score}</td>
                </tr>
            """

        section_report += "</tbody></table>"

        if section in left_sections:
            left_report += section_report
        else:
            right_report += section_report

    # Overall scoring algorithms, displayed in the upper-right header.
    overall_scores = ""
    for column in ["Score LowDiv", "Score HighDiv"]:
        if column not in row.index:
            continue

        overall_scores += f"""
            <div class="overall-score">
                <span>{html.escape(column)}</span>
                <span class="score-arrow">-&gt;</span>
                {score_badge(row[column])}
            </div>
        """

    # Build individual company HTML page.
    detail_page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(company)} ({html.escape(ticker)})</title>
<style>
body {{
    margin: 0;
    padding: 24px;
    font-family: Arial, sans-serif;
    background: #0f1419;
    color: #e7e9ea;
}}
.page-header {{
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    align-items: center;
    gap: 36px;
    padding-bottom: 16px;
    margin-bottom: 18px;
    border-bottom: 2px solid #1d9bf0;
}}
.header-title {{
    grid-column: 1;
}}
.header-title h1 {{ margin: 0 0 5px 0; }}
.overall-scores {{
    grid-column: 2;
    justify-self: start;
    width: min(100%, 700px);
    padding-left: 25px;
    display: flex;
    flex-direction: column;
    align-items: stretch;
    justify-content: center;
    gap: 10px;
    text-align: left;
}}
.overall-score {{
    display: grid;
    grid-template-columns: 42% 38% 20%;
    align-items: center;
    white-space: nowrap;
    color: #aab6c2;
    font-size: 16px;
    font-weight: 600;
}}
.overall-score > span:first-child {{
    grid-column: 1;
}}
.overall-score .score-arrow {{
    grid-column: 2;
    text-align: left;
    color: #8b98a5;
}}
.overall-score .score-badge {{
    grid-column: 3;
    justify-self: end;
}}
.overall-score .score-arrow {{
    text-align: center;
    color: #8b98a5;
}}
.overall-score .score-badge {{
    min-width: 62px;
    padding: 7px 12px;
    font-size: 19px;
}}
h2 {{
    margin-top: 28px;
    padding-bottom: 8px;
    border-bottom: 2px solid #1d9bf0;
    font-size: 17px;
    break-after: avoid;
}}
.report-columns {{
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    column-gap: 36px;
}}
.report-column {{ min-width: 0; }}
.report-column + .report-column {{
    border-left: 1px solid #2f3b4a;
    padding-left: 24px;
}}
.report-column h2:first-child {{ margin-top: 0; }}
@media (max-width: 850px) {{
    .page-header {{
        grid-template-columns: 1fr;
        gap: 14px;
    }}
    .header-title,
    .overall-scores {{
        grid-column: 1;
        justify-self: start;
    }}
    .overall-scores {{
        padding-left: 0;
        width: min(100%, 700px);
    }}
    .report-columns {{
        grid-template-columns: 1fr;
        row-gap: 24px;
    }}
    .report-column + .report-column {{
        border-left: 0;
        border-top: 1px solid #2f3b4a;
        padding-left: 0;
        padding-top: 12px;
    }}
}}
.subtitle {{
    color: #8b98a5;
    margin-bottom: 25px;
}}
.detail-table {{
    width: 100%;
    max-width: 700px;
    border-collapse: collapse;
    background: #1a2332;
}}
.detail-table th {{
    padding: 9px 12px;
    text-align: left;
    color: #aab6c2;
    background: #243447;
    border-bottom: 1px solid #3b4b5e;
}}
.detail-table td {{
    padding: 10px 12px;
    border-bottom: 1px solid #2f3b4a;
}}
.detail-table td:first-child {{
    width: 42%;
    color: #aab6c2;
}}
.detail-table td:nth-child(2) {{
    width: 38%;
    font-weight: 600;
}}
.detail-table .score-column {{
    width: 20%;
    text-align: right;
}}
.detail-table td:last-child {{ font-weight: 600; }}
.score-badge {{
    display: inline-block;
    min-width: 42px;
    text-align: center;
    padding: 5px 9px;
    border-radius: 5px;
    color: white;
    font-weight: bold;
}}
.back-link {{
    color: #1d9bf0;
    text-decoration: none;
}}
.back-link:hover {{ text-decoration: underline; }}
</style>
</head>
<body>
<a class="back-link" href="../screener_results.html">&larr; Back to Screener</a>
<div class="page-header">
    <div class="header-title">
        <h1>{html.escape(company)}</h1>
        <div class="subtitle">
            Ticker: {html.escape(f"{exchange}:{ticker}" if exchange else ticker)}
        </div>
    </div>
    <div class="overall-scores">
        {overall_scores}
    </div>
</div>
<div class="report-columns">
    <div class="report-column">
        {left_report}
    </div>
    <div class="report-column">
        {right_report}
    </div>
</div>
</body>
</html>
"""

    # Save the individual company report.
    (DETAIL_DIR / f"{safe_ticker.lower()}.html").write_text(
        detail_page, encoding="utf-8"
    )


# Generate an individual report for every company BEFORE changing ticker
# values into hyperlinks.
for _, row in df.iterrows():
    generate_company_report(row)

print(f"Generated {len(df)} company reports in {DETAIL_DIR}")

# Make ticker symbols clickable in the main screener table.
df["Ticker"] = df.apply(
    lambda row: (
        f'<a class="ticker-link" href="company_pages/'
        f'{build_company_slug(row.get("Exchange", ""), row["Ticker"])}.html">'
        f'{html.escape(clean_text(row["Ticker"]))}</a>'
    ),
    axis=1
)

html_table = df.to_html(
    index=False,
    classes="display compact nowrap",
    table_id="screener",
    border=0,
    na_rep="",
    escape=False,
    float_format=lambda x: f"{x:.2f}" if pd.notnull(x) else "",
)

page = f"""<!DOCTYPE html>
    <html lang="en">
    <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Stock Screener Results</title>
    <link rel="stylesheet" href="https://cdn.datatables.net/1.13.8/css/jquery.dataTables.min.css">
    <link rel="stylesheet" href="https://cdn.datatables.net/fixedheader/3.4.0/css/fixedHeader.dataTables.min.css">
    <link rel="stylesheet" href="https://cdn.datatables.net/buttons/2.4.2/css/buttons.dataTables.min.css">
    <style>
      :root {{
        --bg: #0f1419;
        --surface: #1a2332;
        --header: #243447;
        --text: #e7e9ea;
        --muted: #8b98a5;
        --accent: #1d9bf0;
        --border: #2f3b4a;
        --row-hover: #1e2a3a;
      }}
      * {{ box-sizing: border-box; }}
      body {{
        margin: 0;
        padding: 16px;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
        background: var(--bg);
        color: var(--text);
        font-size: 13px;
      }}
      h1 {{
        margin: 0 0 4px 0;
        font-size: 1.4rem;
        font-weight: 600;
      }}
      .subtitle {{
        color: var(--muted);
        margin-bottom: 16px;
        font-size: 0.9rem;
      }}
      #screener_wrapper {{
        background: var(--surface);
        border-radius: 8px;
        padding: 12px;
        border: 1px solid var(--border);
      }}
      table.dataTable {{
        width: 100% !important;
        border-collapse: collapse;
      }}
      table.dataTable thead th {{
        background: var(--header) !important;
        color: var(--text) !important;
        border-bottom: 2px solid var(--accent) !important;
        padding: 8px 10px !important;
        white-space: nowrap;
        font-weight: 600;
        font-size: 12px;
      }}
      table.dataTable tbody td {{
        padding: 6px 10px !important;
        border-bottom: 1px solid var(--border) !important;
        white-space: nowrap;
      }}
      table.dataTable tbody tr:hover {{
        background: var(--row-hover) !important;
      }}
      table.dataTable.stripe tbody tr.odd {{
        background: #151c27;
      }}
      table.dataTable.stripe tbody tr.even {{
        background: var(--surface);
      }}
      .dataTables_filter input {{
        background: var(--bg) !important;
        border: 1px solid var(--border) !important;
        color: var(--text) !important;
        border-radius: 4px;
        padding: 6px 10px;
      }}
      .dataTables_length select {{
        background: var(--bg) !important;
        border: 1px solid var(--border) !important;
        color: var(--text) !important;
        border-radius: 4px;
        padding: 4px;
      }}
      .dataTables_info, .dataTables_paginate {{
        color: var(--muted) !important;
      }}
      .dataTables_paginate .paginate_button {{
        color: var(--text) !important;
      }}
      .dataTables_paginate .paginate_button.current {{
        background: var(--accent) !important;
        border-color: var(--accent) !important;
        color: #fff !important;
      }}
      .dt-buttons .dt-button {{
        background: var(--header) !important;
        border: 1px solid var(--border) !important;
        color: var(--text) !important;
        border-radius: 4px;
        padding: 5px 10px;
      }}
      .dt-buttons .dt-button:hover {{
        background: var(--accent) !important;
      }}
      thead tr.filters th {{
        background: #1e2a3a !important;
        padding: 4px !important;
      }}
      thead tr.filters input {{
        width: 100%;
        box-sizing: border-box;
        background: var(--bg);
        border: 1px solid var(--border);
        color: var(--text);
        border-radius: 3px;
        padding: 3px 5px;
        font-size: 11px;
      }}
      /* High-contrast ticker links on the dark table background */
      a.ticker-link,
      a.ticker-link:visited {{
        color: #7dd3fc !important;
        font-weight: 700;
        text-decoration: underline;
        text-decoration-color: #38bdf8;
        text-underline-offset: 2px;
      }}
      a.ticker-link:hover,
      a.ticker-link:focus {{
        color: #ffffff !important;
        background: #075985;
        border-radius: 3px;
        outline: 1px solid #38bdf8;
      }}
      td:nth-last-child(1), td:nth-last-child(2),
      th:nth-last-child(1), th:nth-last-child(2) {{
        font-weight: 600;
        color: #7dd3fc;
      }}
    </style>
    </head>
    <body>
      <h1>Stock Screener Results</h1>
      <div class="subtitle">{len(df)} companies · Click any column header to sort · Use the search box or per-column filters (Div Yield % supports &gt;, &lt;, &gt;=, &lt;=, =, and ranges like 2..5) · Scroll horizontally for all columns</div>

      {html_table}

    <script src="https://code.jquery.com/jquery-3.7.1.min.js"></script>
    <script src="https://cdn.datatables.net/1.13.8/js/jquery.dataTables.min.js"></script>
    <script src="https://cdn.datatables.net/fixedheader/3.4.0/js/dataTables.fixedHeader.min.js"></script>
    <script src="https://cdn.datatables.net/buttons/2.4.2/js/dataTables.buttons.min.js"></script>
    <script src="https://cdn.datatables.net/buttons/2.4.2/js/buttons.html5.min.js"></script>
    <script src="https://cdn.datatables.net/buttons/2.4.2/js/buttons.print.min.js"></script>
    <script>
    $(document).ready(function() {{
      function parseNumericCell(value) {{
        if (value === null || value === undefined) return NaN;
        var text = $('<div>').html(String(value)).text().trim();
        if (text === '') return NaN;
        var normalized = text.replace(/,/g, '').replace(/%/g, '');
        var number = parseFloat(normalized);
        return isNaN(number) ? NaN : number;
      }}

      function matchesNumericExpression(value, expression) {{
        if (!expression) return true;
        if (isNaN(value)) return false;

        var expr = String(expression).trim();
        if (expr === '') return true;

        var rangeMatch = expr.match(/^(-?\\d+(?:\\.\\d+)?)\\s*\\.\\.\\s*(-?\\d+(?:\\.\\d+)?)$/);
        if (rangeMatch) {{
          var minValue = parseFloat(rangeMatch[1]);
          var maxValue = parseFloat(rangeMatch[2]);
          if (isNaN(minValue) || isNaN(maxValue)) return false;
          var lower = Math.min(minValue, maxValue);
          var upper = Math.max(minValue, maxValue);
          return value >= lower && value <= upper;
        }}

        var opMatch = expr.match(/^(>=|<=|>|<|=)\\s*(-?\\d+(?:\\.\\d+)?)$/);
        if (opMatch) {{
          var operator = opMatch[1];
          var target = parseFloat(opMatch[2]);
          if (isNaN(target)) return false;
          if (operator === '>') return value > target;
          if (operator === '>=') return value >= target;
          if (operator === '<') return value < target;
          if (operator === '<=') return value <= target;
          if (operator === '=') return value === target;
          return false;
        }}

        var exactValue = parseFloat(expr);
        if (!isNaN(exactValue)) {{
          return value === exactValue;
        }}

        return false;
      }}

      // Add second header row for per-column filters
      $('#screener thead tr').clone(true).addClass('filters').appendTo('#screener thead');
      $('#screener thead tr.filters th').each(function() {{
        $(this).html('<input type="text" placeholder="Filter..." />');
      }});

      var table = $('#screener').DataTable({{
        orderCellsTop: true,
        fixedHeader: true,
        pageLength: 50,
        lengthMenu: [[10, 25, 50, -1], [10, 25, 50, "All"]],
        scrollX: true,
        scrollY: '70vh',
        scrollCollapse: true,
        order: [[37, 'desc']],          // default sort by Score LowDiv (0-based index)
        dom: 'Bfrtip',
        buttons: ['copy', 'csv', 'excel', 'print'],
        language: {{
          search: "Global search:",
          lengthMenu: "Show _MENU_ rows"
        }},
        initComplete: function() {{
          var api = this.api();
          var divYieldColIdx = -1;
          api.columns().eq(0).each(function(colIdx) {{
            var headerText = $(api.column(colIdx).header()).text().trim();
            if (headerText === 'Div Yield %') {{
              divYieldColIdx = colIdx;
              $('input', $('.filters th')[colIdx]).attr('placeholder', 'e.g. >3.0 or 2..5');
            }}
          }});

          var divYieldFilterExpression = '';
          $.fn.dataTable.ext.search.push(function(settings, data, dataIndex) {{
            if (settings.nTable.id !== 'screener') {{
              return true;
            }}
            if (divYieldColIdx === -1 || divYieldFilterExpression === '') {{
              return true;
            }}

            var value = parseNumericCell(data[divYieldColIdx]);
            return matchesNumericExpression(value, divYieldFilterExpression);
          }});

          api.columns().eq(0).each(function(colIdx) {{
            $('input', $('.filters th')[colIdx]).on('keyup change clear', function() {{
              if (colIdx === divYieldColIdx) {{
                divYieldFilterExpression = this.value.trim();
                api.draw();
                return;
              }}

              if (api.column(colIdx).search() !== this.value) {{
                api.column(colIdx).search(this.value).draw();
              }}
            }});
          }});
        }}
      }});
    }});
    </script>
    </body>
    </html>
    """

OUT_PATH.write_text(page, encoding="utf-8")
print(f"Wrote {OUT_PATH}")
print(f"Rows: {len(df)}, Columns: {len(df.columns)}")