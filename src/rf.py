"""Risk-free rate in BRL — Option B (decided 2026-12-09).

    Rf_nominal = (1 + NTN-B real yield) x (1 + expected IPCA) - 1      (Fisher)

* NTN-B real yield: IPCA-linked Tesouro bond whose maturity is closest to
  `RF_TARGET_MATURITY_YEARS`, on the last trading day <= the reference date.
* Expected IPCA: Focus median for the FURTHEST reference year available on the
  last Focus date <= the reference date (Focus only looks ~4-5 years ahead, so
  this is a proxy for long-run inflation — a documented limitation).

Country risk is already inside the NTN-B yield: do NOT add it again to the ERP.

    python -m src.rf
"""
from __future__ import annotations

import pandas as pd

from src import config


def fisher(real: float, inflation: float) -> float:
    """Nominal rate from real rate and expected inflation (decimals)."""
    return (1 + real) * (1 + inflation) - 1


def ntnb_real_yield(ntnb: pd.DataFrame, date: pd.Timestamp, target_years: float) -> tuple[float, pd.Timestamp]:
    """Real yield (decimal) of the NTN-B with maturity closest to target_years."""
    day = ntnb.loc[ntnb["data_base"] <= date, "data_base"].max()
    d = ntnb[ntnb["data_base"] == day].copy()
    d["years"] = (d["vencimento"] - day).dt.days / 365.25
    d = d[d["years"] > 3]  # ignore short bonds
    row = d.iloc[(d["years"] - target_years).abs().argsort()].iloc[0]
    return float(row["taxa_compra"]) / 100, row["vencimento"]


def expected_inflation(focus: pd.DataFrame, date: pd.Timestamp) -> tuple[float, int]:
    """Focus median IPCA (decimal) for the furthest year, on the last Focus date <= date."""
    day = focus.loc[focus["Data"] <= date, "Data"].max()
    f = focus[focus["Data"] == day]
    row = f.sort_values("DataReferencia").iloc[-1]
    return float(row["Mediana"]) / 100, int(row["DataReferencia"])


def rf_at(date, ntnb: pd.DataFrame, focus: pd.DataFrame,
          target_years: float = config.RF_TARGET_MATURITY_YEARS) -> dict:
    date = pd.Timestamp(date)
    real, venc = ntnb_real_yield(ntnb, date, target_years)
    pi, ref_year = expected_inflation(focus, date)
    return {"date": date, "ntnb_real": real, "ntnb_maturity": venc.year,
            "ipca_expected": pi, "ipca_ref_year": ref_year, "rf_nominal": fisher(real, pi)}


def build_rf_series() -> pd.DataFrame:
    ntnb = pd.read_parquet(config.DATA_RAW / "tesouro" / "ntnb.parquet")
    focus = pd.read_parquet(config.DATA_RAW / "bcb" / "focus_ipca.parquet")
    dates = [f"{y}-12-31" for y in range(config.START_YEAR, config.END_YEAR + 1)]
    dates.append(str(min(ntnb["data_base"].max(), focus["Data"].max()).date()))  # latest available
    rows = []
    for d in dates:
        try:
            rows.append(rf_at(d, ntnb, focus))
        except (IndexError, ValueError):
            print(f"  [WARN] no data for {d}")
    df = pd.DataFrame(rows)
    df["year"] = df["date"].dt.year
    return df


def main() -> None:
    df = build_rf_series()
    config.DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    df.to_parquet(config.DATA_PROCESSED / "rf.parquet", index=False)
    show = df.assign(**{c: df[c].map("{:.2%}".format) for c in ["ntnb_real", "ipca_expected", "rf_nominal"]})
    print(show[["date", "ntnb_maturity", "ntnb_real", "ipca_ref_year", "ipca_expected", "rf_nominal"]].to_string(index=False))


if __name__ == "__main__":
    main()
