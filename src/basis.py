"""Base de valuation: PL e ROE ex-ágio (e ex-híbrido do BB), e valor de mercado por classe ON/PN.

Decisão 02: o ágio fica fixo (não cresce com g), portanto o valor é calculado sobre o PL ex-ágio
e o ROE é o lucro dividido pelo PL ex-ágio do início do ano.

    python -m src.basis
"""
from __future__ import annotations

import pandas as pd

from src import config
from src.inputs import price_at
from src.transform import fix_share_scale


def adjusted_series(goodwill_manual: dict | None = None) -> pd.DataFrame:
    """bank, year, net_income, equity, goodwill, hybrid, equity_adj, roe_adj (NI_t / equity_adj_{t-1})."""
    f = pd.read_parquet(config.DATA_PROCESSED / "fundamentals.parquet")
    f = f[["bank", "year", "net_income", "equity", "goodwill"]].copy()
    manual = f["bank"].map(goodwill_manual if goodwill_manual is not None else config.GOODWILL_MANUAL).fillna(0.0)
    f["goodwill_source"] = ["CVM" if g > 0 else ("estimativa" if m > 0 else "nenhum")
                            for g, m in zip(f["goodwill"], manual)]
    f["goodwill"] = f["goodwill"].where(f["goodwill"] > 0, manual)
    f["hybrid"] = [config.HYBRID_IN_EQUITY.get(b, {}).get(y, 0.0) for b, y in zip(f["bank"], f["year"])]
    f["equity_adj"] = f["equity"] - f["goodwill"] - f["hybrid"]
    f = f.sort_values(["bank", "year"])
    f["equity_adj_begin"] = f.groupby("bank")["equity_adj"].shift(1)
    f["roe_adj"] = f["net_income"] / f["equity_adj_begin"]
    f["roe_adj"] = f["roe_adj"].where(f["equity_adj_begin"] > 0)
    return f.reset_index(drop=True)


def market_cap_by_class(close: pd.DataFrame, bank: dict, shares_row: pd.Series, equity: float) -> dict:
    """ON x preço ON + PN x preço PN (ações em circulação). Banco só com ON (BB): ações x preço."""
    total, scale = fix_share_scale(shares_row["shares_raw"], equity)
    p_pn, _ = price_at(close, bank.get("ticker_pn", bank["ticker"]), config.VALUATION_DATE)
    if "ticker_on" in bank:
        p_on, _ = price_at(close, bank["ticker_on"], config.VALUATION_DATE)
        on, pn = shares_row["on_raw"] * scale, shares_row["pn_raw"] * scale
        return {"mcap_class": on * p_on + pn * p_pn, "shares": total, "price_on": p_on, "price_pn": p_pn}
    p, _ = price_at(close, bank["ticker"], config.VALUATION_DATE)
    return {"mcap_class": total * p, "shares": total, "price_on": p, "price_pn": p}


def build_basis(goodwill_manual: dict | None = None) -> pd.DataFrame:
    adj = adjusted_series(goodwill_manual)
    shares = pd.read_parquet(config.DATA_PROCESSED / "shares_raw.parquet")
    close = pd.read_parquet(config.DATA_RAW / "market" / "close.parquet")
    rows = []
    for b in config.BANKS:
        a = adj[(adj["bank"] == b["name"]) & (adj["year"] == config.END_YEAR)].iloc[0]
        hist = adj[(adj["bank"] == b["name"]) & (adj["year"] > config.END_YEAR - config.ROE_LP_WINDOW_YEARS)]
        sh = shares[(shares["bank"] == b["name"]) & (shares["year"] == config.END_YEAR)].iloc[0]
        m = market_cap_by_class(close, b, sh, a["equity"])
        rec = config.ROE_RECURRING_2025.get(b["name"])
        rows.append({
            "bank": b["name"], "per_unit": b.get("shares_per_unit", 1),
            "equity": a["equity"], "goodwill": a["goodwill"], "goodwill_source": a["goodwill_source"],
            "hybrid": a["hybrid"], "equity_adj": a["equity_adj"], "net_income": a["net_income"],
            "roe_adj_2025": a["roe_adj"], "roe_recurring_adj": rec,
            "roe_lp": hist["roe_adj"].mean(), "roe_lp_years": int(hist["roe_adj"].notna().sum()),
            **m, "pvp_class": m["mcap_class"] / a["equity"], "pvp_adj_class": m["mcap_class"] / a["equity_adj"],
        })
    return pd.DataFrame(rows)


def main() -> None:
    b = build_basis()
    b.to_parquet(config.DATA_PROCESSED / "basis.parquet", index=False)
    show = b.copy()
    for c in ["equity", "goodwill", "hybrid", "equity_adj", "mcap_class", "net_income"]:
        show[c] = show[c] / 1e9
    with pd.option_context("display.width", 250, "display.float_format", "{:.3f}".format):
        print(show[["bank", "equity", "goodwill", "goodwill_source", "hybrid", "equity_adj", "roe_adj_2025",
                    "roe_recurring_adj", "roe_lp", "roe_lp_years", "mcap_class", "pvp_class", "pvp_adj_class"]].to_string(index=False))


if __name__ == "__main__":
    main()
