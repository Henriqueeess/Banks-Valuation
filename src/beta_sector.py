"""Sector beta from Damodaran — the BASE beta of the project (decided 2026-12-10).

Regression betas (src/beta_diagnostics.py) are used for estimation, diagnostics and
as a cross-check; the valuation uses the Damodaran emerging-markets bank beta
because bank regression betas are imprecise (+-0.15 to 0.2) and unstable.

Banks: use the LEVERED beta as published. Debt is the raw material of a bank, so
unlevering and relevering with D/E (as for industrial firms) makes no sense.
No Blume adjustment is applied to this beta.

    python -m src.beta_sector
"""
from __future__ import annotations

import pandas as pd

from src import config

RAW = config.DATA_RAW / "damodaran"
FILES = {"emerging": "betaemerg.xls", "global": "betaGlobal.xls"}
BASE = ("emerging", "Bank (Money Center)")  # large universal banks


def parse_industry_betas(raw: pd.DataFrame) -> pd.DataFrame:
    """'Industry Averages' sheet -> industry, n_firms, beta (levered), de_ratio, unlevered_beta."""
    hdr = raw.index[raw.iloc[:, 0].astype(str).str.strip() == "Industry Name"][0]
    t = raw.iloc[hdr + 1:].copy()
    t.columns = [str(c).strip() for c in raw.iloc[hdr]]
    out = pd.DataFrame({
        "industry": t["Industry Name"].astype(str).str.strip(),
        "n_firms": pd.to_numeric(t["Number of firms"], errors="coerce"),
        "beta": pd.to_numeric(t["Beta"], errors="coerce"),
        "de_ratio": pd.to_numeric(t["D/E Ratio"], errors="coerce"),
        "unlevered_beta": pd.to_numeric(t["Unlevered beta"], errors="coerce"),
    })
    return out.dropna(subset=["beta"]).reset_index(drop=True)


def load_all() -> pd.DataFrame:
    frames = []
    for region, fname in FILES.items():
        raw = pd.read_excel(RAW / fname, sheet_name="Industry Averages", header=None)
        updated = str(raw.iloc[0, 1])[:10]
        frames.append(parse_industry_betas(raw).assign(region=region, updated=updated))
    return pd.concat(frames, ignore_index=True)


def base_beta(all_betas: pd.DataFrame) -> float:
    region, industry = BASE
    row = all_betas[(all_betas["region"] == region) & (all_betas["industry"] == industry)].iloc[0]
    return float(row["beta"])


def main() -> None:
    allb = load_all()
    banks = allb[allb["industry"].str.contains("Bank", case=False)]
    config.DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    banks.to_parquet(config.DATA_PROCESSED / "beta_damodaran.parquet", index=False)
    print(banks[["region", "industry", "n_firms", "beta", "de_ratio", "updated"]].to_string(index=False))
    print(f"\nBase beta (project): {BASE[1]}, {BASE[0]} = {base_beta(allb):.3f}")


if __name__ == "__main__":
    main()
