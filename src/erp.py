"""Equity risk premium (ERP) — Damodaran, mature market.

Decision (2026-12-10): ERP = implied premium of the S&P 500 at each year-end
(Damodaran, 'Implied ERP (FCFE)'), used as the MATURE-market premium.
Because Rf is the NTN-B (Option B), which already carries Brazil's sovereign
risk, NO country risk premium is added here — otherwise Brazil risk would be
counted twice and Ke overstated.

The Brazil CRP is stored only for the Option A sensitivity (UST + CRP).

    python -m src.erp
"""
from __future__ import annotations

import pandas as pd

from src import config

RAW = config.DATA_RAW / "damodaran"


def parse_histimpl(raw: pd.DataFrame) -> pd.DataFrame:
    """Year-end implied ERP table -> columns: year, tbond, erp_mature."""
    hdr = raw.index[raw.iloc[:, 0].astype(str).str.strip() == "Year"][0]
    t = raw.iloc[hdr + 1:].copy()
    t.columns = raw.iloc[hdr].tolist()
    t = t[pd.to_numeric(t["Year"], errors="coerce").notna()]
    out = pd.DataFrame({
        "year": t["Year"].astype(int),
        "tbond": pd.to_numeric(t["T.Bond Rate"], errors="coerce"),
        "erp_mature": pd.to_numeric(t["Implied ERP (FCFE)"], errors="coerce"),
    })
    return out.dropna(subset=["erp_mature"]).reset_index(drop=True)


def parse_brazil_crp(raw: pd.DataFrame) -> dict:
    """Brazil row of 'ERPs by country' (rating-based and CDS-based CRP)."""
    row = raw[raw.iloc[:, 0].astype(str).str.strip() == "Brazil"].iloc[0]
    return {"moodys": str(row.iloc[2]), "default_spread": float(row.iloc[3]),
            "total_erp_rating": float(row.iloc[4]), "crp_rating": float(row.iloc[5]),
            "crp_cds": float(row.iloc[8]), "updated": str(raw.iloc[1, 1])[:10]}


def main() -> None:
    hist = parse_histimpl(pd.read_excel(RAW / "histimpl.xls", sheet_name=0, header=None))
    erp = hist[hist["year"].between(config.START_YEAR, config.END_YEAR)][["year", "erp_mature"]]
    crp = parse_brazil_crp(pd.read_excel(RAW / "ctryprem.xlsx", sheet_name="ERPs by country", header=None))
    config.DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    erp.to_parquet(config.DATA_PROCESSED / "erp.parquet", index=False)
    pd.DataFrame([crp]).to_parquet(config.DATA_PROCESSED / "brazil_crp.parquet", index=False)
    print(erp.assign(erp_mature=erp["erp_mature"].map("{:.2%}".format)).to_string(index=False))
    print(f"\nBrazil ({crp['moodys']}): CRP {crp['crp_rating']:.2%} (rating) / {crp['crp_cds']:.2%} (CDS) "
          f"— Damodaran update {crp['updated']}. Not added to Ke (Option B).")


if __name__ == "__main__":
    main()
