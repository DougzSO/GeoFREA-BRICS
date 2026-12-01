"""Commands 8 and 8c: criteria, exclusions, available area and correlation matrices.

``python -m gfb.criteria.run [--countries ZAF,BRA] [--force] [--no-maps] [--protected central|permissive|restrictive]
[--water-buffer low|central|high]``

Input: the harmonized rasters of Command 7 (``interim/<ISO>``). Output (data root): ``interim/<ISO>/`` fine-resolution
fractions, terrain, distances; ``interim/<ISO>/criteria[_<scenario>]/<tech>/`` the four criteria (resource, terrain,
grid, road), ``f_avail`` and the domain; ``outputs/qc/criteria_*`` reports and correlation matrices; ``figures/c8`` maps.

D-31..D-37: the exclusions (usable land cover, protected areas, water, slope) act through ``f_avail``; the TOPSIS keeps
four criteria; every pixel with ``f_avail > 0`` is in the domain and weighs ``A x f_avail``. Parameters come from
``config/parameters.yaml``; OPEN ones run in draft mode and every output is marked DRAFT. The raster passes use row strips.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.windows import Window

from gfb.core import restrictive as restrictive_skip
from gfb.core.config import assert_stage_ready, load_parameters, load_settings
from gfb.core.memgate import Gate
from gfb.core.rng import RunRng, write_rng_manifest
from gfb.core.schemas import Parameter, Settings
from gfb.criteria import core as C
from gfb.criteria import fine, proximity, vectors
from gfb.criteria import terrain as CT
from gfb.harmonize import grid as G
from gfb.harmonize import landcover as LC
from gfb.harmonize import masks as M
from gfb.harmonize import run as H
from gfb.io import layers, wdpa
from gfb.io import registry as R

TECHS = ("solar_pv", "wind_onshore")
GATE = 0.95                 # D-24
FINE_FACTOR = 10            # 0.001 degree for protected areas, lakes and setbacks (D-28)
DIST_CAP_KM = 100.0
SAMPLE_N = 200_000
CF_HIST_STEP = 0.01          # reporting grid of the available-area histogram by capacity factor (D-41 curve)
CF_HIST_BINS = 100
CORR_COLS = ["resource", "terrain", "grid", "road"]  # D-31..D-35: final TOPSIS criteria
PROTECTED_SCENARIOS = ("central", "permissive", "restrictive")
WATER_LEVELS = ("low", "central", "high")
MANDATORY = ("resource", "terrain", "fslope", "landcover")


class GateError(Exception):
    """A mandatory layer covers less than the D-24 gate of the domain: stop and report."""


def _say(msg: str) -> None:
    print(msg, flush=True)


def pv(params: dict[str, Parameter], name: str) -> float:
    return float(params[name].central)


def lc_usable(params: dict[str, Parameter], tech: str) -> dict[int, float]:
    """Usable fraction of each WorldCover class for ``tech`` (D-30, D-32), central values."""
    return {c: pv(params, f"landcover.usable.{tech}.c{c}") for c in LC.CLASS_CODES}


# ---------------------------------------------------------------------------------------------------------------
# Context
# ---------------------------------------------------------------------------------------------------------------


class Ctx:
    def __init__(self, settings: Settings, iso: str, protected: str = "central", water: str = "central", tag: str = ""):
        self.settings, self.iso = settings, iso
        self.protected, self.water = protected, water
        self.tag = f"_{tag}" if tag else ""      # a parameter set other than the active one (Command 8c diagnostic)
        self.scenario = ("" if (protected, water) == ("central", "central") else f"_{protected}_{water}") + self.tag
        self.dir = settings.data_dir("interim") / iso
        rep = json.loads((settings.data_dir("outputs") / "qc" / f"harmonization_{iso}.json").read_text(encoding="utf-8"))
        g = rep["grid"]
        self.grid = G.Grid(g["west"], g["north"], g["res"], g["height"], g["width"], g["lon_convention"])
        self.convention = g["lon_convention"]
        self.row_area = self.grid.row_area_km2().astype(np.float32)

    def path(self, name: str) -> Path:
        return self.dir / name

    @property
    def crit_dir(self) -> Path:
        return self.dir / f"criteria{self.scenario}"

    def read_window(self, name: str, r0: int, r1: int, band: int | None = None) -> np.ndarray:
        with rasterio.open(self.path(name)) as ds:
            win = Window(0, r0, ds.width, r1 - r0)
            return ds.read(band, window=win) if band else ds.read(window=win)


def _write_like(path: Path, grid: G.Grid, arr: np.ndarray, desc: list[str] | None = None, nodata=np.nan) -> None:
    G.write_raster(path, arr, grid, nodata=nodata, descriptions=desc)


# ---------------------------------------------------------------------------------------------------------------
# Stages that write rasters at 0.01 degree
# ---------------------------------------------------------------------------------------------------------------


def _limits(params) -> dict[str, float]:
    return {t: pv(params, f"terrain.slope_exclusion_limit_deg.{t}") for t in TECHS}


def stage_terrain(ctx: Ctx, params, force: bool) -> None:
    outs = {f"{k}_{t}": ctx.path(f"{k}_{t}{ctx.tag}.tif") for k in ("terrain", "fslope") for t in TECHS}
    if not force and all(p.is_file() for p in outs.values()):
        return
    s = ctx.settings
    _say(f"-- {ctx.iso} native terrain (D-35) from the Horn slope at the DEM resolution")
    pairs: list[tuple[Path, Path]] = [(R.registered_files(s, "dem_copernicus", ctx.iso, include_new=False)[0], ctx.path("_slope_from_dem.tif"))]
    if ctx.iso == "IND":
        tiles = R.registered_files(s, "dem_copernicus_glo30", ctx.iso)
        for gi, group in enumerate(H._tile_groups(tiles)):
            blk = ctx.path(f"_dem_block_group{gi}.tif")
            if not blk.is_file() or force:
                _write_block_dem(group, blk)
            pairs.append((blk, ctx.path(f"_slope_from_dem_group{gi}.tif")))
    native: dict[str, list[Path]] = {}
    for k, (_dem, slope) in enumerate(pairs):
        for name, pth in CT.native_products(slope, ctx.dir, f"p{k}", _limits(params), _say).items():
            native.setdefault(name, []).append(pth)
    for name, srcs in native.items():
        arr = G.read_to_grid(srcs, ctx.grid, "average")
        _write_like(outs[name], ctx.grid, arr)
    for srcs in native.values():
        for pth in srcs:
            pth.unlink(missing_ok=True)


def _write_block_dem(group: list[Path], out: Path, block: int = 18) -> None:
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


def _inputs_path(raster: Path) -> Path:
    return raster.with_suffix(".inputs.json")


def _built_from(raster: Path, record: dict) -> bool:
    """Whether ``raster`` exists and its record states these inputs. A raster without a record is stale."""
    saved = _inputs_path(raster)
    return raster.is_file() and saved.is_file() and json.loads(saved.read_text(encoding="utf-8")) == record


def _wdpa_records(ctx: Ctx, cfg: dict, source, variant: str, buf_km: float) -> tuple[dict, dict]:
    """The inputs record of ``wdpa_fractions.tif`` and of ``wdpa_buffer_<km>km.tif`` for the pinned source."""
    g = ctx.grid
    record = {"release": source.release, "zip_sha256": source.sha256, "variant": variant, "rules": cfg,
              "grid": {"west": g.west, "north": g.north, "res": g.res, "height": g.height, "width": g.width,
                       "lon_convention": g.lon_convention},
              "fine_factor": FINE_FACTOR, "groups": list(vectors.WDPA_GROUPS)}
    return record, {**record, "buffer_km": buf_km}


def require_wdpa_rasters(ctx: Ctx, params, buffer: bool) -> None:
    """Consumers of the protected-area rasters (potential tables, joint tables, competitiveness) call this before
    reading them: each raster needs an inputs record that equals the one of the pinned release, rules and grid, or the
    call raises (no silent fallback). ``buffer`` also checks the restrictive buffer raster. The base variant is the one
    of the base and central scenarios (S7)."""
    buf_km = float(params["protected.sensitivity_buffer_km"].high)
    cfg = wdpa.load_config()
    variant = vectors.scenario_rule(vectors.load_coverage_config(), "central")["reader_variant"]
    source = wdpa.release_source(cfg, ctx.settings.paths.data_root, ctx.iso)
    record, buf_record = _wdpa_records(ctx, cfg, source, variant, buf_km)
    checks = [(ctx.path("wdpa_fractions.tif"), record)]
    if buffer:
        checks.append((ctx.path(f"wdpa_buffer_{buf_km:g}km.tif"), buf_record))
    for raster, expected in checks:
        if not _built_from(raster, expected):
            raise wdpa.WdpaError(f"{ctx.iso}: {raster.name} has no inputs record or one that differs from release "
                                 f"{source.release}, its rules or the grid; rebuild it with gfb.criteria.run")


def stage_release_check(settings: Settings) -> list:
    """First pipeline stage that touches protected areas: one release for the five countries, every zip against its
    size and SHA-256 (D-63, D-66). Any difference raises; a download is never started here."""
    return wdpa.check_single_release(wdpa.load_config(), settings.paths.data_root)


def restrictive_buffer_needed(ctx, force: bool, buf: Path, buf_record: dict) -> bool:
    """The buffer raster is built for the restrictive scenario, except for a country the owner skipped (L-57)."""
    if ctx.protected != "restrictive" or restrictive_skip.is_skipped(ctx.iso):
        return False
    return force or not _built_from(buf, buf_record)


def stage_protected(ctx: Ctx, params, force: bool) -> dict[str, int]:
    """Group shares (central and permissive scenarios) and, for the restrictive scenario, the share within the
    buffer of any designated polygon (D-31).

    The source is the pinned zip of the release, checked on every call (D-66). Each raster records its inputs in
    ``<name>.inputs.json`` and is rebuilt when they differ; ``wdpa_read.json`` holds the counts by rule."""
    out = ctx.path("wdpa_fractions.tif")
    cnt_path = ctx.path("wdpa_counts.json")
    buf_km = float(params["protected.sensitivity_buffer_km"].high)
    buf = ctx.path(f"wdpa_buffer_{buf_km:g}km.tif")
    cfg = wdpa.load_config()
    variant = vectors.scenario_rule(vectors.load_coverage_config(), ctx.protected)["reader_variant"]   # S7: the base
    source = wdpa.release_source(cfg, ctx.settings.paths.data_root, ctx.iso)
    record, buf_record = _wdpa_records(ctx, cfg, source, variant, buf_km)
    need_groups = force or not (_built_from(out, record) and cnt_path.is_file())
    need_buf = restrictive_buffer_needed(ctx, force, buf, buf_record)
    if ctx.protected == "restrictive" and restrictive_skip.is_skipped(ctx.iso):
        _say(f"   {ctx.iso} restrictive scenario: {restrictive_skip.NOT_COMPUTED}")
    if not need_groups and not need_buf:
        return json.loads(cnt_path.read_text(encoding="utf-8"))
    _say(f"-- {ctx.iso} protected areas by IUCN group (release {source.release}, fine factor {FINE_FACTOR})")
    read: dict = {}
    items, counts = vectors.load_wdpa_items(ctx.settings, ctx.iso, ctx.convention, variant=variant, source=source,
                                            report=read)
    ctx.path("wdpa_read.json").write_text(json.dumps(read, indent=1), encoding="utf-8")
    _say(f"   {len(items)} polygons {counts}; {len(read['outside_boundary']['included_site_ids'])} sites included "
         "outside the boundary")
    if need_groups:
        _inputs_path(out).unlink(missing_ok=True)
        frac = fine.polygon_class_fractions(items, vectors.WDPA_CODES, ctx.grid, FINE_FACTOR, log=_say)
        _write_like(out, ctx.grid, frac, list(vectors.WDPA_GROUPS), nodata=None)
        cnt_path.write_text(json.dumps(counts), encoding="utf-8")
        _inputs_path(out).write_text(json.dumps(record, indent=1), encoding="utf-8")
    if need_buf:
        _say(f"   restrictive scenario: all polygons plus a {buf_km:g} km buffer")
        _inputs_path(buf).unlink(missing_ok=True)
        b = fine.buffered_fraction([([g for g, _ in items], False)], ctx.grid, buf_km, FINE_FACTOR, log=_say, label="protected buffer")
        _write_like(buf, ctx.grid, b, nodata=None)
        _inputs_path(buf).write_text(json.dumps(buf_record, indent=1), encoding="utf-8")
    return counts


def water_buffer_km(params, level: str) -> float:
    p = params["water.exclusion_buffer_km"]
    return float({"low": p.low, "central": p.central, "high": p.high}[level])


def stage_water(ctx: Ctx, params, force: bool) -> None:
    """Share of the cell within the exclusion buffer of water bodies (HydroLAKES only; D-33 as corrected in Command 8d).

    Rivers are not buffered: wide channels are already excluded by the WorldCover water class, and buffering every
    HydroRIVERS reach produced an artificial exclusion (ZAF solar 81% -> 48% with 1 km).
    """
    km = water_buffer_km(params, ctx.water)
    out = ctx.path(f"water_exclusion_lakes_{km:g}km.tif")
    if not force and out.is_file():
        return
    _say(f"-- {ctx.iso} water exclusion buffer {km:g} km (lakes only)")
    lakes = vectors.load_lakes(ctx.settings, ctx.iso, ctx.convention)
    _say(f"   {len(lakes)} lakes")
    f = fine.buffered_fraction([(lakes, False)], ctx.grid, km, FINE_FACTOR, log=_say, label="water buffer")
    _write_like(out, ctx.grid, f, nodata=None)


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

OUT_RAW = ("resource_raw", "terrain", "grid_raw", "road_raw", "f_avail")


def criteria_pass(ctx: Ctx, params, log=_say) -> dict[str, object]:
    grid = ctx.grid
    H_, W_ = grid.shape
    rows = max(32, int(3_000_000 / W_))
    gcodes = list(vectors.WDPA_GROUPS)
    permissive_groups = vectors.scenario_rule(vectors.load_coverage_config(), "permissive")["iucn_groups"]   # D-31, S7
    usable = {t: lc_usable(params, t) for t in TECHS}
    wkm = water_buffer_km(params, ctx.water)
    cf_min = {t: pv(params, f"resource.cf_min.{t}") for t in TECHS}      # D-41
    prot_file = ("wdpa_buffer_%gkm.tif" % float(params["protected.sensitivity_buffer_km"].high)) if ctx.protected == "restrictive" else "wdpa_fractions.tif"
    names = {"mask": "country_mask.tif", "flags": "scope_masks.tif", "pvout": "pvout_kwh_kwp_day.tif", "wspd": "wind_speed_100m.tif",
             "cf1": "wind_cf_iec1.tif", "cf2": "wind_cf_iec2.tif", "cf3": "wind_cf_iec3.tif",
             "terrain_solar_pv": f"terrain_solar_pv{ctx.tag}.tif", "terrain_wind_onshore": f"terrain_wind_onshore{ctx.tag}.tif",
             "fs_solar_pv": f"fslope_solar_pv{ctx.tag}.tif", "fs_wind_onshore": f"fslope_wind_onshore{ctx.tag}.tif", "lc": "land_cover_fractions.tif",
             "prot": prot_file, "water": f"water_exclusion_lakes_{wkm:g}km.tif", "droad": "dist_road_km.tif", "dgrid": "dist_grid_km.tif"}
    srcs = {n: rasterio.open(ctx.path(f)) for n, f in names.items()}
    outs: dict[tuple[str, str], rasterio.DatasetReader] = {}
    prof = dict(driver="GTiff", height=H_, width=W_, count=1, crs="EPSG:4326", transform=grid.transform, compress="deflate",
                tiled=True, blockxsize=256, blockysize=256, BIGTIFF="IF_SAFER")
    for t in TECHS:
        d = ctx.crit_dir / t
        d.mkdir(parents=True, exist_ok=True)
        for n in OUT_RAW:
            outs[(t, n)] = rasterio.open(d / f"{n}.tif", "w", dtype="float32", nodata=np.nan, predictor=3, **prof)
        outs[(t, "domain")] = rasterio.open(d / "domain.tif", "w", dtype="uint8", predictor=2, **prof)

    acc = {t: dict(country_km2=0.0, dom_km2=0.0, nodata={k: 0.0 for k in MANDATORY}, valid_km2=0.0, avail_km2=0.0, zero_km2=0.0,
                   vec={k: [] for k in CORR_COLS}, lat=[], area=[], removed_km2=0.0, avail_cf_km2=0.0,
                   cf_hist=np.zeros(CF_HIST_BINS + 1)) for t in TECHS}
    t0 = time.time()
    try:
        for r0 in range(0, H_, rows):
            r1 = min(H_, r0 + rows)
            win = Window(0, r0, W_, r1 - r0)
            def rd(n, b=None):
                return srcs[n].read(b, window=win) if b else srcs[n].read(window=win)
            inside = rd("mask", 1).astype(bool)
            flags = rd("flags", 1)
            area = np.broadcast_to(ctx.row_area[r0:r1, None], inside.shape)
            lat = np.broadcast_to((grid.north - (np.arange(r0, r1) + 0.5) * grid.res)[:, None], inside.shape)
            pvout, wspd = rd("pvout", 1), rd("wspd", 1)
            cfs = [rd("cf1", 1), rd("cf2", 1), rd("cf3", 1)]
            lcf = rd("lc")
            pr = rd("prot")
            f_prot = (pr[0] if pr.shape[0] == 1 else C.protected_share({g: pr[i] for i, g in enumerate(gcodes)}, "permissive" if ctx.protected == "permissive" else "central", permissive_groups))
            f_prot = np.nan_to_num(f_prot, nan=0.0)
            f_water = np.nan_to_num(rd("water", 1), nan=0.0)
            droad, dgrid = rd("droad", 1), rd("dgrid", 1)
            a_in = float(area[inside].sum(dtype=np.float64))
            for t in TECHS:
                a = acc[t]
                a["country_km2"] += a_in
                dom0 = inside & ((flags & M.TECH_BITS[t]) == 0)
                res = C.solar_cf(pvout) if t == "solar_pv" else C.wind_cf_by_class(wspd, *cfs)[0]
                terr, fs = rd(f"terrain_{t}", 1), rd(f"fs_{t}", 1)
                f_lc = C.usable_fraction(lcf, LC.CLASS_CODES, usable[t])
                f_pre = C.available_fraction(f_lc, f_prot, fs, f_water)
                f_res = C.resource_pass(res, cf_min[t])
                f_avail = C.available_fraction(f_lc, f_prot, fs, f_water, f_res)
                layers_ok = {"resource": np.isfinite(res), "terrain": np.isfinite(terr), "fslope": np.isfinite(fs), "landcover": np.isfinite(f_lc)}
                finite_all = np.ones_like(dom0)
                for k in MANDATORY:
                    finite_all &= layers_ok[k]
                    a["nodata"][k] += float(area[dom0 & ~layers_ok[k]].sum(dtype=np.float64))
                a["dom_km2"] += float(area[dom0].sum(dtype=np.float64))
                ok0 = dom0 & finite_all
                dom = ok0 & (f_avail > 0)                      # D-36: every pixel with f_avail > 0
                a["valid_km2"] += float(area[ok0].sum(dtype=np.float64))
                a["zero_km2"] += float(area[ok0 & ~dom].sum(dtype=np.float64))
                a["avail_km2"] += float((area * np.nan_to_num(f_avail, nan=0.0))[dom].sum(dtype=np.float64))
                # D-41: area removed by the minimum CF, energy basis and the histogram behind the potential x threshold curve
                pre = np.nan_to_num(f_pre, nan=0.0) * area
                okp = ok0 & (f_pre > 0)
                a["removed_km2"] += float(pre[okp & (f_res == 0)].sum(dtype=np.float64))
                a["avail_cf_km2"] += float((np.where(dom, area * np.nan_to_num(f_avail, nan=0.0) * np.nan_to_num(res, nan=0.0), 0.0)).sum(dtype=np.float64))
                b = np.clip((res[okp] / CF_HIST_STEP).astype(np.int64), 0, CF_HIST_BINS)
                a["cf_hist"] += np.bincount(b, weights=pre[okp], minlength=CF_HIST_BINS + 1)[:CF_HIST_BINS + 1]
                write = {"resource_raw": res, "terrain": terr, "grid_raw": dgrid, "road_raw": droad, "f_avail": f_avail}
                for n, arr in write.items():
                    outs[(t, n)].write(np.where(dom, arr, np.nan).astype(np.float32), 1, window=win)
                outs[(t, "domain")].write(dom.astype(np.uint8), 1, window=win)
                for k, arr in (("resource", res), ("terrain", terr), ("grid", dgrid), ("road", droad)):
                    a["vec"][k].append(arr[dom].astype(np.float32))
                a["lat"].append(lat[dom].astype(np.float32))
                a["area"].append((area * f_avail)[dom].astype(np.float32))   # weight = available area (D-36)
            if (r0 // rows) % 5 == 0:
                log(f"    criteria strip {r0 // rows + 1}/{(H_ + rows - 1) // rows} ({time.time() - t0:.0f}s)")
    finally:
        for d in list(srcs.values()) + list(outs.values()):
            d.close()
    for t in TECHS:
        acc[t]["vec"] = {c: np.concatenate(v) if v else np.zeros(0, np.float32) for c, v in acc[t]["vec"].items()}
        acc[t]["lat"] = np.concatenate(acc[t]["lat"]) if acc[t]["lat"] else np.zeros(0, np.float32)
        acc[t]["area"] = np.concatenate(acc[t]["area"]) if acc[t]["area"] else np.zeros(0, np.float32)
    return acc


def normalize_and_write(ctx: Ctx, acc, log=_say) -> dict[str, dict[str, tuple[float, float]]]:
    """P5-P95 rescale (D-15, D-16, D-34) of the resource and the two distance criteria, weighted by the available area
    (A x f_avail) inside the domain; writes the normalized rasters and returns the limits. The terrain criterion is already a score in [0, 1] (D-35)."""
    limits: dict[str, dict[str, tuple[float, float]]] = {}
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
            d = ctx.crit_dir / t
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


def correlation(ctx: Ctx, acc, qc_dir: Path, rng: RunRng) -> dict[str, object]:
    out: dict[str, object] = {}
    for t in TECHS:
        a = acc[t]
        n_dom = a["lat"].size
        if n_dom < 1000:
            out[t] = {"error": "too few pixels in the domain"}
            continue
        r = rng.stream(ctx.iso, t, "correlation")
        idx, wts = C.stratified_sample(a["lat"], a["area"], SAMPLE_N, r)
        data = np.column_stack([a["vec"][c][idx] for c in CORR_COLS]).astype(np.float64)
        rho = C.weighted_spearman(data, wts)
        df = pd.DataFrame(rho, index=CORR_COLS, columns=CORR_COLS)
        df.to_csv(qc_dir / f"criteria_correlation_{ctx.iso}_{t}{ctx.scenario}.csv", float_format="%.4f")
        _heatmap(df, qc_dir / f"criteria_correlation_{ctx.iso}_{t}{ctx.scenario}.png", f"{ctx.iso} {t} (DRAFT, n={idx.size:,} of {n_dom:,})")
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


MAPS = [("resource_norm", "resource"), ("terrain", "terrain score"), ("grid_norm", "grid distance (rescaled, cost)"),
        ("road_norm", "road distance (rescaled, cost)"), ("f_avail", "available fraction")]


def render_maps(ctx: Ctx, fig_dir: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig_dir.mkdir(parents=True, exist_ok=True)
    g = ctx.grid
    for t in TECHS:
        d = ctx.crit_dir / t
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
            fig.savefig(fig_dir / f"{ctx.iso}_{t}_{name}{ctx.scenario}.png")
            plt.close(fig)


# ---------------------------------------------------------------------------------------------------------------
# Country driver
# ---------------------------------------------------------------------------------------------------------------


def run_country(settings: Settings, params, iso: str, force: bool, maps: bool, rng: RunRng,
                protected: str = "central", water: str = "central", tag: str = "", gate: Gate | None = None) -> dict[str, object]:
    t0 = time.time()
    if protected == "restrictive" and restrictive_skip.is_skipped(iso):
        _say(f"== {iso}: criteria with protected restrictive: {restrictive_skip.NOT_COMPUTED}")
        return {"country": iso, "scenario": {"protected": protected}, "restrictive": restrictive_skip.NOT_COMPUTED,
                "correlation": {}}
    ctx = Ctx(settings, iso, protected, water, tag)
    qc = settings.data_dir("outputs") / "qc"
    qc.mkdir(parents=True, exist_ok=True)

    def stage(name: str):                       # the free-memory gate (G32-PREP); without a gate the stage runs as before
        return gate.stage(iso, name) if gate is not None else contextlib.nullcontext()

    _say(f"== {iso}: criteria (protected {protected}, water buffer {water})")
    with stage("terrain"):
        stage_terrain(ctx, params, force)
    with stage("protected"):
        counts = stage_protected(ctx, params, force)
    with stage("water"):
        stage_water(ctx, params, force)
    with stage("distances"):
        stage_distances(ctx, force)
    _say(f"-- {iso} criteria pass")
    with stage("criteria_pass"):
        acc = criteria_pass(ctx, params)
    report: dict[str, object] = {"country": iso, "draft": True, "scenario": {"protected": protected, "water_buffer": water,
                                 "water_buffer_km": water_buffer_km(params, water)}, "wdpa_polygons_by_group": counts, "techs": {}}
    gate_fail = []
    for t in TECHS:
        a = acc[t]
        cov = {k: (1.0 - a["nodata"][k] / a["dom_km2"]) if a["dom_km2"] else float("nan") for k in MANDATORY}
        for k, c in cov.items():
            if not c >= GATE:
                gate_fail.append((t, k, c))
        report["techs"][t] = {
            "country_km2": a["country_km2"], "domain_after_explicit_masks_km2": a["dom_km2"], "nodata_km2": a["nodata"], "coverage": cov,
            "valid_km2": a["valid_km2"], "zero_f_avail_km2": a["zero_km2"], "available_km2": a["avail_km2"],
            "cf_min": pv(params, f"resource.cf_min.{t}"), "removed_by_cf_min_km2": a["removed_km2"],
            "available_before_cf_min_km2": a["avail_km2"] + a["removed_km2"],
            "available_cf_weighted_km2": a["avail_cf_km2"], "cf_hist_available_km2": a["cf_hist"].tolist(), "cf_hist_step": CF_HIST_STEP,
            "available_share_of_country": a["avail_km2"] / a["country_km2"] if a["country_km2"] else float("nan"),
            "available_share_of_domain": a["avail_km2"] / a["dom_km2"] if a["dom_km2"] else float("nan"),
        }
        _say(f"   {t}: domain {a['dom_km2']:,.0f} km2, available {a['avail_km2']:,.0f} km2 "
             f"({report['techs'][t]['available_share_of_country']:.1%} of the country); coverage {cov}")
    if gate_fail:
        (qc / f"criteria_{iso}{ctx.scenario}.json").write_text(json.dumps(report, indent=1, default=float), encoding="utf-8")
        raise GateError(f"{iso}: mandatory layer below the {GATE:.0%} gate: {gate_fail}")
    limits = normalize_and_write(ctx, acc)
    for t in TECHS:
        report["techs"][t]["normalization_p5_p95"] = {k: list(v) for k, v in limits[t].items()}
    report["correlation"] = correlation(ctx, acc, qc, rng)
    del acc
    if maps:
        render_maps(ctx, settings.data_dir("figures") / "c8")
    report["elapsed_s"] = time.time() - t0
    (qc / f"criteria_{iso}{ctx.scenario}.json").write_text(json.dumps(report, indent=1, default=float), encoding="utf-8")
    _write_md(qc, report, ctx.scenario)
    return report


def _write_md(qc: Path, r: dict[str, object], scenario: str = "") -> None:
    iso = r["country"]
    sc = r["scenario"]
    lines = [f"# Criteria and available area: {iso} (Commands 8 and 8c, DRAFT)", "",
             "**DRAFT:** parameters with status OPEN or AUTHOR_ASSUMPTION in `config/parameters.yaml` use their provisional central values.", "",
             f"Scenario: protected areas **{sc['protected']}** (D-31), water buffer **{sc['water_buffer']}** = {sc['water_buffer_km']:g} km (D-33).", "",
             "## Protected-area polygons by group", "", "`" + json.dumps(r["wdpa_polygons_by_group"]) + "`", ""]
    for t, x in r["techs"].items():
        lines += [f"## {t}", "",
                  f"- Country area: {x['country_km2']:,.0f} km2; domain after the explicit masks (D-08, D-20, D-25): {x['domain_after_explicit_masks_km2']:,.0f} km2.",
                  "- Removed for no data (D-24): " + ", ".join(f"{k} {v:,.0f} km2 ({v / x['domain_after_explicit_masks_km2']:.3%})" for k, v in x["nodata_km2"].items()) + ".",
                  f"- Pixels with f_avail = 0 (excluded entirely): {x['zero_f_avail_km2']:,.0f} km2 (D-36).",
                  f"- **Available area (sum of A x f_avail): {x['available_km2']:,.0f} km2 = {x['available_share_of_country']:.2%} of the country, {x['available_share_of_domain']:.2%} of the domain.**",
                  f"- Normalization limits (area-weighted P5, P95; weights A x f_avail): {x.get('normalization_p5_p95')}.", ""]
    for t, x in r.get("correlation", {}).items():
        lines.append(f"- Correlation sample {t}: {x.get('sample_size')} of {x.get('domain_pixels')} pixels; pairs with |rho| >= 0.6: "
                     + (", ".join(f"{p['a']}-{p['b']} {p['rho']:+.2f}" for p in x.get("pairs", [])) or "none"))
    lines.append(f"\nElapsed: {r.get('elapsed_s', 0):.0f} s.")
    (qc / f"criteria_{iso}{scenario}.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def protected_coverage_report(settings: Settings, isos: list[str], log=_say, work_dir: Path | None = None,
                              after_country=None) -> dict[str, dict]:
    """Coverage of the base and of every D-66 (q) variant, with the indicative gate (D-66 (o)), from the pinned
    zips. Read only: nothing is written to the data root and no pipeline raster is built or checked."""
    cfg, cov = wdpa.load_config(), vectors.load_coverage_config()
    reports: dict[str, dict] = {}
    for iso in isos:
        source = wdpa.release_source(cfg, settings.paths.data_root, iso)
        boundary = layers.country_boundary(settings, iso).geometry
        reports[iso] = vectors.coverage_by_variant(iso, source, boundary, settings.country(iso).longitude_convention,
                                                   cov, wdpa_cfg=cfg, work_dir=work_dir, log=log)
        if after_country is not None:
            after_country(iso, reports[iso])
    return reports


def _fmt(value: float | None, digits: int = 2) -> str:
    return "-" if value is None else f"{value:.{digits}f}"


def coverage_markdown(reports: dict[str, dict]) -> str:
    cov = vectors.load_coverage_config()
    label = cov["official_coverage"]["label"]
    intro = (f"Indicative gate (D-66 (o)): the difference against the official land values read on "
             f"{cov['official_coverage']['read_on']} is labelled \"{label}\" and neither fails nor blocks. "
             "Variants of D-66 (q) are reported only and are never the base. Percent of the land area inside the "
             "national boundary; one boolean pass at the stated resolution, not the fine rasters of the pipeline.")
    gate_head = ("| Country | Release | Base % | Permissive % | Official land % (low / central / high) "
                 "| Diff central (pp) | With OECMs % | Official with OECMs % | State |")
    lines = ["# Protected-area coverage and variants (G15-S7)", "", intro, "", "## Gate (base: protected areas only)", "",
             gate_head, "|---|---|---|---|---|---|---|---|---|"]
    for iso, r in reports.items():
        g, lv = r["gate"], r["gate"]["levels"]
        official = " / ".join(f"blocked ({lv[k]['reason']})" if lv[k].get("state") == "blocked"
                              else _fmt(lv[k].get("official_pct")) for k in ("low", "central", "high"))
        oecm = r["variants"]["with_oecm"]["pct"]
        official_oecm = cov["official_coverage"]["land_pct_with_oecm"].get(iso)
        lines.append(f"| {iso} | {r['release']} | {_fmt(r['base']['pct'])} | {_fmt(r['permissive_pct'])} | {official} "
                     f"| {_fmt(lv['central'].get('diff_pp'))} | {_fmt(oecm)} | {_fmt(official_oecm)} | {g['state']} ({label}) |")
    lines += ["", "## Variants (reported only, never the base)", "",
              "| Country | Variant | Coverage % | Change vs base (pp) | Sites included |", "|---|---|---|---|---|"]
    for iso, r in reports.items():
        lines.append(f"| {iso} | base | {_fmt(r['base']['pct'])} | 0.00 | {r['base']['sites_included']} |")
        for name, v in r["variants"].items():
            lines.append(f"| {iso} | {name} | {_fmt(v['pct'])} | {v['delta_pp']:+.2f} | {v['sites_included']} |")
    blocked = ("China high level (official share of about 18%): blocked by OQ-42 (no verified source or definition). "
               "It is not run and cannot be enabled: `config/protected_coverage.yaml` rejects a value for it.")
    lines += ["", "## Blocked level", "", blocked, ""]
    return "\n".join(lines)


def write_coverage_report(reports: dict[str, dict], folder: Path) -> None:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "protected_coverage.json").write_text(json.dumps(reports, indent=1, default=float), encoding="utf-8")
    (folder / "protected_coverage.md").write_text(coverage_markdown(reports), encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    root = Path(__file__).resolve().parents[3]
    ap.add_argument("--config", default=str(root / "config" / "settings.yaml"))
    ap.add_argument("--parameters", default=str(root / "config" / "parameters.yaml"))
    ap.add_argument("--countries", default="")
    ap.add_argument("--force", action="store_true", help="recompute the cached interim rasters")
    ap.add_argument("--no-maps", action="store_true")
    ap.add_argument("--protected", choices=PROTECTED_SCENARIOS, default="central", help="D-31 sensitivity factor")
    ap.add_argument("--water-buffer", choices=WATER_LEVELS, default="central", help="D-33 range low/central/high")
    ap.add_argument("--tag", default="", help="suffix for the terrain rasters, criteria folder and reports when --parameters is not the active file")
    ap.add_argument("--protected-coverage", default="", metavar="OUT_DIR",
                    help="only write the coverage and variants report (G15-S7) to OUT_DIR, read only, no pipeline run")
    a = ap.parse_args(argv)
    s = load_settings(Path(a.config))
    stage_release_check(s)
    if a.protected_coverage:
        isos = [x for x in a.countries.split(",") if x] or [c.iso3 for c in s.countries]
        write_coverage_report(protected_coverage_report(s, isos), Path(a.protected_coverage))
        _say("DONE")
        return 0
    params, reqs = load_parameters(Path(a.parameters))
    assert_stage_ready("criteria", params, reqs, allow_open=True)  # draft mode: OPEN parameters allowed (OQ-18)
    open_names = [n for n in reqs["criteria"] if params[n].is_open]
    assum = [n for n in reqs["criteria"] if params[n].is_author_assumption]
    _say(f"DRAFT run: {len(open_names)} OPEN parameters in use (provisional central values); {len(assum)} AUTHOR_ASSUMPTION")
    rng = RunRng(s.rng.root_seed)
    gate = Gate.for_settings(s)
    isos = [x for x in a.countries.split(",") if x] or [c.iso3 for c in s.countries]
    pairs: list[dict] = []
    for iso in isos:
        r = run_country(s, params, iso, a.force, not a.no_maps, rng, a.protected, a.water_buffer, a.tag, gate)
        for _, x in r["correlation"].items():
            pairs += x.get("pairs", [])
    qc = s.data_dir("outputs") / "qc"
    tag = ("" if (a.protected, a.water_buffer) == ("central", "central") else f"_{a.protected}_{a.water_buffer}") + (f"_{a.tag}" if a.tag else "")
    if pairs:
        pd.DataFrame(pairs).to_csv(qc / f"criteria_correlation_pairs{tag}.csv", index=False)
    write_rng_manifest(qc / f"criteria_rng_manifest{tag}.json", rng.manifest())
    _say("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
