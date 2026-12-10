"""Opção A para o Ke (sensibilidade): T-bond + prêmio de risco (mercado maduro + risco-país), convertido para BRL.

    Ke_USD = UST_10y + beta × (ERP_maduro + CRP_Brasil)
    Ke_BRL = (1 + Ke_USD) × (1 + IPCA_esperado) / (1 + inflação_EUA_esperada) − 1

Inflação dos EUA = breakeven de 10 anos (FRED T10YIE); IPCA esperado = Focus de longo prazo (o mesmo da Opção B).
O CRP entra multiplicado pelo beta (abordagem de Damodaran, "beta × (ERP + CRP)").

    python -m src.ke_option_a
"""
from __future__ import annotations

import pandas as pd

from src import config


def fred_at(series: str, date: str) -> float:
    """Último valor (em decimal) até a data."""
    s = pd.read_parquet(config.DATA_RAW / "fred" / f"{series}.parquet")
    s = s[s["date"] <= pd.Timestamp(date)]
    return float(s["value"].iloc[-1]) / 100


def ke_usd(ust: float, beta: float, erp: float, crp: float) -> float:
    return ust + beta * (erp + crp)


def usd_to_brl(ke_usd_: float, pi_br: float, pi_us: float) -> float:
    """Paridade de inflação (Fisher): converte custo de capital em USD para BRL."""
    return (1 + ke_usd_) * (1 + pi_br) / (1 + pi_us) - 1


def ke_option_a(beta: float, date: str = config.VALUATION_DATE) -> dict:
    year = pd.Timestamp(date).year
    ust, pi_us = fred_at("dgs10", date), fred_at("t10yie", date)
    erp = float(pd.read_parquet(config.DATA_PROCESSED / "erp.parquet").query("year == @year")["erp_mature"].iloc[0])
    crp = float(pd.read_parquet(config.DATA_PROCESSED / "brazil_crp.parquet")["crp_rating"].iloc[0])
    pi_br = float(pd.read_parquet(config.DATA_PROCESSED / "rf.parquet").query("year == @year")["ipca_expected"].iloc[0])
    usd = ke_usd(ust, beta, erp, crp)
    return {"beta": beta, "ust": ust, "erp": erp, "crp": crp, "pi_br": pi_br, "pi_us": pi_us,
            "ke_usd": usd, "ke_brl": usd_to_brl(usd, pi_br, pi_us)}


def main() -> None:
    k = pd.read_parquet(config.DATA_PROCESSED / "ke_spread.parquet").query("year == @config.END_YEAR")
    rows = [{"bank": "setorial (Damodaran)", **ke_option_a(float(k["beta_sector"].iloc[0]))}]
    rows += [{"bank": r["bank"], **ke_option_a(float(r["beta"]))} for _, r in k.iterrows()]
    out = pd.DataFrame(rows)
    out.to_csv(config.OUTPUTS / "ke_option_a.csv", index=False)
    with pd.option_context("display.width", 200, "display.float_format", "{:.4f}".format):
        print(out.to_string(index=False))


if __name__ == "__main__":
    main()
