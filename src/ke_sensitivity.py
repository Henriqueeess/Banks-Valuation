"""Sensibilidade do valor ao método do Ke: Opção B × Opção A, beta setorial × beta de regressão.

Caso-base do Excess Return (g = 5%, ROE_LP = média de 10 anos) com o Ke trocado; todo o resto igual.

    python -m src.ke_sensitivity
"""
from __future__ import annotations

import pandas as pd

from src import config
from src.excess_return import excess_return_value, scenario_inputs
from src.ke_option_a import ke_option_a


def run() -> pd.DataFrame:
    basis = pd.read_parquet(config.DATA_PROCESSED / "basis.parquet")
    k = pd.read_parquet(config.DATA_PROCESSED / "ke_spread.parquet").query("year == @config.END_YEAR").set_index("bank")
    rows = []
    for _, r in basis.iterrows():
        kb = k.loc[r["bank"]]
        base = scenario_inputs(r, "base", float(kb["ke_sector"]))
        variants = {
            "B setorial (base)": float(kb["ke_sector"]),
            "B regressão": float(kb["ke"]),
            "A setorial": ke_option_a(float(kb["beta_sector"]))["ke_brl"],
            "A regressão": ke_option_a(float(kb["beta"]))["ke_brl"],
        }
        v_base = None
        for name, ke in variants.items():
            v = excess_return_value(r["equity_adj"], base["roe0"], base["roe_lp"], ke, base["g"])["value"]
            v_base = v if v_base is None else v_base
            rows.append({"bank": r["bank"], "variant": name, "ke": ke, "d_ke_pp": (ke - variants["B setorial (base)"]) * 100,
                         "value": v, "value_per_unit": v / r["shares"] * r["per_unit"],
                         "d_value_pct": v / v_base - 1, "upside": v / r["mcap_class"] - 1,
                         "pb_model": v / r["equity_adj"]})
    return pd.DataFrame(rows)


def main() -> None:
    out = run()
    out.to_csv(config.OUTPUTS / "ke_sensitivity.csv", index=False)
    show = out.assign(value=out["value"] / 1e9)
    with pd.option_context("display.width", 220, "display.float_format", "{:.3f}".format):
        print(show.to_string(index=False))


if __name__ == "__main__":
    main()
