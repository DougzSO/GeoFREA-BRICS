"""Command 12: spatial LCOE, parametric Monte Carlo over the bins of the joint CF x distance tables, supply curves and maps.

``python -m gfb.economics.lcoe [--countries ZAF,BRA] [--no-maps]``

LCOE of a pixel (cell of the joint table): ``((CAPEX + spur x distance + POI) x CRF(WACC, life) + fixed O&M) / (CF x 8.76)`` in USD/MWh (units and conventions of
``config/economics.yaml``: WACC real, after tax, USD; costs 2024 USD; solar CAPEX per kW DC). Weights are the available areas of the cells at the central parameters
of Command 11 (D-16). Every economic parameter varies between its low and high with the mode at the central (D-46: the shape of D-43; uniform as the alternative); independent
draws per country x technology from the D-17 streams ``lcoe_<distribution>``. One draw sorts the cells by LCOE: the weighted median and the supply curve (LCOE at each share of
the technical capacity) follow; percentiles are taken across draws. The capacity of the supply curve is the available area times the central power density (the
uncertainty of the potential is Command 11). Validation (Command 12 criterion): for ZAF the median of the bins is compared with the median of the pixels for the same draws.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Dict, List

import numpy as np
import rasterio
from rasterio.windows import Window

from gfb.core.config import load_parameters, load_settings
from gfb.core.rng import RunRng
from gfb.criteria.run import Ctx, TECHS
from gfb.economics import joint as J
from gfb.economics.draft_closure import weighted_quantile
from gfb.economics.propose import ISO
from gfb.potential import mc as MC

ECON_KEYS = ("capex", "fom", "wacc", "life", "spur", "poi")


class LcoeError(Exception):
    pass


def _say(msg: str) -> None:
    print(msg, flush=True)


def economic_ranges(eparams, tech: str, iso: str) -> Dict[str, tuple]:
    def r(name):
        p = eparams[name]
        return float(p.low), float(p.central), float(p.high)
    return {"capex": r(f"economics.capex_usd_per_kw.{tech}.{iso}"), "fom": r(f"economics.fixed_om_usd_per_kw_year.{tech}.{iso}"), "wacc": r(f"economics.wacc_real.{tech}.{iso}"),
            "life": r(f"economics.life_years.{tech}"), "spur": r("economics.spur_usd_per_mw_km"), "poi": r(f"economics.poi_usd_per_kw.{tech}")}


def draw_economics(gen: np.random.Generator, dist: str, ranges: Dict[str, tuple], n: int) -> Dict[str, np.ndarray]:
    return {k: MC._draw(gen, dist, *ranges[k], n) for k in ECON_KEYS}


def central_economics(ranges: Dict[str, tuple]) -> Dict[str, np.ndarray]:
    return {k: np.array([ranges[k][1]]) for k in ECON_KEYS}


def crf(rate: np.ndarray, years: np.ndarray) -> np.ndarray:
    g = (1.0 + rate) ** years
    return rate * g / (g - 1.0)


def cells_of(joint: Dict[str, np.ndarray]) -> Dict[str, np.ndarray]:
    area = joint["area"]
    nb, nd = area.shape
    cf = (np.arange(nb) + 0.5) * float(joint["cf_bin_step"])
    dist = (np.arange(nd) + 0.5) * float(joint["dist_step_km"])
    CF, D = np.meshgrid(cf, dist, indexing="ij")
    m = area > 0
    return {"cf": CF[m], "dist": D[m], "w": area[m]}


def lcoe_matrix(e: Dict[str, np.ndarray], cf: np.ndarray, dist: np.ndarray) -> np.ndarray:
    """LCOE (USD/MWh) of every draw (rows) in every cell or pixel (columns)."""
    c = crf(e["wacc"], e["life"])[:, None]
    return ((e["capex"][:, None] + e["spur"][:, None] / 1000.0 * dist[None, :] + e["poi"][:, None]) * c + e["fom"][:, None]) / (cf[None, :] * 8.76)


def weighted_median_rows(L: np.ndarray, w: np.ndarray) -> np.ndarray:
    out = np.empty(L.shape[0])
    for i in range(L.shape[0]):
        out[i] = weighted_quantile(L[i], w, 0.5)
    return out


def supply_rows(L: np.ndarray, w: np.ndarray, shares: np.ndarray) -> np.ndarray:
    """LCOE at each capacity share (cells sorted by LCOE, cumulative weight), one row per draw."""
    out = np.empty((L.shape[0], len(shares)))
    tot = w.sum()
    for i in range(L.shape[0]):
        order = np.argsort(L[i], kind="stable")
        c = np.cumsum(w[order]) / tot
        idx = np.minimum(np.searchsorted(c, shares, side="left"), len(c) - 1)
        out[i] = L[i][order][idx]
    return out


def run_draws(cells: Dict[str, np.ndarray], e: Dict[str, np.ndarray], shares: np.ndarray, chunk: int) -> Dict[str, np.ndarray]:
    n = len(e["capex"])
    med, sup = np.empty(n), np.empty((n, len(shares)))
    for a in range(0, n, chunk):
        sl = slice(a, min(n, a + chunk))
        L = lcoe_matrix({k: v[sl] for k, v in e.items()}, cells["cf"], cells["dist"])
        med[sl] = weighted_median_rows(L, cells["w"])
        sup[sl] = supply_rows(L, cells["w"], shares)
    return {"median": med, "supply": sup}


def pixel_arrays(ctx: Ctx, params, tech: str, settings) -> Dict[str, np.ndarray]:
    cf, dist, w = [], [], []
    for _, _, _, c, d, ww in J.domain_strips(ctx, params, tech, settings, lambda m: None):
        keep = ww > 0
        cf.append(c[keep]); dist.append(d[keep]); w.append(ww[keep])
    return {"cf": np.concatenate(cf), "dist": np.concatenate(dist), "w": np.concatenate(w)}


def validate_bins_vs_pixels(cells, pixels, e: Dict[str, np.ndarray], tol: float) -> Dict[str, float]:
    """Relative difference of the weighted median LCOE of the bins versus the pixels for the same draws."""
    n = len(e["capex"])
    mb = weighted_median_rows(lcoe_matrix(e, cells["cf"], cells["dist"]), cells["w"])
    mp = np.empty(n)
    for i in range(n):
        L = lcoe_matrix({k: v[i:i + 1] for k, v in e.items()}, pixels["cf"], pixels["dist"])
        mp[i] = weighted_quantile(L[0], pixels["w"], 0.5)
    rel = np.abs(mb - mp) / mp
    out = {"n_draws": n, "max_rel_diff": float(rel.max()), "mean_rel_diff": float(rel.mean()), "median_rel_diff": float(np.median(rel)), "tolerance": tol}
    if out["max_rel_diff"] >= tol:
        raise LcoeError(f"bins versus pixels: maximum relative difference of the median {out['max_rel_diff']:.4f} >= {tol}")
    return out


def summarize(x: np.ndarray, pcts: List[float]) -> Dict[str, float]:
    q = np.percentile(x, pcts)
    return {f"p{int(p):02d}": float(v) for p, v in zip(pcts, q)} | {"mean": float(x.mean())}


def lcoe_map(ctx: Ctx, params, tech: str, eparams, settings, rng_central: Dict[str, np.ndarray], iso: str, log=_say) -> Path:
    """Central LCOE per pixel (GeoTIFF, USD/MWh) over the available area of Command 11 (central parameters)."""
    grid = ctx.grid
    out = settings.data_dir("outputs") / "lcoe" / f"lcoe_central_{iso}_{tech}.tif"
    out.parent.mkdir(parents=True, exist_ok=True)
    prof = dict(driver="GTiff", height=grid.height, width=grid.width, count=1, dtype="float32", crs="EPSG:4326", transform=grid.transform, nodata=np.nan, compress="deflate",
                predictor=3, tiled=True, blockxsize=256, blockysize=256, BIGTIFF="IF_SAFER")
    with rasterio.open(out, "w", **prof) as dst:
        for r0 in range(0, grid.height, 512):
            r1 = min(grid.height, r0 + 512)
            dst.write(np.full((1, r1 - r0, grid.width), np.nan, dtype=np.float32), window=Window(0, r0, grid.width, r1 - r0))
        for r0, r1, ok, cf, dist, w in J.domain_strips(ctx, params, tech, settings, log):
            lc = lcoe_matrix(rng_central, cf, dist)[0]
            lc[w <= 0] = np.nan
            arr = np.full(ok.shape, np.nan, dtype=np.float32)
            arr[ok] = lc.astype(np.float32)
            dst.write(arr[None], window=Window(0, r0, grid.width, r1 - r0))
    return out


def figures(settings, iso: str, tech: str, res: Dict[str, object], map_path: Path | None) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    d = settings.data_dir("figures") / "c12"
    d.mkdir(parents=True, exist_ok=True)
    s = res["supply_curve"]
    gw = np.array(s["capacity_gw"])
    q = np.array(s["lcoe_usd_mwh"])
    fig, ax = plt.subplots(figsize=(5.2, 3.8), dpi=110)
    ax.fill_betweenx(gw, q[:, 0], q[:, 2], color="#9ecae1", label="P5-P95 (economic parameters)")
    ax.plot(q[:, 1], gw, color="#08519c", label="median")
    ax.plot(np.array(s["lcoe_central"]), gw, color="#d94801", lw=1.0, ls="--", label="central parameters")
    ax.set_xlabel("LCOE (USD/MWh, 2024 USD)")
    ax.set_ylabel("cumulative capacity (GW)")
    ax.set_xlim(0, float(np.percentile(q[:, 2], 95)) * 1.05)
    ax.legend(fontsize=7)
    ax.set_title(f"{iso} {'solar PV' if tech == 'solar_pv' else 'onshore wind'}: supply curve", fontsize=9)
    fig.tight_layout()
    fig.savefig(d / f"supply_{iso}_{tech}.png")
    plt.close(fig)
    if map_path is not None:
        dec = settings.economics.map_decimation
        with rasterio.open(map_path) as ds:
            a = ds.read(1, out_shape=(max(1, ds.height // dec), max(1, ds.width // dec)))
            ext = (ds.bounds.left, ds.bounds.right, ds.bounds.bottom, ds.bounds.top)
        fig, ax = plt.subplots(figsize=(6, 4.6), dpi=110)
        v = a[np.isfinite(a)]
        im = ax.imshow(a, extent=ext, cmap="viridis_r", vmin=float(np.percentile(v, 2)), vmax=float(np.percentile(v, 98)))
        fig.colorbar(im, ax=ax, shrink=0.8, label="central LCOE (USD/MWh)")
        ax.set_title(f"{iso} {'solar PV' if tech == 'solar_pv' else 'onshore wind'}: central LCOE of the available area", fontsize=9)
        fig.tight_layout()
        fig.savefig(d / f"map_{iso}_{tech}.png")
        plt.close(fig)


def country_tech(settings, params, eparams, iso: str, tech: str, rng: RunRng, maps: bool, log=_say) -> Dict[str, object]:
    ec = settings.economics
    joint = dict(np.load(J.joint_path(settings, iso, tech)))
    cells = cells_of(joint)
    ranges = economic_ranges(eparams, tech, iso)
    pcts = list(ec.percentiles)
    shares = np.linspace(0.0, 1.0, ec.supply_curve_points)
    rho = MC.param_ranges(params, tech)["rho"][1]
    cap_gw = float(joint["area"].sum()) * rho / 1000.0
    out: Dict[str, object] = {"ranges": {k: list(v) for k, v in ranges.items()}, "available_area_km2": float(joint["area"].sum()), "capacity_gw_central_rho": cap_gw,
                              "central_power_density_mw_km2": rho, "n_cells": int(len(cells["w"]))}
    cen = central_economics(ranges)
    Lc = lcoe_matrix(cen, cells["cf"], cells["dist"])
    out["lcoe_central_median_usd_mwh"] = float(weighted_quantile(Lc[0], cells["w"], 0.5))
    cen0 = dict(cen, spur=np.array([0.0]), poi=np.array([0.0]))
    out["lcoe_central_median_without_connection_usd_mwh"] = float(weighted_quantile(lcoe_matrix(cen0, cells["cf"], cells["dist"])[0], cells["w"], 0.5))
    sup_c = supply_rows(Lc, cells["w"], shares)[0]
    d_main = None
    for label, dist in (("main", ec.distribution), ("alternative", ec.alternative_distribution)):
        t0 = time.time()
        gen = rng.stream(iso, tech, f"lcoe_{dist}")
        e = draw_economics(gen, dist, ranges, ec.n_draws)
        r = run_draws(cells, e, shares, ec.chunk_draws)
        out[label] = {"distribution": dist, "n_draws": ec.n_draws, "lcoe_median_usd_mwh": summarize(r["median"], pcts)}
        if label == "main":
            d_main, r_main = e, r
            out["supply_curve"] = {"share": shares.tolist(), "capacity_gw": (shares * cap_gw).tolist(), "percentiles": pcts, "lcoe_usd_mwh": np.percentile(r["supply"], pcts, axis=0).T.tolist(),
                                   "lcoe_central": sup_c.tolist()}
            out["lcoe_at_share_usd_mwh"] = {f"{int(sh * 100)}": summarize(r["supply"][:, int(round(sh * (len(shares) - 1)))], pcts) for sh in (0.1, 0.25, 0.5, 0.75, 0.9)}
        log(f"   {iso} {tech} {label}: LCOE median P5-P50-P95 {out[label]['lcoe_median_usd_mwh']['p05']:.1f}-{out[label]['lcoe_median_usd_mwh']['p50']:.1f}-"
            f"{out[label]['lcoe_median_usd_mwh']['p95']:.1f} USD/MWh ({time.time() - t0:.0f}s)")
    if iso == "ZAF":
        pix = pixel_arrays(Ctx(settings, iso), params, tech, settings)
        nv = ec.validation_draws
        out["validation_bins_vs_pixels"] = validate_bins_vs_pixels(cells, pix, {k: v[:nv] for k, v in d_main.items()}, ec.validation_tolerance)
        v = out["validation_bins_vs_pixels"]
        log(f"   ZAF {tech}: bins vs pixels, max relative difference of the median {v['max_rel_diff']:.5f} (mean {v['mean_rel_diff']:.5f}, {v['n_draws']} draws)")
    mp = None
    if maps:
        mp = lcoe_map(Ctx(settings, iso), params, tech, eparams, settings, cen, iso, log)
        out["map"] = mp.name
    figures(settings, iso, tech, out, mp)
    return out


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(root / "config" / "settings.yaml"))
    ap.add_argument("--parameters", default=str(root / "config" / "parameters.yaml"))
    ap.add_argument("--economics", default=str(root / "config" / "economics.yaml"))
    ap.add_argument("--countries", default="")
    ap.add_argument("--no-maps", action="store_true")
    ap.add_argument("--figures-only", action="store_true", help="redraw the figures from outputs/qc/lcoe_<ISO>.json")
    a = ap.parse_args(argv)
    s = load_settings(Path(a.config))
    params, _ = load_parameters(Path(a.parameters))
    eparams, ereq = load_parameters(Path(a.economics))
    missing = [n for n in ereq["lcoe"] if eparams[n].is_open]
    if missing:
        raise LcoeError(f"OPEN economic parameters: {missing}")
    rng = RunRng(s.rng.root_seed)
    qc = s.data_dir("outputs") / "qc"
    if a.figures_only:
        for iso in [x for x in a.countries.split(",") if x] or [c.iso3 for c in s.countries]:
            r = json.loads((qc / f"lcoe_{iso}.json").read_text(encoding="utf-8"))
            for t, x in r["techs"].items():
                figures(s, iso, t, x, s.data_dir("outputs") / "lcoe" / x["map"] if "map" in x else None)
        _say("figures redrawn")
        return 0
    for iso in [x for x in a.countries.split(",") if x] or [c.iso3 for c in s.countries]:
        _say(f"== {iso}: LCOE")
        res = {"country": iso, "units": "USD/MWh (2024 USD); WACC real after tax USD (D-44)", "techs": {}}
        for t in TECHS:
            res["techs"][t] = country_tech(s, params, eparams, iso, t, rng, not a.no_maps)
        (qc / f"lcoe_{iso}.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    mp = qc / "lcoe_rng_manifest.json"
    man = rng.manifest()
    if mp.is_file():     # countries run separately keep their streams in the manifest
        old = json.loads(mp.read_text(encoding="utf-8"))
        keep = {(x["country"], x["tech"], x["analysis"]): x for x in old.get("streams", [])}
        keep.update({(x["country"], x["tech"], x["analysis"]): x for x in man["streams"]})
        man["streams"] = [keep[k] for k in sorted(keep)]
    mp.write_text(json.dumps(man, indent=1), encoding="utf-8")
    _say("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
