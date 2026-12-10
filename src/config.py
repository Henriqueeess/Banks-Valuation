"""Central configuration: banks, period, paths and (provisional) Ke assumptions."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
OUTPUTS = ROOT / "outputs"
FIGURES = OUTPUTS / "figures"

START_YEAR = 2010
END_YEAR = 2025
VALUATION_DATE = "2025-12-31"

BANKS = [
    {"name": "Itaú Unibanco",   "ticker": "ITUB4.SA",  "ticker_on": "ITUB3.SA", "cnpj": "60.872.504/0001-23"},
    {"name": "Bradesco",        "ticker": "BBDC4.SA",  "ticker_on": "BBDC3.SA", "cnpj": "60.746.948/0001-12"},
    {"name": "Banco do Brasil", "ticker": "BBAS3.SA",  "cnpj": "00.000.000/0001-91"},
    {"name": "Santander BR",    "ticker": "SANB11.SA", "ticker_on": "SANB3.SA", "ticker_pn": "SANB4.SA",
     "cnpj": "90.400.888/0001-42", "shares_per_unit": 2},  # unit = 1 ON + 1 PN
]
MARKET_INDEX = "^BVSP"

# ── Cost of equity (CAPM) ─────────────────────────────────────────────
# PROVISIONAL values (week 1). To be replaced in week 3 by sourced and
# dated inputs: NTN-B long real yield + Focus inflation (Option B) or
# UST 10y + country risk (Option A); Damodaran ERP. See README/Method.
# Country risk must be counted ONCE (either in Rf or in ERP, never both).
# Rf (decided 2026-12-09): Option B — long NTN-B real yield combined with Focus
# expected inflation via Fisher. Option A (UST + country risk) is a sensitivity.
RF_TARGET_MATURITY_YEARS = 10  # NTN-B maturity closest to this horizon

KE_ASSUMPTIONS = {
    "rf_nominal_brl": 0.130,   # fallback only; Rf now comes from src/rf.py
    # ERP: mature-market implied premium (Damodaran, S&P 500 at each year-end) — src/erp.py.
    # No country risk premium is added: it is already inside the NTN-B yield (Rf, Option B).
    "beta_window_years": 5,    # weekly returns, rolling window
    "blume_adjust": True,      # beta_adj = 0.67*beta + 0.33*1
}


# ── Ajustes da base de patrimônio (decisão 02, 2026-12-10: valor sobre PL e ROE ex-ágio) ──
# Ágio (goodwill) fixo, sem crescer. Santander: linha "Goodwill" do BPA da CVM.
# Demais bancos não abrem o ágio no BPA (fica em Intangíveis/Investimentos): ESTIMATIVA a partir
# das conciliações BRGAAP→IFRS dos releases de 4T25 (Itaú: reversão de amortização de ágio +R$ 5,3 bi
# sobre ágio BRGAAP de R$ 0,7 bi; Bradesco: ajuste de ágio +R$ 5,0 bi sobre ágio BRGAAP de R$ 4,1 bi;
# BB: não amortiza ágio e o ágio sobre investimentos é imaterial).
GOODWILL_MANUAL = {"Itaú Unibanco": 6.0e9, "Bradesco": 9.0e9, "Banco do Brasil": 0.0}
# Instrumento híbrido de dívida (IECP) do BB dentro do PL dos controladores: não pertence ao acionista ordinário.
HYBRID_IN_EQUITY = {"Banco do Brasil": {2024: 5.1e9, 2025: 4.1e9}}
# ROE recorrente/ajustado de 2025 divulgado pelos bancos (início do cenário otimista). Santander: o ROE
# recorrente é sobre PL BRGAAP (sem ágio) e não é comparável ao PL IFRS -> não usado.
ROE_RECURRING_2025 = {"Itaú Unibanco": 0.234, "Bradesco": 0.152, "Banco do Brasil": 0.114, "Santander BR": None}

# ── Modelo Excess Return ──
ROE_LP_WINDOW_YEARS = 10      # ROE de longo prazo = média do ROE contábil ex-ágio dos últimos 10 anos
EXPLICIT_YEARS = 5            # convergência linear do ROE até o ROE_LP
SCENARIOS = {                 # deltas sobre o caso-base (definidos ANTES de ver resultados)
    "pessimista": {"d_ke": +0.015, "d_roe_lp": -0.03, "g": 0.035, "roe0": "contabil"},
    "base":       {"d_ke": 0.0,    "d_roe_lp": 0.0,   "g": 0.05,  "roe0": "contabil"},
    "otimista":   {"d_ke": -0.010, "d_roe_lp": +0.02, "g": 0.06,  "roe0": "recorrente"},
}
