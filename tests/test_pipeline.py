import numpy as np
import pandas as pd
import pytest

from src.model import blume, capm, ols_beta
from src.transform import compute_roe, extract_equity, extract_net_income


def _row(cnpj, year, code, desc, value, ordem="ÚLTIMO"):
    return {"CNPJ_CIA": cnpj, "DT_REFER": f"{year}-12-31", "ORDEM_EXERC": ordem,
            "ESCALA_MOEDA": "MIL", "CD_CONTA": code, "DS_CONTA": desc, "VL_CONTA": value}


def test_net_income_picks_single_controller_line():
    """Legacy bug: summing every 'Lucro/Prejuízo' line double-counted."""
    dre = pd.DataFrame([
        _row("X", 2024, "3.11", "Lucro ou Prejuízo Líquido Consolidado do Período", 110),
        _row("X", 2024, "3.11.01", "Atribuído a Sócios da Empresa Controladora", 100),
        _row("X", 2024, "3.11.02", "Atribuído a Sócios Não Controladores", 10),
        _row("X", 2024, "3.11", "Lucro ou Prejuízo Líquido Consolidado do Período", 999, ordem="PENÚLTIMO"),
    ])
    ni = extract_net_income(dre)
    assert len(ni) == 1
    assert ni.loc[0, "net_income"] == 100_000  # MIL -> R$


def test_net_income_fallback_to_consolidated():
    dre = pd.DataFrame([_row("X", 2015, "3.11", "Lucro ou Prejuízo Líquido Consolidado do Período", 50)])
    assert extract_net_income(dre).loc[0, "ni_source"] == "consolidated"


def test_equity_excludes_non_controlling():
    bpp = pd.DataFrame([
        _row("X", 2024, "2.08", "Patrimônio Líquido Consolidado", 1_000),
        _row("X", 2024, "2.08.09", "Participação dos Acionistas Não Controladores", 40),
    ])
    assert extract_equity(bpp).loc[0, "equity"] == 960_000


def test_roe_uses_beginning_equity():
    ni = pd.DataFrame({"cnpj": ["X", "X"], "year": [2023, 2024], "net_income": [15, 20]})
    eq = pd.DataFrame({"cnpj": ["X", "X"], "year": [2023, 2024], "equity": [100, 110]})
    roe = compute_roe(ni, eq).set_index("year")["roe"]
    assert np.isnan(roe[2023])
    assert roe[2024] == pytest.approx(20 / 100)


def test_beta_recovers_known_slope():
    rng = np.random.default_rng(0)
    m = pd.Series(rng.normal(0, 0.03, 260))
    s = 1.2 * m + pd.Series(rng.normal(0, 0.005, 260))
    assert ols_beta(s, m) == pytest.approx(1.2, abs=0.05)


def test_blume_and_capm_are_ex_ante_and_positive():
    assert blume(1.0) == pytest.approx(1.0)
    assert blume(1.5) == pytest.approx(1.335)
    ke = capm(blume(1.2), rf=0.13, erp=0.055)
    assert 0.13 < ke < 0.25  # legacy model produced Ke of -22% and +49%


# ── Rf (Option B) ────────────────────────────────────────────────────────
from src.rf import expected_inflation, fisher, ntnb_real_yield  # noqa: E402


def test_fisher_is_multiplicative_not_additive():
    assert fisher(0.07, 0.04) == pytest.approx(0.1128)  # 11.28%, not 11.00%
    assert fisher(0.0, 0.05) == pytest.approx(0.05)


def test_ntnb_picks_maturity_closest_to_target_on_last_available_day():
    ntnb = pd.DataFrame({
        "data_base": pd.to_datetime(["2025-12-30"] * 3 + ["2025-12-31"] * 3),
        "vencimento": pd.to_datetime(["2030-05-15", "2035-05-15", "2050-08-15"] * 2),
        "taxa_compra": [1.0, 2.0, 3.0, 7.0, 7.34, 7.0],
    })
    real, venc = ntnb_real_yield(ntnb, pd.Timestamp("2026-01-05"), target_years=10)
    assert real == pytest.approx(0.0734) and venc.year == 2035


def test_focus_uses_furthest_year_on_last_date_before_reference():
    focus = pd.DataFrame({
        "Data": pd.to_datetime(["2025-12-30"] * 2 + ["2026-01-05"] * 2),
        "DataReferencia": [2028, 2029, 2029, 2030],
        "Mediana": [3.4, 3.5, 3.6, 3.7],
    })
    pi, year = expected_inflation(focus, pd.Timestamp("2025-12-31"))
    assert (pi, year) == (pytest.approx(0.035), 2029)  # ignores later 2026-01-05 data (no look-ahead)


# ── ERP (Damodaran, mature market) ───────────────────────────────────────
from src.erp import parse_brazil_crp, parse_histimpl  # noqa: E402


def test_parse_histimpl_finds_header_and_drops_missing_erp():
    raw = pd.DataFrame([
        ["Date updated:", "2024-01-05", None, None],
        ["Year", "T.Bond Rate", "Implied ERP (FCFE)", "other"],
        [2020, 0.0093, 0.0472, 1],
        [2021, 0.0151, 0.0424, 1],
        [2022, 0.0388, None, 1],
        ["* footnote", None, None, None],
    ])
    out = parse_histimpl(raw)
    assert out["year"].tolist() == [2020, 2021]
    assert out.loc[1, "erp_mature"] == pytest.approx(0.0424)


def test_parse_brazil_crp_reads_rating_and_cds_columns():
    raw = pd.DataFrame([[None] * 9, ["Date of update:", "2026-01-01"] + [None] * 7,
                        ["Brazil", "Central and South America", "Ba1", 0.0213, 0.0747, 0.0324, 0.0221, 0.0760, 0.0337]])
    crp = parse_brazil_crp(raw)
    assert crp["moodys"] == "Ba1" and crp["crp_rating"] == pytest.approx(0.0324)
    assert crp["crp_cds"] == pytest.approx(0.0337)


def test_ke_does_not_add_country_risk_on_top_of_ntnb():
    """Option B: Ke = NTN-B-based Rf + beta x MATURE ERP (no CRP). Adding the 3.24% CRP would be double counting."""
    ke = capm(1.0, rf=0.1110, erp=0.0423)
    assert ke == pytest.approx(0.1533)
    assert capm(1.0, rf=0.1110, erp=0.0423 + 0.0324) > ke  # the (wrong) double-counted version is higher


# ── Beta diagnostics and Damodaran sector beta ───────────────────────────
from src.beta_diagnostics import diagnose_window, get_window, make_returns  # noqa: E402
from src.beta_sector import parse_industry_betas  # noqa: E402

TK = "BANK.SA"


def _window(n=260, beta=1.2, hetero=False, fat=False, seed=0):
    rng = np.random.default_rng(seed)
    m = rng.normal(0, 0.03, n)
    scale = 0.004 + (0.08 * np.abs(m) if hetero else 0.0)
    e = rng.standard_t(3, n) * scale if fat else rng.normal(0, 1, n) * scale
    idx = pd.date_range("2021-01-01", periods=n, freq="W-FRI")
    return pd.DataFrame({TK: beta * m + e, "^BVSP": m}, index=idx)


def test_diagnose_recovers_beta_and_ci_contains_truth():
    d = diagnose_window(_window(), TK)
    assert d["beta"] == pytest.approx(1.2, abs=0.05)
    assert d["ci_hac_lo"] < 1.2 < d["ci_hac_hi"]
    assert d["p_breusch_pagan"] > 0.05  # homoskedastic errors: no rejection


def test_white_detects_heteroskedasticity_that_breusch_pagan_can_miss():
    """Variance grows with |market| (symmetric): White (has x^2) catches it; Breusch-Pagan (linear in x) may not."""
    d = diagnose_window(_window(hetero=True, n=400), TK)
    assert d["p_white"] < 0.05


def test_jarque_bera_flags_fat_tails_but_beta_stays_unbiased():
    d = diagnose_window(_window(fat=True, n=600, seed=3), TK)
    assert d["p_jarque_bera"] < 0.05 and d["kurtosis"] > 3
    assert d["beta"] == pytest.approx(1.2, abs=0.1)  # fat tails hurt inference, not the slope


def test_split_halves_detect_unstable_beta():
    w = _window(n=300, beta=1.0, seed=5)
    w.iloc[150:, 0] = 0.4 * w.iloc[150:, 1] + w.iloc[150:, 0] * 0  # beta drops to 0.4 in 2nd half
    d = diagnose_window(w, TK)
    assert d["beta_first_half"] > d["beta_second_half"] + 0.3


def test_get_window_has_no_lookahead():
    idx = pd.date_range("2019-01-04", "2026-06-30", freq="W-FRI")
    rets = pd.DataFrame({TK: 0.01, "^BVSP": 0.01}, index=idx)
    w = get_window(rets, TK, 2025, years=5)
    assert w.index.max() <= pd.Timestamp("2025-12-31")


def test_parse_industry_betas_reads_levered_beta():
    raw = pd.DataFrame([
        ["Date updated:", "2026-01-05", None, None, None, None],
        ["Industry Name", "Number of firms", "Beta", "D/E Ratio", "Effective Tax rate", "Unlevered beta"],
        ["Bank (Money Center)", 455, 0.5857, 1.79, 0.215, 0.2495],
        ["Total Market", 9000, 1.0, 0.5, 0.2, 0.8],
    ])
    out = parse_industry_betas(raw)
    assert out.loc[0, "industry"] == "Bank (Money Center)"
    assert out.loc[0, "beta"] == pytest.approx(0.5857)


# ── Distributions (DMPL), shares and valuation inputs ────────────────────
from src.transform import extract_distributions, extract_shares, fix_share_scale  # noqa: E402


def _dmpl(closing=1000.0):
    """Total equity sits under a WRONG label ('Participação dos Não Controladores'), as in Bradesco/BB/Santander."""
    def r(code, desc, val, col="Participação dos Não Controladores"):
        return {"CNPJ_CIA": "X", "DT_REFER": "2024-12-31", "ORDEM_EXERC": "ÚLTIMO", "ESCALA_MOEDA": "UNIDADE",
                "CD_CONTA": code, "DS_CONTA": desc, "COLUNA_DF": col, "VL_CONTA": val}
    return pd.DataFrame([
        r("5.01", "Saldos Iniciais", 900), r("5.03", "Saldos Iniciais Ajustados", 900),
        r("5.04", "Transações de Capital com os Sócios", -80),
        r("5.04.04", "Ações em Tesouraria Adquiridas", 0),
        r("5.04.06", "Dividendos", -50), r("5.04.07", "Juros sobre Capital Próprio", -30),
        r("5.05", "Resultado Abrangente Total", 180), r("5.05.01", "Lucro Líquido do Período", 180),
        r("5.06", "Mutações Internas do Patrimônio Líquido", 0), r("5.07", "Saldos Finais", closing),
        r("5.07", "Saldos Finais", 3, col="Patrimônio Líquido"),  # decoy column with the "right" label
    ])


_EQ = pd.DataFrame({"cnpj": ["X"], "year": [2024], "equity": [1000.0]})
_NI = pd.DataFrame({"cnpj": ["X"], "year": [2024], "net_income": [180.0]})


def test_distributions_identify_equity_column_by_value_not_label():
    d = extract_distributions(_dmpl(), _EQ, _NI).iloc[0]
    assert d["dividends_jcp"] == 80
    assert d["quality_ok"]
    assert d["dividends_jcp"] / 180 == pytest.approx(0.444, abs=1e-3)  # payout on net income of 180


def test_distributions_flag_year_when_statement_does_not_roll_forward():
    eq = _EQ.assign(equity=1100.0)  # closing 1100 but 900 - 80 + 180 = 1000 -> broken statement
    d = extract_distributions(_dmpl(closing=1100.0), eq, _NI).iloc[0]
    assert not d["quality_ok"] and abs(d["rollforward_resid"]) > 0.02


def test_fix_share_scale_handles_units_and_thousands():
    assert fix_share_scale(5_708_000_000, 189.2e9)[1] == 1       # BB: units
    assert fix_share_scale(11_026_869, 204.5e9)[1] == 1_000      # Itaú: thousands
    with pytest.raises(ValueError):
        fix_share_scale(1_000, 189.2e9)


def test_extract_shares_uses_latest_version_and_subtracts_treasury():
    comp = pd.DataFrame({"CNPJ_CIA": ["X", "X"], "DT_REFER": ["2025-12-31"] * 2, "VERSAO": [1, 2],
                         "QT_ACAO_TOTAL_CAP_INTEGR": [100, 120], "QT_ACAO_TOTAL_TESOURO": [5, 10],
                         "QT_ACAO_ORDIN_CAP_INTEGR": [50, 60], "QT_ACAO_ORDIN_TESOURO": [2, 4],
                         "QT_ACAO_PREF_CAP_INTEGR": [50, 60], "QT_ACAO_PREF_TESOURO": [3, 6]})
    out = extract_shares(comp).loc[0]
    assert out["shares_raw"] == 110 and out["on_raw"] == 56 and out["pn_raw"] == 54


def test_dmpl_cvm_double_deduction_is_flagged_and_accepted():
    """BB 2022: o saldo final do arquivo da CVM desconta os proventos duas vezes."""
    from src.transform import extract_distributions
    eq_end, div, ni_v = 158.0, 12.0, 27.0
    closing = eq_end - div                      # CVM deduz de novo
    opening = 142.0
    # abertura + proventos(-12) + lucro(27) + mutações internas(1) = 158 (balanço); arquivo mostra 146
    rows = []
    for code, desc, val in [("5.03", "Saldos Iniciais Ajustados", opening), ("5.04", "Transações de Capital", -div),
                            ("5.04.07", "Juros sobre Capital Próprio", -div), ("5.05", "Resultado Abrangente", ni_v),
                            ("5.05.01", "Lucro Líquido do Período", ni_v), ("5.05.02", "Outros", 0.0),
                            ("5.06", "Mutações Internas", 1.0), ("5.07", "Saldos Finais", closing)]:
        rows.append({"CNPJ_CIA": "X", "DT_REFER": "2022-12-31", "ORDEM_EXERC": "ÚLTIMO", "ESCALA_MOEDA": "UNIDADE",
                     "COLUNA_DF": "Patrimônio Líquido", "CD_CONTA": code, "DS_CONTA": desc, "VL_CONTA": val})
    eq = pd.DataFrame({"cnpj": ["X"], "year": [2022], "equity": [eq_end]})
    ni = pd.DataFrame({"cnpj": ["X"], "year": [2022], "net_income": [ni_v]})
    out = extract_distributions(pd.DataFrame(rows), eq, ni).iloc[0]
    assert out["cvm_double_deduction"] and out["quality_ok"] and out["dividends_jcp"] == div


def test_dupont_level1_components_add_up_to_consolidated_income():
    from src.dupont import _level1
    def r(code, val, year=2025):
        return {"CNPJ_CIA": "X", "DT_REFER": f"{year}-12-31", "ORDEM_EXERC": "ÚLTIMO", "ESCALA_MOEDA": "UNIDADE",
                "CD_CONTA": code, "DS_CONTA": "x", "VL_CONTA": val}
    dre = pd.DataFrame([r("3.03", 101.0), r("3.04", -95.4), r("3.05", 5.6), r("3.06", 11.2), r("3.08", 0.0),
                        r("3.09", 16.8), r("3.10", 0.0), r("3.11", 16.8)])
    out = _level1(dre).iloc[0]
    assert out["ni_cons"] == pytest.approx(16.8)
    assert out["gross"] + out["other_op"] + out["tax"] == pytest.approx(out["ni_cons"])
    # banco sem 3.11 (ex.: Itaú): usa 3.09
    dre2 = pd.DataFrame([r("3.03", 100.0), r("3.04", -60.0), r("3.05", 40.0), r("3.06", -5.0), r("3.09", 35.0)])
    assert _level1(dre2).iloc[0]["ni_cons"] == pytest.approx(35.0)
