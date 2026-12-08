"""Figures 1-5 and 7-8 of the manuscript (D-53): ``python -m gfb.figures.make [--figs 1,2,...]``.

Five countries as columns (BRA, RUS, IND, CHN, ZAF), the same colour scale of a variable in every country, Elsevier widths, 300 dpi, PNG; PNG/PDF/SVG per country and one CSV with the data of each
figure (``figures/manuscript/data``). Every value comes from the pipeline outputs (``outputs/qc`` and ``outputs``, rasters of ``interim`` and ``outputs/lcoe``); nothing is typed here.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import to_hex
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter

from gfb.core.config import load_settings
from gfb.figures import style as S
from gfb.figures.geo import GeoInfo, draw_raster, frame, read_decimated

TECHS = ("solar_pv", "wind_onshore")
NAME = {"solar_pv": "Solar PV", "wind_onshore": "Onshore wind"}
ANCHOR_LABEL = {"i": "(i) current investment", "ii": "(ii) official plan", "iii": "(iii) Paris-compatible"}
ANCHOR_LS = {"i": "-", "ii": "--", "iii": ":"}
F2_UNAVAILABLE_LABEL = "Inside country — unavailable/NoData (reason unresolved)"   # f_avail.tif stores NaN for criterion exclusion, scope masks and missing layers alike (G28)
LCOE_SCALE_USD_MWH = (20.0, 120.0)  # F4 common scale (D-73, author decision 2026-12-06; measured on the full rasters, not on a sample)


class Ctx:
    def __init__(self, settings):
        self.s = settings
        self.root = Path(__file__).resolve().parents[3]
        self.qc = settings.data_dir("outputs") / "qc"
        self.names = {c.iso3: c.name for c in settings.countries}
        self._geo: dict[str, GeoInfo] = {}
        self._cache: dict[str, object] = {}

    def geo(self, iso, padding: float = 0.02):
        key = f"{iso}_{padding:.3f}"
        if key not in self._geo:
            self._geo[key] = GeoInfo(self.s, iso, self.names[iso], padding=padding)
        return self._geo[key]




    def js(self, kind, iso):
        key = f"{kind}_{iso}"
        if key not in self._cache:
            self._cache[key] = json.loads((self.qc / f"{kind}_{iso}.json").read_text(encoding="utf-8"))
        return self._cache[key]

    def facts(self, iso):
        return json.loads((self.s.data_dir("outputs") / f"narrative_facts_{iso}.json").read_text(encoding="utf-8"))

    def raster(self, path):
        key = f"r_{path}"
        if key not in self._cache:
            self._cache[key] = read_decimated(path, self.s.figures.display_pixels)
        return self._cache[key]


def layout(fig, heights, n, cbar: bool = True, hspace: float = 0.3):
    """Grid of axes (rows with the given height ratios) plus, when ``cbar``, a thin row for a horizontal colour bar below the maps (no overlap with the scale bars)."""
    rows = len(heights) + (2 if cbar else 0)
    ratios = list(heights) + ([0.45, 0.12] if cbar else [])
    gs = fig.add_gridspec(rows, n, height_ratios=ratios, hspace=hspace, wspace=0.22, left=0.07, right=0.99, top=0.93, bottom=0.17 if cbar else 0.1)
    axs = np.array([[fig.add_subplot(gs[r, c]) for c in range(n)] for r in range(len(heights))])
    cax = None
    if cbar:
        c0, c1 = (0, 1) if n == 1 else (1, n - 1)
        cax = fig.add_subplot(gs[-1, c0:max(c1, c0 + 1)])
    return axs, cax


def col_title(fig, ax, text: str, size: float) -> None:
    """Title centred on the column (the equal-aspect axes of different countries have different heights)."""
    pos = ax.get_position(original=True)
    fig.text(pos.x0 + pos.width / 2, pos.y1 + 0.004, text, ha="center", va="bottom", fontsize=size)


def _groups(isos: list[str]):
    """The full figure plus one figure per country (single-column width)."""
    yield "all", isos
    for iso in isos:
        yield iso, [iso]


def _name(base: str, tag: str) -> str:
    return base if tag == "all" else f"{base}_{tag}"


def _width(tag: str) -> str:
    return "double" if tag == "all" else "single"


# --------------------------------------------------------------------------------------------------------------------------------------------
def _compass_rose(fig, rect=(0.90, 0.035, 0.075, 0.12)):
    """Place the shared geometric compass rose in figure coordinates."""
    ax = fig.add_axes(rect)
    return _draw_compass(ax)




def _style_axes(ax):
    ax.tick_params(axis="both", labelsize=7.0, length=2, pad=2)
    for spine in ax.spines.values():
        spine.set_color("#B8B8B8")
        spine.set_linewidth(0.5)




def _scenario_anchor(inv, key):
    anchor = inv.get("anchors", {}).get(key, {})
    if anchor.get("value") is None:
        return None, anchor
    return inv.get("by_budget", {}).get(f"anchor_{key}"), anchor




def _draw_compass(ax):
    """Geometric eight-point compass rose; North alone is labelled."""
    from matplotlib.patches import Polygon
    ax.set_xlim(-1.22, 1.22)
    ax.set_ylim(-1.34, 1.18)
    ax.set_aspect("equal")
    ax.axis("off")
    vertices = []
    for i in range(16):
        angle = np.deg2rad(90.0 - 22.5 * i)
        if i % 2:
            radius = 0.14
        else:
            radius = 1.0 if i % 4 == 0 else 0.70
        vertices.append((radius*np.cos(angle), radius*np.sin(angle)))
    for i in range(16):
        tri = [(0.0, 0.0), vertices[i], vertices[(i+1) % 16]]
        face = "#444444" if i % 2 == 0 else "#FFFFFF"
        ax.add_patch(Polygon(tri, closed=True, facecolor=face,
                             edgecolor="#444444", linewidth=0.45))
    ax.add_patch(Polygon(vertices, closed=True, fill=False,
                         edgecolor="#333333", linewidth=0.65))
    ax.text(0, 1.10, "N", ha="center", va="bottom", fontsize=7.0,
            weight="bold", color="#222222")
    return ax


def _card_border(ax, color="#CCCCCC", linewidth=0.8):
    from matplotlib.patches import Rectangle
    ax.add_patch(Rectangle((0, 0), 1, 1, transform=ax.transAxes,
                           fill=False, edgecolor=color, linewidth=linewidth,
                           zorder=30, clip_on=False))


def _equal_card(fig, cell, ax):
    """Frame a grid cell (not the equal-aspect axes) so that the cards of different countries have the same size; the map stays centred in it."""
    from matplotlib.patches import Rectangle
    ax.set_anchor("C")
    pos = cell.get_position(fig)
    fig.add_artist(Rectangle((pos.x0, pos.y0), pos.width, pos.height, transform=fig.transFigure,
                             fill=False, edgecolor="#CCCCCC", linewidth=0.8, zorder=30))
    return pos


def _scale_align(iso: str) -> str:
    """ZAF: a lower-left bar runs over the south-west coast, so it goes to the lower right in every figure."""
    return "right" if iso == "ZAF" else "left"


def _scale_bar_inside(ax, geo, scale_km, align="left", margin=0.055):
    """Draw one scale bar inside the lower map margin (``align`` left or right). A negative ``margin`` puts a left bar beside the map, inside a card wider than the axes."""
    if not scale_km or scale_km <= 0:
        return
    x0, x1, y0, y1 = geo.extent
    length = float(scale_km)*1000.0
    xx = x0 + margin*(x1-x0) if align == "left" else x1 - margin*(x1-x0) - length
    yy = y0 + 0.075*(y1-y0)
    ax.plot([xx, xx+length], [yy, yy], color="#222222", lw=1.2,
            solid_capstyle="butt", zorder=15, clip_on=False)
    ax.plot([xx, xx], [yy-0.006*(y1-y0), yy+0.006*(y1-y0)],
            color="#222222", lw=0.8, zorder=15, clip_on=False)
    ax.plot([xx+length, xx+length], [yy-0.006*(y1-y0), yy+0.006*(y1-y0)],
            color="#222222", lw=0.8, zorder=15, clip_on=False)
    ax.text(xx, yy+0.018*(y1-y0), f"{scale_km:,.0f} km", ha="left",
            va="bottom", fontsize=7.0, color="#222222", zorder=15,
            bbox={"facecolor":"white", "edgecolor":"none", "alpha":0.78, "pad":1.1})


def _find_d55_facts(fact_doc):
    """Find D-55 spatial facts across current and legacy JSON nesting layouts."""
    def has_spatial(value):
        return (isinstance(value, dict)
                and isinstance(value.get("sites"), dict)
                and isinstance(value.get("displaced_units"), dict))

    def walk(node):
        if isinstance(node, dict):
            if has_spatial(node):
                yield node
            for child in node.values():
                yield from walk(child)
        elif isinstance(node, list):
            for child in node:
                yield from walk(child)

    if not isinstance(fact_doc, dict):
        raise TypeError(f"narrative_facts document must be an object, got {type(fact_doc).__name__}")

    # Search explicitly named reference-scenario containers first; this avoids
    # accidentally selecting the ordinary national anchors (i), (ii) or (iii).
    for key, value in fact_doc.items():
        norm = str(key).lower().replace("_", "").replace(" ", "")
        if norm in {"reference_scenario", "referencescenario", "d55", "d-55"} or "d-55" in norm:
            for candidate in walk(value):
                return candidate

    anchors = fact_doc.get("anchors", {})
    if isinstance(anchors, dict):
        for key, value in anchors.items():
            norm = str(key).lower().replace("_", "").replace(" ", "")
            if norm in {"d55", "d-55", "reference", "referencescenario", "1%gdp/yr"} or "d-55" in norm:
                for candidate in walk(value):
                    return candidate

    top_keys = list(fact_doc.keys())
    ref = fact_doc.get("reference_scenario")
    ref_keys = list(ref.keys()) if isinstance(ref, dict) else type(ref).__name__
    raise KeyError(
        "central D-55 spatial facts not found; "
        f"top-level keys={top_keys}; reference_scenario keys/type={ref_keys}"
    )



def fig1(ctx: Ctx) -> None:
    """Publication schematic with separate suitability and technical-potential branches."""
    from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

    s = ctx.s
    fig = plt.figure(figsize=S.size(s, "double", 66))
    ax = fig.add_axes([0, 0, 1, 1])                       # full width: the 7 pt labels (D-53) need it
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    def box(x, y, w, h, title, subtitle, edge="#777777", face="#FFFFFF"):
        patch = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.008,rounding_size=0.012",
                               transform=ax.transAxes, facecolor=face, edgecolor=edge, linewidth=0.8)
        ax.add_patch(patch)
        ax.text(x+w/2, y+h*0.80, title, ha="center", va="center", fontsize=7.2,
                weight="bold", transform=ax.transAxes)
        ax.text(x+w/2, y+h*0.34, subtitle, ha="center", va="center", fontsize=7.0,
                color="#444444", transform=ax.transAxes)

    def arrow(p1, p2, color="#555555", rad=0.0):
        ax.add_patch(FancyArrowPatch(p1, p2, transform=ax.transAxes, arrowstyle="-|>",
                                     mutation_scale=7, linewidth=0.8, color=color,
                                     connectionstyle=f"arc3,rad={rad}"))

    box(0.012, 0.29, 0.138, 0.42, "Harmonised data", "resources\nland cover\nterrain\ngrid • roads")
    box(0.180, 0.29, 0.112, 0.42, "Eligibility", "hard\nexclusions\navailable area")
    box(0.345, 0.59, 0.185, 0.31, "Suitability", "AHP weights • TOPSIS\npriority-zone\nuncertainty", edge="#CC8A00", face="#FFF9EC")
    box(0.345, 0.11, 0.185, 0.31, "Technical potential", "resource thresholds\npower density\nparametric Monte Carlo", edge="#0072B2", face="#F0F7FB")
    box(0.575, 0.29, 0.116, 0.42, "Spatial LCOE", "CAPEX • O&M\nWACC\nconnection\nsupply curves")
    box(0.722, 0.29, 0.116, 0.42, "Thermal\nscreening", "GFC • SRMC\ncarbon price")
    box(0.869, 0.29, 0.116, 0.42, "Investment", "allocation &\ndisplacement")

    arrow((0.158, 0.50), (0.172, 0.50))
    arrow((0.300, 0.50), (0.318, 0.50))
    arrow((0.318, 0.50), (0.337, 0.745), rad=-0.12)
    arrow((0.318, 0.50), (0.337, 0.265), rad=0.12)
    arrow((0.538, 0.745), (0.570, 0.57), rad=-0.08)
    arrow((0.538, 0.265), (0.570, 0.43), rad=0.08)
    arrow((0.699, 0.50), (0.714, 0.50))
    arrow((0.846, 0.50), (0.861, 0.50))

    ax.text(0.5, 0.965, "GeoFREA-BRICS analytical workflow", ha="center", va="top",
            fontsize=9, weight="bold", transform=ax.transAxes)
    ax.text(0.5, 0.035,
            "Five countries • solar PV and onshore wind • 0.01° grid • uncertainty propagated within declared model stages",
            ha="center", va="bottom", fontsize=7.0, color="#444444", transform=ax.transAxes)
    S.save(s, fig, "fig1_framework")



def _avail(ctx: Ctx, iso: str, tech: str):
    base = ctx.s.data_dir("interim") / iso / "criteria" / tech
    fa, lon, lat = ctx.raster(base / "f_avail.tif")
    if not (base / "p_top25.tif").is_file():                    # stated in the figure and on the console: the raster of this country was not retained (regenerate with gfb.suitability.uncertainty)
        print(f"WARNING: {iso} {tech}: p_top25.tif not found; the panel shows the available area only", flush=True)
        return fa, np.full_like(fa, np.nan), lon, lat
    pt, _, _ = ctx.raster(base / "p_top25.tif")
    return fa, pt, lon, lat


def _country_mask_fraction(mask_path, grid_path, shape):
    """Fraction of country pixels in each block of the decimated grid. The mask must share the grid of ``grid_path`` (checked); it is read in floating point because
    the GDAL average of a uint8 raster rounds to 0 or 1 and loses the coastal blocks."""
    import rasterio
    from rasterio.enums import Resampling

    with rasterio.open(mask_path) as m, rasterio.open(grid_path) as g:
        if m.shape != g.shape or m.transform != g.transform or str(m.crs) != str(g.crs):
            raise ValueError(f"{mask_path}: the country mask does not share the grid of {grid_path}")
        full_fa = g.read(1, masked=True)
        outside = int(((~np.ma.getmaskarray(full_fa)) & (np.ma.getdata(full_fa) > 0) & (m.read(1) == 0)).sum())   # full resolution: the decimated grids differ by sub-pixel shifts at the edges
        if outside:
            raise ValueError(f"{grid_path}: {outside} available pixels fall outside the country mask")
        return m.read(1, out_shape=shape, resampling=Resampling.average, out_dtype="float32").astype(float)


def fig2(ctx: Ctx) -> None:
    """One framed solar/wind map pair per country (no aggregate 5x2 panel, G28). Four classes:
    outside the country (white), inside but unavailable/NoData (pale sand; ``f_avail`` is not above zero; the cause is not separable from the raster, so none is claimed), available with P = 0 (grey), available with P > 0 (``figures.sequential_cmap``, D-53)."""
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import ListedColormap, Normalize
    from matplotlib.patches import Patch

    s = ctx.s
    for tag, isos in _groups(list(S.ISO)):
        if tag == "all":
            continue
        n = len(isos)
        height = 92
        fig = plt.figure(figsize=S.size(s, "double", height))
        gs = fig.add_gridspec(n, 2, left=0.115, right=0.985, top=0.925, bottom=0.205,
                              wspace=0.045, hspace=0.105)
        axs = np.array([[fig.add_subplot(gs[r, c]) for c in range(2)] for r in range(n)])
        grey = ListedColormap(["#C8CDD3"])
        sand = ListedColormap(["#F1E7D0"])
        sm = ScalarMappable(norm=Normalize(0, 1), cmap=s.figures.sequential_cmap)
        csv_rows = []
        fig.text(0.32, 0.966, "Solar PV", ha="center", va="center", fontsize=7.5, weight="bold")
        fig.text(0.75, 0.966, "Onshore wind", ha="center", va="center", fontsize=7.5, weight="bold")
        for r, iso in enumerate(isos):
            geo = ctx.geo(iso, padding=0.02)
            for c, tech in enumerate(TECHS):
                ax = axs[r, c]
                ax.set_facecolor("white")
                fa, pt, lon, lat = _avail(ctx, iso, tech)
                eligible = np.isfinite(fa) & (fa > 0)
                cmask = _country_mask_fraction(s.data_dir("interim") / iso / "country_mask.tif",
                                               s.data_dir("interim") / iso / "criteria" / tech / "f_avail.tif", fa.shape)
                inside = cmask > 0                                  # block fraction of the 0/1 mask: any inside pixel in the block
                base = np.where(eligible, 1.0, np.nan)
                not_available = np.where(inside & ~eligible, 1.0, np.nan)
                positive_probability = np.where(eligible & np.isfinite(pt) & (pt > 0), pt, np.nan)
                draw_raster(ax, geo, not_available, lon, lat, cmap=sand, vmin=0, vmax=1)
                draw_raster(ax, geo, base, lon, lat, cmap=grey, vmin=0, vmax=1)
                draw_raster(ax, geo, positive_probability, lon, lat,
                            cmap=s.figures.sequential_cmap, vmin=0, vmax=1)
                frame(ax, geo, 0)
                if c == 1:
                    _scale_bar_inside(ax, geo, s.figures.scale_bar_km[iso], align=_scale_align(iso))
                _card_border(ax)
                LON, LAT = np.meshgrid(lon, lat)
                mask = eligible
                step = max(1, int(np.ceil(np.count_nonzero(mask)/10000)))
                for x, y, f, p in zip(LON[mask][::step], LAT[mask][::step],
                                     fa[mask][::step], pt[mask][::step], strict=True):
                    csv_rows.append((iso, tech, float(x), float(y), float(f),
                                     float(p) if np.isfinite(p) else None))
            pos = axs[r, 0].get_position()
            fig.text(0.065, (pos.y0+pos.y1)/2, iso, ha="center", va="center",
                     rotation=90, fontsize=7.2, weight="bold")
        cax = fig.add_axes([0.30, 0.115, 0.47, 0.018])
        cb = fig.colorbar(sm, cax=cax, orientation="horizontal")
        cb.set_ticks([0, 1])
        cb.set_ticklabels(["0.0 (Never)", "1.0 (Always)"])
        cb.ax.tick_params(labelsize=7.0, length=2, pad=2)
        fig.text(0.535, 0.151, "Probability of ranking in top 25% suitability, P(top 25%)",
                 ha="center", va="bottom", fontsize=7.0)
        fig.legend(handles=[Patch(facecolor="#C8CDD3", edgecolor="#888888", label="Available area with P = 0"),
                            Patch(facecolor="#F1E7D0", edgecolor="#888888", label=F2_UNAVAILABLE_LABEL),
                            Patch(facecolor="white", edgecolor="#888888", label="Outside the country (no data)")],
                   loc="lower left", bbox_to_anchor=(0.04, 0.02), ncol=3, frameon=False, fontsize=7.0,
                   columnspacing=1.0, handlelength=1.4)
        _compass_rose(fig, (0.87, 0.072, 0.08, 0.095))
        S.write_csv(s, _name("fig2_data", tag),
                    ["country", "tech", "lon", "lat", "f_avail", "p_top25"], csv_rows)
        S.save(s, fig, _name("fig2_available_ptop25", tag))





def fig3(ctx: Ctx) -> None:
    """Two-row 2x5 composite: technical potential and benchmark CO2-abatement bars."""
    from matplotlib.patches import Patch

    s = ctx.s
    benchmark_keys = ["i", "ii", "d55", "iii"]
    benchmark_labels = ["Current", "Official", "1% GDP", "Paris"]
    benchmark_colors = ["#666666", "#0072B2", "#D55E00", "#009E73"]
    for tag, isos in _groups(list(S.ISO)):
        n = len(isos)
        fig = plt.figure(figsize=S.size(s, "double", 162 if tag == "all" else 150))
        gs = fig.add_gridspec(2, n, left=0.075, right=0.99, top=0.945, bottom=0.265,
                              wspace=0.20 if n == 1 else 0.36, hspace=0.40, height_ratios=[1.22, 1.0])
        axs = np.empty((2, n), dtype=object)
        for c in range(n):
            axs[0, c] = fig.add_subplot(gs[0, c], sharey=axs[0, 0] if c else None)
            axs[1, c] = fig.add_subplot(gs[1, c])
        gw_all = []
        for iso in isos:
            pot = ctx.js("potential", iso)["techs"]
            for tech in TECHS:
                y = np.asarray(pot[tech]["curve"]["gw"], dtype=float)
                v = y[np.isfinite(y) & (y > 0)]
                if v.size:
                    gw_all.extend(v.tolist())
        if gw_all:
            ymin = max(1e-3, float(np.min(gw_all))*0.75)
            ymax = float(np.max(gw_all))*1.25
        else:
            ymin, ymax = 1e-3, 1.0
        potential_rows, abatement_rows = [], []
        for c, iso in enumerate(isos):
            ax = axs[0, c]
            tech_data = ctx.js("potential", iso)["techs"]
            for tech, color in (("solar_pv", s.figures.colors["solar_pv"]),
                                ("wind_onshore", s.figures.colors["wind_onshore"])):
                curve = tech_data[tech]["curve"]
                x = np.asarray(curve["theta"], dtype=float)
                y = np.asarray(curve["gw"], dtype=float)
                lo, hi = map(float, curve["literature_range"])
                ax.axvspan(lo, hi, color=color, alpha=0.12, lw=0, zorder=0)
                ax.fill_between(x, np.maximum(y[:, 0], 1e-4), np.maximum(y[:, 2], 1e-4),
                                color=color, alpha=0.22, linewidth=0, zorder=1)
                ax.plot(x, np.maximum(y[:, 1], 1e-4), color=color, lw=1.35, zorder=2)
                if curve.get("central_theta") is not None:
                    ax.axvline(float(curve["central_theta"]), color=color, lw=0.65,
                               ls="--", alpha=0.8)
                potential_rows.extend((iso, tech, float(xx), float(yy[0]),
                                       float(yy[1]), float(yy[2]), lo, hi)
                                      for xx, yy in zip(x, y, strict=True))
            ax.set_yscale("log")
            ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.3g}" if v < 1000 else f"{v:,.0f}"))   # plain numbers: exponent glyphs would fall below the minimum font size (D-53)
            ax.set_ylim(ymin, ymax)
            ax.set_title(iso, fontsize=8.6, weight="bold", pad=3)
            ax.set_xlabel("")
            if c == 0:
                ax.set_ylabel("Technical potential (GW)", fontsize=8)
            else:
                ax.tick_params(labelleft=False)
            _style_axes(ax)
            ax.tick_params(axis="both", labelsize=7.0)

            inv = ctx.js("investment", iso)
            bar_ax = axs[1, c]
            grid = np.asarray(inv["budgets"]["grid_pct_gdp"], dtype=float)
            matches = np.flatnonzero(np.isclose(grid, 1.0, atol=1e-8, rtol=0))
            if not len(matches):
                raise ValueError(f"{iso}: exact D-55 1% GDP point missing from investment grid")
            d55_idx = int(matches[0])
            labels_for_country = list(benchmark_labels)
            bar_highs = []
            for j, key in enumerate(benchmark_keys):
                if key == "d55":
                    budget = inv["by_budget"]["grid"]
                    idx = d55_idx
                    region = False
                else:
                    budget, anchor = _scenario_anchor(inv, key)
                    idx = 0
                    region = bool(anchor.get("region", False))
                if budget is None:
                    bar_ax.text(j, 0.03, "not available", transform=bar_ax.get_xaxis_transform(),
                                ha="center", va="bottom", rotation=90, fontsize=7.0, color="#555555",
                                style="italic")
                    abatement_rows.append((iso, benchmark_labels[j], None, None, None, None, region))
                    continue
                co2 = budget["co2_mt_yr"]
                disp = budget["disp_share"]
                val = float(co2["p50"][idx])
                low = float(co2["p05"][idx])
                high = float(co2["p95"][idx])
                share = 100*float(disp["p50"][idx])
                bar_highs.append(high)
                bar_ax.bar(j, val, width=0.62, color=benchmark_colors[j], alpha=0.9,
                           edgecolor="#555555" if region else "white", linewidth=0.45,
                           hatch="//" if region else None, zorder=2)
                bar_ax.errorbar(j, val,
                                yerr=[[max(0.0, val-low)], [max(0.0, high-val)]],
                                fmt="none", ecolor="#222222", elinewidth=0.75,
                                capsize=1.8, zorder=5)
                abatement_rows.append((iso, benchmark_labels[j], val, low, high, share, region))
                bar_ax.annotate(f"{share:.0f}%", (j, high), xytext=(0, 2),
                                textcoords="offset points", ha="center", va="bottom",
                                fontsize=7.0, color="#444444")
            bar_ax.set_xticks(np.arange(4))
            bar_ax.set_xticklabels(labels_for_country, rotation=90, ha="center", va="top", fontsize=7.0)
            bar_ax.set_xlim(-0.65, 3.65)
            bar_ax.set_ylim(0, max(bar_highs)*1.22 if bar_highs else 1.0)
            # Independent y-axes (a shared linear axis leaves BRA/ZAF/RUS bars at <7% of panel height):
            # every panel keeps its own tick labels so heights are not read across countries.
            if c == 0:
                bar_ax.set_ylabel("Avoided emissions\n(MtCO₂/yr)", fontsize=7.6)
            bar_ax.grid(axis="y", color="#DDDDDD", linewidth=0.4, alpha=0.65, zorder=0)
            _style_axes(bar_ax)
            bar_ax.tick_params(axis="y", labelsize=7.0)
        axs[0, n//2].set_xlabel("Minimum capacity factor", fontsize=8, labelpad=7)
        axs[1, n//2].set_xlabel("Investment benchmark", fontsize=7.6, labelpad=20)
        potential_legend = [
            Line2D([], [], color=s.figures.colors["solar_pv"], lw=1.4, label="Solar PV median"),
            Patch(facecolor=s.figures.colors["solar_pv"], alpha=0.22, label="Solar PV P5–P95"),
            Line2D([], [], color=s.figures.colors["wind_onshore"], lw=1.4, label="Onshore wind median"),
            Patch(facecolor=s.figures.colors["wind_onshore"], alpha=0.22, label="Wind P5–P95"),
            Patch(facecolor="white", edgecolor="#555555", hatch="//", label="Regional benchmark"),
        ]
        fig.legend(handles=potential_legend, loc="lower center", bbox_to_anchor=(0.5, 0.075),
                   ncol=5, frameon=False, fontsize=7.0, columnspacing=1.1, handlelength=1.6)
        fig.text(0.5, 0.022 if n == 1 else 0.038,
                 "Percent labels above bars: share of modelled fossil generation displaced. "
                 "“not available”: no value for that benchmark (not zero).",
                 ha="center", va="center", fontsize=7.0, color="#555555")
        if n > 1:
            fig.text(0.5, 0.012, "Lower-row y-axes are independent by country (heights are not comparable across panels); "
                                 "upper-row axis is shared.",
                     ha="center", va="center", fontsize=7.0, color="#555555")
        S.write_csv(s, _name("fig3_potential_data", tag),
                    ["country", "tech", "minimum_cf", "gw_p05", "gw_p50", "gw_p95", "literature_low", "literature_high"],
                    potential_rows)
        S.write_csv(s, _name("fig3_abatement_data", tag),
                    ["country", "benchmark", "co2_p50_mt_yr", "co2_p05_mt_yr", "co2_p95_mt_yr", "displaced_share_pct", "regional_scope"],
                    abatement_rows)
        S.save(s, fig, _name("fig3_potential_abatement", tag))





def fig4(ctx: Ctx) -> None:
    """Portrait 5x2 spatial LCOE maps only; grey available cells without valid LCOE."""
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import Normalize
    from matplotlib.patches import Patch

    s = ctx.s
    cmap = plt.get_cmap(f"{s.figures.sequential_cmap}_r").copy()     # reversed: low LCOE light, high LCOE dark (D-53)
    lo_scale, hi_scale = LCOE_SCALE_USD_MWH
    cmap.set_under("#00B7E8")                 # < 20: cyan, distinct from both ends of the reversed sequential map
    cmap.set_over("#B2182B")                  # > 120
    norm = Normalize(vmin=lo_scale, vmax=hi_scale, clip=False)
    sm = ScalarMappable(norm=norm, cmap=cmap)

    gap_cache: dict[tuple[str, str], float] = {}

    def gap_share(iso, tech):
        """Share (%) of the available cells (full resolution) with no valid LCOE; the maps are decimated, so these cells are far smaller than a display pixel."""
        if (iso, tech) not in gap_cache:
            gap_cache[(iso, tech)] = _gap_share_full(iso, tech)
        return gap_cache[(iso, tech)]

    def _gap_share_full(iso, tech):
        import rasterio
        base = s.data_dir("interim") / iso / "criteria" / tech / "f_avail.tif"
        with rasterio.open(base) as fa_ds, rasterio.open(s.data_dir("outputs") / "lcoe" / f"lcoe_central_{iso}_{tech}.tif") as lc_ds:
            if fa_ds.shape != lc_ds.shape:
                raise ValueError(f"{iso} {tech}: available-area and LCOE raster shapes differ")
            fa_full = fa_ds.read(1, masked=True).filled(np.nan).astype("float32")
            lc_full = lc_ds.read(1, masked=True).filled(np.nan).astype("float32")
        el = np.isfinite(fa_full) & (fa_full > 0)
        n_el = int(el.sum())
        return 100.0*float((el & ~np.isfinite(lc_full)).sum())/n_el if n_el else 0.0
    for tag, isos in _groups(list(S.ISO)):
        n = len(isos)
        fig = plt.figure(figsize=S.size(s, "double", 218 if tag == "all" else 92))
        # single-country figures are short: the note under each map and the colour bar need their own bands
        top, bottom, cbar_y, hspace = (0.95, 0.125, 0.074, 0.17) if tag == "all" else (0.925, 0.27, 0.145, 0.105)
        gs = fig.add_gridspec(n, 2, left=0.115, right=0.985, top=top, bottom=bottom,
                              wspace=0.045, hspace=hspace)
        axs = np.array([[fig.add_subplot(gs[r, c]) for c in range(2)] for r in range(n)])
        rows = []
        gaps = {}
        fig.text(0.32, 0.966, "Solar PV", ha="center", va="center", fontsize=7.5, weight="bold")
        fig.text(0.75, 0.966, "Onshore wind", ha="center", va="center", fontsize=7.5, weight="bold")
        grey = plt.get_cmap("Greys")
        from matplotlib.colors import ListedColormap
        grey = ListedColormap(["#C8CDD3"])
        for r, iso in enumerate(isos):
            geo = ctx.geo(iso, padding=0.02)
            for c, tech in enumerate(TECHS):
                ax = axs[r, c]
                fa, lon, lat = ctx.raster(s.data_dir("interim") / iso / "criteria" / tech / "f_avail.tif")
                lcoe, llon, llat = ctx.raster(s.data_dir("outputs") / "lcoe" / f"lcoe_central_{iso}_{tech}.tif")
                if fa.shape != lcoe.shape:
                    raise ValueError(f"{iso} {tech}: available-area and LCOE raster shapes differ")
                eligible = np.isfinite(fa) & (fa > 0)
                base = np.where(eligible, 1.0, np.nan)
                value = np.where(eligible & np.isfinite(lcoe), lcoe, np.nan)
                draw_raster(ax, geo, base, lon, lat, cmap=grey, vmin=0, vmax=1)
                draw_raster(ax, geo, value, llon, llat, cmap=cmap, norm=norm)
                frame(ax, geo, 0)
                # five-country figure: one card size per cell; the IND bar goes beside the map, not over its southern tip
                _scale_bar_inside(ax, geo, s.figures.scale_bar_km[iso], align=_scale_align(iso),
                                  margin=-0.30 if (tag == "all" and iso == "IND") else 0.055)
                if tag == "all":
                    _equal_card(fig, gs[r, c], ax)
                else:
                    _card_border(ax)
                gaps[(iso, tech)] = gap_share(iso, tech)
                if gaps[(iso, tech)] > 0:
                    ax.text(0.5, -0.025, f"{iso}: no valid LCOE in {gaps[(iso, tech)]:.3f}% of available cells",
                            transform=ax.transAxes, ha="center", va="top", fontsize=7.0, color="#444444",
                            bbox={"facecolor": "#C8CDD3", "edgecolor": "none", "alpha": 0.9, "pad": 1.4}, zorder=20)
                mask = np.isfinite(value)
                step = max(1, int(np.ceil(np.count_nonzero(mask)/10000)))
                LON, LAT = np.meshgrid(lon, lat)
                rows.extend((iso, tech, float(x), float(y), float(v))
                            for x, y, v in zip(LON[mask][::step], LAT[mask][::step], value[mask][::step], strict=True))
            pos = axs[r, 0].get_position()
            fig.text(0.065, (pos.y0+pos.y1)/2, iso, ha="center", va="center",
                     rotation=90, fontsize=7.2, weight="bold")
        cax = fig.add_axes([0.30, cbar_y, 0.47, 0.018])
        cb = fig.colorbar(sm, cax=cax, orientation="horizontal", extend="both")
        cb.set_ticks([20, 40, 60, 80, 100, 120])
        cb.ax.tick_params(labelsize=7.0, length=2, pad=2)
        fig.text(0.295, cbar_y + 0.009, "< 20", ha="right", va="center", fontsize=7.0, color="#00B7E8", weight="bold")
        fig.text(0.775, cbar_y + 0.009, "> 120", ha="left", va="center", fontsize=7.0, color="#B2182B", weight="bold")
        fig.text(0.535, cbar_y + 0.036, "Spatial LCOE, central parameters (USD/MWh); common scale 20–120",
                 ha="center", va="bottom", fontsize=7.0)
        with_gap = sorted({iso for (iso, _), v in gaps.items() if v > 0})
        if with_gap:
            fig.legend(handles=[Patch(facecolor="#C8CDD3", edgecolor="#888888",
                                      label=f"Available area without valid LCOE ({', '.join(with_gap)}; share stated below the panel)")],
                       loc="lower left", bbox_to_anchor=(0.04, 0.017 if tag == "all" else 0.028), frameon=False, fontsize=7.0)
        else:
            fig.text(0.04, 0.04, "Every available cell has a valid LCOE.", ha="left", va="center",
                     fontsize=7.0, color="#555555")
        fig.text(0.04, 0.004 if tag == "all" else 0.008, "Values below 20 and above 120 USD/MWh are shown in the end colours; no value is clipped or masked.",
                 ha="left", va="center", fontsize=7.0, color="#555555")
        _compass_rose(fig, (0.86, 0.022, 0.08, 0.075) if tag == "all" else (0.84, 0.035, 0.105, 0.115))
        S.write_csv(s, _name("fig4_lcoe_map_data", tag),
                    ["country", "tech", "lon", "lat", "lcoe_usd_mwh"], rows)
        S.save(s, fig, _name("fig4_lcoe", tag))




TIER_POSITIONS = (0.98, 0.78, 0.60, 0.43, 0.23, 0.00)      # one position of the sequential map per F5 price tier, from the lowest to the highest price


def fig5(ctx: Ctx) -> None:
    """Framed 2x3 country cards with data-driven active carbon-price tiers."""
    from matplotlib.patches import Rectangle

    s = ctx.s
    edges = np.array([0.0, 15.0, 30.0, 50.0, 75.0, 100.0, np.inf])
    labels = ["<15", "15–30", "30–50", "50–75", "75–100", "≥100"]
    colors = [to_hex(c) for c in plt.get_cmap(s.figures.sequential_cmap)(TIER_POSITIONS)]   # ordered tiers: a higher price is darker (D-53, OQ-52)

    def country_data(iso):
        res = ctx.js("retirement", iso)["techs"]
        a, b = res[TECHS[0]], res[TECHS[1]]
        ua, ub = a["unit_probability"], b["unit_probability"]
        for key in ("lat", "lon", "capacity_mw", "fuel"):
            v1, v2 = np.asarray(ua[key]), np.asarray(ub[key])
            same = np.array_equal(v1, v2) if key == "fuel" else np.allclose(v1, v2, equal_nan=True)
            if not same:
                raise ValueError(f"{iso}: solar/wind thermal-unit order differs for {key}")
        pa, pb = a["unit_carbon_price"], b["unit_carbon_price"]
        if pa.get("capture_rate") != pb.get("capture_rate") or pa.get("radius_km") != pb.get("radius_km"):
            raise ValueError(f"{iso}: solar/wind carbon-price settings do not match")
        if float(pa["capture_rate"]) != float(s.competitiveness.map_capture_rate) or float(pa["radius_km"]) != float(s.competitiveness.map_radius_km):
            raise ValueError(f"{iso}: F5 settings differ from active capture/radius configuration")
        price = np.fmin(np.asarray(pa["p50_usd_t"], float), np.asarray(pb["p50_usd_t"], float))
        return {"lat": np.asarray(ua["lat"], float), "lon": np.asarray(ua["lon"], float),
                "capacity": np.asarray(ua["capacity_mw"], float),
                "fuel": np.asarray(ua["fuel"], str), "price": price}

    def active_bins(values):
        finite = np.asarray(values, float)
        finite = finite[np.isfinite(finite)]
        counts = np.array([np.count_nonzero((finite >= edges[i]) & (finite < edges[i+1]))
                           for i in range(len(labels))], dtype=int)
        return [i for i, count in enumerate(counts) if count > 0], counts

    def plot_map(ax, iso, d, active, fig=None, cell=None):
        geo = ctx.geo(iso, padding=0.03)
        ax.set_facecolor("#EFECE6")
        geo.outline.plot(ax=ax, facecolor="#FAF8F5", edgecolor="none", zorder=0)
        x, y = geo.xy(d["lon"], d["lat"])
        price, fuel, cap = d["price"], d["fuel"], d["capacity"]
        size = 9.0 + 10.0*np.sqrt(np.maximum(cap, 0)/max(1.0, float(np.nanmax(cap))))   # area in points^2, square-root scaled by capacity
        for fuel_name, marker in (("coal", "o"), ("gas", "^")):
            fm = np.char.lower(fuel).astype(str)
            m_fuel = np.array([v.startswith(fuel_name) for v in fm])
            for i in active:
                m = m_fuel & np.isfinite(price) & (price >= edges[i]) & (price < edges[i+1])
                if m.any():
                    ax.scatter(x[m], y[m], s=size[m], marker=marker, c=colors[i],
                               edgecolors="#2B2B2B", linewidths=0.2, alpha=0.96, zorder=6)
            missing = m_fuel & ~np.isfinite(price)
            if missing.any():
                ax.scatter(x[missing], y[missing], s=size[missing], marker=marker,
                           facecolors="none", edgecolors="#777777", linewidths=0.6, zorder=6)
        frame(ax, geo, 0)
        _scale_bar_inside(ax, geo, s.figures.scale_bar_km[iso], align=_scale_align(iso))
        if cell is None:
            _card_border(ax)
            ax.text(0.035, 0.955, iso, transform=ax.transAxes, ha="left", va="top",
                    fontsize=8.6, weight="bold", color="#222222",
                    bbox={"facecolor":"white", "edgecolor":"none", "alpha":0.78, "pad":1.5})
        else:
            pos = _equal_card(fig, cell, ax)
            fig.text(pos.x0 + 0.012, pos.y1 - 0.012, iso, ha="left", va="top", fontsize=8.6, weight="bold", color="#222222")
        return geo

    for tag, isos in _groups(list(S.ISO)):
        data = {iso: country_data(iso) for iso in isos}
        pooled = np.concatenate([data[iso]["price"] for iso in isos]) if data else np.array([])
        active, counts = active_bins(pooled)
        all_rows = []
        if tag == "all":
            fig = plt.figure(figsize=S.size(s, "double", 150))
            gs = fig.add_gridspec(2, 3, left=0.025, right=0.99, top=0.975, bottom=0.03,
                                  wspace=0.05, hspace=0.07)
            axs = [fig.add_subplot(gs[r, c]) for r in range(2) for c in range(3)]
            for index, iso in enumerate(isos):
                plot_map(axs[index], iso, data[iso], active, fig=fig, cell=gs[index // 3, index % 3])
                d = data[iso]
                all_rows.extend((iso, float(lon), float(lat), str(fuel), float(cap),
                                 float(p) if np.isfinite(p) else None)
                                for lon, lat, fuel, cap, p in zip(d["lon"], d["lat"], d["fuel"], d["capacity"], d["price"], strict=True))
            legend_ax = axs[5]
            legend_ax.set_xlim(0, 1)
            legend_ax.set_ylim(0, 1)
            legend_ax.axis("off")
            _card_border(legend_ax)
            legend_ax.text(0.07, 0.95, "Break-even carbon price", ha="left", va="top",
                           fontsize=8.0, weight="bold", transform=legend_ax.transAxes)
            legend_ax.text(0.07, 0.885, "n = number of generating units", ha="left", va="top",
                           fontsize=7.0, color="#444444", transform=legend_ax.transAxes)
            y = 0.78
            for i in active:
                legend_ax.add_patch(Rectangle((0.08, y-0.025), 0.075, 0.045,
                                              transform=legend_ax.transAxes,
                                              facecolor=colors[i], edgecolor="#2B2B2B", linewidth=0.3))
                label = f"{labels[i]} USD/tCO₂   {counts[i]:,} units"
                legend_ax.text(0.19, y, label, transform=legend_ax.transAxes,
                               ha="left", va="center", fontsize=7.0)
                y -= 0.085
            legend_ax.plot([0.07, 0.93], [y-0.02, y-0.02], transform=legend_ax.transAxes,
                           color="#DDDDDD", lw=0.6)
            y -= 0.075
            legend_ax.plot([0.12], [y], marker="o", color="#444444", ms=4,
                           transform=legend_ax.transAxes, ls="")
            legend_ax.text(0.23, y, "Coal", transform=legend_ax.transAxes, va="center", fontsize=7.0)
            legend_ax.plot([0.53], [y], marker="^", color="#444444", ms=4,
                           transform=legend_ax.transAxes, ls="")
            legend_ax.text(0.64, y, "Gas", transform=legend_ax.transAxes, va="center", fontsize=7.0)
            y -= 0.09
            legend_ax.plot([0.12], [y], marker="o", markerfacecolor="none",
                           markeredgecolor="#777777", ms=4, transform=legend_ax.transAxes, ls="")
            legend_ax.text(0.23, y, "No eligible estimate", transform=legend_ax.transAxes,
                           va="center", fontsize=7.0)
            legend_ax.text(0.07, 0.035, "Size follows unit capacity.\nCounts are generating-unit\nrecords, not unique plants.",
                           transform=legend_ax.transAxes, ha="left", va="bottom", fontsize=7.0, color="#444444")
            rose_ax = legend_ax.inset_axes([0.76, 0.025, 0.19, 0.25])
            _draw_compass(rose_ax)
        else:
            iso = isos[0]
            active, counts = active_bins(data[iso]["price"])
            fig = plt.figure(figsize=S.size(s, "double", 112))
            ax = fig.add_axes([0.015, 0.035, 0.715, 0.93])
            plot_map(ax, iso, data[iso], active)
            # Legend column outside the map (D-53), so that no unit is hidden; count only active bins.
            leg = fig.add_axes([0.745, 0.035, 0.245, 0.60])
            leg.set_facecolor((1, 1, 1, 0.94))
            leg.set_xlim(0, 1)
            leg.set_ylim(0, 1)
            for sp in leg.spines.values():
                sp.set_visible(True)
                sp.set_color("#CCCCCC")
                sp.set_linewidth(0.55)
            leg.set_xticks([])
            leg.set_yticks([])
            leg.text(0.07, 0.95, "Carbon price (USD/tCO₂)", fontsize=7.0,
                     weight="bold", va="top")
            leg.text(0.07, 0.865, "n = generating units", fontsize=7.0, color="#444444", va="top")
            y = 0.75
            for i in active:
                leg.add_patch(Rectangle((0.07, y-0.023), 0.09, 0.045,
                                        transform=leg.transAxes, facecolor=colors[i], edgecolor="#2B2B2B", linewidth=0.3))
                leg.text(0.22, y, f"{labels[i]}  n = {counts[i]:,}", fontsize=7.0,
                         transform=leg.transAxes, va="center")
                y -= 0.095
            y -= 0.015
            leg.text(0.07, y, "● Coal     ▲ Gas", fontsize=7.0, transform=leg.transAxes, va="center")
            y -= 0.10
            leg.text(0.07, y, "○ No eligible estimate", fontsize=7.0,
                     transform=leg.transAxes, va="center")
            rose_ax = fig.add_axes([0.80, 0.73, 0.14, 0.22])
            _draw_compass(rose_ax)
            d = data[iso]
            all_rows.extend((iso, float(lon), float(lat), str(fuel), float(cap),
                             float(p) if np.isfinite(p) else None)
                            for lon, lat, fuel, cap, p in zip(d["lon"], d["lat"], d["fuel"], d["capacity"], d["price"], strict=True))
        S.write_csv(s, _name("fig5_data", tag),
                    ["country", "lon", "lat", "fuel", "capacity_mw", "carbon_price_usd_t"], all_rows)
        S.save(s, fig, _name("fig5_thermal_carbon_price", tag))



def _anchor_pct(ctx: Ctx, iso: str) -> dict[str, float]:
    a = ctx.js("investment", iso)["anchors"]
    return {k: v["pct_gdp"] for k, v in a.items() if v.get("value") is not None and v.get("pct_gdp") is not None}


def fig7(ctx: Ctx) -> None:
    """2x5 capacity and LCOE panels with total-value labels and foreground intervals."""
    from matplotlib.patches import Patch

    s = ctx.s
    labels, keys = ["Current", "Official", "Paris"], ["i", "ii", "iii"]
    colors = [s.figures.colors["solar_pv"], s.figures.colors["wind_onshore"]]
    for tag, isos in _groups(list(S.ISO)):
        n = len(isos)
        fig = plt.figure(figsize=S.size(s, "double", 116 if tag == "all" else 122))
        gs = fig.add_gridspec(2, n, left=0.06, right=0.99, top=0.865, bottom=0.17,
                              wspace=0.40, hspace=0.30, height_ratios=[1.2, 0.88])
        axs = np.array([[fig.add_subplot(gs[r, c]) for c in range(n)] for r in range(2)])
        for c in range(1, n):
            axs[1, c].sharey(axs[1, 0])
        rows = []
        error_proxy = None
        for c, iso in enumerate(isos):
            inv = ctx.js("investment", iso)
            top, bottom = axs[0, c], axs[1, c]
            annotations = []
            high_values = []
            current_disp = None
            for j, (key, label) in enumerate(zip(keys, labels, strict=True)):
                budget, anchor = _scenario_anchor(inv, key)
                if budget is None:
                    top.text(j, 0.025, "N/A", transform=top.get_xaxis_transform(),
                             ha="center", va="bottom", fontsize=7.0, color="#888888")
                    bottom.text(j, 0.025, "N/A", transform=bottom.get_xaxis_transform(),
                                ha="center", va="bottom", fontsize=7.0, color="#888888")
                    rows.append((iso, label, None, None, None, None, None, None, None, None, bool(anchor.get("region", False))))
                    continue
                sol = float(budget["gw_solar_pv"]["p50"][0])
                win = float(budget["gw_wind_onshore"]["p50"][0])
                total = budget["gw_total"]
                med, lo, hi = (float(total[k][0]) for k in ("p50", "p05", "p95"))
                region = bool(anchor.get("region", False))
                hatch = "//" if region else None
                top.bar(j, sol, width=0.62, color=colors[0], edgecolor="white", linewidth=0.35,
                        hatch=hatch, zorder=2)
                top.bar(j, win, width=0.62, bottom=sol, color=colors[1], edgecolor="white",
                        linewidth=0.35, hatch=hatch, zorder=2)
                top.errorbar(j, med, yerr=[[max(0, med-lo)], [max(0, hi-med)]], fmt="none",
                             ecolor="#222222", elinewidth=0.8, capsize=2, zorder=5)
                lcoe = budget["lcoe"]
                lc_med, lc_lo, lc_hi = (float(lcoe[k][0]) for k in ("p50", "p05", "p95"))
                err = bottom.errorbar(j, lc_med,
                                      yerr=[[max(0, lc_med-lc_lo)], [max(0, lc_hi-lc_med)]],
                                      fmt="o", color="#333333", ms=3, ecolor="#333333",
                                      elinewidth=0.8, capsize=2, zorder=5)
                err.set_label("Median & P5–P95")
                if error_proxy is None:
                    error_proxy = err
                bottom.annotate(f"{lc_med:.0f}", (j, lc_med), xytext=(4, 2),
                                textcoords="offset points", fontsize=7.0, color="#444444",
                                ha="left", va="bottom", zorder=6)
                high_values.append(hi)
                annotations.append((j, med, hi))
                disp = float(budget["disp_share"]["p50"][0])
                if key == "i":
                    current_disp = disp
                rows.append((iso, label, float(anchor.get("value")), sol, win,
                             lo, med, hi, lc_med, disp*100.0, region))
            top.set_xticks(range(3))
            top.set_xticklabels([])
            bottom.set_xticks(range(3))
            bottom.set_xticklabels(labels, fontsize=7.0, rotation=35, ha="right", rotation_mode="anchor")
            top.set_title(iso, fontsize=7.5, weight="bold", pad=3)
            top.set_ylabel("Capacity bought (GW)" if c == 0 else "", fontsize=7)
            bottom.set_ylabel("Mean LCOE (USD/MWh)" if c == 0 else "", fontsize=7)
            top.set_xlim(-0.55, 2.55)
            bottom.set_xlim(-0.55, 2.55)
            ymax = max(high_values)*1.27 if high_values else 1.0
            top.set_ylim(0, ymax)
            for j, med, hi in annotations:
                top.annotate(f"{med:,.0f}", (j, hi), xytext=(0, 3),
                             textcoords="offset points", ha="center", va="bottom",
                             fontsize=7.0, color="#333333", zorder=7)
            top.grid(axis="y", color="#DDDDDD", linewidth=0.45, alpha=0.65, zorder=0)
            bottom.set_ylim(30, 80)
            bottom.grid(axis="y", color="#DDDDDD", linewidth=0.45, alpha=0.65, zorder=0)
            top.tick_params(axis="y", labelsize=7.0, pad=1.5)
            bottom.tick_params(axis="y", labelsize=7.0, pad=1.5)
            if iso == "BRA" and current_disp is not None and current_disp >= 0.999:
                top.text(0.97, 0.96, "100% fossil displaced at Current",
                         transform=top.transAxes, ha="right", va="top",
                         fontsize=7.0, color="#555555")
            _style_axes(top)
            _style_axes(bottom)
        handles = [Patch(facecolor=colors[0], label="Solar PV"),
                   Patch(facecolor=colors[1], label="Onshore wind"),
                   Patch(facecolor="white", edgecolor="#555555", hatch="//", label="Regional benchmark"),
                   error_proxy if error_proxy is not None else Line2D([], [], marker="o", linestyle="none", color="#333333", label="Median & P5–P95")]
        fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.52, 0.985),
                   ncol=4, frameon=False, fontsize=7.0, columnspacing=1.4, handlelength=1.6)
        fig.text(0.52, 0.075, "Investment benchmark", ha="center", va="center", fontsize=7)
        fig.text(0.52, 0.03, "Capacity panels have independent scales; bars are technology medians, labels and intervals are the total (median, P5–P95).",
                 ha="center", va="center", fontsize=7.0, color="#444444")
        S.write_csv(s, _name("fig7_data", tag),
                    ["country", "benchmark", "budget_usd_bn_yr", "solar_gw_p50", "wind_gw_p50",
                     "total_gw_p05", "total_gw_p50", "total_gw_p95", "mean_lcoe_p50",
                     "displaced_share_pct", "regional_scope"], rows)
        S.save(s, fig, _name("fig7_mix_and_lcoe_by_anchor", tag))



def fig8(ctx: Ctx) -> None:
    """Central-parameter D-55 allocation (1% GDP/year): five equal country cards plus a BRICS-5 summary card (2x3), and one figure per country."""

    s = ctx.s
    all_facts = {iso: _find_d55_facts(ctx.facts(iso)) for iso in S.ISO}
    solar_note = "No solar allocated (allocation result,\nnot an absence of solar potential)"
    summary = {
        "solar_gw": sum(float(f["tech"]["solar_pv"]["gw"]) for f in all_facts.values()),
        "wind_gw": sum(float(f["tech"]["wind_onshore"]["gw"]) for f in all_facts.values()),
        "coal_twh": sum(float(f["fuel_displaced_twh_yr"]["coal"]) for f in all_facts.values()),
        "gas_twh": sum(float(f["fuel_displaced_twh_yr"]["gas"]) for f in all_facts.values()),
        "total_twh": sum(float(f["displaced_fossil_generation_twh_yr"]) for f in all_facts.values()),
        "co2_mt": sum(float(f["co2_avoided_mt_yr"]) for f in all_facts.values()),
    }
    if abs(summary["coal_twh"] + summary["gas_twh"] - summary["total_twh"]) > 1e-6*max(1.0, summary["total_twh"]):
        raise ValueError("F8 summary: coal + gas displaced generation differs from the total")
    for tag, isos in _groups(list(S.ISO)):
        n = len(isos)
        if tag == "all":
            fig = plt.figure(figsize=S.size(s, "double", 150))
            gs = fig.add_gridspec(2, 3, left=0.025, right=0.99, top=0.975, bottom=0.03, wspace=0.05, hspace=0.07)
            axs = [fig.add_subplot(gs[r, c]) for r in range(2) for c in range(3)]
        else:
            fig = plt.figure(figsize=S.size(s, "single", 96))
            gs = fig.add_gridspec(1, n, left=0.045, right=0.985, top=0.90, bottom=0.20, wspace=0.18)
            axs = [fig.add_subplot(gs[0, c]) for c in range(n)]
        rows = []
        for c, iso in enumerate(isos):
            ax, geo = axs[c], ctx.geo(iso, padding=0.03)
            ax.set_facecolor("#EFECE6")
            geo.outline.plot(ax=ax, facecolor="#FAF8F5", edgecolor="none", zorder=0)
            f = all_facts[iso]
            st, du = f["sites"], f["displaced_units"]
            x, y = geo.xy(st["lon"], st["lat"])
            max_gw = max(float(np.nanmax(np.asarray(st.get(f"gw_{t}", [0]), float))) for t in TECHS)
            max_gw = max(max_gw, 1e-12)
            for tech in TECHS:
                gw = np.asarray(st[f"gw_{tech}"], dtype=float)
                mask = np.isfinite(gw) & (gw > 0)
                if mask.any():
                    ax.scatter(x[mask], y[mask], s=4+32*np.sqrt(gw[mask]/max_gw),
                               c=s.figures.colors[tech], alpha=0.86, edgecolors="none", marker="s", zorder=2)
            ux, uy = geo.xy(du["lon"], du["lat"])
            cap = np.asarray(du["capacity_mw"], dtype=float)
            if cap.size:
                ax.scatter(ux, uy, s=5+22*np.sqrt(cap/max(1.0, float(np.nanmax(cap)))),
                           facecolors="none", edgecolors="#222222", linewidths=0.6, marker="^", zorder=3)
            frame(ax, geo, 0)
            _scale_bar_inside(ax, geo, s.figures.scale_bar_km[iso], align=_scale_align(iso))
            no_solar =not float(np.nansum(np.asarray(st["gw_solar_pv"], dtype=float))) > 0
            if tag == "all":
                pos = _equal_card(fig, gs[c // 3, c % 3], ax)
                fig.text(pos.x0 + 0.012, pos.y1 - 0.012, iso, ha="left", va="top", fontsize=8.6, weight="bold", color="#222222")
                if no_solar:
                    fig.text(pos.x0 + pos.width/2, pos.y0 + 0.008, solar_note, ha="center", va="bottom", fontsize=7.0,
                             color="#444444", style="italic")
            else:
                _card_border(ax)
                ax.set_title(iso, fontsize=8.0, weight="bold", pad=3)
                if no_solar:
                    ax.text(0.5, -0.015, "No solar allocated: an allocation result,\nnot an absence of solar potential",
                            transform=ax.transAxes, ha="center", va="top", fontsize=7.0, color="#444444", style="italic")
                _style_axes(ax)
            rows.extend((iso, "renewable_site", float(lon), float(lat), float(gw_solar), float(gw_wind))
                        for lon, lat, gw_solar, gw_wind in zip(st["lon"], st["lat"], st["gw_solar_pv"], st["gw_wind_onshore"], strict=True))
            rows.extend((iso, "displaced_thermal_unit", float(lon), float(lat), float(cap_mw), float(share))
                        for lon, lat, cap_mw, share in zip(du["lon"], du["lat"], du["capacity_mw"], du["displaced_share"], strict=True))
        if tag == "all":
            ax = axs[5]
            ax.axis("off")
            _equal_card(fig, gs[1, 2], ax)
            T = ax.transAxes
            ax.text(0.06, 0.95, "BRICS-5 summary", transform=T, ha="left", va="top", fontsize=8.0, weight="bold")
            ax.text(0.06, 0.885, "central parameters, 1% of GDP per year;\nsum of the five national allocations", transform=T,
                    ha="left", va="top", fontsize=7.0, color="#444444")
            panels = (("Allocated capacity (GW)", 0.545, (("Solar PV", summary["solar_gw"], s.figures.colors["solar_pv"]),
                                                          ("Onshore wind", summary["wind_gw"], s.figures.colors["wind_onshore"]))),
                      ("Fossil generation displaced (TWh/yr)", 0.27, (("Coal", summary["coal_twh"], s.figures.colors["coal"]),
                                                                       ("Gas", summary["gas_twh"], s.figures.colors["gas"]))))
            for title, y0, items in panels:
                ax.text(0.06, y0 + 0.205, title, transform=T, ha="left", va="bottom", fontsize=7.0, weight="bold")
                bax = ax.inset_axes([0.36, y0, 0.42, 0.17])
                vmax = max(v for _, v, _ in items)
                for k, (name, value, color) in enumerate(items):
                    bax.barh(k, value, color=color, height=0.62)
                    bax.text(value + 0.03*vmax, k, f"{value:,.0f}", va="center", ha="left", fontsize=7.0)
                bax.set_yticks(range(len(items)))
                bax.set_yticklabels([name for name, _, _ in items], fontsize=7.0)
                bax.set_xlim(0, vmax*1.45)
                bax.invert_yaxis()
                bax.set_xticks([])
                for sp in ("left", "bottom"):
                    bax.spines[sp].set_visible(False)
                bax.tick_params(axis="y", length=0, pad=2)
            ax.text(0.06, 0.205, f"CO₂ avoided: {summary['co2_mt']:,.0f} MtCO₂/yr", transform=T, ha="left", va="center",
                    fontsize=7.0, weight="bold")
            ax.text(0.06, 0.145, f"Total displaced: {summary['total_twh']:,.0f} TWh/yr", transform=T, ha="left", va="center", fontsize=7.0)
            ax.plot([0.07], [0.085], marker="s", ls="", color=s.figures.colors["solar_pv"], ms=4, transform=T)
            ax.text(0.11, 0.085, "Solar PV sites", transform=T, va="center", fontsize=7.0)
            ax.plot([0.50], [0.085], marker="s", ls="", color=s.figures.colors["wind_onshore"], ms=4, transform=T)
            ax.text(0.54, 0.085, "Wind sites", transform=T, va="center", fontsize=7.0)
            ax.plot([0.07], [0.03], marker="^", ls="", markerfacecolor="none", markeredgecolor="#222222", ms=4, transform=T)
            ax.text(0.11, 0.03, "Thermal units with displaced generation", transform=T, va="center", fontsize=7.0)
            rose_ax = ax.inset_axes([0.80, 0.03, 0.16, 0.20])
            _draw_compass(rose_ax)
            rows.extend(("BRICS-5", f"summary_{key}", None, None, float(value), None) for key, value in summary.items())
        else:
            handles = [Line2D([], [], marker="s", ls="", color=s.figures.colors["solar_pv"], label="Solar PV sites"),
                       Line2D([], [], marker="s", ls="", color=s.figures.colors["wind_onshore"], label="Onshore-wind sites"),
                       Line2D([], [], marker="^", ls="", markerfacecolor="none", markeredgecolor="#222222", label="Thermal units with displaced generation")]
            fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 0.045),
                       ncol=3, frameon=False, fontsize=7.0, columnspacing=1.5)
        S.write_csv(s, _name("fig8_d55_data", tag),
                    ["country", "feature", "lon", "lat", "value1", "value2"], rows)
        S.save(s, fig, _name("fig8_d55_spatial_allocation", tag))


FIGS = {1: fig1, 2: fig2, 3: fig3, 4: fig4, 5: fig5, 7: fig7, 8: fig8}


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser()
    ap.add_argument("--figs", default="1,2,3,4,5,7,8")
    a = ap.parse_args(argv)
    s = load_settings(root / "config" / "settings.yaml")
    S.apply(s)
    ctx = Ctx(s)
    for k in [int(x) for x in a.figs.split(",") if x]:
        print(f"figure {k} ...", flush=True)
        FIGS[k](ctx)
    print("figures written to", S.out_dir(s), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
