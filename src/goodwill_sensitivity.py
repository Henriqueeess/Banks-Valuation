"""Sensibilidade ao ágio estimado (Itaú, Bradesco) e ao ágio não confirmado do BB.

Santander usa o ágio da CVM (sem incerteza). Para os demais, varia-se o ágio e recalcula-se PL ex-ágio,
ROE de 2025, ROE_LP (média de 10 anos) e o valor do caso-base. Ke, g e regras ficam fixos.

    python -m src.goodwill_sensitivity
"""
from __future__ import annotations

import pandas as pd

from src import config
from src.basis import build_basis
from src.excess_return import excess_return_value, ke_base, scenario_inputs

# ágio (R$ bi) testado por banco; o do meio é a estimativa central
GRID = {"Itaú Unibanco": [0, 3, 6, 9, 12], "Bradesco": [0, 4.5, 9, 13.5, 18], "Banco do Brasil": [0, 1, 3]}


def run() -> pd.DataFrame:
    ke = ke_base()
    rows = []
    for bank, values in GRID.items():
        for gw in values:
            manual = {**config.GOODWILL_MANUAL, bank: gw * 1e9}
            r = build_basis(manual).query("bank == @bank").iloc[0]
            p = scenario_inputs(r, "base", ke)
            v = excess_return_value(r["equity_adj"], p["roe0"], p["roe_lp"], p["ke"], p["g"])["value"]
            rows.append({"bank": bank, "goodwill_bi": gw, "equity_adj_bi": r["equity_adj"] / 1e9,
                         "roe_2025": r["roe_adj_2025"], "roe_lp": r["roe_lp"], "value_bi": v / 1e9,
                         "upside": v / r["mcap_class"] - 1})
    out = pd.DataFrame(rows)
    ref = out[out["goodwill_bi"] == out["bank"].map({"Itaú Unibanco": 6, "Bradesco": 9, "Banco do Brasil": 0})]
    out["d_value_vs_central"] = out["value_bi"] / out["bank"].map(ref.set_index("bank")["value_bi"]) - 1
    return out


def main() -> None:
    out = run()
    out.to_csv(config.OUTPUTS / "goodwill_sensitivity.csv", index=False)
    with pd.option_context("display.width", 200, "display.float_format", "{:.3f}".format):
        print(out.to_string(index=False))


if __name__ == "__main__":
    main()
