"""Layer 2 — clean raw CVM data into annual fundamentals per bank.

Output: data/processed/fundamentals.parquet
    bank, year, net_income (to controlling shareholders), equity (controlling),
    equity_begin, roe

    python -m src.transform
"""
from __future__ import annotations

import re
import unicodedata

import numpy as np
import pandas as pd

from src import config


def _norm(s: pd.Series) -> pd.Series:
    """Upper-case, accent-free text (robust to latin1/utf-8 differences)."""
    return s.astype(str).map(
        lambda x: unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode().upper().strip()
    )


def _last_year_only(df: pd.DataFrame) -> pd.DataFrame:
    """Keep current-year figures (ORDEM_EXERC == 'ÚLTIMO') and scale to R$."""
    df = df[_norm(df["ORDEM_EXERC"]) == "ULTIMO"].copy()
    df["year"] = pd.to_datetime(df["DT_REFER"]).dt.year
    scale = _norm(df["ESCALA_MOEDA"]).map({"MIL": 1_000, "UNIDADE": 1}).fillna(1_000)
    df["value"] = df["VL_CONTA"] * scale
    return df


# Net income attributable to the controlling shareholders.
# Bank DRE layouts change code across years (3.09 / 3.11 / 3.13 ...), so we
# select by description but take ONE row: the attributable-to-parent line.
# Fallback: the consolidated net income line when no split is reported.
_RE_CONTROLLER = re.compile(r"ATRIBUIDO.*(?:SOCIOS|ACIONISTAS).*CONTROLADOR")
_RE_NET_INCOME = re.compile(r"^LUCRO.*(?:LIQUIDO|CONSOLIDADO).*PERIODO")


def extract_net_income(dre: pd.DataFrame) -> pd.DataFrame:
    df = _last_year_only(dre)
    df["desc"] = _norm(df["DS_CONTA"])
    df["level"] = df["CD_CONTA"].str.count(r"\.")

    out = []
    for (cnpj, year), g in df.groupby(["CNPJ_CIA", "year"]):
        ctrl = g[g["desc"].str.contains(_RE_CONTROLLER)]
        pick = ctrl if not ctrl.empty else g[g["desc"].str.contains(_RE_NET_INCOME)]
        if pick.empty:
            continue
        row = pick.sort_values(["level", "CD_CONTA"]).iloc[0]  # top-most matching line
        out.append({"cnpj": cnpj, "year": year, "net_income": row["value"],
                    "ni_account": row["CD_CONTA"], "ni_source": "controller" if not ctrl.empty else "consolidated"})
    return pd.DataFrame(out)


def extract_equity(bpp: pd.DataFrame) -> pd.DataFrame:
    """Controlling equity = total equity (2.08 / 2.07 ...) minus non-controlling interests."""
    df = _last_year_only(bpp)
    df["desc"] = _norm(df["DS_CONTA"])
    df["level"] = df["CD_CONTA"].str.count(r"\.")

    out = []
    for (cnpj, year), g in df.groupby(["CNPJ_CIA", "year"]):
        total = g[(g["level"] == 1) & g["desc"].str.contains("PATRIMONIO LIQUIDO")]
        if total.empty:
            continue
        total = total.iloc[0]
        nci = g[g["CD_CONTA"].str.startswith(total["CD_CONTA"] + ".")
                & g["desc"].str.contains("NAO CONTROLADOR")]
        nci_val = nci.sort_values("level")["value"].iloc[0] if not nci.empty else 0.0
        out.append({"cnpj": cnpj, "year": year, "equity": total["value"] - nci_val,
                    "eq_account": total["CD_CONTA"]})
    return pd.DataFrame(out)


def compute_roe(ni: pd.DataFrame, eq: pd.DataFrame) -> pd.DataFrame:
    """ROE_t = NI_t / Equity_{t-1} (beginning-of-year equity)."""
    df = ni.merge(eq, on=["cnpj", "year"], how="inner").sort_values(["cnpj", "year"])
    prev = eq.assign(year=eq["year"] + 1)[["cnpj", "year", "equity"]].rename(columns={"equity": "equity_begin"})
    df = df.merge(prev, on=["cnpj", "year"], how="left")
    df["roe"] = df["net_income"] / df["equity_begin"]
    return df


def _load(stmt: str) -> pd.DataFrame:
    files = sorted((config.DATA_RAW / "cvm").glob(f"{stmt}_*.parquet"))
    return pd.concat([pd.read_parquet(f) for f in files], ignore_index=True) if files else pd.DataFrame()


def coverage_report(df: pd.DataFrame) -> pd.DataFrame:
    """Years x banks matrix — flags gaps (e.g. the old 'stops in 2019' bug)."""
    return df.pivot_table(index="year", columns="bank", values="roe", aggfunc="count").fillna(0).astype(int)


# ── Distributions (dividends, JCP, buybacks) from the DMPL ───────────────────
def _pick_equity_column(g: pd.DataFrame, equity_end: float) -> tuple[str | None, float]:
    """Find the DMPL column holding total controlling equity.

    Column LABELS are unreliable in the CVM files (e.g. Bradesco/BB/Santander publish the
    total under 'Participação dos Não Controladores'), so the column is identified by VALUE:
    the one whose closing balance (5.07) matches the equity taken from the balance sheet.
    """
    closing = g[g["CD_CONTA"] == "5.07"].groupby("COLUNA_DF")["value"].sum()
    if closing.empty or not equity_end:
        return None, np.nan
    err = (closing - equity_end).abs() / abs(equity_end)
    return err.idxmin(), float(err.min())


def extract_distributions(dmpl: pd.DataFrame, eq: pd.DataFrame, ni: pd.DataFrame | None = None) -> pd.DataFrame:
    """Dividends + JCP paid, net buybacks and quality checks, per bank-year (R$).

    Quality flags (a year is used only if all pass, see `quality_ok`):
    * the total-equity column is found by VALUE (closing balance within 1% of the balance sheet);
    * the statement rolls forward (opening + transactions + comprehensive result + internal = closing, within 2%);
    * the net income from the DRE appears among the DMPL's 5.05.01 values (any column, within 0.5%).
    """
    df = _last_year_only(dmpl)
    df["desc"] = _norm(df["DS_CONTA"])
    eq_end = eq.set_index(["cnpj", "year"])["equity"]
    ni_map = ni.set_index(["cnpj", "year"])["net_income"] if ni is not None else pd.Series(dtype=float)
    out = []
    for (cnpj, year), g in df.groupby(["CNPJ_CIA", "year"]):
        if (cnpj, year) not in eq_end.index:
            continue
        col, err = _pick_equity_column(g, eq_end[(cnpj, year)])
        if col is None:
            continue
        c = g[g["COLUNA_DF"] == col]
        v = lambda code: float(c.loc[c["CD_CONTA"] == code, "value"].sum())  # noqa: E731
        lvl2 = c[c["CD_CONTA"].str.match(r"^5\.04\.\d{2}$")]
        pay = lvl2["desc"].str.contains("DIVIDENDO|JUROS SOBRE CAPITAL") & ~lvl2["desc"].str.contains("PRESCRIT")
        opening = v("5.03") if (c["CD_CONTA"] == "5.03").any() else v("5.01") + v("5.02")
        resid = v("5.07") - (opening + v("5.04") + v("5.05") + v("5.06"))
        ni_ref = ni_map.get((cnpj, year), np.nan)
        cand = g.loc[g["CD_CONTA"] == "5.05.01", "value"].to_numpy()
        ni_found = bool(len(cand) and np.isfinite(ni_ref) and (np.abs(cand - ni_ref) / abs(ni_ref) < 0.005).any())
        resid_pct = resid / v("5.07") if v("5.07") else np.nan
        div = -float(lvl2.loc[pay, "value"].sum())
        # CVM file artifact (BB 2022): closing balance deducts dividends/JCP a second time, so the roll-forward
        # residual equals minus the distributions and closing + distributions equals the balance-sheet equity.
        double_ded = bool(div > 0 and abs(resid + div) < 0.01 * div
                          and abs(v("5.07") + div - eq_end[(cnpj, year)]) < 0.01 * abs(eq_end[(cnpj, year)]))
        if double_ded:
            err = abs(v("5.07") + div - eq_end[(cnpj, year)]) / abs(eq_end[(cnpj, year)])
            resid_pct = (resid + div) / v("5.07")
        out.append({"cnpj": cnpj, "year": year, "ni_found_in_dmpl": ni_found, "cvm_double_deduction": double_ded,
                    "quality_ok": bool(err < 0.01 and abs(resid_pct) < 0.02 and ni_found), "dividends_jcp": div,
                    "buyback_net": -float(lvl2.loc[lvl2["CD_CONTA"].isin(["5.04.04", "5.04.05"]), "value"].sum()),
                    "ni_dmpl": v("5.05.01"), "oci": v("5.05.02"),
                    "col_match_err": err, "rollforward_resid": resid_pct})
    return pd.DataFrame(out)


def extract_goodwill(bpa: pd.DataFrame) -> pd.DataFrame:
    """Goodwill (R$) from the asset side of the balance sheet (CVM 1.07.02 / 1.08.02, line 'Goodwill').

    Only some banks report goodwill on its own line (Santander does; Itaú, Bradesco and BB keep it inside
    'Intangíveis' or 'Investimentos'). Banks without the line get goodwill = 0 and goodwill_reported = False.
    """
    df = _last_year_only(bpa)
    df["desc"] = _norm(df["DS_CONTA"])
    df["level"] = df["CD_CONTA"].str.count(r"\.")
    g = df[df["desc"] == "GOODWILL"].sort_values(["CNPJ_CIA", "year", "level"])
    g = g.groupby(["CNPJ_CIA", "year"], as_index=False).first()
    return pd.DataFrame({"cnpj": g["CNPJ_CIA"], "year": g["year"], "goodwill": g["value"], "goodwill_reported": True})


def extract_shares(comp: pd.DataFrame) -> pd.DataFrame:
    """Shares outstanding (total - treasury) from the capital composition, latest version per year."""
    c = comp.copy()
    c["year"] = pd.to_datetime(c["DT_REFER"]).dt.year
    c = c.sort_values(["CNPJ_CIA", "year", "DT_REFER", "VERSAO"]).groupby(["CNPJ_CIA", "year"]).tail(1)
    return pd.DataFrame({"cnpj": c["CNPJ_CIA"], "year": c["year"],
                         "shares_raw": c["QT_ACAO_TOTAL_CAP_INTEGR"] - c["QT_ACAO_TOTAL_TESOURO"],
                         "on_raw": c["QT_ACAO_ORDIN_CAP_INTEGR"] - c["QT_ACAO_ORDIN_TESOURO"],
                         "pn_raw": c["QT_ACAO_PREF_CAP_INTEGR"] - c["QT_ACAO_PREF_TESOURO"]}).reset_index(drop=True)


def fix_share_scale(shares_raw: float, equity: float) -> tuple[float, int]:
    """CVM reports shares in units for some companies and in thousands for others.
    Book value per share must be plausible (R$ 1–200); otherwise multiply by 1,000."""
    for scale in (1, 1_000):
        if 1 <= equity / (shares_raw * scale) <= 200:
            return shares_raw * scale, scale
    raise ValueError(f"implausible book value per share for equity={equity:.3g}, shares={shares_raw:.3g}")


def main() -> None:
    names = {b["cnpj"]: b["name"] for b in config.BANKS}
    ni = extract_net_income(_load("DRE"))
    eq = extract_equity(_load("BPP"))
    df = compute_roe(ni, eq)
    gw = extract_goodwill(_load("BPA"))
    df = df.merge(gw, on=["cnpj", "year"], how="left")
    df["goodwill"] = df["goodwill"].fillna(0.0)
    df["goodwill_reported"] = df["goodwill_reported"].fillna(False).astype(bool)
    df.insert(0, "bank", df["cnpj"].map(names))
    config.DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    df.to_parquet(config.DATA_PROCESSED / "fundamentals.parquet", index=False)
    dist = extract_distributions(_load("DMPL"), eq, ni)
    dist.insert(0, "bank", dist["cnpj"].map(names))
    dist.to_parquet(config.DATA_PROCESSED / "distributions.parquet", index=False)
    comp = pd.concat([pd.read_parquet(f) for f in sorted((config.DATA_RAW / "cvm").glob("COMP_*.parquet"))])
    sh = extract_shares(comp)
    sh.insert(0, "bank", sh["cnpj"].map(names))
    sh.to_parquet(config.DATA_PROCESSED / "shares_raw.parquet", index=False)
    print(coverage_report(df))
    print(df.pivot_table(index="year", columns="bank", values="roe").map("{:.1%}".format))


if __name__ == "__main__":
    main()
