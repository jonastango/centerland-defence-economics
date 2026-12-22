"""Static PNG charts for the sensitivity results (light background, labelled, colour-blind-safe pair)."""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

BLUE, ORANGE = "#257de0", "#f47230"      # validated categorical slots 1-2 (dataviz reference palette)
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"


def _style(ax: plt.Axes) -> None:
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(MUTED)
    ax.tick_params(colors=TEXT, labelsize=9)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def tornado_chart(df: pd.DataFrame, path: Path, top: int = 16) -> None:
    """Horizontal tornado: saving at -20 % (blue) and +20 % (orange) around the case saving."""
    d = df[df.swing_M > 1e-6].head(top).iloc[::-1]
    base = float(df.saving_base_M.iloc[0])
    fig, ax = plt.subplots(figsize=(10, 0.42 * len(d) + 1.6))
    y = np.arange(len(d))
    for yy, (_, r) in zip(y, d.iterrows()):
        ax.barh(yy, r.saving_low_M - base, left=base, height=0.62, color=BLUE, edgecolor="white", linewidth=1)
        ax.barh(yy, r.saving_high_M - base, left=base, height=0.62, color=ORANGE, edgecolor="white", linewidth=1)
    ax.axvline(base, color=TEXT, linewidth=1)
    ax.set_yticks(y, d.label, fontsize=9)
    ax.set_xlabel("Saving vs doing nothing, recommended portfolio held fixed ($M)", color=TEXT)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.set_title(f"One-at-a-time sensitivity: each input -20% / +20% (case saving ${base:,.0f}M)",
                 color=TEXT, fontsize=11, loc="left")
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=BLUE), plt.Rectangle((0, 0), 1, 1, color=ORANGE)],
              labels=["input -20%", "input +20%"], frameon=False, loc="lower right", fontsize=9)
    _style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def sobol_chart(df: pd.DataFrame, path: Path, title: str, top: int = 12) -> None:
    """Grouped bars of first-order S1 and total ST with 95 % bootstrap CIs."""
    d = df.head(top).iloc[::-1]
    y = np.arange(len(d))
    fig, ax = plt.subplots(figsize=(10, 0.45 * len(d) + 1.6))
    h = 0.36
    ax.barh(y + h / 2, d.ST, height=h, color=ORANGE, xerr=d.ST_conf95, ecolor=MUTED, capsize=2,
            label="Total-order ST (incl. interactions)", edgecolor="white")
    ax.barh(y - h / 2, d.S1.clip(lower=0), height=h, color=BLUE, xerr=d.S1_conf95, ecolor=MUTED, capsize=2,
            label="First-order S1 (alone)", edgecolor="white")
    for yy, st, ci in zip(y, d.ST, d.ST_conf95):
        ax.text(st + ci + 0.012, yy + h / 2, f"{st:.3f}", va="center", fontsize=8, color=TEXT)
    ax.set_yticks(y, d.label, fontsize=9)
    ax.set_xlim(0, max(1.0, float(d.ST.max()) + 0.08))
    ax.set_xlabel("Sobol index (share of variance of the saving)", color=TEXT)
    ax.set_title(title, color=TEXT, fontsize=11, loc="left")
    ax.legend(frameon=False, loc="lower right", fontsize=9)
    _style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def discount_chart(df: pd.DataFrame, path: Path) -> None:
    """PV saving of the fixed portfolio against discount rate."""
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.plot(df.discount_rate * 100, df.saving_pv_M, color=BLUE, linewidth=2)
    for r in (0.0, 0.035, 0.07):
        row = df.iloc[(df.discount_rate - r).abs().argmin()]
        ax.plot(row.discount_rate * 100, row.saving_pv_M, "o", color=BLUE, markersize=7,
                markeredgecolor="white", markeredgewidth=2)
        ax.annotate(f"{row.discount_rate:.1%}: ${row.saving_pv_M:,.0f}M", (row.discount_rate * 100, row.saving_pv_M),
                    textcoords="offset points", xytext=(6, 8), fontsize=9, color=TEXT)
    ax.set_ylim(0, float(df.saving_pv_M.max()) * 1.15)
    ax.set_xlabel("Annual discount rate applied to costs and expected losses (%)", color=TEXT)
    ax.set_ylabel("Present-value saving vs doing nothing ($M)", color=TEXT)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    verdict = "still beats" if (df.saving_pv_M > 0).all() else "does NOT always beat"
    ax.set_title(f"Recommended portfolio {verdict} doing nothing at rates "
                 f"{df.discount_rate.min():.0%}-{df.discount_rate.max():.0%} (PV, fixed portfolio)",
                 color=TEXT, fontsize=11, loc="left")
    _style(ax)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)
