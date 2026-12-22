#!/usr/bin/env python3
"""Draw docs/img/zone-accuracy.png from figures.json.  python3 docs/img/make_figures.py"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
D = json.loads((HERE / "figures.json").read_text(encoding="utf-8"))

# Palette shared by all repos. OURS = our result; STOCK = baseline.
OURS, OURS_LIGHT, OURS_PALE = "#f47230", "#f9a77e", "#fcd3be"
STOCK, STOCK_DARK = "#8c8c8c", "#555555"
BLUE, SKY, GREEN, PURPLE = "#0072b2", "#56b4e9", "#009e73", "#cc79a7"
INK, MUTED = "#222222", "#666666"

plt.rcParams.update({
    "font.size": 11, "axes.titlesize": 12, "axes.labelsize": 11,
    "axes.edgecolor": "#cccccc", "axes.labelcolor": MUTED, "text.color": INK,
    "xtick.color": MUTED, "ytick.color": INK, "figure.dpi": 150, "savefig.dpi": 150,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "font.family": "DejaVu Sans",
})


def clean(ax, grid="x"):
    ax.grid(axis=grid, color="#e6e6e6", lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def finish(fig, name, source, y=-0.06):
    fig.text(0.01, y, source, fontsize=8.5, color=MUTED, ha="left", va="top")
    fig.savefig(HERE / name, bbox_inches="tight", pad_inches=0.2, facecolor="white")
    plt.close(fig)


fig, (a, b) = plt.subplots(1, 2, figsize=(10, 3.0), gridspec_kw={"wspace": 0.75})


def bars(ax, labels, vals, colors, title, fmt="{:.2f}"):
    y = range(len(vals))
    ax.barh(list(y), vals, color=colors, height=0.62)
    ax.set_yticks(list(y), labels)
    ax.invert_yaxis()
    ax.set_xlim(0, 1.12)
    ax.set_xticks([0, 0.5, 1.0])
    for i, v in zip(y, vals):
        ax.text(v + 0.02, i, fmt.format(v), va="center", fontsize=11, color=INK)
    ax.set_title(title, loc="left", fontsize=11.5)
    clean(ax)


bars(a, D["loo"]["labels"], D["loo"]["acc"], [OURS, STOCK, STOCK],
     "10-28: adding WiFi features hurt")
a.set_xlabel("zone accuracy, leave-one-visit-out")
bars(b, D["tracker"]["labels"], D["tracker"]["bal"], [STOCK, OURS],
     "11-13 replay: the tracker did better")
b.set_xlabel("balanced accuracy, hand truth")
finish(fig, "zone-accuracy.png",
       "Two different tests, do not compare across panels. Left: 85 manual labels, 4 zones (2026-10-28). "
       "Right: replay of 11-03..11-13 (commit 7a4218f).", y=-0.1)
