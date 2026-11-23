"""Command 8: criteria, exclusions, eligible domain and correlation matrices.

``python -m gfb.criteria.run [--countries ZAF,BRA] [--force] [--no-maps]``

Input: the harmonized rasters of Command 7 (``interim/<ISO>``). Output (data root):
``interim/<ISO>/`` fine-resolution fractions, terrain, distances; ``interim/<ISO>/criteria/<tech>/`` criteria,
``f_avail``, eligibility; ``outputs/qc/criteria_*`` reports and correlation matrices; ``figures/c8`` maps.

Parameters are read from ``config/parameters.yaml``. They are OPEN (OQ-18), so the stage runs in draft mode and
every output is marked DRAFT. The raster passes use row strips (the machine has little memory).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import rasterio
from rasterio.windows import Window

from gfb.core import geodesy
from gfb.core.config import assert_stage_ready, load_parameters, load_settings
from gfb.core.rng import RunRng
from gfb.core.schemas import Parameter, Settings
from gfb.criteria import core as C
from gfb.criteria import fine, proximity, vectors
from gfb.criteria import terrain as CT
from gfb.harmonize import grid as G
from gfb.harmonize import landcover as LC
from gfb.harmonize import masks as M
from gfb.harmonize import run as H
from gfb.io import layers as L
from gfb.io import registry as R

TECHS = ("solar_pv", "wind_onshore")
GATE = 0.95                 # D-24
FINE_FACTOR = 10            # 0.001 degree for protected areas, lakes and setbacks (D-28)
DIST_CAP_KM = 100.0
SAMPLE_N = 200_000
CORR_COLS = ["resource", "terrain", "landcover", "protected", "water", "grid", "road"]
MANDATORY = ("resource", "terrain", "fslope", "landcover")


class GateError(Exception):
    """A mandatory layer covers less than the D-24 gate of the domain: stop and report."""


def _say(msg: str) -> None:
    print(msg, flush=True)


def pv(params: Dict[str, Parameter], name: str) -> float:
    return float(params[name].central)


def lc_scores(params: Dict[str, Parameter], tech: str) -> Dict[int, float]:
    return {c: pv(params, f"landcover.score.{tech}.c{c}") for c in LC.CLASS_CODES}


def protected_scores(params: Dict[str, Parameter]) -> Dict[str, float]:
    s = {g: pv(params, f"protected.score.{g}") for g in ("iucn_iii", "iucn_iv", "iucn_v", "iucn_vi", "not_reported", "not_applicable")}
    s["hard"] = 0.0  # Ia, Ib, II: hard exclusion (D-18)
    return s


# ---------------------------------------------------------------------------------------------------------------
# Context
# ---------------------------------------------------------------------------------------------------------------


class Ctx:
    def __init__(self, settings: Settings, iso: str):
        self.settings, self.iso = settings, iso
        self.dir = settings.data_dir("interim") / iso
        rep = json.loads((settings.data_dir("outputs") / "qc" / f"harmonization_{iso}.json").read_text(encoding="utf-8"))
        g = rep["grid"]
        self.grid = G.Grid(g["west"], g["north"], g["res"], g["height"], g["width"], g["lon_convention"])
        self.convention = g["lon_convention"]
        self.row_area = self.grid.row_area_km2().astype(np.float32)

    def path(self, name: str) -> Path:
        return self.dir / name

    def read_window(self, name: str, r0: int, r1: int, band: Optional[int] = None) -> np.ndarray:
        with rasterio.open(self.path(name)) as ds:
            win = Window(0, r0, ds.width, r1 - r0)
            return ds.read(band, window=win) if band else ds.read(window=win)


def _write_like(path: Path, grid: G.Grid, arr: np.ndarray, desc: Optional[List[str]] = None, nodata=np.nan) -> None:
    G.write_raster(path, arr, grid, nodata=nodata, descriptions=desc)


# ---------------------------------------------------------------------------------------------------------------
# Stages that write rasters at 0.01 degree
# ---------------------------------------------------------------------------------------------------------------


def stage_terrain(ctx: Ctx, params, force: bool) -> None:
    outs = {n: ctx.path(f"{n}.tif") for n in ("terrain_score", "fslope_solar_pv", "fslope_wind_onshore")}
    if not force and all(p.is_file() for p in outs.values()):
        return
    s = ctx.settings
    _say(f"-- {ctx.iso} native terrain (slope, TRI) at the DEM resolution")
    limits = {t: pv(params, f"terrain.slope_exclusion_limit_deg.{t}") for t in TECHS}
    kw = dict(
        slope_score_limit=pv(params, "terrain.slope_score_limit_deg"), tri_limit=pv(params, "terrain.tri_limit_m"),
        w_slope=pv(params, "terrain.weight_slope"), w_tri=pv(params, "terrain.weight_tri"), limits=limits, log=_say,
    )
    pairs: List[Tuple[Path, Path]] = [(R.registered_files(s, "dem_copernicus", ctx.iso, include_new=False)[0], ctx.path("_slope_from_dem.tif"))]
    if ctx.iso == "IND":
        tiles = R.registered_files(s, "dem_copernicus_glo30", ctx.iso)
        for gi, group in enumerate(H._tile_groups(tiles)):
            blk = ctx.path(f"_dem_block_group{gi}.tif")
            if not blk.is_file() or force:
                _write_block_dem(group, blk)
            pairs.append((blk, ctx.path(f"_slope_from_dem_group{gi}.tif")))
    native: Dict[str, List[Path]] = {}
    for k, (dem, slope) in enumerate(pairs):
        paths = CT.native_products(dem, slope, ctx.dir, f"p{k}", **kw)
        for name, p in paths.items():
            native.setdefault(name, []).append(p)
    for name, srcs in native.items():
        arr = G.read_to_grid(srcs, ctx.grid, "average")
        _write_like(outs[name], ctx.grid, arr)
    for srcs in native.values():
        for p in srcs:
            p.unlink(missing_ok=True)


def _write_block_dem(group: List[Path], out: Path, block: int = 18) -> None:
    bounds = []
    for t in group:
        with rasterio.open(t) as ds:
            bounds.append(ds.bounds)
            px = abs(ds.transform.a)
    west = min(b.left for b in bounds)
    north = max(b.top for b in bounds)
    east = max(b.right for b in bounds)
    south = min(b.bottom for b in bounds)
    w, h = int(round((east - west) / px)), int(round((north - south) / px))
    dem = np.full((h, w), np.nan, dtype=np.float32)
    for t in group:
        with rasterio.open(t) as ds:
            r0, c0 = int(round((north - ds.bounds.top) / px)), int(round((ds.bounds.left - west) / px))
            dem[r0 : r0 + ds.height, c0 : c0 + ds.width] = ds.read(1)
    dem = H._block_mean(dem, block)
    from rasterio.transform import from_origin

    with rasterio.open(out, "w", driver="GTiff", height=dem.shape[0], width=dem.shape[1], count=1, dtype="float32", crs="EPSG:4326",
                       transform=from_origin(west, north, px * block, px * block), nodata=np.nan, compress="deflate", predictor=3, tiled=True) as dst:
        dst.write(dem, 1)


def stage_protected(ctx: Ctx, force: bool) -> Dict[str, int]:
    out = ctx.path("wdpa_fractions.tif")
    cnt_path = ctx.path("wdpa_counts.json")
    if not force and out.is_file() and cnt_path.is_file():
        return json.loads(cnt_path.read_text(encoding="utf-8"))
    _say(f"-- {ctx.iso} protected areas by IUCN group (fine factor {FINE_FACTOR})")
    items, counts = vectors.load_wdpa_items(ctx.settings, ctx.iso, ctx.convention)
    _say(f"   {len(items)} polygons {counts}")
    frac = fine.polygon_class_fractions(items, vectors.WDPA_CODES, ctx.grid, FINE_FACTOR, log=_say)
    _write_like(out, ctx.grid, frac, list(vectors.WDPA_GROUPS), nodata=None)
    cnt_path.write_text(json.dumps(counts), encoding="utf-8")
    return counts


def stage_water(ctx: Ctx, params, force: bool) -> None:
    lk, rp = ctx.path("lakes_fraction.tif"), ctx.path("riparian_fraction.tif")
    if not force and lk.is_file() and rp.is_file():
        return
    _say(f"-- {ctx.iso} lakes and river setback")
    lakes = vectors.load_lakes(ctx.settings, ctx.iso, ctx.convention)
    _say(f"   {len(lakes)} lakes")
    f = fine.polygon_class_fractions([(g, 1) for g in lakes], (1,), ctx.grid, FINE_FACTOR, log=_say)[0]
    _write_like(lk, ctx.grid, f)
    rivers = vectors.load_rivers(ctx.settings, ctx.iso, ctx.convention)
    _say(f"   {len(rivers)} river segments")
    r = fine.line_buffer_fraction(rivers, ctx.grid, pv(params, "water.river_buffer_km"), FINE_FACTOR, log=_say)
    _write_like(rp, ctx.grid, r)


def stage_distances(ctx: Ctx, force: bool) -> None:
    road, gridp = ctx.path("dist_road_km.tif"), ctx.path("dist_grid_km.tif")
    if not force and road.is_file() and gridp.is_file():
        return
    _say(f"-- {ctx.iso} distances to roads and transmission lines (cap {DIST_CAP_KM:.0f} km)")
    inside = ctx.read_window("country_mask.tif", 0, ctx.grid.height, 1).astype(bool)
    for name, chunks, path in (("roads", vectors.iter_road_chunks(ctx.settings, ctx.iso, ctx.convention), road),
                               ("grid", vectors.iter_grid_chunks(ctx.settings, ctx.iso, ctx.convention), gridp)):
        presence = np.zeros(ctx.grid.shape, dtype=bool)
        n = 0
        for geoms in chunks:
            proximity.burn_lines(presence, geoms, ctx.grid)
            n += len(geoms)
            _say(f"    {name}: {n:,} lines burned")
        d = proximity.distance_to_presence_km(presence, ctx.grid, inside, DIST_CAP_KM, _say)
        _write_like(path, ctx.grid, d)
        del presence, d


# ---------------------------------------------------------------------------------------------------------------
# Criteria pass
# ---------------------------------------------------------------------------------------------------------------

OUT_RAW = ("resource_raw", "terrain", "landcover", "protected", "water", "grid_raw", "road_raw", "f_avail")


def criteria_pass(ctx: Ctx, params, log=_say) -> Dict[str, object]:
    s, grid, iso = ctx.settings, ctx.grid, ctx.iso
    H_, W_ = grid.shape
    rows = max(32, int(3_000_000 / W_))
    f_min = pv(params, "eligibility.f_min")
    grid_max, road_max = pv(params, "proximity.grid_max_km"), pv(params, "proximity.road_max_km")
    pscores = protected_scores(params)
    gcodes = list(vectors.WDPA_GROUPS)
    lcs = {t: lc_scores(params, t) for t in TECHS}
    srcs = {n: rasterio.open(ctx.path(f)) for n, f in {
        "mask": "country_mask.tif", "flags": "scope_masks.tif", "pvout": "pvout_kwh_kwp_day.tif", "wspd": "wind_speed_100m.tif",
        "cf1": "wind_cf_iec1.tif", "cf2": "wind_cf_iec2.tif", "cf3": "wind_cf_iec3.tif", "terrain": "terrain_score.tif",
        "fs_solar_pv": "fslope_solar_pv.tif", "fs_wind_onshore": "fslope_wind_onshore.tif", "lc": "land_cover_fractions.tif",
        "wdpa": "wdpa_fractions.tif", "lakes": "lakes_fraction.tif", "ripar": "riparian_fraction.tif",
        "droad": "dist_road_km.tif", "dgrid": "dist_grid_km.tif"}.items()}
    outs: Dict[Tuple[str, str], rasterio.DatasetReader] = {}
    prof = dict(driver="GTiff", height=H_, width=W_, count=1, crs="EPSG:4326", transform=grid.transform, compress="deflate",
                tiled=True, blockxsize=256, blockysize=256, BIGTIFF="IF_SAFER")
    for t in TECHS:
        d = ctx.dir / "criteria" / t
        d.mkdir(parents=True, exist_ok=True)
        for n in OUT_RAW:
            outs[(t, n)] = rasterio.open(d / f"{n}.tif", "w", dtype="float32", nodata=np.nan, predictor=3, **prof)
        outs[(t, "eligible")] = rasterio.open(d / "eligible.tif", "w", dtype="uint8", predictor=2, **prof)

    acc = {t: dict(dom_km2=0.0, nodata={k: 0.0 for k in MANDATORY}, elig_km2=0.0, avail_km2=0.0, lost_fmin_km2=0.0,
                   stats={k: np.zeros(3) for k in ("terrain", "protected", "water")},
                   stats_dom={k: np.zeros(3) for k in ("terrain", "protected", "water")},
                   vec={k: [] for k in CORR_COLS}, lat=[], area=[]) for t in TECHS}
    t0 = time.time()
    try:
        for r0 in range(0, H_, rows):
            r1 = min(H_, r0 + rows)
            win = Window(0, r0, W_, r1 - r0)
            rd = lambda n, b=None: (srcs[n].read(b, window=win) if b else srcs[n].read(window=win))
            inside = rd("mask", 1).astype(bool)
            flags = rd("flags", 1)
            area = np.broadcast_to(ctx.row_area[r0:r1, None], inside.shape)
            lat = np.broadcast_to((grid.north - (np.arange(r0, r1) + 0.5) * grid.res)[:, None], inside.shape)
            pvout, wspd = rd("pvout", 1), rd("wspd", 1)
            cfs = [rd("cf1", 1), rd("cf2", 1), rd("cf3", 1)]
            terr = rd("terrain", 1)
            lcf = rd("lc")
            wd = rd("wdpa")
            lakes, ripar = rd("lakes", 1), rd("ripar", 1)
            droad, dgrid = rd("droad", 1), rd("dgrid", 1)
            prot = C.protected_score({g: wd[i] for i, g in enumerate(gcodes)}, pscores)
            water_score = (1.0 - ripar).astype(np.float32)
            grid_raw = C.proximity_score(dgrid, grid_max)
            road_raw = C.proximity_score(droad, road_max)
            f_hard = wd[gcodes.index("hard")]
            for t in TECHS:
                a = acc[t]
                dom0 = inside & ((flags & M.TECH_BITS[t]) == 0)
                if t == "solar_pv":
                    res = C.solar_cf(pvout)
                else:
                    res, _ = C.wind_cf_by_class(wspd, *cfs)
                fs = rd(f"fs_{t}", 1)
                lcs_t = C.landcover_score(lcf, LC.CLASS_CODES, lcs[t])
                compat = C.landcover_compatible_fraction(lcf, LC.CLASS_CODES, lcs[t])
                f_avail = C.available_fraction(compat, f_hard, fs, lakes)
                layers_ok = {"resource": np.isfinite(res), "terrain": np.isfinite(terr), "fslope": np.isfinite(fs), "landcover": np.isfinite(compat)}
                finite_all = np.ones_like(dom0)
                for k in MANDATORY:
                    finite_all &= layers_ok[k]
                    a["nodata"][k] += float(area[dom0 & ~layers_ok[k]].sum(dtype=np.float64))
                a["dom_km2"] += float(area[dom0].sum(dtype=np.float64))
                ok0 = dom0 & finite_all
                elig = ok0 & (f_avail >= f_min)
                a["lost_fmin_km2"] += float(area[ok0 & ~elig].sum(dtype=np.float64))
                a["elig_km2"] += float(area[elig].sum(dtype=np.float64))
                a["avail_km2"] += float((area * np.nan_to_num(f_avail, nan=0.0))[elig].sum(dtype=np.float64))
                for key, arr in (("terrain", terr), ("protected", prot), ("water", water_score)):
                    for tgt, sel in (("stats_dom", ok0), ("stats", elig)):
                        w = area[sel].astype(np.float64)
                        x = arr[sel].astype(np.float64)
                        a[tgt][key] += np.array([w.sum(), (w * x).sum(), (w * x * x).sum()])
                write = {"resource_raw": res, "terrain": terr, "landcover": lcs_t, "protected": prot, "water": water_score,
                         "grid_raw": grid_raw, "road_raw": road_raw, "f_avail": f_avail}
                for n, arr in write.items():
                    out = np.where(elig, arr, np.nan).astype(np.float32)
                    outs[(t, n)].write(out, 1, window=win)
                outs[(t, "eligible")].write(elig.astype(np.uint8), 1, window=win)
                for k, arr in (("resource", res), ("terrain", terr), ("landcover", lcs_t), ("protected", prot),
                               ("water", water_score), ("grid", grid_raw), ("road", road_raw)):
                    a["vec"][k].append(arr[elig].astype(np.float32))
                a["lat"].append(lat[elig].astype(np.float32))
                a["area"].append(area[elig].astype(np.float32))
            if (r0 // rows) % 5 == 0:
                log(f"    criteria strip {r0 // rows + 1}/{(H_ + rows - 1) // rows} ({time.time() - t0:.0f}s)")
    finally:
        for d in list(srcs.values()) + list(outs.values()):
            d.close()
    for t in TECHS:
        for k in ("vec",):
            acc[t][k] = {c: np.concatenate(v) if v else np.zeros(0, np.float32) for c, v in acc[t][k].items()}
        acc[t]["lat"] = np.concatenate(acc[t]["lat"]) if acc[t]["lat"] else np.zeros(0, np.float32)
        acc[t]["area"] = np.concatenate(acc[t]["area"]) if acc[t]["area"] else np.zeros(0, np.float32)
    return acc


def normalize_and_write(ctx: Ctx, acc, log=_say) -> Dict[str, Dict[str, Tuple[float, float]]]:
    """P5-P95 area-weighted rescale (D-15, D-16) of the resource and the two proximity criteria inside the eligible
    domain; writes the normalized rasters and returns the limits. The other criteria are already scores in [0, 1]."""
    limits: Dict[str, Dict[str, Tuple[float, float]]] = {}
    for t in TECHS:
        a = acc[t]
        w = a["area"]
        limits[t] = {}
        for crit, raw in (("resource", "resource_raw"), ("grid", "grid_raw"), ("road", "road_raw")):
            v = a["vec"][crit]
            if v.size == 0:
                limits[t][crit] = (float("nan"), float("nan"))
                continue
            norm, lim = C.normalize_p5_p95(v, w, np.ones(v.shape, dtype=bool))
            a["vec"][crit] = norm
            limits[t][crit] = lim
            lo, hi = lim
            d = ctx.dir / "criteria" / t
            with rasterio.open(d / f"{raw}.tif") as src, rasterio.open(
                d / f"{crit}_norm.tif", "w", driver="GTiff", height=src.height, width=src.width, count=1, dtype="float32",
                crs="EPSG:4326", transform=src.transform, nodata=np.nan, compress="deflate", predictor=3, tiled=True,
                blockxsize=256, blockysize=256, BIGTIFF="IF_SAFER",
            ) as dst:
                step = 512
                for r0 in range(0, src.height, step):
                    win = Window(0, r0, src.width, min(step, src.height - r0))
                    x = src.read(1, window=win)
                    y = np.clip((x - lo) / (hi - lo), 0.0, 1.0) if hi > lo else np.where(np.isfinite(x), 0.5, np.nan)
                    dst.write(y.astype(np.float32), 1, window=win)
    return limits


def correlation(ctx: Ctx, acc, qc_dir: Path, rng: RunRng) -> Dict[str, object]:
    out: Dict[str, object] = {}
    for t in TECHS:
        a = acc[t]
        n_dom = a["lat"].size
        if n_dom < 1000:
            out[t] = {"error": "too few eligible pixels"}
            continue
        r = rng.stream(ctx.iso, t, "correlation")
        idx, wts = C.stratified_sample(a["lat"], a["area"], SAMPLE_N, r)
        data = np.column_stack([a["vec"][c][idx] for c in CORR_COLS]).astype(np.float64)
        rho = C.weighted_spearman(data, wts)
        df = pd.DataFrame(rho, index=CORR_COLS, columns=CORR_COLS)
        df.to_csv(qc_dir / f"criteria_correlation_{ctx.iso}_{t}.csv", float_format="%.4f")
        _heatmap(df, qc_dir / f"criteria_correlation_{ctx.iso}_{t}.png", f"{ctx.iso} {t} (DRAFT, n={idx.size:,} of {n_dom:,})")
        pairs = []
        for i, ci in enumerate(CORR_COLS):
            for j in range(i + 1, len(CORR_COLS)):
                v = rho[i, j]
                if np.isfinite(v) and abs(v) >= 0.6:
                    pairs.append({"country": ctx.iso, "technology": t, "a": ci, "b": CORR_COLS[j], "rho": float(v),
                                  "level": ">=0.8" if abs(v) >= 0.8 else ">=0.6"})
        out[t] = {"sample_size": int(idx.size), "domain_pixels": int(n_dom), "pairs": pairs}
    return out


def _heatmap(df: pd.DataFrame, path: Path, title: str) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(6.2, 5.2), dpi=120)
    im = ax.imshow(df.values, vmin=-1, vmax=1, cmap="RdBu_r")
    ax.set_xticks(range(len(df)), df.columns, rotation=45, ha="right")
    ax.set_yticks(range(len(df)), df.index)
    for i in range(len(df)):
        for j in range(len(df)):
            v = df.values[i, j]
            ax.text(j, i, "" if not np.isfinite(v) else f"{v:.2f}", ha="center", va="center", fontsize=7)
    fig.colorbar(im, ax=ax, label="weighted Spearman rho")
    ax.set_title(title, fontsize=9)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


MAPS = [("resource_norm", "resource"), ("terrain", "terrain score"), ("landcover", "land-cover score"), ("protected", "protected-areas score"),
        ("water", "water (riparian) score"), ("grid_norm", "grid proximity"), ("road_norm", "road proximity"), ("f_avail", "available fraction")]


def render_maps(ctx: Ctx, fig_dir: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig_dir.mkdir(parents=True, exist_ok=True)
    g = ctx.grid
    for t in TECHS:
        d = ctx.dir / "criteria" / t
        for name, label in MAPS:
            f = d / ("resource_norm.tif" if name == "resource_norm" else "grid_norm.tif" if name == "grid_norm" else "road_norm.tif" if name == "road_norm" else f"{name}.tif")
            if not f.is_file():
                continue
            with rasterio.open(f) as ds:
                k = max(1, int(np.ceil(ds.width / 1400)))
                arr = ds.read(1, out_shape=(ds.height // k, ds.width // k), resampling=rasterio.enums.Resampling.nearest)
            fig, ax = plt.subplots(figsize=(8, 6), dpi=110)
            ax.set_facecolor("#d9d9d9")
            im = ax.imshow(arr, cmap="viridis", vmin=0, vmax=1, extent=(g.west, g.east, g.south, g.north), aspect="auto")
            fig.colorbar(im, ax=ax, label="score (0-1)")
            ax.set_title(f"{ctx.iso} {t}: {label} (DRAFT: OPEN parameters)", fontsize=9)
            ax.set_xlabel("longitude (deg E)" if g.lon_convention == "0..360" else "longitude (deg)")
            ax.set_ylabel("latitude (deg)")
            fig.tight_layout()
            fig.savefig(fig_dir / f"{ctx.iso}_{t}_{name}.png")
            plt.close(fig)


# ---------------------------------------------------------------------------------------------------------------
# Country driver
# ---------------------------------------------------------------------------------------------------------------


def run_country(settings: Settings, params, iso: str, force: bool, maps: bool, rng: RunRng) -> Dict[str, object]:
    t0 = time.time()
    ctx = Ctx(settings, iso)
    qc = settings.data_dir("outputs") / "qc"
    qc.mkdir(parents=True, exist_ok=True)
    _say(f"== {iso}: criteria")
    stage_terrain(ctx, params, force)
    counts = stage_protected(ctx, force)
    stage_water(ctx, params, force)
    stage_distances(ctx, force)
    _say(f"-- {iso} criteria pass")
    acc = criteria_pass(ctx, params)
    report: Dict[str, object] = {"country": iso, "draft": True, "wdpa_polygons_by_group": counts, "techs": {}}
    gate_fail = []
    for t in TECHS:
        a = acc[t]
        cov = {k: (1.0 - a["nodata"][k] / a["dom_km2"]) if a["dom_km2"] else float("nan") for k in MANDATORY}
        for k, c in cov.items():
            if not c >= GATE:
                gate_fail.append((t, k, c))
        var = {}
        for k in ("terrain", "protected", "water"):
            def wvar(v):
                return (v[2] / v[0] - (v[1] / v[0]) ** 2) if v[0] > 0 else float("nan")
            vd, ve = wvar(a["stats_dom"][k]), wvar(a["stats"][k])
            var[k] = {"variance_before_exclusion": vd, "variance_in_domain": ve, "remaining_share": (ve / vd) if vd and vd > 0 else float("nan")}
        report["techs"][t] = {
            "domain_after_explicit_masks_km2": a["dom_km2"], "nodata_km2": a["nodata"], "coverage": cov,
            "lost_below_f_min_km2": a["lost_fmin_km2"], "eligible_km2": a["elig_km2"], "available_km2": a["avail_km2"],
            "eligible_share_of_domain": a["elig_km2"] / a["dom_km2"] if a["dom_km2"] else float("nan"),
            "remaining_variance": var,
        }
        _say(f"   {t}: domain {a['dom_km2']:,.0f} km2, eligible {a['elig_km2']:,.0f}, available {a['avail_km2']:,.0f}; coverage {cov}")
    if gate_fail:
        (qc / f"criteria_{iso}.json").write_text(json.dumps(report, indent=1, default=float), encoding="utf-8")
        raise GateError(f"{iso}: mandatory layer below the {GATE:.0%} gate: {gate_fail}")
    limits = normalize_and_write(ctx, acc)
    for t in TECHS:
        report["techs"][t]["normalization_p5_p95"] = {k: list(v) for k, v in limits[t].items()}
    report["correlation"] = correlation(ctx, acc, qc, rng)
    del acc
    if maps:
        render_maps(ctx, settings.data_dir("figures") / "c8")
    report["elapsed_s"] = time.time() - t0
    (qc / f"criteria_{iso}.json").write_text(json.dumps(report, indent=1, default=float), encoding="utf-8")
    _write_md(qc, report)
    return report


def _write_md(qc: Path, r: Dict[str, object]) -> None:
    iso = r["country"]
    lines = [f"# Criteria and eligible domain: {iso} (Command 8, DRAFT)", "",
             "**DRAFT:** the parameters of `config/parameters.yaml` are OPEN (OQ-18); results use their provisional central values.", ""]
    lines += ["## Protected-area polygons by group", "", "`" + json.dumps(r["wdpa_polygons_by_group"]) + "`", ""]
    for t, x in r["techs"].items():
        lines += [f"## {t}", "",
                  f"- Domain after the explicit masks (D-08, D-20, D-25): {x['domain_after_explicit_masks_km2']:,.0f} km2.",
                  f"- Removed for no data (D-24): " + ", ".join(f"{k} {v:,.0f} km2 ({v / x['domain_after_explicit_masks_km2']:.3%})" for k, v in x["nodata_km2"].items()) + ".",
                  f"- Removed because f_avail < f_min: {x['lost_below_f_min_km2']:,.0f} km2.",
                  f"- Eligible domain: {x['eligible_km2']:,.0f} km2 ({x['eligible_share_of_domain']:.2%} of the domain); available area (sum of A x f_avail): {x['available_km2']:,.0f} km2.",
                  f"- Normalization limits (weighted P5, P95): {x.get('normalization_p5_p95')}.",
                  "- Remaining variance of the criteria that are also exclusions: " + "; ".join(
                      f"{k} {v['remaining_share']:.2f}" for k, v in x["remaining_variance"].items()) + ".", ""]
    for t, x in r.get("correlation", {}).items():
        lines.append(f"- Correlation sample {t}: {x.get('sample_size')} of {x.get('domain_pixels')} pixels; pairs with |rho| >= 0.6: "
                     + (", ".join(f"{p['a']}-{p['b']} {p['rho']:+.2f}" for p in x.get("pairs", [])) or "none"))
    lines.append(f"\nElapsed: {r.get('elapsed_s', 0):.0f} s.")
    (qc / f"criteria_{iso}.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    root = Path(__file__).resolve().parents[3]
    ap.add_argument("--config", default=str(root / "config" / "settings.yaml"))
    ap.add_argument("--parameters", default=str(root / "config" / "parameters.yaml"))
    ap.add_argument("--countries", default="")
    ap.add_argument("--force", action="store_true", help="recompute the cached interim rasters")
    ap.add_argument("--no-maps", action="store_true")
    a = ap.parse_args(argv)
    s = load_settings(Path(a.config))
    params, reqs = load_parameters(Path(a.parameters))
    assert_stage_ready("criteria", params, reqs, allow_open=True)  # draft mode: OPEN parameters allowed (OQ-18)
    open_names = [n for n in reqs["criteria"] if params[n].is_open]
    _say(f"DRAFT run: {len(open_names)} OPEN parameters in use (provisional central values)")
    rng = RunRng(s.rng.root_seed)
    isos = [x for x in a.countries.split(",") if x] or [c.iso3 for c in s.countries]
    pairs: List[dict] = []
    for iso in isos:
        r = run_country(s, params, iso, a.force, not a.no_maps, rng)
        for t, x in r["correlation"].items():
            pairs += x.get("pairs", [])
    qc = s.data_dir("outputs") / "qc"
    if pairs:
        pd.DataFrame(pairs).to_csv(qc / "criteria_correlation_pairs.csv", index=False)
    (qc / "criteria_rng_manifest.json").write_text(json.dumps(rng.manifest(), indent=1), encoding="utf-8")
    _say("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
