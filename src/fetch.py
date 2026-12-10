"""Layer 1 — raw data collection. Everything lands in data/raw/ as Parquet.

    python -m src.fetch
"""
from __future__ import annotations

import io
import zipfile
from urllib.parse import quote

import pandas as pd
import requests

from src import config

CVM_URL = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_{year}.zip"
SGS_URL = ("https://api.bcb.gov.br/dados/serie/bcdata.sgs.{serie}/dados"
           "?formato=json&dataInicial=01/01/{ini}&dataFinal=31/12/{fim}")
PTD_URL = ("https://www.tesourotransparente.gov.br/ckan/dataset/df56aa42-484a-4a59-8184-7676580c81e3/"
           "resource/796d2059-14e9-44e3-80c9-2d9e30b405c1/download/precotaxatesourodireto.csv")
FOCUS_URL = "https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata/ExpectativasMercadoAnuais"
DAMODARAN_BASE = "https://pages.stern.nyu.edu/~adamodar/pc/datasets/"
STATEMENTS = ["DRE", "BPA", "BPP", "DFC_MI", "DMPL"]  # income, assets, liabilities+equity, cash flow, equity changes


def _cvm_zip(year: int) -> zipfile.ZipFile | None:
    try:
        r = requests.get(CVM_URL.format(year=year), timeout=120)
        r.raise_for_status()
        return zipfile.ZipFile(io.BytesIO(r.content))
    except Exception as exc:  # noqa: BLE001
        print(f"  [WARN] DFP {year} unavailable: {exc}")
        return None


def _read_statement(zf: zipfile.ZipFile, stmt: str) -> pd.DataFrame:
    """Consolidated file for a statement (e.g. dfp_cia_aberta_DRE_con_2023.csv)."""
    names = [n for n in zf.namelist() if f"_{stmt}_con_" in n]
    if not names:
        return pd.DataFrame()
    return pd.read_csv(zf.open(names[0]), sep=";", encoding="latin1", dtype={"CD_CONTA": str})


def fetch_cvm(years=None, statements=None) -> None:
    years = years or range(config.START_YEAR, config.END_YEAR + 1)
    statements = statements or STATEMENTS
    cnpjs = {b["cnpj"] for b in config.BANKS}
    out = config.DATA_RAW / "cvm"
    out.mkdir(parents=True, exist_ok=True)
    for year in years:
        print(f"[CVM] DFP {year}")
        zf = _cvm_zip(year)
        if zf is None:
            continue
        for stmt in statements:
            df = _read_statement(zf, stmt)
            if df.empty:
                print(f"  [WARN] {stmt} {year}: file not found")
                continue
            df = df[df["CNPJ_CIA"].isin(cnpjs)]
            df.to_parquet(out / f"{stmt}_{year}.parquet", index=False)
            print(f"  {stmt}: {len(df):>6} rows | banks: {df['CNPJ_CIA'].nunique()}")
        # share counts (capital composition) are inside the same DFP zip
        comp = [n for n in zf.namelist() if "composicao_capital" in n]
        if comp:
            c = pd.read_csv(zf.open(comp[0]), sep=";", encoding="latin1")
            c[c["CNPJ_CIA"].isin(cnpjs)].to_parquet(out / f"COMP_{year}.parquet", index=False)


def fetch_sgs(serie: int, name: str) -> None:
    rows = []
    for ini in range(config.START_YEAR, config.END_YEAR + 1, 10):  # API limit ~10y/request
        fim = min(ini + 9, config.END_YEAR)
        r = requests.get(SGS_URL.format(serie=serie, ini=ini, fim=fim), timeout=60)
        r.raise_for_status()
        rows.extend(r.json())
    df = pd.DataFrame(rows)
    df["data"] = pd.to_datetime(df["data"], dayfirst=True)
    df["valor"] = pd.to_numeric(df["valor"])
    (config.DATA_RAW / "bcb").mkdir(parents=True, exist_ok=True)
    df.to_parquet(config.DATA_RAW / "bcb" / f"{name}.parquet", index=False)
    print(f"[BCB] {name}: {len(df)} obs")


def fetch_ntnb() -> None:
    """Tesouro Direto historical rates; keeps only the IPCA-linked bonds (NTN-B family)."""
    r = requests.get(PTD_URL, timeout=300)
    r.raise_for_status()
    df = pd.read_csv(io.BytesIO(r.content), sep=";", decimal=",", encoding="latin1")
    df = df[df["Tipo Titulo"].str.startswith("Tesouro IPCA+")].copy()
    df["data_base"] = pd.to_datetime(df["Data Base"], dayfirst=True)
    df["vencimento"] = pd.to_datetime(df["Data Vencimento"], dayfirst=True)
    df = df.rename(columns={"Tipo Titulo": "tipo", "Taxa Compra Manha": "taxa_compra"})
    out = config.DATA_RAW / "tesouro"
    out.mkdir(parents=True, exist_ok=True)
    df[["tipo", "data_base", "vencimento", "taxa_compra"]].to_parquet(out / "ntnb.parquet", index=False)
    print(f"[TESOURO] NTN-B: {len(df)} rows, {df['data_base'].min().date()} -> {df['data_base'].max().date()}")


def fetch_focus_ipca() -> None:
    """Focus annual IPCA expectations (median), all reference years, since 2009-12."""
    flt = quote("Indicador eq 'IPCA' and baseCalculo eq 0 and Data ge '2009-12-01'")
    sel = quote("Data,DataReferencia,Mediana")
    r = requests.get(f"{FOCUS_URL}?$filter={flt}&$select={sel}&$format=json&$top=100000", timeout=180)
    r.raise_for_status()
    df = pd.DataFrame(r.json()["value"])
    df["Data"] = pd.to_datetime(df["Data"])
    df["DataReferencia"] = df["DataReferencia"].astype(int)
    out = config.DATA_RAW / "bcb"
    out.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out / "focus_ipca.parquet", index=False)
    print(f"[FOCUS] IPCA expectations: {len(df)} rows, up to {df['Data'].max().date()}")


def fetch_damodaran() -> None:
    """Raw Damodaran files: implied ERP (S&P 500), country risk premiums, sector betas."""
    out = config.DATA_RAW / "damodaran"
    out.mkdir(parents=True, exist_ok=True)
    for name in ["histimpl.xls", "ctryprem.xlsx", "betaemerg.xls", "betaGlobal.xls"]:
        r = requests.get(DAMODARAN_BASE + name, timeout=120)
        r.raise_for_status()
        (out / name).write_bytes(r.content)
        print(f"[DAMODARAN] {name}: {len(r.content) / 1e3:.0f} kB")


def fetch_prices() -> None:
    import yfinance as yf

    tickers = ([b["ticker"] for b in config.BANKS] + [b[k] for b in config.BANKS for k in ("ticker_on", "ticker_pn") if k in b]
               + [config.MARKET_INDEX])
    px = yf.download(tickers, start=f"{config.START_YEAR - 5}-01-01",
                     end=f"{config.END_YEAR + 1}-01-01", auto_adjust=False, progress=False)
    (config.DATA_RAW / "market").mkdir(parents=True, exist_ok=True)
    for field in ["Close", "Adj Close"]:
        px[field].to_parquet(config.DATA_RAW / "market" / f"{field.lower().replace(' ', '_')}.parquet")
    print(f"[YF] prices: {px.shape[0]} days, {len(tickers)} tickers")


FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={start}-01-01&coed={end}-12-31"


def fetch_fred() -> None:
    """UST 10y (DGS10) and 10y breakeven inflation (T10YIE), % a.a. — inputs of the Option A sensitivity."""
    out = config.DATA_RAW / "fred"
    out.mkdir(parents=True, exist_ok=True)
    for sid in ["DGS10", "T10YIE"]:
        r = requests.get(FRED_CSV.format(sid=sid, start=config.START_YEAR, end=config.END_YEAR), timeout=60)
        r.raise_for_status()
        df = pd.read_csv(io.StringIO(r.text), na_values=["."])
        df.columns = ["date", "value"]
        df["date"] = pd.to_datetime(df["date"])
        df.dropna().to_parquet(out / f"{sid.lower()}.parquet", index=False)
        print(f"[FRED] {sid}: {df['value'].notna().sum()} obs")


def main() -> None:
    fetch_cvm()
    fetch_sgs(432, "selic_meta")
    fetch_sgs(433, "ipca_mensal")
    fetch_ntnb()
    fetch_focus_ipca()
    fetch_damodaran()
    fetch_fred()
    fetch_prices()


if __name__ == "__main__":
    main()
