"""DuPont do ROE a partir da DRE e do BPA da CVM (mesma base IFRS consolidada do modelo).

Identidade exata, tudo sobre saldos do INÍCIO do ano (a mesma base do ROE do modelo):

    ROE = (LL_controladores / LL_consolidado) × (LL_consolidado / Ativo_ini) × (Ativo_ini / PL_controladores_ini)
          participação dos      ROA consolidado                                alavancagem
          controladores

    ROA = margem bruta + outras receitas/despesas + imposto + outros       (todos em % do ativo inicial)
          3.03/A         3.04/A          3.06/A         (descontinuadas e participações estatutárias)

Os subgrupos da DRE (provisões, tarifas, pessoal) mudam de conta entre bancos e anos (o Itaú põe tarifas
em 3.01 e provisões em 3.02; os outros põem em 3.04), por isso a decomposição usa só as linhas de 1º nível,
que são comparáveis.

    python -m src.dupont
"""
from __future__ import annotations

import pandas as pd

from src import config
from src.transform import _last_year_only, _load


def _level1(dre: pd.DataFrame) -> pd.DataFrame:
    df = _last_year_only(dre)
    df = df[df["CD_CONTA"].isin(["3.03", "3.04", "3.05", "3.06", "3.08", "3.09", "3.10", "3.11"])]
    w = df.pivot_table(index=["CNPJ_CIA", "year"], columns="CD_CONTA", values="value", aggfunc="first").fillna(0.0)
    ni_cons = w["3.11"].where(w["3.11"] != 0, w["3.09"]) if "3.11" in w else w["3.09"]
    return pd.DataFrame({"gross": w["3.03"], "other_op": w["3.04"], "ebt": w["3.05"], "tax": w["3.06"],
                         "ni_cons": ni_cons}).reset_index()


def _assets(bpa: pd.DataFrame) -> pd.DataFrame:
    df = _last_year_only(bpa)
    a = df[df["CD_CONTA"] == "1"].groupby(["CNPJ_CIA", "year"], as_index=False)["value"].first()
    return a.rename(columns={"value": "assets"})


def build() -> pd.DataFrame:
    fund = pd.read_parquet(config.DATA_PROCESSED / "fundamentals.parquet")
    d = _level1(_load("DRE")).merge(_assets(_load("BPA")), on=["CNPJ_CIA", "year"])
    d = d.sort_values(["CNPJ_CIA", "year"])
    d["assets_begin"] = d.groupby("CNPJ_CIA")["assets"].shift(1)
    d = d.rename(columns={"CNPJ_CIA": "cnpj"}).merge(
        fund[["cnpj", "bank", "year", "net_income", "equity_begin", "roe"]], on=["cnpj", "year"])
    a = d["assets_begin"]
    d["f_ctrl_share"] = d["net_income"] / d["ni_cons"]
    d["roa"] = d["ni_cons"] / a
    d["leverage"] = a / d["equity_begin"]
    d["roe_dupont"] = d["f_ctrl_share"] * d["roa"] * d["leverage"]
    d["m_gross"], d["m_other_op"], d["m_tax"] = d["gross"] / a, d["other_op"] / a, d["tax"] / a
    d["m_residual"] = d["roa"] - d["m_gross"] - d["m_other_op"] - d["m_tax"]
    return d.dropna(subset=["assets_begin"]).reset_index(drop=True)


def main() -> None:
    d = build()
    cols = ["bank", "year", "roe", "roe_dupont", "f_ctrl_share", "roa", "leverage", "m_gross", "m_other_op", "m_tax", "m_residual"]
    d[cols].to_csv(config.OUTPUTS / "dupont.csv", index=False)
    d[cols].to_parquet(config.DATA_PROCESSED / "dupont.parquet", index=False)
    with pd.option_context("display.width", 220, "display.float_format", "{:.4f}".format):
        print(d[d["year"] == config.END_YEAR][cols].to_string(index=False))
        hist = d[(d["year"] > config.END_YEAR - 10) & (d["year"] < config.END_YEAR)].groupby("bank")[cols[2:]].mean()
        print("\nMédia 2016-2024:\n", hist)
        print("\nmax |ROE - ROE_dupont| =", (d["roe"] - d["roe_dupont"]).abs().max())


if __name__ == "__main__":
    main()
