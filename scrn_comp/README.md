# Screener Comparison

# TODO
+ [x] Get filenames consistent
+ [x] Get field consistent in screeners
+ [ ] Start Parsing Data


Step 1: Cleanup input files into single csv
- files in input path: /home/dev/stock/scrn_comp/input

## 1. filenames:

```text
v01_typ_siz_moat_div_addn
 │   |   │   │    │   │
 │   |   │   │    │   +-- 6. [extra] Additional filters ("roe", "prof_solv", "def", or "-")
 │   |   │   │    +------ 5. [div]   Dividend yield filter ("lowDv, < 2%>", "higDv > 2%", or "anyDv")
 │   |   │   +----------- 4. [moat]  Economic moat ("widM", "narM", or "anyM")
 │   |   +--------------- 3. [siz]   Market cap size ("smlS", "medS", "lrgS", or "anyS")
 │   +------------------- 2. [typ]   Type of Sceener, (ratio, score, defen, loDiv, hiDiv)
 +----------------------- 1. [v##]   'v'=value, Zero-padded sequential number ("01"–"08")
```

| Filename | Type | Size | Moat | Div | Additional Criteria |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `v01_ratio_smlS_anyM_anyDv               ` | 'ratio' | `medS` | `anyM` | `anyDv` | mid-cap w/ good ratios |
| `v02_ratio_medS_anyM_anyDv               ` | 'ratio' | 'smlS' | `anyM` | `anyDv` | small-cap w/ good ratios |
| `v03_ratio_lrgS_anyM_anyDv               ` | 'ratio' | `lrgS` | `anyM` | `anyDv` | large-cap w/ good ratios |
| `v04_divid_anyS_anyM_lowDv_roe           ` | 'divid' | `anyS` | `anyM` | `lowDv` | low div compounder for taxible account, high ROE/ROIC |
| `v05_score_anyS_widM_anyDv_high_prof_solv` | 'score' | `anyS` | `widM` | `anyDv` | high profitability & solvency |
| `v06_score_anyS_widM_lowDv_roe           ` | 'score' | `anyS` | `widM` | `lowDv` | high ROE |
| `v07_proft_anyS_narM_anyDv_solv          ` | 'proft' | `anyS` | `narM` | `anyDv` | high profitability & solvency |
| `v08_defen_anyS_widM_anyDv               ` | 'defen' | `anyS` | `widM` | `anyDv` | defensive sector / low-beta stocks |
| `v09_divid_anyS_anyM_higDv_roe           ` | 'divid' | `anyS` | `anyM` | `higDv` | high div compounder for taxible account |

ref sizes:
`smlS` ($300M–$2B) 
`medS` ($2B–$10B)
`lrgS` (> $10B)

## 2. field names:

| checklist | screener_name | var_name |
 :--- | :--- | :---: |
| `x x x x x x X X _ `| `Company` | `company` |
| `x x x x x x X X _ `| `Ticker` | `ticker` |
| `x x x x x x X X _ `| `Market Cap` | `market_cap` |
| `x x x x x x X X _ `| `Last Price` | `last_price` |
| `x x x x x x X X _ `| `Price Change` | `price_change` |
| `x x x x x x X X _ `| `Mispricing` | `mispricing` |
| `x x x x x x X X _ `| `P/E` | `p_e_current` |
| `x x x x x x X X _ `| `P/E 1-Y Forward` | `p_e_forward` |
| `x x x x x x X X _ `| `Solvency Score` | `solvency_score` |
| `x x x x x x X X _ `| `Debt to Equity` | `debt_to_equity` |
| `x x x x x x X X _ `| `Current Ratio` | `current_ratio` |
| `x x x x x x X X _ `| `Profitability Score` | `profitability_score` |
| `x x x x x x X X _ `| `ROE` | `roe` |
| `x x x x x x X X _ `| `ROIC` | `roic` |
| `x x x x x x X X _ `| `Net Margin` | `net_margin_current` |
| `x x x x x x X X _ `| `Net Margin 3Y Average` | `net_margin_3yr_avg` |
| `x x x x x x X X _ `| `FCF Margin` | `fcf_margin` |
| `x x x x x x X X _ `| `EPS (Diluted) 1-Y Est. CAGR` | `eps_diluted_1yr` |
| `x x x x x x X X _ `| `EPS (Diluted) 3-Y CAGR` | `eps_diluted_3yr` |
| `x x x x x x X X _ `| `Share Buyback Yield` | `share_buyback_yield` |
| `x x x x x x X X _ `| `Dividend Yield` | `dividend_yield` |
| `x x x x x x X X _ `| `Economic Moat` | `economic_moat` |
