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
- The program should cycle through all the screener input data and verify all the field names

| screener_name | var_name |
| :--- | :---: |
| `Company` | `company` |
| `Ticker` | `ticker` |
| `Market Cap` | `market_cap` |
| `Last Price` | `last_price` |
| `Price Change` | `price_change` |
| `Mispricing` | `mispricing` |
| `P/E` | `p_e_current` |
| `P/E 1-Y Forward` | `p_e_forward` |
| `Solvency Score` | `solvency_score` |
| `Debt to Equity` | `debt_to_equity` |
| `Current Ratio` | `current_ratio` |
| `Profitability Score` | `profitability_score` |
| `ROE` | `roe` |
| `ROIC` | `roic` |
| `Net Margin` | `net_margin_current` |
| `Net Margin 3Y Average` | `net_margin_3yr_avg` |
| `FCF Margin` | `fcf_margin` |
| `EPS (Diluted) 1-Y Est. CAGR` | `eps_diluted_1yr` |
| `EPS (Diluted) 3-Y CAGR` | `eps_diluted_3yr` |
| `Share Buyback Yield` | `share_buyback_yield` |
| `Dividend Yield` | `dividend_yield` |
| `Economic Moat` | `economic_moat` |

## 3. read / parse data:
