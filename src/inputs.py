"""Valuation inputs at the valuation date: equity, ROE, payout, shares, price, market P/B.

    python -m src.inputs
"""
from __future__ import annotations

import pandas as pd

from src import config
from src.transform import fix_share_scale


def price_at(close: pd.DataFrame, ticker: str, date: str) -> tuple[float, pd.Timestamp]:
    """Last unadjusted close on or before `date` (dividend-adjusted prices would understate the price)."""
    s = close[ticker].dropna()
    s = s[s.index <= pd.Timestamp(date)]
    return float(s.iloc[-1]), s.index[-1]


def build_inputs(window_years: int = 5) -> tuple[pd.DataFrame, pd.DataFrame]:
    year = config.END_YEAR
    fund = pd.read_parquet(config.DATA_PROCESSED / "fundamentals.parquet")
    dist = pd.read_parquet(config.DATA_PROCESSED / "distributions.parquet")
    shares = pd.read_parquet(config.DATA_PROCESSED / "shares_raw.parquet")
    close = pd.read_parquet(config.DATA_RAW / "market" / "close.parquet")

    rows, quality = [], []
    for b in config.BANKS:
        f = fund[(fund["bank"] == b["name"]) & (fund["year"] == year)].iloc[0]
        d = dist[(dist["bank"] == b["name"]) & (dist["year"] > year - window_years)]
        d = d.merge(fund[["bank", "year", "net_income"]], on=["bank", "year"])
        ok = d[d["quality_ok"]]
        sh_raw = shares[(shares["bank"] == b["name"]) & (shares["year"] == year)]["shares_raw"].iloc[0]
        sh, scale = fix_share_scale(sh_raw, f["equity"])
        price, px_date = price_at(close, b["ticker"], config.VALUATION_DATE)
        per_unit = b.get("shares_per_unit", 1)
        mcap = price / per_unit * sh
        rows.append({
            "bank": b["name"], "ticker": b["ticker"], "year": year,
            "equity": f["equity"], "net_income": f["net_income"], "roe": f["roe"],
            "payout_5y_div": ok["dividends_jcp"].sum() / ok["net_income"].sum() if len(ok) else float("nan"),
            "payout_5y_total": (ok["dividends_jcp"].sum() + ok["buyback_net"].sum()) / ok["net_income"].sum() if len(ok) else float("nan"),
            "payout_years_used": len(ok), "payout_years_excluded": window_years - len(ok),
            "shares_outstanding": sh, "share_scale_fixed": scale, "shares_per_unit": per_unit,
            "price": price, "price_date": px_date, "market_cap": mcap,
            "bvps": f["equity"] / sh * per_unit, "pvp_market": mcap / f["equity"],
        })
        quality.append(d.assign(bank=b["name"]))
    return pd.DataFrame(rows), pd.concat(quality, ignore_index=True)


def main() -> None:
    inp, q = build_inputs()
    inp.to_parquet(config.DATA_PROCESSED / "valuation_inputs.parquet", index=False)
    q.to_csv(config.OUTPUTS / "data_quality_distributions.csv", index=False)
    show = inp.assign(equity=inp["equity"] / 1e9, market_cap=inp["market_cap"] / 1e9, shares_outstanding=inp["shares_outstanding"] / 1e9)
    with pd.option_context("display.width", 220, "display.float_format", "{:.3f}".format):
        print(show[["bank", "equity", "roe", "payout_5y_div", "payout_5y_total", "payout_years_excluded",
                    "shares_outstanding", "price", "price_date", "market_cap", "bvps", "pvp_market"]].to_string(index=False))


if __name__ == "__main__":
    main()
