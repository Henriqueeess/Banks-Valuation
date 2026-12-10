"""Testes de contrato sobre os dados processados reais. São pulados se o pipeline ainda não rodou (`python run.py`)."""
import pandas as pd
import pytest

from src import config

PROC = config.DATA_PROCESSED
needs_data = pytest.mark.skipif(not (PROC / "excess_return.parquet").exists(), reason="rode `python run.py` antes")

BANKS = [b["name"] for b in config.BANKS]


@needs_data
def test_fundamentals_cover_every_bank_every_year():
    f = pd.read_parquet(PROC / "fundamentals.parquet")
    n = f[f["year"] > config.START_YEAR].groupby("bank")["year"].nunique()
    assert set(n.index) == set(BANKS)
    assert (n == config.END_YEAR - config.START_YEAR).all()     # lição da v1: bancos sem dados após 2019


@needs_data
def test_known_2025_figures_match_official_reports():
    """Valores conferidos contra os relatórios de RI (R$): se mudarem, a coleta quebrou."""
    f = pd.read_parquet(PROC / "fundamentals.parquet").query("year == 2025").set_index("bank")
    assert f.loc["Itaú Unibanco", "net_income"] == pytest.approx(44_857e6, rel=1e-3)
    assert f.loc["Itaú Unibanco", "equity"] == pytest.approx(204_501e6, rel=1e-3)
    assert f.loc["Bradesco", "net_income"] == pytest.approx(23_673e6, rel=1e-3)
    assert f.loc["Banco do Brasil", "net_income"] == pytest.approx(13_698_124e3, rel=1e-3)
    assert f.loc["Santander BR", "equity"] == pytest.approx(125_173_530e3, rel=1e-3)
    assert f.loc["Santander BR", "goodwill"] == pytest.approx(27.84e9, rel=2e-3)


@needs_data
def test_prices_match_b3_official_close_on_2025_12_30():
    b = pd.read_parquet(PROC / "valuation_inputs.parquet").set_index("bank")
    assert b.loc["Itaú Unibanco", "price"] == pytest.approx(39.23, abs=0.005)
    assert b.loc["Bradesco", "price"] == pytest.approx(18.19, abs=0.005)
    assert b.loc["Banco do Brasil", "price"] == pytest.approx(21.92, abs=0.005)
    assert b.loc["Santander BR", "price"] == pytest.approx(34.06, abs=0.005)


@needs_data
def test_market_cap_by_class_matches_bradesco_own_report():
    b = pd.read_parquet(PROC / "basis.parquet").set_index("bank")
    assert b.loc["Bradesco", "mcap_class"] == pytest.approx(178_678e6, rel=2e-3)


@needs_data
def test_basis_removes_goodwill_and_hybrid():
    b = pd.read_parquet(PROC / "basis.parquet").set_index("bank")
    assert (b["equity_adj"] <= b["equity"]).all()
    assert b.loc["Banco do Brasil", "equity_adj"] == pytest.approx(b.loc["Banco do Brasil", "equity"] - 4.1e9)


@needs_data
def test_scenarios_ordered_and_ke_above_growth_everywhere():
    r = pd.read_parquet(PROC / "excess_return.parquet")
    assert (r["ke"] > r["g"]).all()
    for bank, g in r.groupby("bank"):
        v = g.set_index("scenario")["value"]
        assert v["pessimista"] < v["base"] < v["otimista"], bank


@needs_data
def test_dupont_reproduces_model_roe():
    d = pd.read_parquet(PROC / "dupont.parquet")
    assert (d["roe"] - d["roe_dupont"]).abs().max() < 1e-9
