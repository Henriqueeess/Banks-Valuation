"""Valuation por Excess Return (Residual Income) sobre o PL ex-ágio.

    Valor = PL_0 + sum_{t=1..N} (ROE_t - Ke) * PL_{t-1} / (1+Ke)^t + TV_N / (1+Ke)^N
    TV_N  = (ROE_LP - Ke) * PL_N / (Ke - g)           (exige g < Ke)

ROE converge linearmente de ROE_0 até ROE_LP em N anos. Payout derivado: payout_t = 1 - g/ROE_t,
logo o PL cresce exatamente a g (clean surplus: PL_t = PL_{t-1} + LL_t - Div_t).

    python -m src.excess_return
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from src import config


def roe_path(roe0: float, roe_lp: float, n: int = config.EXPLICIT_YEARS) -> np.ndarray:
    """ROE_t, t=1..n: convergência linear de roe0 (t=0) a roe_lp (t=n)."""
    t = np.arange(1, n + 1)
    return roe0 + (roe_lp - roe0) * t / n


def excess_return_value(pl0: float, roe0: float, roe_lp: float, ke: float, g: float,
                        n: int = config.EXPLICIT_YEARS) -> dict:
    """Valor do patrimônio (R$) pelo Excess Return. Levanta ValueError se g >= Ke."""
    if g >= ke:
        raise ValueError(f"g ({g:.3%}) deve ser menor que Ke ({ke:.3%})")
    roe = roe_path(roe0, roe_lp, n)
    pl_begin = pl0 * (1 + g) ** np.arange(n)           # PL cresce a g (payout derivado)
    ri = (roe - ke) * pl_begin
    disc = (1 + ke) ** np.arange(1, n + 1)
    pv_ri = float((ri / disc).sum())
    pl_n = pl0 * (1 + g) ** n
    tv = (roe_lp - ke) * pl_n / (ke - g)
    pv_tv = tv / (1 + ke) ** n
    return {"value": pl0 + pv_ri + pv_tv, "pl0": pl0, "pv_explicit": pv_ri, "pv_terminal": pv_tv,
            "payout_t": 1 - g / roe}


def justified_pb(roe: float, ke: float, g: float) -> float:
    """P/VP justificado em perpetuidade com ROE constante: (ROE - g) / (Ke - g)."""
    return (roe - g) / (ke - g)


def implied_roe_lp(target: float, pl0: float, roe0: float, ke: float, g: float) -> float:
    """ROE_LP que iguala o valor do modelo ao valor de mercado (engenharia reversa)."""
    f = lambda r: excess_return_value(pl0, roe0, r, ke, g)["value"] - target
    return brentq(f, -0.5, 1.0)


def scenario_inputs(row: pd.Series, name: str, ke_base: float) -> dict:
    s = config.SCENARIOS[name]
    roe0 = row["roe_adj_2025"]
    if s["roe0"] == "recorrente" and pd.notna(row["roe_recurring_adj"]):
        roe0 = max(roe0, row["roe_recurring_adj"])
    return {"ke": ke_base + s["d_ke"], "g": s["g"], "roe0": roe0, "roe_lp": row["roe_lp"] + s["d_roe_lp"]}


def ke_base() -> float:
    k = pd.read_parquet(config.DATA_PROCESSED / "ke_spread.parquet")
    k = k[k["year"] == config.END_YEAR]["ke_sector"].dropna()
    return float(k.iloc[0])


def run() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    basis = pd.read_parquet(config.DATA_PROCESSED / "basis.parquet")
    ke0 = ke_base()
    res, ke_g, roe_g = [], [], []
    for _, r in basis.iterrows():
        for name in config.SCENARIOS:
            p = scenario_inputs(r, name, ke0)
            v = excess_return_value(r["equity_adj"], p["roe0"], p["roe_lp"], p["ke"], p["g"])
            res.append({"bank": r["bank"], "scenario": name, **p, "equity_adj": r["equity_adj"],
                        "value": v["value"], "pv_explicit": v["pv_explicit"], "pv_terminal": v["pv_terminal"],
                        "mcap": r["mcap_class"], "upside": v["value"] / r["mcap_class"] - 1,
                        "pb_model": v["value"] / r["equity_adj"], "pb_market": r["pvp_adj_class"],
                        "value_per_unit": v["value"] / r["shares"] * r["per_unit"]})
        base = scenario_inputs(r, "base", ke0)
        res[-2]["roe_lp_implied"] = implied_roe_lp(r["mcap_class"], r["equity_adj"], base["roe0"], base["ke"], base["g"])
        for ke in ke0 + np.array([-0.02, -0.01, 0, 0.01, 0.02]):
            for g in [0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06]:
                if g < ke:
                    v = excess_return_value(r["equity_adj"], base["roe0"], base["roe_lp"], ke, g)["value"]
                    ke_g.append({"bank": r["bank"], "ke": ke, "g": g, "value": v, "upside": v / r["mcap_class"] - 1})
        for d in [-0.04, -0.02, 0, 0.02, 0.04]:
            for g in [0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06]:
                v = excess_return_value(r["equity_adj"], base["roe0"], base["roe_lp"] + d, ke0, g)["value"]
                roe_g.append({"bank": r["bank"], "roe_lp": base["roe_lp"] + d, "g": g, "value": v,
                              "upside": v / r["mcap_class"] - 1})
    return pd.DataFrame(res), pd.DataFrame(ke_g), pd.DataFrame(roe_g)


def main() -> None:
    res, ke_g, roe_g = run()
    config.OUTPUTS.mkdir(exist_ok=True)
    res.to_parquet(config.DATA_PROCESSED / "excess_return.parquet", index=False)
    res.to_csv(config.OUTPUTS / "excess_return_scenarios.csv", index=False)
    ke_g.to_csv(config.OUTPUTS / "sens_ke_g.csv", index=False)
    roe_g.to_csv(config.OUTPUTS / "sens_roelp_g.csv", index=False)
    show = res.assign(value=res["value"] / 1e9, mcap=res["mcap"] / 1e9)
    with pd.option_context("display.width", 250, "display.float_format", "{:.3f}".format):
        print(show[["bank", "scenario", "ke", "g", "roe0", "roe_lp", "value", "mcap", "upside",
                    "pb_model", "pb_market", "value_per_unit"]].to_string(index=False))
        print(res.dropna(subset=["roe_lp_implied"])[["bank", "roe_lp", "roe_lp_implied"]].to_string(index=False))


if __name__ == "__main__":
    main()
