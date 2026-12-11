# Brazilian Bank Valuation — Excess Return Model (v2)

[![Português](https://img.shields.io/badge/idioma-Português-lightgrey)](README.md) [![English](https://img.shields.io/badge/language-English-009c3b)](README.en.md)

> **Not investment advice.** Academic and portfolio project.
> Full report (Portuguese): [`docs/relatorio_final.md`](docs/relatorio_final.md)

Valuation of the four largest listed banks in Brazil — Itaú Unibanco (ITUB4), Bradesco (BBDC4), Banco do Brasil (BBAS3) and Santander Brasil (SANB11) — over 2010–2025, with a valuation date of 31 December 2025.

## Question
A high ROE does not make a bank expensive or cheap; what matters is the spread over the cost of equity. Version 1 measured the historical ROE − Ke spread. Version 2 turns it into a full valuation: model value vs. market value, scenarios, sensitivities, and the long-run ROE that the market price implies.

## Why not a DCF?
For a bank, debt (deposits and funding) is an operating input, regulatory capital limits reinvestment, and free cash flow is hard to define. Equity-based models (Excess Return / Residual Income) are the standard for financial institutions.

## Data
| Data | Source |
|---|---|
| Net income, equity, assets, income statement, goodwill (annual filings) | CVM open data (DFP, IFRS consolidated, controlling shareholders) |
| Selic and IPCA | BCB SGS (series 432 and 433) |
| Implied ERP (S&P 500) and country risk | Damodaran (`histimpl.xls`, `ctryprem.xlsx`) |
| NTN-B (real yield) | Tesouro Transparente — Tesouro Direto rates |
| Expected IPCA | BCB Focus (Olinda, annual median) |
| Prices and IBOV | Yahoo Finance (`yfinance`), checked against the official B3 price file (COTAHIST) |
| US 10-year yield and US breakeven inflation | FRED (`DGS10`, `T10YIE`) — Option A sensitivity only |
| Sector betas | Damodaran (`betaemerg.xls`, `betaGlobal.xls`) |

## Data reliability
All data comes from official sources (CVM, BCB, Treasury, Damodaran) and goes through cross-checks in the code:
- **Equity and net income:** equity comes from the balance sheet and net income from the income statement (controlling-shareholder line); net income is checked against the statement of changes in equity (DMPL).
- **Dividends (DMPL):** CVM sometimes publishes total equity in columns with swapped labels, so the right column is identified **by value** (it must match the balance sheet). Years in which the DMPL does not roll forward internally are flagged and **excluded** from averages (`outputs/data_quality_distributions.csv`). A CVM file artifact that deducts distributions twice (Banco do Brasil, 2022) is detected and handled by an explicit rule.
- **Shares:** CVM reports units for some banks and thousands for others; the scale is fixed by requiring a plausible book value per share (R$ 1–200).
- **Prices:** close **not adjusted for dividends**, on the last trading day up to 31/12/2025; identical to the official B3 file for all four banks.
- **Cross-check with investor-relations reports:** 2025 net income, equity, dividends and shares of the four banks match the official reports (up to rounding).
- **Market value:** by share class (common × common price + preferred × preferred price), using CVM outstanding shares.

## Methodology
- **ROE** = net income attributable to controlling shareholders / controlling equity at the start of the year.
- **Risk-free rate (Option B, decided 09/12/2026)** = (1 + real yield of the ~10-year NTN-B) × (1 + Focus expected IPCA) − 1 (Fisher equation). Country risk is already inside the NTN-B yield and is **not** added again to the ERP. Option A (T-bond + country risk) is computed as a sensitivity.
- **Cost of equity (CAPM, ex-ante)** = Rf + β × ERP.
- **Beta (decided 10/12/2026):** the valuation **base is the Damodaran sector beta** (emerging-market banks, *Money Center*, 0.59, no Blume adjustment and no relevering). The regression beta (weekly, 5 years) is kept for estimation, econometric diagnostics (`src/beta_diagnostics.py`) and cross-checking.
- **ERP (decided 10/12/2026)** = implied S&P 500 premium at each year-end (Damodaran), used as a **mature-market** premium. Country risk is not added: it is already in the Rf (NTN-B). Brazil's country risk (3.24%, Ba1) is kept only for the Option A sensitivity.
- **Equity base (decision 02, 10/12/2026): equity and ROE ex-goodwill.** If equity grows at g, goodwill would grow with it, which makes no sense. Goodwill is held fixed and the valuation is done on equity ex-goodwill (`src/basis.py`). Santander: R$ 27.8 bn from the CVM *Goodwill* line. Itaú (~R$ 6 bn) and Bradesco (~R$ 9 bn): **estimates** from the BRGAAP→IFRS reconciliations in the earnings releases; Banco do Brasil: immaterial. Banco do Brasil also has ~R$ 4.1 bn of a hybrid capital instrument (IECP) inside equity, which is deducted.
- **Excess Return (`src/excess_return.py`):** Value = PL₀ + Σ (ROEₜ − Ke)·PLₜ₋₁/(1+Ke)ᵗ + TV/(1+Ke)ᴺ, with TV = (ROE_LR − Ke)·PL_N/(Ke − g). ROE converges linearly over 5 years from the 2025 accounting ROE ex-goodwill to ROE_LR; derived payout = 1 − g/ROE (equity grows exactly at g). **ROE_LR = average of the last 10 years of each bank's accounting ROE ex-goodwill** (rule fixed before seeing the results).
- **Scenarios:** base (g = 5%), pessimistic (Ke +1.5 p.p., ROE_LR −3 p.p., g = 3.5%) and optimistic (Ke −1.0 p.p., ROE_LR +2 p.p., g = 6%, starting from the recurring ROE reported by the bank). Ke × g and ROE_LR × g sensitivities and the ROE_LR implied by the market price are written to `outputs/`.
- **Ke sensitivity (`src/ke_option_a.py`, `src/ke_sensitivity.py`):** Option A = US 10-year yield (FRED, 4.18%) + β × (ERP 4.23% + country risk 3.24%), converted to BRL by inflation parity (expected IPCA 3.5% vs. US breakeven 2.25%). With the sector beta, Ke(A) = 9.9% vs. 13.6% for Option B: Option A does not capture Brazil's high real rate (and multiplying country risk by a 0.59 beta cuts it to 1.9%), so it is **not** the base. Value is recomputed under Option A and B, sector beta and regression beta (`outputs/ke_sensitivity.csv`).
- **Goodwill sensitivity (`src/goodwill_sensitivity.py`):** varying the estimated goodwill of Itaú (R$ 0–12 bn) and Bradesco (R$ 0–18 bn) changes the base-case value by at most ±2.4% (Itaú) and ±6% (Bradesco); for Banco do Brasil (R$ 0–3 bn) the change is ≤ 1.1%.
- **DMPL reconciliation (Banco do Brasil 2022):** the CVM file deducts distributions and hybrid-instrument interest twice in the closing balance. Rule: if the roll-forward residual equals −(distributions) and closing balance + distributions equals balance-sheet equity (±1%), the year is flagged `cvm_double_deduction` and the movement lines are accepted. 59 of 64 bank-years pass; the remaining 5 are Santander.
- **DuPont (`src/dupont.py`):** ROE = controlling share × consolidated ROA × leverage, all on start-of-year balances (exact identity, error < 1e-16). ROA is split into gross margin, other operating items and tax, as % of assets. It uses the CVM income statement and balance sheet (IFRS, same base as the model); the income-statement sub-accounts are not comparable across banks (Itaú books fees in 3.01 and provisions in 3.02), so only first-level lines are used.
- **Market value by class:** common × common price + preferred × preferred price (applying the preferred price to all shares overstates Itaú by 3.7% and Bradesco by 7.1%).

## Results (31/12/2025)
Full report (Portuguese): [`docs/relatorio_final.md`](docs/relatorio_final.md).

| Bank | Model value ÷ market (pessimistic / base / optimistic) | Long-run ROE implied by the price | Bank's own 10-year average |
|---|---|---|---|
| Itaú | 0.60× / 0.85× / 1.18× | 23.2% | 20.1% |
| Bradesco | 0.76× / 1.13× / 1.60× | 13.9% | 15.3% |
| Banco do Brasil | 0.87× / 1.38× / 2.11× | 11.3% | 13.9% |
| Santander | 0.74× / 1.10× / 1.54× | 16.4% | 17.7% |

How to read it: the most solid result is not the upside but the long-run ROE the price embeds. The market pays a quality premium for Itaú (above its own average) and prices the other three below their averages. The base-case upside of Bradesco (+13%) and Santander (+10%) depends on accepting a 13.6% Ke: with the regression beta (Ke of 15.1%–15.6%) it becomes downside. Santander's upside also falls to about −1% if the 10-year ROE average is rescaled to today's goodwill share.

![Model value ÷ market](outputs/figures/football_field.png)
![ROE ex-goodwill and trajectory](outputs/figures/roe_trajetoria.png)
![Ke × g sensitivity](outputs/figures/sensibilidade_ke_g.png)
![Ke methods](outputs/figures/ke_metodos.png)

## Project structure
```
src/
  config.py      banks, period, paths and assumptions
  fetch.py       raw data -> data/raw/*.parquet
  transform.py   CVM cleaning -> data/processed/fundamentals.parquet
  erp.py         mature-market ERP (Damodaran) -> data/processed/erp.parquet
  beta_sector.py Damodaran sector beta (valuation base)
  beta_diagnostics.py econometric tests of the regression beta
  basis.py       ex-goodwill/hybrid base, ROE_LR and market value by class
  dupont.py      ROE decomposition (CVM income statement and balance sheet)
  goodwill_sensitivity.py sensitivity to estimated goodwill
  ke_option_a.py Ke under Option A (sensitivity)
  ke_sensitivity.py value under 4 Ke variants
  excess_return.py Excess Return model, scenarios and sensitivities
  inputs.py      valuation inputs (equity, payout, shares, price, market P/B)
  rf.py          risk-free rate (NTN-B + Focus) -> data/processed/rf.parquet
  model.py       beta, Ke, spread -> data/processed/ke_spread.parquet
  plots.py       report charts (football field, ROE, heat maps, Ke methods)
  report.py      historical ROE − Ke spread -> outputs/ke_spread.csv
  diagnose.py    data coverage diagnostic
tests/           pytest
legacy/          v1 script (kept for reference)
```

## How to run
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py              # fetch -> transform -> model -> report
python -m src.diagnose     # year × bank coverage
pytest                     # 56 tests; contract tests on real data are skipped if the pipeline has not run
pytest --cov=src           # coverage
```

## Roadmap
- [x] Repository restructuring, Parquet layers and tests
- [x] Fix: net income double counting; Ke computed with realized IBOV return
- [x] Fix: Bradesco/BB/Santander with no data after 2019 (equity moved from account 2.08 to 2.07 in 2020)
- [x] BRL risk-free rate: NTN-B + Focus (Option B), 2010–2025 series
- [x] Mature-market ERP (Damodaran), no double counting of country risk
- [x] Econometric diagnostics of beta and Damodaran sector beta as the base
- [x] Option A as a sensitivity (UST + country risk)
- [x] Excess Return valuation, value per share and upside/downside
- [x] Model vs. market P/B, scenarios and Ke × g and ROE_LR × g sensitivities
- [x] ROE decomposition (DuPont, CVM income statement/balance sheet)
- [x] Charts and final report
- [x] English README

## Limitations
- Ke dominates the result: the regression beta (Ke of 15.1%–15.6%) turns the moderate upside of Bradesco and Santander into downside. Ke is the same for all four banks (sector beta).
- The long-run ROE rule (10-year average ex-goodwill) weighs heavily, especially for Santander.
- Itaú and Bradesco goodwill is estimated; Banco do Brasil goodwill is not confirmed.
- Regression betas of banks are unstable (state control at BB, Bradesco's 2023 crisis).
- Data is IFRS (CVM), not COSIF; the model's ROE is accounting ROE, not the recurring ROE the banks report.
- Details and figures are in the [final report](docs/relatorio_final.md). Academic exercise, not investment advice.
