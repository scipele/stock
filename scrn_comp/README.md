# Screener Comparison

Step 1: Cleanup input files into single csv
- files in input path: /home/dev/stock/scrn_comp/input

## filenames:

```text
v01_siz_moet_div_addn
│ │  │   │    │    │
│ │  │   │    │    +--- [extra] Additional filters ("roe", "prof_solv", "def", or "-")
│ │  │   │    +-------- [div]   Dividend yield filter ("low", "high", or "-")
│ │  │   +------------- [moat]  Economic moat ("wid", "nar", or "any")
│ │  +----------------- [sz]    Market cap size ("sm", "md", "lg", or "all")
│ +-------------------- [##]    Zero-padded sequential number ("01"–"08")
+---------------------- [v]     Prefix indicating Intrinsic Value > Current Price (Undervalued)
```

| Filename | Size | Moat | Div | Additional Criteria |
| :--- | :---: | :---: | :---: | :--- |
| `v01_sml_all_any_-` | `sm` ($300M–$2B) | `all` | `-` | Standard small-cap screen |
| `v02_mid_all_any_-` | `md` ($2B–$10B) | `all` | `-` | Standard mid-cap screen |
| `v03_lrg_all_any_-` | `lg` (> $10B) | `all` | `-` | Standard large-cap screen |
| `v04_all_all_low_roe` | `all` | `all` | `low` | High ROE |
| `v05_all_wid_any_prof_solv` | `all` | `wmoat` | `-` | High profitability & solvency |
| `v06_all_wid_low_roe` | `all` | `wmoat` | `low` | High ROE |
| `v07_all_nar_any_prof_solv` | `all` | `nmoat` | `-` | High profitability & solvency |
| `v08_all_all_any_def` | `all` | `all` | `-` | Defensive sector / low-beta stocks |

## field names:

### company_info:
- company_name  (default)
- ticker        (default)
- market_cap

### current_value:
- last_price
- price_change
- intrinsic_value (included mispricing)
- pe_ratio (current)
- pe_forward (1 year)

### solvency_related:
- solv_score
- debt_to_equity
- current_ratio

### profitability:
- prof_score
- roe
- roic
- net_margin
- net_margin_3yr

## misc:
- ecom_moat
- div_yield
