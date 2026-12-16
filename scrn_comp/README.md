# Screener Comparison

# TODO
+ [x] Get filenames consistent
+ [ ] Get field consistent in screeners


Step 1: Cleanup input files into single csv
- files in input path: /home/dev/stock/scrn_comp/input

## filenames:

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
| `v02_ratio_medS_anyM_anyDv               ` | 'ratio' | `medS` | `anyM` | `anyDv` | mid-cap w/ good ratios |
| `v01_ratio_smlS_anyM_anyDv               ` | 'ratio' | 'smlS' | `anyM` | `anyDv` | small-cap w/ good ratios |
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

## field names:

### company_info:
- [x] company_name  (default)
- [x] ticker        (default)
- [x] market_cap

### current_value:
- [x] last_price
- [x] price_return
- [x] intrinsic_value (included mispricing)
- [x] pe_ratio (current)
- [x] pe_forward (1 year)

### solvency_related:
- [x] solv_score
- [x] debt_to_equity
- [x] current_ratio

### profitability:
- [ ] prof_score
- [ ] roe
- [ ] roic
- [ ] net_margin
- [ ] net_margin_3yr

## misc:
- [ ] ecom_moat
- [ ] div_yield
