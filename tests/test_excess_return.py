import pandas as pd
import numpy as np
import pytest

from src.excess_return import excess_return_value, implied_roe_lp, justified_pb, roe_path
from src.transform import extract_goodwill




def test_constant_roe_matches_justified_pb():
    """ROE constante => valor/PL = (ROE-g)/(Ke-g) (identidade do Gordon sobre o PL)."""
    v = excess_return_value(100.0, 0.18, 0.18, 0.136, 0.05)
    assert v["value"] / 100.0 == pytest.approx(justified_pb(0.18, 0.136, 0.05), rel=1e-9)


def test_roe_equal_ke_gives_book_value():
    assert excess_return_value(100.0, 0.136, 0.136, 0.136, 0.05)["value"] == pytest.approx(100.0)


def test_g_not_below_ke_raises():
    with pytest.raises(ValueError):
        excess_return_value(100.0, 0.15, 0.15, 0.10, 0.10)


def test_roe_path_endpoints():
    p = roe_path(0.10, 0.20, 5)
    assert p[-1] == pytest.approx(0.20) and p[0] == pytest.approx(0.12)


def test_terminal_value_formula_by_hand():
    pl0, roe, ke, g = 100.0, 0.20, 0.12, 0.04
    v = excess_return_value(pl0, roe, roe, ke, g)
    ri1 = (roe - ke) * pl0
    manual = pl0 + sum(ri1 * (1 + g) ** (t - 1) / (1 + ke) ** t for t in range(1, 6)) \
        + (roe - ke) * pl0 * (1 + g) ** 5 / (ke - g) / (1 + ke) ** 5
    assert v["value"] == pytest.approx(manual)


def test_payout_keeps_equity_growth_at_g():
    """payout = 1 - g/ROE  =>  PL_t = PL_{t-1} + LL - Div cresce exatamente g."""
    roe = roe_path(0.12, 0.18, 5)
    payout = excess_return_value(100.0, 0.12, 0.18, 0.136, 0.05)["payout_t"]
    assert np.allclose(roe * (1 - payout), 0.05)


def test_value_monotonic_in_ke_and_roe_lp():
    base = excess_return_value(100.0, 0.15, 0.15, 0.13, 0.04)["value"]
    assert excess_return_value(100.0, 0.15, 0.15, 0.14, 0.04)["value"] < base
    assert excess_return_value(100.0, 0.15, 0.17, 0.13, 0.04)["value"] > base


def test_implied_roe_recovers_input():
    target = excess_return_value(100.0, 0.12, 0.17, 0.136, 0.05)["value"]
    assert implied_roe_lp(target, 100.0, 0.12, 0.136, 0.05) == pytest.approx(0.17, abs=1e-6)


def test_goodwill_extracted_from_bpa_line():
    rows = [{"CNPJ_CIA": "X", "DT_REFER": "2025-12-31", "ORDEM_EXERC": "ÚLTIMO", "ESCALA_MOEDA": "MIL",
             "CD_CONTA": "1.07.02", "DS_CONTA": "Goodwill", "VL_CONTA": 27_844},
            {"CNPJ_CIA": "X", "DT_REFER": "2025-12-31", "ORDEM_EXERC": "ÚLTIMO", "ESCALA_MOEDA": "MIL",
             "CD_CONTA": "1.07.01", "DS_CONTA": "Intangíveis", "VL_CONTA": 5_000}]
    gw = extract_goodwill(pd.DataFrame(rows))
    assert len(gw) == 1 and gw.loc[0, "goodwill"] == 27_844_000


def test_option_a_ke_usd_formula():
    from src.ke_option_a import ke_usd
    assert ke_usd(0.04, 1.0, 0.05, 0.03) == pytest.approx(0.12)
    assert ke_usd(0.04, 0.5, 0.05, 0.03) == pytest.approx(0.08)


def test_usd_to_brl_parity():
    from src.ke_option_a import usd_to_brl
    assert usd_to_brl(0.10, 0.04, 0.04) == pytest.approx(0.10)          # mesma inflação: sem ajuste
    assert usd_to_brl(0.10, 0.05, 0.025) == pytest.approx(1.10 * 1.05 / 1.025 - 1)
    assert usd_to_brl(0.10, 0.05, 0.025) > 0.10                          # BRL: inflação maior => Ke maior
