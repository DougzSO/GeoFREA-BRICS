"""One style for every figure (D-53): Elsevier widths, 300 dpi, fonts of at least the configured size, Okabe-Ito colours, perceptually uniform colour maps."""

from __future__ import annotations

import csv
from collections.abc import Iterable, Sequence
from pathlib import Path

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
                         "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none"})


def size(settings, width: str, height_mm: float):
    return (settings.figures.width_mm[width] * MM, height_mm * MM)


def out_dir(settings) -> Path:
    d = settings.data_dir("figures") / settings.figures.out_dir
    (d / "data").mkdir(parents=True, exist_ok=True)
    return d


def save(settings, fig, name: str) -> Path:
    """Write PNG and vector PDF into separate manuscript subfolders."""
    d = out_dir(settings)
    png_dir = d / "png"
    pdf_dir = d / "pdf"
    png_dir.mkdir(parents=True, exist_ok=True)
    pdf_dir.mkdir(parents=True, exist_ok=True)
    png = png_dir / f"{name}.png"
    pdf = pdf_dir / f"{name}.pdf"
    fig.savefig(png, dpi=settings.figures.dpi, facecolor="white", bbox_inches="tight")
    fig.savefig(pdf, facecolor="white", bbox_inches="tight", metadata={"Creator": "GeoFREA-BRICS"})
    plt.close(fig)
    return png




def write_csv(settings, name: str, header: Sequence[str], rows: Iterable[Sequence[object]]) -> Path:
    """Write standards-compliant CSV, including quoted text containing commas."""
    p = out_dir(settings) / "data" / f"{name}.csv"
    with open(p, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        for row in rows:
            values = []
            for value in row:
                if value is None:
                    values.append("")
                elif isinstance(value, (float, np.floating)) and not np.isfinite(value):
                    values.append("")
                elif isinstance(value, (float, np.floating)):
                    values.append(f"{float(value):.8g}")
                else:
                    values.append(value)
            writer.writerow(values)
    return p



