"""Gráficos do relatório (PNG em outputs/figures). Cor fixa por banco em todos os gráficos.

    python -m src.plots
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.ticker import FuncFormatter, MultipleLocator, PercentFormatter  # noqa: E402

from src import config  # noqa: E402
from src.excess_return import roe_path  # noqa: E402

COLORS = {"Itaú Unibanco": "#257de0", "Bradesco": "#f47230", "Banco do Brasil": "#00b894", "Santander BR": "#f2a600"}
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
DIVERGING = LinearSegmentedColormap.from_list("div", ["#f47230", "#f2f2f2", "#257de0"])  # laranja = abaixo, azul = acima


def _x(v: float, d: int = 2) -> str:
    return f"{v:.{d}f}×".replace(".", ",")


def _style(ax) -> None:
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=INK2, length=0)
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)


def _save(fig, name: str) -> None:
    config.FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(config.FIGURES / name, dpi=150, facecolor="white", bbox_inches="tight")
    plt.close(fig)


def fig_football_field(res: pd.DataFrame) -> None:
    """Valor do modelo ÷ valor de mercado por classe, nos 3 cenários."""
    banks = list(COLORS)
    fig, ax = plt.subplots(figsize=(9, 4.2))
    for i, b in enumerate(banks):
        g = res[res["bank"] == b].set_index("scenario")
        r = g["value"] / g["mcap"]
        ax.barh(i, r["otimista"] - r["pessimista"], left=r["pessimista"], height=0.32, color=COLORS[b], alpha=0.35)
        ax.plot([r["base"]], [i], "o", ms=9, color=COLORS[b], mec="white", mew=2)
        ax.text(r["pessimista"] - 0.03, i, _x(r['pessimista']), ha="right", va="center", color=INK2, fontsize=9)
        ax.text(r["otimista"] + 0.03, i, _x(r['otimista']), ha="left", va="center", color=INK2, fontsize=9)
        ax.text(r["base"], i + 0.30, "base " + _x(r['base']), ha="center", va="bottom", color=INK, fontsize=9)
    ax.axvline(1, color=INK, lw=1.2)
    ax.text(1.02, -0.6, "preço de mercado = 1,0×", ha="left", va="center", color=INK, fontsize=9)
    ax.set_ylim(3.5, -0.85)
    ax.set_yticks(range(len(banks)), banks, color=INK)
    ax.set_xlim(0.45, 2.45)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: _x(v, 1)))
    _style(ax)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, lw=0.6)
    ax.set_title("Valor do modelo ÷ valor de mercado, por cenário (31/12/2025)", loc="left", color=INK, fontsize=12)
    fig.text(0.01, -0.02, "Excess Return sobre PL ex-ágio, Ke base 13,6%. Barra: pessimista a otimista; ponto: base (g = 5%). "
             "Mercado por classe ON/PN.", color=INK2, fontsize=8)
    _save(fig, "football_field.png")


def fig_roe_path(basis: pd.DataFrame, adj: pd.DataFrame, ke: float) -> None:
    """ROE ex-ágio histórico e trajetória projetada (base) até o ROE_LP, com o Ke."""
    fig, axes = plt.subplots(1, 4, figsize=(12, 3.6), sharey=True)
    for ax, (_, r) in zip(axes, basis.iterrows()):
        h = adj[(adj["bank"] == r["bank"]) & (adj["year"] >= 2016)]
        ax.plot(h["year"], h["roe_adj"], color=COLORS[r["bank"]], lw=2)
        yrs = np.arange(2025, 2031)
        ax.plot(yrs, np.r_[r["roe_adj_2025"], roe_path(r["roe_adj_2025"], r["roe_lp"])], color=COLORS[r["bank"]], lw=2, ls=(0, (3, 2)))
        ax.axhline(ke, color=INK2, lw=1)
        if r["bank"] == "Itaú Unibanco":
            ax.text(2016, ke + 0.004, "Ke 13,6%", color=INK2, fontsize=8)
        ax.yaxis.set_major_locator(MultipleLocator(0.04))
        ax.set_title(r["bank"], loc="left", color=INK, fontsize=10)
        ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
        ax.set_xticks([2016, 2020, 2025, 2030])
        _style(ax)
    fig.suptitle("ROE contábil ex-ágio (2016–2025) e trajetória do caso-base até o ROE de longo prazo", x=0.01, ha="left", color=INK, fontsize=12)
    fig.text(0.01, -0.03, "Linha cheia: histórico. Tracejada: convergência linear em 5 anos até a média de 10 anos (ROE_LP). Linha cinza: Ke.", color=INK2, fontsize=8)
    fig.tight_layout()
    _save(fig, "roe_trajetoria.png")


def fig_heatmap_ke_g(ke_g: pd.DataFrame) -> None:
    """Upside (valor ÷ mercado − 1) do caso-base para Ke × g."""
    fig, axes = plt.subplots(1, 4, figsize=(13, 3.8), sharey=True)
    gs = sorted(ke_g["g"].unique())
    for ax, b in zip(axes, COLORS):
        t = ke_g[ke_g["bank"] == b].pivot(index="g", columns="ke", values="upside").reindex(gs)
        im = ax.imshow(t.values, cmap=DIVERGING, vmin=-0.6, vmax=0.6, aspect="auto")
        ax.set_xticks(range(len(t.columns)), [f"{k * 100:.1f}".replace(".", ",") for k in t.columns], color=INK2, fontsize=8)
        ax.set_yticks(range(len(gs)), [f"{g * 100:.0f}%" for g in gs], color=INK2, fontsize=8)
        for i in range(t.shape[0]):
            for j in range(t.shape[1]):
                v = t.values[i, j]
                if np.isfinite(v):
                    ax.text(j, i, (f"{round(v * 100):+d}" if round(v * 100) else "0"), ha="center", va="center", fontsize=8, color=INK)
        ax.set_title(b, loc="left", color=INK, fontsize=10)
        ax.set_xlabel("Ke (%)", color=INK2, fontsize=8)
        for s in ax.spines.values():
            s.set_visible(False)
        ax.tick_params(length=0)
    axes[0].set_ylabel("g", color=INK2)
    fig.suptitle("Upside do caso-base (%) por Ke e crescimento perpétuo g", x=0.01, ha="left", color=INK, fontsize=12)
    fig.text(0.01, -0.03, "Azul: valor do modelo acima do mercado; laranja: abaixo. Ke central = 13,6%.", color=INK2, fontsize=8)
    fig.tight_layout()
    _save(fig, "sensibilidade_ke_g.png")


def fig_ke_methods(ks: pd.DataFrame, basis: pd.DataFrame) -> None:
    """Valor ÷ mercado sob as 4 variantes de Ke."""
    mc = basis.set_index("bank")["mcap_class"] * 1.0
    ks = ks.assign(ratio=ks["value"] / ks["bank"].map(mc))
    variants = list(ks["variant"].unique())
    fig, ax = plt.subplots(figsize=(9, 3.8))
    for i, b in enumerate(COLORS):
        g = ks[ks["bank"] == b].set_index("variant")
        ax.hlines(i, g["ratio"].min(), g["ratio"].max(), color=COLORS[b], alpha=0.3, lw=6)
        for k, (v, mk) in enumerate(zip(variants, ["o", "s", "^", "D"])):
            ax.plot(g.loc[v, "ratio"], i + (k - 1.5) * 0.11, mk, ms=8, color=COLORS[b], mec="white", mew=1.5)
    ax.axvline(1, color=INK, lw=1.2)
    ax.set_yticks(range(4), list(COLORS), color=INK)
    ax.invert_yaxis()
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: _x(v, 1)))
    _style(ax)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, lw=0.6)
    ax.set_title("Valor do modelo ÷ mercado sob quatro métodos de Ke (caso-base)", loc="left", color=INK, fontsize=12)
    handles = [plt.Line2D([], [], marker=m, ls="", color=INK2, ms=7, label=v) for v, m in zip(variants, ["o", "s", "^", "D"])]
    ax.legend(handles=handles, frameon=False, fontsize=8, ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.1))
    _save(fig, "ke_metodos.png")


def main() -> None:
    res = pd.read_parquet(config.DATA_PROCESSED / "excess_return.parquet")
    basis = pd.read_parquet(config.DATA_PROCESSED / "basis.parquet")
    from src.basis import adjusted_series
    from src.excess_return import ke_base
    fig_football_field(res)
    fig_roe_path(basis, adjusted_series(), ke_base())
    fig_heatmap_ke_g(pd.read_csv(config.OUTPUTS / "sens_ke_g.csv"))
    fig_ke_methods(pd.read_csv(config.OUTPUTS / "ke_sensitivity.csv"), basis)
    print(f"[OK] figures in {config.FIGURES}")


if __name__ == "__main__":
    main()
