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
    {"name": "Itaú Unibanco",   "ticker": "ITUB4.SA",  "cnpj": "60.872.504/0001-23"},
    {"name": "Bradesco",        "ticker": "BBDC4.SA",  "cnpj": "60.746.948/0001-12"},
    {"name": "Banco do Brasil", "ticker": "BBAS3.SA",  "cnpj": "00.000.000/0001-91"},
    {"name": "Santander BR",    "ticker": "SANB11.SA", "cnpj": "90.400.888/0001-42", "shares_per_unit": 2},  # unit = 1 ON + 1 PN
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
