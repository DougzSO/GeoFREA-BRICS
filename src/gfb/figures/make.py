"""Figures 1-8 of the manuscript (D-53): ``python -m gfb.figures.make [--figs 1,2,...] [--draft]``.

Five countries as columns (BRA, RUS, IND, CHN, ZAF), the same colour scale of a variable in every country, Elsevier widths, 300 dpi, PNG; one PNG per country and one CSV with the data of each
figure (``figures/c13c/data``). Every value comes from the pipeline outputs (``outputs/qc`` and ``outputs``, rasters of ``interim`` and ``outputs/lcoe``); nothing is typed here.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

from gfb.core.config import load_settings
from gfb.figures import style as S
from gfb.figures.geo import GeoInfo, draw_raster, frame, read_decimated

TECHS = ("solar_pv", "wind_onshore")
NAME = {"solar_pv": "Solar PV", "wind_onshore": "Onshore wind"}
ANCHOR_LABEL = {"i": "(i) current investment", "ii": "(ii) official plan", "iii": "(iii) Paris-compatible"}
ANCHOR_LS = {"i": "-", "ii": "--", "iii": ":"}


class Ctx:
    def __init__(self, settings):
        self.s = settings
        self.root = Path(__file__).resolve().parents[3]
        self.qc = settings.data_dir("outputs") / "qc"
        self.names = {c.iso3: c.name for c in settings.countries}
        self._geo: Dict[str, GeoInfo] = {}
        self._cache: Dict[str, object] = {}

    def geo(self, iso):
        if iso not in self._geo:
            self._geo[iso] = GeoInfo(self.s, iso, self.names[iso])
        return self._geo[iso]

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


def _groups(isos: List[str]):
    """The full figure plus one figure per country (single-column width)."""
    yield "all", isos
    for iso in isos:
        yield iso, [iso]


def _name(base: str, tag: str) -> str:
    return base if tag == "all" else f"{base}_{tag}"


def _width(tag: str) -> str:
    return "double" if tag == "all" else "single"


# --------------------------------------------------------------------------------------------------------------------------------------------
def fig1(ctx: Ctx) -> None:
    s = ctx.s
    fig, ax = plt.subplots(figsize=S.size(s, "double", 62))
    ax.set_axis_off()
    boxes = [("Harmonised data\n(land cover, protection, terrain,\nresource, grid, roads)", 0.0), ("Suitability and priority zones\n(AHP weights, TOPSIS, Monte Carlo\nof the weights)", 1.0),
             ("Technical potential\n(parametric Monte Carlo, minimum\ncapacity factor)", 2.0), ("Spatial LCOE\n(CAPEX, O&M, WACC, grid\nconnection; supply curves)", 3.0),
             ("Competitiveness\n(new-build fossil; existing fleet,\ngoing-forward cost)", 4.0), ("Replacement and investment\n(carbon price, cost, budget\nscenarios, anchors)", 5.0)]
    w, h = 0.145, 0.34
    for k, (txt, i) in enumerate(boxes):
        x = 0.01 + i * 0.165
        ax.add_patch(plt.Rectangle((x, 0.42), w, h, fc="#F2F2F2", ec="#333333", lw=0.6, transform=ax.transAxes))
        ax.text(x + w / 2, 0.42 + h / 2, txt, ha="center", va="center", transform=ax.transAxes)
        if k < len(boxes) - 1:
            ax.annotate("", xy=(x + 0.165 - 0.006, 0.59), xytext=(x + w + 0.003, 0.59), xycoords="axes fraction", arrowprops={"arrowstyle": "-|>", "lw": 0.8, "color": "#333333"})
    ax.add_patch(plt.Rectangle((0.01, 0.06), 0.97, 0.2, fc="#E8F1F8", ec="#56B4E9", lw=0.6, transform=ax.transAxes))
    ax.text(0.495, 0.16, "Uncertainty throughout: every parameter has a low, central and high value with its source; the Monte Carlo draws are paired by index across the stages;\n"
                         "results are reported as median and P5-P95; BRA, RUS, IND, CHN and ZAF, solar PV and onshore wind", ha="center", va="center", transform=ax.transAxes)
    S.save(s, fig, "fig1_framework")


def _avail(ctx: Ctx, iso: str, tech: str):
    base = ctx.s.data_dir("interim") / iso / "criteria" / tech
    fa, lon, lat = ctx.raster(base / "f_avail.tif")
    if not (base / "p_top25.tif").is_file():                    # stated in the figure and on the console: the raster of this country was not retained (regenerate with gfb.suitability.uncertainty)
        print(f"WARNING: {iso} {tech}: p_top25.tif not found; the panel shows the available area only", flush=True)
        return fa, np.full_like(fa, np.nan), lon, lat
    pt, _, _ = ctx.raster(base / "p_top25.tif")
    return fa, pt, lon, lat


def fig2(ctx: Ctx) -> None:
    s = ctx.s
    for tag, isos in _groups(list(S.ISO)):
        n = len(isos)
        fig = plt.figure(figsize=S.size(s, _width(tag), 78 if tag == "all" else 105))
        axs, cax = layout(fig, [1, 1], n)
        rows = []
        for r, t in enumerate(TECHS):
            for c, iso in enumerate(isos):
                ax, geo = axs[r, c], ctx.geo(iso)
                fa, pt, lon, lat = _avail(ctx, iso, t)
                draw_raster(ax, geo, np.where(fa > 0, 1.0, np.nan), lon, lat, cmap="Greys", vmin=0, vmax=2.5)
                im = draw_raster(ax, geo, pt, lon, lat, cmap=s.figures.sequential_cmap, vmin=0, vmax=1)
                frame(ax, geo, s.figures.scale_bar_km[iso])
                if not np.isfinite(pt).any():
                    ax.text(0.5, 0.5, "P(top 25%)\nraster not\nretained", transform=ax.transAxes, ha="center", va="center", color="#B03A2E")
                if r == 0:
                    col_title(fig, ax, iso, s.figures.min_font_pt + 1)
                if c == 0:
                    ax.text(-0.02, 0.5, NAME[t], rotation=90, ha="right", va="center", transform=ax.transAxes)
                LON, LAT = np.meshgrid(lon, lat)
                m = np.isfinite(pt) | (fa > 0)
                rows += [(iso, t, float(a), float(b), float(f), float(p)) for a, b, f, p in zip(LON[m][::7], LAT[m][::7], fa[m][::7], pt[m][::7])]
        cb = fig.colorbar(im, cax=cax, orientation="horizontal")
        cb.set_label("P(top 25% of the suitability); grey = available area without a probability")
        S.write_csv(s, _name("fig2_data", tag), ["country", "tech", "lon", "lat", "f_avail", "p_top25"], rows)
        S.save(s, fig, _name("fig2_available_ptop25", tag))


def fig3(ctx: Ctx) -> None:
    s = ctx.s
    for tag, isos in _groups(list(S.ISO)):
        n = len(isos)
        fig, axs = plt.subplots(2, n, figsize=S.size(s, _width(tag), 64 if tag == "all" else 90), squeeze=False, sharex=False)
        rows = []
        for r, t in enumerate(TECHS):
            for c, iso in enumerate(isos):
                ax = axs[r, c]
                d = ctx.js("potential", iso)["techs"][t]
                th, gw = np.array(d["curve"]["theta"]), np.array(d["curve"]["gw"])
                lo, hi = d["curve"]["literature_range"]
                ax.axvspan(lo, hi, color=s.figures.colors["band"], alpha=0.25, lw=0)
                ax.fill_between(th, gw[:, 0], gw[:, 2], color=s.figures.colors[t], alpha=0.25, lw=0)
                ax.plot(th, gw[:, 1], color=s.figures.colors[t])
                ax.axvline(d["curve"]["central_theta"], color=s.figures.colors["central"], lw=0.6, ls="--")
                inst = d["sanity"]["installed_gw"]
                if inst:
                    ax.axhline(inst, color="black", lw=0.7, ls=":")
                for p in d["sanity"]["published"]:
                    pass
                ax.set_yscale("log")
                ax.set_ylim(bottom=max(float(gw[:, 1].max()) * 1e-4, 1e-3))
                ax.text(0.97, 0.95, NAME[t], transform=ax.transAxes, ha="right", va="top")
                if r == 0:
                    ax.set_title(iso, fontsize=s.figures.min_font_pt + 1)
                if r == 1:
                    ax.set_xlabel("Minimum capacity factor")
                if c == 0:
                    ax.set_ylabel("Technical potential (GW)")
                rows += [(iso, t, float(a), float(b[0]), float(b[1]), float(b[2]), lo, hi, inst) for a, b in zip(th, gw)]
        handles = [Line2D([0], [0], color="#555555", label="median and P5-P95"), Line2D([0], [0], color=s.figures.colors["band"], lw=4, alpha=0.4, label="range of the literature threshold"),
                   Line2D([0], [0], color=s.figures.colors["central"], ls="--", lw=0.8, label="central threshold"), Line2D([0], [0], color="black", ls=":", lw=0.8, label="installed (Ember)")]
        fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False)
        fig.tight_layout(rect=(0, 0.07, 1, 1))
        S.write_csv(s, _name("fig3_data", tag), ["country", "tech", "min_cf", "gw_p05", "gw_p50", "gw_p95", "literature_low", "literature_high", "installed_gw"], rows)
        S.save(s, fig, _name("fig3_potential_threshold", tag))


def fig4(ctx: Ctx) -> None:
    s = ctx.s
    vals = []
    for iso in S.ISO:
        for t in TECHS:
            a, _, _ = ctx.raster(s.data_dir("outputs") / "lcoe" / f"lcoe_central_{iso}_{t}.tif")
            vals.append(a[np.isfinite(a)])
    allv = np.concatenate(vals)
    vmin, vmax = float(np.percentile(allv, 1)), float(np.percentile(allv, 99))
    for tag, isos in _groups(list(S.ISO)):
        n = len(isos)
        fig = plt.figure(figsize=S.size(s, _width(tag), 112 if tag == "all" else 160))
        axs, cax = layout(fig, [3, 1.1, 3, 1.1], n, hspace=0.45)
        rows = []
        for r, t in enumerate(TECHS):
            for c, iso in enumerate(isos):
                ax, geo = axs[2 * r, c], ctx.geo(iso)
                a, lon, lat = ctx.raster(s.data_dir("outputs") / "lcoe" / f"lcoe_central_{iso}_{t}.tif")
                im = draw_raster(ax, geo, a, lon, lat, cmap=s.figures.sequential_cmap, vmin=vmin, vmax=vmax)
                frame(ax, geo, s.figures.scale_bar_km[iso])
                if r == 0:
                    col_title(fig, ax, iso, s.figures.min_font_pt + 1)
                if c == 0:
                    ax.text(-0.02, 0.5, NAME[t], rotation=90, ha="right", va="center", transform=ax.transAxes)
                axi = axs[2 * r + 1, c]
                sc = ctx.js("lcoe", iso)["techs"][t]["supply_curve"]
                sh, y = np.array(sc["share"]), np.array(sc["lcoe_usd_mwh"])
                axi.fill_between(100 * sh, y[:, 0], y[:, 2], color=s.figures.colors[t], alpha=0.25, lw=0)
                axi.plot(100 * sh, y[:, 1], color=s.figures.colors[t])
                axi.set_xlabel("Capacity share (%)" if r == 1 else "")
                axi.set_ylabel("LCOE (USD/MWh)" if c == 0 else "")
                rows += [(iso, t, float(a_), float(b[0]), float(b[1]), float(b[2])) for a_, b in zip(100 * sh, y)]
        cb = fig.colorbar(im, cax=cax, orientation="horizontal")
        cb.set_label("LCOE, central parameters (USD/MWh); same scale in every country")
        S.write_csv(s, _name("fig4_data", tag), ["country", "tech", "capacity_share_pct", "lcoe_p05", "lcoe_p50", "lcoe_p95"], rows)
        S.save(s, fig, _name("fig4_lcoe", tag))


def fig5(ctx: Ctx) -> None:
    s = ctx.s
    vmax = s.figures.carbon_price_cmap_max_usd_t
    for tag, isos in _groups(list(S.ISO)):
        n = len(isos)
        fig = plt.figure(figsize=S.size(s, _width(tag), 62 if tag == "all" else 85))
        axs, cax = layout(fig, [1], n)
        rows = []
        for c, iso in enumerate(isos):
            ax, geo = axs[0, c], ctx.geo(iso)
            frame(ax, geo, s.figures.scale_bar_km[iso])
            col_title(fig, ax, iso, s.figures.min_font_pt + 1)
            res = ctx.js("retirement", iso)["techs"]
            ps = [np.array(res[t]["unit_carbon_price"]["p50_usd_t"], dtype=float) for t in TECHS if res[t].get("n_units")]
            if not ps:
                continue
            with np.errstate(all="ignore"):
                price = np.nanmin(np.vstack(ps), axis=0)
            up = res[TECHS[0]]["unit_probability"]
            x, y = geo.xy(up["lon"], up["lat"])
            cap = np.array(up["capacity_mw"])
            ok = np.isfinite(price)
            ax.scatter(x[~ok], y[~ok], s=3 + 25 * cap[~ok] / cap.max(), c="#BBBBBB", edgecolors="none", label="not replaceable within the radius")
            im = ax.scatter(x[ok], y[ok], s=3 + 25 * cap[ok] / cap.max(), c=np.minimum(price[ok], vmax), cmap=s.figures.sequential_cmap, vmin=0, vmax=vmax, edgecolors="none")
            rows += [(iso, float(a), float(b), float(cp_), float(p) if np.isfinite(p) else None) for a, b, cp_, p in zip(up["lon"], up["lat"], cap, price)]
        cb = fig.colorbar(im, cax=cax, orientation="horizontal")
        cb.set_label("Break-even carbon price (USD/tCO2); grey = not replaceable; size = capacity")
        S.write_csv(s, _name("fig5_data", tag), ["country", "lon", "lat", "capacity_mw", "carbon_price_usd_t"], rows)
        S.save(s, fig, _name("fig5_thermal_carbon_price", tag))


def _anchor_pct(ctx: Ctx, iso: str) -> Dict[str, float]:
    a = ctx.js("investment", iso)["anchors"]
    return {k: v["pct_gdp"] for k, v in a.items() if v.get("value") is not None and v.get("pct_gdp") is not None}


def fig6(ctx: Ctx) -> None:
    s = ctx.s
    for tag, isos in _groups(list(S.ISO)):
        n = len(isos)
        fig, axs = plt.subplots(1, n, figsize=S.size(s, _width(tag), 62 if tag == "all" else 85), squeeze=False)
        rows = []
        for c, iso in enumerate(isos):
            ax = axs[0, c]
            d = ctx.js("investment", iso)
            g = np.array(d["budgets"]["grid_pct_gdp"])
            b = d["by_budget"]["grid"]
            ax.fill_between(g, 100 * np.array(b["disp_share"]["p05"]), 100 * np.array(b["disp_share"]["p95"]), color=s.figures.colors["solar_pv"], alpha=0.25, lw=0)
            ax.plot(g, 100 * np.array(b["disp_share"]["p50"]), color=s.figures.colors["solar_pv"])
            ax.set_ylim(0, 100)
            ax.set_xlim(0, g.max())
            ax.set_xlabel("Investment (% of GDP/yr)")
            ax.set_title(iso, fontsize=s.figures.min_font_pt + 1)
            if c == 0:
                ax.set_ylabel("Fossil generation displaced (%), orange")
            ax2 = ax.twinx()
            ax2.spines["right"].set_visible(True)
            ax2.fill_between(g, b["co2_mt_yr"]["p05"], b["co2_mt_yr"]["p95"], color=s.figures.colors["wind_onshore"], alpha=0.2, lw=0)
            ax2.plot(g, b["co2_mt_yr"]["p50"], color=s.figures.colors["wind_onshore"])
            ax2.set_ylim(bottom=0)
            if c == n - 1:
                ax2.set_ylabel("MtCO2/yr avoided, blue")
            for k, pc in _anchor_pct(ctx, iso).items():
                ax.axvline(min(pc, g.max()), color="black", lw=0.8, ls=ANCHOR_LS[k])
                if pc > g.max():
                    ax.text(g.max(), 97 - 7 * ("i", "ii", "iii").index(k), f"({k}) {pc:.1f}%", ha="right", va="top", fontsize=s.figures.min_font_pt)
            rows += [(iso, float(x), float(a), float(bb), float(cc_), float(e0), float(e1), float(e2)) for x, a, bb, cc_, e0, e1, e2 in zip(
                g, b["disp_share"]["p05"], b["disp_share"]["p50"], b["disp_share"]["p95"], b["co2_mt_yr"]["p05"], b["co2_mt_yr"]["p50"], b["co2_mt_yr"]["p95"])]
        handles = [Line2D([0], [0], color="black", ls=ANCHOR_LS[k], lw=0.8, label=ANCHOR_LABEL[k]) for k in ("i", "ii", "iii")]
        fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False)
        fig.tight_layout(rect=(0, 0.1, 1, 1))
        S.write_csv(s, _name("fig6_data", tag), ["country", "pct_gdp", "displaced_p05", "displaced_p50", "displaced_p95", "mtco2_p05", "mtco2_p50", "mtco2_p95"], rows)
        S.save(s, fig, _name("fig6_displaced_vs_investment", tag))


def fig7(ctx: Ctx) -> None:
    s = ctx.s
    keys = ("i", "ii", "iii")
    fig, axs = plt.subplots(2, 1, figsize=S.size(s, "one_and_half", 110), sharex=True)
    rows = []
    x = np.arange(len(S.ISO))
    wd = 0.26
    for ki, k in enumerate(keys):
        for xi, iso in enumerate(S.ISO):
            d = ctx.js("investment", iso)
            a = d["anchors"][k]
            pos = xi + (ki - 1) * wd
            if a.get("value") is None:
                axs[0].text(pos, 0.5, "n/a", ha="center", va="bottom", rotation=90)
                continue
            b = d["by_budget"][f"anchor_{k}"]
            sol, win, tot = b["gw_solar_pv"]["p50"][0], b["gw_wind_onshore"]["p50"][0], b["gw_total"]
            axs[0].bar(pos, sol, wd, color=s.figures.colors["solar_pv"], hatch="//" if a.get("region") else None, edgecolor="white", lw=0.3)
            axs[0].bar(pos, win, wd, bottom=sol, color=s.figures.colors["wind_onshore"], hatch="//" if a.get("region") else None, edgecolor="white", lw=0.3)
            axs[0].errorbar(pos, sol + win, yerr=[[sol + win - tot["p05"][0]], [tot["p95"][0] - sol - win]], color="black", lw=0.6, capsize=1.5)
            lc = b["lcoe"]
            axs[1].errorbar(pos, lc["p50"][0], yerr=[[lc["p50"][0] - lc["p05"][0]], [lc["p95"][0] - lc["p50"][0]]], fmt="o", color="black", ms=3, lw=0.6, capsize=1.5)
            rows.append((iso, k, a["value"], bool(a.get("region")), sol, win, tot["p05"][0], tot["p50"][0], tot["p95"][0], lc["p05"][0], lc["p50"][0], lc["p95"][0], b["saturated_share"][0]))
    axs[0].set_ylabel("Capacity bought (GW)")
    axs[1].set_ylabel("Mean LCOE (USD/MWh)")
    axs[1].set_xticks(x); axs[1].set_xticklabels(S.ISO)
    handles = [plt.Rectangle((0, 0), 1, 1, color=s.figures.colors["solar_pv"], label="solar PV"), plt.Rectangle((0, 0), 1, 1, color=s.figures.colors["wind_onshore"], label="onshore wind"),
               plt.Rectangle((0, 0), 1, 1, fc="white", ec="black", hatch="//", label="regional value (no country value)")]
    axs[0].legend(handles=handles, frameon=False, loc="upper left", bbox_to_anchor=(0.0, 1.0), ncol=1)
    for ki, k in enumerate(keys):
        axs[1].text(0.01 + ki * 0.14, -0.28, f"bars left to right in each country: {ANCHOR_LABEL['i']}, {ANCHOR_LABEL['ii']}, {ANCHOR_LABEL['iii']}" if ki == 0 else "", transform=axs[1].transAxes, va="top")
    fig.tight_layout()
    S.write_csv(s, "fig7_data", ["country", "anchor", "budget_usd_bn_yr", "regional", "gw_solar_p50", "gw_wind_p50", "gw_total_p05", "gw_total_p50", "gw_total_p95", "lcoe_p05", "lcoe_p50", "lcoe_p95", "share_of_draws_exhausting_stock"], rows)
    S.save(s, fig, "fig7_mix_and_lcoe_by_anchor")
    for iso in S.ISO:
        fig, ax = plt.subplots(figsize=S.size(s, "single", 70))
        d = ctx.js("investment", iso)
        for ki, k in enumerate(keys):
            a = d["anchors"][k]
            if a.get("value") is None:
                ax.text(ki, 0.5, "n/a", ha="center", rotation=90)
                continue
            b = d["by_budget"][f"anchor_{k}"]
            sol, win = b["gw_solar_pv"]["p50"][0], b["gw_wind_onshore"]["p50"][0]
            ax.bar(ki, sol, 0.6, color=s.figures.colors["solar_pv"]); ax.bar(ki, win, 0.6, bottom=sol, color=s.figures.colors["wind_onshore"])
        ax.set_xticks(range(3)); ax.set_xticklabels(["(i)", "(ii)", "(iii)"]); ax.set_ylabel("Capacity bought (GW)"); ax.set_title(iso)
        fig.tight_layout()
        S.save(s, fig, f"fig7_mix_and_lcoe_by_anchor_{iso}")


def fig8(ctx: Ctx) -> None:
    s = ctx.s
    for tag, isos in _groups(list(S.ISO)):
        n = len(isos)
        fig = plt.figure(figsize=S.size(s, _width(tag), 66 if tag == "all" else 88))
        axs, cax = layout(fig, [1], n)
        cax.set_axis_off()
        rows = []
        for c, iso in enumerate(isos):
            ax, geo = axs[0, c], ctx.geo(iso)
            frame(ax, geo, s.figures.scale_bar_km[iso])
            col_title(fig, ax, iso, s.figures.min_font_pt + 1)
            f = ctx.facts(iso)["anchors"].get("ii")
            if f is None:
                ax.text(0.5, 0.5, "no numeric\nplan value\nfor this scope", transform=ax.transAxes, ha="center", va="center")
                continue
            st = f["sites"]
            x, y = geo.xy(st["lon"], st["lat"])
            for t in TECHS:
                gw = np.array(st[f"gw_{t}"])
                m = gw > 0
                ax.scatter(x[m], y[m], s=2 + 40 * gw[m] / max(1e-9, np.nanmax([np.max(st["gw_solar_pv"]), np.max(st["gw_wind_onshore"])])), c=s.figures.colors[t], alpha=0.8, edgecolors="none", marker="s")
            du = f["displaced_units"]
            ux, uy = geo.xy(du["lon"], du["lat"])
            ax.scatter(ux, uy, s=3 + 20 * np.array(du["capacity_mw"]) / max(1.0, max(du["capacity_mw"])), facecolors="none", edgecolors="black", linewidths=0.5, marker="^")
            rows += [(iso, "site", float(a), float(b), float(g1), float(g2)) for a, b, g1, g2 in zip(st["lon"], st["lat"], st["gw_solar_pv"], st["gw_wind_onshore"])]
            rows += [(iso, "thermal", float(a), float(b), float(cp_), float(sh)) for a, b, cp_, sh in zip(du["lon"], du["lat"], du["capacity_mw"], du["displaced_share"])]
        handles = [Line2D([0], [0], marker="s", ls="", color=s.figures.colors["solar_pv"], label="solar PV sites bought"), Line2D([0], [0], marker="s", ls="", color=s.figures.colors["wind_onshore"], label="onshore wind sites bought"),
                   Line2D([0], [0], marker="^", ls="", mfc="none", mec="black", label="thermal units displaced")]
        cax.legend(handles=handles, loc="center", ncol=3, frameon=False)
        S.write_csv(s, _name("fig8_data", tag), ["country", "kind", "lon", "lat", "value1", "value2"], rows)
        S.save(s, fig, _name("fig8_anchor_ii_map", tag))


FIGS = {1: fig1, 2: fig2, 3: fig3, 4: fig4, 5: fig5, 6: fig6, 7: fig7, 8: fig8}


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser()
    ap.add_argument("--figs", default="1,2,3,4,5,6,7,8")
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
