import numpy as np
import pandas as pd
import pytest

from src import basis, config
from src.excess_return import excess_return_value, scenario_inputs
from src.inputs import price_at


# ── RI = DDM: o modelo de lucro excedente deve render o mesmo valor que descontar dividendos ──
def _ddm_value(pl0, roe0, roe_lp, ke, g, n=config.EXPLICIT_YEARS, horizon=3000):
    """Valor por clean surplus: LL_t = ROE_t·PL_{t-1}; PL cresce a g; Div_t = LL_t − (PL_t − PL_{t-1})."""
    value, pl = 0.0, pl0
    for t in range(1, horizon + 1):
        roe = roe0 + (roe_lp - roe0) * t / n if t <= n else roe_lp
        ni = roe * pl
        pl_next = pl * (1 + g)
        value += (ni - (pl_next - pl)) / (1 + ke) ** t
        pl = pl_next
    return value


@pytest.mark.parametrize("roe0,roe_lp,ke,g", [(0.22, 0.20, 0.136, 0.05), (0.08, 0.14, 0.136, 0.05),
                                                (0.15, 0.12, 0.151, 0.035), (0.11, 0.16, 0.126, 0.06)])
def test_residual_income_equals_discounted_dividends(roe0, roe_lp, ke, g):
    ri = excess_return_value(100.0, roe0, roe_lp, ke, g)["value"]
    assert ri == pytest.approx(_ddm_value(100.0, roe0, roe_lp, ke, g), rel=1e-6)


def test_scenarios_are_ordered_for_a_typical_bank():
    row = pd.Series({"roe_adj_2025": 0.15, "roe_recurring_adj": 0.17, "roe_lp": 0.16})
    vals = {}
    for name in config.SCENARIOS:
        p = scenario_inputs(row, name, 0.136)
        vals[name] = excess_return_value(100.0, p["roe0"], p["roe_lp"], p["ke"], p["g"])["value"]
    assert vals["pessimista"] < vals["base"] < vals["otimista"]


def test_scenario_inputs_apply_deltas_and_recurring_start():
    row = pd.Series({"roe_adj_2025": 0.10, "roe_recurring_adj": 0.15, "roe_lp": 0.14})
    base, pess, opt = (scenario_inputs(row, n, 0.136) for n in ("base", "pessimista", "otimista"))
    assert base["ke"] == pytest.approx(0.136) and base["roe0"] == 0.10 and base["g"] == 0.05
    assert pess["ke"] == pytest.approx(0.151) and pess["roe_lp"] == pytest.approx(0.11) and pess["roe0"] == 0.10
    assert opt["ke"] == pytest.approx(0.126) and opt["roe_lp"] == pytest.approx(0.16) and opt["roe0"] == 0.15


def test_optimistic_start_falls_back_when_no_recurring_roe():
    """Santander: o ROE recorrente é sobre PL BRGAAP e não é usado."""
    row = pd.Series({"roe_adj_2025": 0.139, "roe_recurring_adj": np.nan, "roe_lp": 0.177})
    assert scenario_inputs(row, "otimista", 0.136)["roe0"] == 0.139


def test_optimistic_start_never_below_accounting_roe():
    row = pd.Series({"roe_adj_2025": 0.20, "roe_recurring_adj": 0.15, "roe_lp": 0.18})
    assert scenario_inputs(row, "otimista", 0.136)["roe0"] == 0.20


# ── base ex-ágio / ex-híbrido ──
@pytest.fixture
def fake_fundamentals(tmp_path, monkeypatch):
    rows = []
    for bank, eq, ni, gw in [("Santander BR", [100e9, 110e9, 120e9], [10e9, 12e9, 13e9], 28e9),
                             ("Bradesco", [150e9, 160e9, 170e9], [20e9, 22e9, 24e9], 0.0),
                             ("Banco do Brasil", [180e9, 185e9, 190e9], [25e9, 20e9, 14e9], 0.0)]:
        for y, e, n in zip([2023, 2024, 2025], eq, ni):
            rows.append({"bank": bank, "year": y, "equity": e, "net_income": n, "goodwill": gw})
    monkeypatch.setattr(config, "DATA_PROCESSED", tmp_path)
    pd.DataFrame(rows).to_parquet(tmp_path / "fundamentals.parquet")
    return basis.adjusted_series()


def _row(df, bank, year):
    return df[(df["bank"] == bank) & (df["year"] == year)].iloc[0]


def test_goodwill_uses_cvm_when_reported_and_estimate_otherwise(fake_fundamentals):
    s = _row(fake_fundamentals, "Santander BR", 2025)
    b = _row(fake_fundamentals, "Bradesco", 2025)
    assert s["goodwill"] == 28e9 and s["goodwill_source"] == "CVM"
    assert b["goodwill"] == config.GOODWILL_MANUAL["Bradesco"] and b["goodwill_source"] == "estimativa"


def test_hybrid_only_for_banco_do_brasil_and_only_listed_years(fake_fundamentals):
    assert _row(fake_fundamentals, "Banco do Brasil", 2025)["hybrid"] == 4.1e9
    assert _row(fake_fundamentals, "Banco do Brasil", 2024)["hybrid"] == 5.1e9
    assert _row(fake_fundamentals, "Banco do Brasil", 2023)["hybrid"] == 0.0
    assert _row(fake_fundamentals, "Bradesco", 2025)["hybrid"] == 0.0
    bb = _row(fake_fundamentals, "Banco do Brasil", 2025)
    assert bb["equity_adj"] == pytest.approx(190e9 - 4.1e9)       # o híbrido sai do PL do acionista ordinário


def test_roe_adj_is_net_income_over_beginning_equity_ex_goodwill(fake_fundamentals):
    s = _row(fake_fundamentals, "Santander BR", 2025)
    assert s["equity_adj"] == pytest.approx(120e9 - 28e9)
    assert s["roe_adj"] == pytest.approx(13e9 / (110e9 - 28e9))
    assert np.isnan(_row(fake_fundamentals, "Santander BR", 2023)["roe_adj"])  # sem PL inicial


# ── valor de mercado por classe ──
def _close(**cols):
    return pd.DataFrame(cols, index=pd.to_datetime(["2025-12-29", "2025-12-30", "2026-01-02"]))


def test_market_cap_by_class_prices_each_class_separately():
    close = _close(**{"ON.SA": [9.0, 10.0, 99.0], "PN.SA": [11.0, 12.0, 99.0]})
    bank = {"ticker": "PN.SA", "ticker_on": "ON.SA"}
    shares = pd.Series({"shares_raw": 300.0, "on_raw": 100.0, "pn_raw": 200.0})   # em milhares
    m = basis.market_cap_by_class(close, bank, shares, equity=600_000.0)          # VPA 2.000 por ação em milhares → escala 1.000
    assert m["shares"] == 300_000.0
    assert m["mcap_class"] == pytest.approx(100_000 * 10.0 + 200_000 * 12.0)     # preço de 30/12, não de 02/01


def test_market_cap_single_class_bank():
    close = _close(**{"BB.SA": [20.0, 21.0, 22.0]})
    m = basis.market_cap_by_class(close, {"ticker": "BB.SA"}, pd.Series({"shares_raw": 1_000.0, "on_raw": 1_000.0, "pn_raw": 0.0}), equity=50_000.0)
    assert m["mcap_class"] == pytest.approx(1_000 * 21.0)


def test_price_at_never_looks_ahead():
    close = _close(**{"X.SA": [1.0, 2.0, 3.0]})
    price, date = price_at(close, "X.SA", "2025-12-31")
    assert price == 2.0 and date == pd.Timestamp("2025-12-30")
