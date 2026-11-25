"""One style for every figure (D-53): Elsevier widths, 300 dpi, fonts of at least the configured size, Okabe-Ito colours, perceptually uniform colour maps."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Iterable, Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

MM = 1.0 / 25.4
ISO = ("BRA", "RUS", "IND", "CHN", "ZAF")


def apply(settings) -> None:
    f = settings.figures
    plt.rcParams.update({"font.size": f.min_font_pt, "axes.titlesize": f.min_font_pt, "axes.labelsize": f.min_font_pt, "xtick.labelsize": f.min_font_pt, "ytick.labelsize": f.min_font_pt,
                         "legend.fontsize": f.min_font_pt, "figure.dpi": f.dpi, "savefig.dpi": f.dpi, "axes.linewidth": 0.6, "lines.linewidth": 1.0, "font.family": "DejaVu Sans",
                         "axes.spines.top": False, "axes.spines.right": False})


def size(settings, width: str, height_mm: float):
    return (settings.figures.width_mm[width] * MM, height_mm * MM)


def out_dir(settings) -> Path:
    d = settings.data_dir("figures") / settings.figures.out_dir
    (d / "data").mkdir(parents=True, exist_ok=True)
    return d


def save(settings, fig, name: str) -> Path:
    p = out_dir(settings) / f"{name}.png"
    fig.savefig(p, dpi=settings.figures.dpi)
    plt.close(fig)
    return p


def write_csv(settings, name: str, header: Sequence[str], rows: Iterable[Sequence[object]]) -> Path:
    p = out_dir(settings) / "data" / f"{name}.csv"
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(",".join(header) + "\n")
        for r in rows:
            f.write(",".join("" if v is None or (isinstance(v, float) and not np.isfinite(v)) else (f"{v:.6g}" if isinstance(v, (float, np.floating)) else str(v)) for v in r) + "\n")
    return p
