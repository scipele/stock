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

html_table = df.to_html(
    index=False,
    classes="display compact nowrap",
    table_id="screener",
    border=0,
    na_rep="",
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
  td:nth-last-child(1), td:nth-last-child(2),
  th:nth-last-child(1), th:nth-last-child(2) {{
    font-weight: 600;
    color: #7dd3fc;
  }}
</style>
</head>
<body>
  <h1>Stock Screener Results</h1>
  <div class="subtitle">{len(df)} companies · Click any column header to sort · Use the search box or per-column filters · Scroll horizontally for all columns</div>

  {html_table}

<script src="https://code.jquery.com/jquery-3.7.1.min.js"></script>
<script src="https://cdn.datatables.net/1.13.8/js/jquery.dataTables.min.js"></script>
<script src="https://cdn.datatables.net/fixedheader/3.4.0/js/dataTables.fixedHeader.min.js"></script>
<script src="https://cdn.datatables.net/buttons/2.4.2/js/dataTables.buttons.min.js"></script>
<script src="https://cdn.datatables.net/buttons/2.4.2/js/buttons.html5.min.js"></script>
<script src="https://cdn.datatables.net/buttons/2.4.2/js/buttons.print.min.js"></script>
<script>
$(document).ready(function() {{
  // Add second header row for per-column filters
  $('#screener thead tr').clone(true).addClass('filters').appendTo('#screener thead');
  $('#screener thead tr.filters th').each(function() {{
    $(this).html('<input type="text" placeholder="Filter..." />');
  }});

  var table = $('#screener').DataTable({{
    orderCellsTop: true,
    fixedHeader: true,
    pageLength: 25,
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
      api.columns().eq(0).each(function(colIdx) {{
        $('input', $('.filters th')[colIdx]).on('keyup change clear', function() {{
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