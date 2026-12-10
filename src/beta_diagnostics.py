"""Econometric diagnostics of the market-model regression used to estimate beta.

    r_bank,t = alpha + beta * r_IBOV,t + e_t        (OLS, weekly returns, 5y window)

What is checked, and why it matters for beta:

1. Standard errors: classic OLS vs. HC3 (robust to heteroskedasticity) vs. HAC /
   Newey-West (robust to heteroskedasticity AND autocorrelation).
2. Heteroskedasticity: Breusch-Pagan, White; volatility clustering: ARCH-LM.
3. Autocorrelation: Durbin-Watson, Breusch-Godfrey.
4. Normality / fat tails: Jarque-Bera, kurtosis.
5. Influence: Cook's distance and beta without the 5 most influential weeks.
6. Non-synchronous trading: Dimson beta (sum of contemporaneous + lagged betas).
7. Stability: beta in the first vs. second half of the window.
8. Sensitivity: window (2, 3, 5 years) x frequency (weekly, monthly).

Failing a test does not bias the OLS slope; it makes the classic confidence
interval unreliable (hence robust SEs). Instability and influence DO change beta.

    python -m src.beta_diagnostics
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.diagnostic import acorr_breusch_godfrey, het_arch, het_breuschpagan, het_white
from statsmodels.stats.stattools import durbin_watson, jarque_bera

from src import config
from src.model import weekly_returns

MARKET = config.MARKET_INDEX
HAC_LAGS = 4  # ~1 month of weekly data


def make_returns(prices: pd.DataFrame, freq: str) -> pd.DataFrame:
    """Simple returns at 'W' (Friday close) or 'M' (month-end) frequency."""
    if freq == "W":
        return weekly_returns(prices)
    return prices.resample("ME").last().pct_change(fill_method=None).dropna(how="all")


def get_window(rets: pd.DataFrame, ticker: str, year: int, years: int = 5) -> pd.DataFrame:
    """Trailing window ending on 31-Dec of `year` (no look-ahead)."""
    end = pd.Timestamp(f"{year}-12-31")
    return rets.loc[end - pd.DateOffset(years=years):end, [ticker, MARKET]].dropna()


def slope(y: pd.Series, x: pd.Series) -> float:
    return float(np.cov(y, x, ddof=1)[0, 1] / np.var(x, ddof=1))


def ci95(beta: float, se: float) -> tuple[float, float]:
    return beta - 1.96 * se, beta + 1.96 * se


def diagnose_window(w: pd.DataFrame, ticker: str) -> dict:
    """Run every diagnostic on one estimation window (columns: ticker, market)."""
    y, x = w[ticker], w[MARKET]
    X = sm.add_constant(x)
    ols = sm.OLS(y, X).fit()
    hc3 = sm.OLS(y, X).fit(cov_type="HC3")
    hac = sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": HAC_LAGS})
    beta = float(ols.params[MARKET])

    # influence: drop the 5 weeks with the largest Cook's distance and re-estimate
    cook = ols.get_influence().cooks_distance[0]
    keep = w.drop(w.index[np.argsort(cook)[-5:]])

    # Dimson: regress on contemporaneous and lagged market return, sum the slopes
    lagged = pd.DataFrame({"m": x, "m_lag": x.shift(1)}).dropna()
    dimson = sm.OLS(y.loc[lagged.index], sm.add_constant(lagged)).fit().params[["m", "m_lag"]].sum()

    half = len(w) // 2
    return {
        "ticker": ticker, "n": len(w), "beta": beta, "alpha_weekly": float(ols.params["const"]),
        "r2": float(ols.rsquared),
        # confidence intervals
        "ci_ols_lo": ci95(beta, ols.bse[MARKET])[0], "ci_ols_hi": ci95(beta, ols.bse[MARKET])[1],
        "ci_hc3_lo": ci95(beta, hc3.bse[MARKET])[0], "ci_hc3_hi": ci95(beta, hc3.bse[MARKET])[1],
        "ci_hac_lo": ci95(beta, hac.bse[MARKET])[0], "ci_hac_hi": ci95(beta, hac.bse[MARKET])[1],
        # heteroskedasticity / ARCH / autocorrelation / normality (p-values; < 0.05 = problem)
        "p_breusch_pagan": float(het_breuschpagan(ols.resid, X)[1]),
        "p_white": float(het_white(ols.resid, X)[1]),
        "p_arch": float(het_arch(ols.resid, nlags=HAC_LAGS, result_object=False)[1]),
        "p_breusch_godfrey": float(acorr_breusch_godfrey(ols, nlags=HAC_LAGS, result_object=False)[1]),
        "durbin_watson": float(durbin_watson(ols.resid)),
        "p_jarque_bera": float(jarque_bera(ols.resid)[1]),
        "kurtosis": float(pd.Series(ols.resid).kurt() + 3),  # normal = 3
        # influence, thin trading, stability
        "max_cooks_d": float(cook.max()),
        "beta_ex_top5_weeks": slope(keep[ticker], keep[MARKET]),
        "beta_dimson": float(dimson),
        "beta_first_half": slope(y.iloc[:half], x.iloc[:half]),
        "beta_second_half": slope(y.iloc[half:], x.iloc[half:]),
    }


def sensitivity(prices: pd.DataFrame, ticker: str, year: int) -> pd.DataFrame:
    """Beta for window (2, 3, 5 years) x frequency (weekly, monthly), with HAC interval."""
    rows = []
    for freq in ["W", "M"]:
        rets = make_returns(prices, freq)
        for years in [2, 3, 5]:
            w = get_window(rets, ticker, year, years)
            if len(w) < 20:
                continue
            fit = sm.OLS(w[ticker], sm.add_constant(w[MARKET])).fit(
                cov_type="HAC", cov_kwds={"maxlags": HAC_LAGS if freq == "W" else 1})
            b = float(fit.params[MARKET])
            lo, hi = ci95(b, fit.bse[MARKET])
            rows.append({"ticker": ticker, "year": year, "freq": freq, "window_years": years,
                         "n": len(w), "beta": b, "ci_lo": lo, "ci_hi": hi})
    return pd.DataFrame(rows)


def main() -> None:
    prices = pd.read_parquet(config.DATA_RAW / "market" / "adj_close.parquet")
    rets = make_returns(prices, "W")
    names = {b["ticker"]: b["name"] for b in config.BANKS}
    cases = [(b["ticker"], config.END_YEAR) for b in config.BANKS] + [("BBAS3.SA", 2020)]

    diag, sens = [], []
    for ticker, year in cases:
        d = diagnose_window(get_window(rets, ticker, year), ticker)
        d.update(bank=names[ticker], year=year)
        diag.append(d)
        if year == config.END_YEAR:
            sens.append(sensitivity(prices, ticker, year).assign(bank=names[ticker]))
    diag, sens = pd.DataFrame(diag), pd.concat(sens, ignore_index=True)

    config.DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    diag.to_parquet(config.DATA_PROCESSED / "beta_diagnostics.parquet", index=False)
    sens.to_parquet(config.DATA_PROCESSED / "beta_sensitivity.parquet", index=False)
    diag.to_csv(config.OUTPUTS / "beta_diagnostics.csv", index=False)
    sens.to_csv(config.OUTPUTS / "beta_sensitivity.csv", index=False)

    with pd.option_context("display.width", 200, "display.float_format", "{:.3f}".format):
        print(diag[["bank", "year", "n", "beta", "ci_ols_lo", "ci_ols_hi", "ci_hac_lo", "ci_hac_hi"]].to_string(index=False))
        print(diag[["bank", "year", "p_breusch_pagan", "p_white", "p_arch", "p_breusch_godfrey",
                    "p_jarque_bera", "durbin_watson", "kurtosis"]].to_string(index=False))
        print(diag[["bank", "year", "beta", "beta_ex_top5_weeks", "beta_dimson", "beta_first_half",
                    "beta_second_half", "max_cooks_d"]].to_string(index=False))
        print(sens.pivot_table(index="bank", columns=["freq", "window_years"], values="beta").to_string())


if __name__ == "__main__":
    main()
