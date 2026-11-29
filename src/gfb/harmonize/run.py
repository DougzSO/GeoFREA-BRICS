"""Command 7: harmonize the raster layers of each country onto its 0.01 degree grid.

``python -m gfb.harmonize.run [--countries ZAF,BRA] [--skip-landcover]``

Outputs (data root): ``interim/<ISO>/*.tif`` and ``outputs/qc/harmonization_<ISO>.md`` (+ ``.json``),
and ``outputs/qc/harmonization_masks.csv``. Vector layers (WDPA, roads, grid, lakes, rivers) are
rasterized or turned into distances in Command 8, where the criteria are defined.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Callable, Dict, List

import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import from_origin
from shapely.ops import unary_union

from gfb.core import geodesy
from gfb.core.config import load_settings
from gfb.core.schemas import Settings
from gfb.harmonize import grid as G
from gfb.harmonize import landcover as LC
from gfb.harmonize import masks as M
from gfb.harmonize import terrain
from gfb.io import layers as L
from gfb.io import registry as R

COVERAGE_MIN = 0.95      # D-24 gate: coverage of every mandatory layer in the domain left after the explicit masks
AREA_DIFF_MAX = 0.01     # grid area versus polygon area
SEAM_LON = (179.0, 181.0)

SOLAR_BITS = M.TECH_BITS["solar_pv"]
WIND_BITS = M.TECH_BITS["wind_onshore"]
BOTH_BITS = SOLAR_BITS & WIND_BITS


def _say(msg: str) -> None:
    print(msg, flush=True)


def layer_specs(settings: Settings, iso: str) -> List[Dict[str, object]]:
    """Continuous layers of a country: name, registry layers, masks that apply, kind."""
    def reg(layer, country, only_tif=False, include_new=True):
        files = R.registered_files(settings, layer, country, include_new=include_new)
        return [f for f in files if f.suffix.lower() == ".tif"] if only_tif else files

    specs: List[Dict[str, object]] = [
        {"name": "pvout_kwh_kwp_day", "bits": SOLAR_BITS, "sources": reg("gsa_pvout", "GLOBAL", only_tif=True)},
        {"name": "wind_speed_100m", "bits": WIND_BITS, "sources": reg("gwa_wind_speed_100m", iso)},
    ]
    for n in (1, 2, 3):
        specs.append({"name": f"wind_cf_iec{n}", "bits": WIND_BITS, "sources": reg(f"gwa_capacity_factor_IEC{n}", iso)})
    dem = reg("dem_copernicus", iso, include_new=False)
    try:
        dem += R.registered_files(settings, "dem_copernicus_glo30", iso)
    except R.RegistryError:
        pass
    specs.append({"name": "elevation_m", "bits": BOTH_BITS, "sources": dem})
    specs.append({"name": "slope_deg", "bits": BOTH_BITS, "sources": reg("slope", iso, include_new=False)})
    return specs


def _tile_groups(tiles: List[Path]) -> List[List[Path]]:
    """Connected groups of 1x1 degree DEM tiles (8-neighborhood)."""
    import re

    pos = {}
    for t in tiles:
        m = re.search(r"_([NS])(\d+)_00_([EW])(\d+)_00_DEM", t.name)
        lat = int(m.group(2)) * (1 if m.group(1) == "N" else -1)
        lon = int(m.group(4)) * (1 if m.group(3) == "E" else -1)
        pos[(lat, lon)] = t
    seen, groups = set(), []
    for k in pos:
        if k in seen:
            continue
        stack, comp = [k], []
        seen.add(k)
        while stack:
            a = stack.pop()
            comp.append(a)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    b = (a[0] + dy, a[1] + dx)
                    if b in pos and b not in seen:
                        seen.add(b)
                        stack.append(b)
        groups.append([pos[c] for c in comp])
    return groups


def _block_mean(a: np.ndarray, k: int) -> np.ndarray:
    """Mean of the valid pixels of each k x k block (NaN if none); the array is cropped to a multiple of k."""
    h, w = (a.shape[0] // k) * k, (a.shape[1] // k) * k
    b = a[:h, :w].reshape(h // k, k, w // k, k)
    ok = np.isfinite(b)
    n = ok.sum(axis=(1, 3))
    tot = np.where(ok, b, 0.0).sum(axis=(1, 3), dtype=np.float64)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(n > 0, tot / n, np.nan).astype(np.float32)


def slope_from_dem_file(src: Path, out: Path, log: Callable[[str], None], step: int = 600) -> Path:
    """Horn slope of a DEM file at its own resolution (one-pixel NaN gaps of the DEM closed first), written next to the harmonized layers. It is the
    fallback source of ``slope_deg`` where the local slope raster has gaps (tile seams) and has the
    resolution of the local DEM (0.005 degree), the one of the slope raster."""
    out.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(src) as ds:
        h, w, tf, nd = ds.height, ds.width, ds.transform, ds.nodata
        with rasterio.open(out, "w", driver="GTiff", height=h, width=w, count=1, dtype="float32", crs="EPSG:4326",
                           transform=tf, nodata=np.nan, compress="deflate", predictor=3, tiled=True) as dst:
            for r in range(0, h, step):
                a, b = max(0, r - 2), min(h, r + step + 2)
                dem = ds.read(1, window=((a, b), (0, w))).astype(np.float32)
                if nd is not None and np.isfinite(nd):
                    dem[dem == np.float32(nd)] = np.nan
                dem = terrain.fill_one_pixel_gaps(dem)
                sl = terrain.slope_degrees(dem, tf @ rasterio.Affine.translation(0, a))
                n = min(step, h - r)
                dst.write(sl[r - a : r - a + n], 1, window=((r, r + n), (0, w)))
    log(f"    slope from {src.name} -> {out.name}")
    return out


def slope_from_dem_tiles(tiles: List[Path], out_dir: Path, log: Callable[[str], None], block: int = 18) -> List[Path]:
    """Horn slope of each connected group of DEM tiles (1 arc second), written as GeoTIFFs. Used for the Indian
    north edge where the local DEM and slope stop (DL-04 tiles). The tiles are first averaged in ``block`` x
    ``block`` pixels (18 gives 0.005 degree) so the slope has the scale of the local slope raster; slope depends
    on the DEM resolution."""
    outs = []
    for gi, group in enumerate(_tile_groups(tiles)):
        bounds = []
        for t in group:
            with rasterio.open(t) as ds:
                bounds.append(ds.bounds)
                px = abs(ds.transform.a)
        west = min(b.left for b in bounds)
        east = max(b.right for b in bounds)
        south = min(b.bottom for b in bounds)
        north = max(b.top for b in bounds)
        w = int(round((east - west) / px))
        h = int(round((north - south) / px))
        dem = np.full((h, w), np.nan, dtype=np.float32)
        for t in group:
            with rasterio.open(t) as ds:
                r0 = int(round((north - ds.bounds.top) / px))
                c0 = int(round((ds.bounds.left - west) / px))
                dem[r0 : r0 + ds.height, c0 : c0 + ds.width] = ds.read(1)
        dem = _block_mean(dem, block)
        px = px * block
        h, w = dem.shape
        tf = from_origin(west, north, px, px)
        slope = terrain.slope_degrees(dem, tf)
        out = out_dir / f"_slope_from_dem_group{gi}.tif"
        out_dir.mkdir(parents=True, exist_ok=True)
        with rasterio.open(out, "w", driver="GTiff", height=h, width=w, count=1, dtype="float32", crs="EPSG:4326",
                           transform=tf, nodata=np.nan, compress="deflate", predictor=3, tiled=True) as dst:
            dst.write(slope, 1)
        log(f"    slope from {len(group)} DEM tiles (block {block}) -> {out.name}")
        outs.append(out)
        del dem, slope
    return outs


def _coverage(valid: np.ndarray, inside: np.ndarray, area: np.ndarray, flags: np.ndarray, bits: int) -> Dict[str, float]:
    tot = float(area[inside].sum(dtype=np.float64))
    has = float(area[inside & valid].sum(dtype=np.float64))
    dom = inside & ((flags & bits) == 0)
    dom_tot = float(area[dom].sum(dtype=np.float64))
    dom_has = float(area[dom & valid].sum(dtype=np.float64))
    return {"coverage_total": has / tot, "coverage_excluding_masks": dom_has / dom_tot,
            "missing_km2_in_domain": dom_tot - dom_has, "domain_km2": dom_tot}


def _seam_empty_columns(valid: np.ndarray, inside: np.ndarray, grid: G.Grid, flags: np.ndarray, bits: int) -> Dict[str, int]:
    """Columns between 179 and 181 degrees with national cells but no data: ``all`` counts every national
    cell, ``domain`` only cells not removed by the scope masks that apply to the layer (a column that holds
    only D-20 or D-08 masked cells is empty by decision, not by a seam)."""
    lon = grid.lon_centers()
    cols = np.where((lon >= SEAM_LON[0]) & (lon <= SEAM_LON[1]))[0]
    dom = inside & ((flags & bits) == 0)
    e_all = e_dom = 0
    for c in cols:
        if inside[:, c].any() and not (valid[:, c] & inside[:, c]).any():
            e_all += 1
        if dom[:, c].any() and not (valid[:, c] & dom[:, c]).any():
            e_dom += 1
    return {"all": e_all, "domain": e_dom}


def _seam_from_disk(d: Path, grid: G.Grid, inside: np.ndarray, flags: np.ndarray) -> Dict[str, Dict[str, int]]:
    out: Dict[str, Dict[str, int]] = {}
    for name, bits in (("pvout_kwh_kwp_day", SOLAR_BITS), ("wind_speed_100m", WIND_BITS), ("wind_cf_iec1", WIND_BITS),
                       ("wind_cf_iec2", WIND_BITS), ("wind_cf_iec3", WIND_BITS), ("elevation_m", BOTH_BITS),
                       ("slope_deg", BOTH_BITS)):
        with rasterio.open(d / f"{name}.tif") as ds:
            out[name] = _seam_empty_columns(np.isfinite(ds.read(1)), inside, grid, flags, bits)
    with rasterio.open(d / "land_cover_valid_share.tif") as ds:
        out["land_cover_fractions"] = _seam_empty_columns(ds.read(1) > 0.5, inside, grid, flags, BOTH_BITS)
    return out


def harmonize_country(
    settings: Settings, iso: str, out_dir: Path, qc_dir: Path, skip_landcover: bool, verify_hash: bool,
    only: set | None = None,
) -> Dict[str, object]:
    t0 = time.time()
    c = settings.country(iso)
    res = settings.grid.resolution_deg
    _say(f"== {iso}: grid and masks")
    boundary = unary_union(list(L.country_boundary(settings, iso).geometry))
    grid, geom = G.build_grid(boundary, res, c.longitude_convention)
    inside = G.country_mask(grid, geom, settings.harmonize.strip_rows)
    area = G.area_raster_km2(grid)
    flags = M.build_mask_flags(settings, iso, grid)
    grid_area = float(area[inside].sum(dtype=np.float64))
    poly_area = geodesy.equal_area_polygon_km2(geom)
    area_diff = grid_area / poly_area - 1.0
    d = out_dir / iso
    G.write_raster(d / "area_km2.tif", area, grid)
    G.write_raster(d / "country_mask.tif", inside.astype(np.uint8), grid, nodata=None)
    G.write_raster(d / "scope_masks.tif", flags, grid, nodata=None)
    _say(f"   {grid.height} x {grid.width} cells, {int(inside.sum())} in the country, grid area vs polygon {area_diff:+.4%}")

    report: Dict[str, object] = {
        "country": iso, "grid": {"west": grid.west, "north": grid.north, "res": grid.res, "height": grid.height,
                                 "width": grid.width, "lon_convention": grid.lon_convention},
        "cells_in_country": int(inside.sum()), "grid_area_km2": grid_area, "polygon_area_km2": poly_area,
        "area_diff": area_diff, "layers": [], "masks": M.mask_report(iso, flags, inside, area),
    }

    prior_path = qc_dir / f"harmonization_{iso}.json"
    if only and prior_path.is_file():  # partial rerun: keep the rows of the layers not rerun
        prior = json.loads(prior_path.read_text(encoding="utf-8"))
        report["layers"] = [x for x in prior["layers"] if x["layer"] not in only]
        for k in ("seam_empty_columns_179_181", "slope_validation"):
            if k in prior:
                report[k] = prior[k]

    method = settings.harmonize.continuous_resampling
    specs = [sp for sp in layer_specs(settings, iso) if not only or sp["name"] in only]
    for sp in specs:
        if sp["name"] == "slope_deg":
            # The local slope raster has NaN rows at tile seams: the Horn slope of the local DEM (same
            # resolution) fills them. India north of the local DEM comes from the DL-04 tiles, averaged to
            # the same resolution.
            dem_main = R.registered_files(settings, "dem_copernicus", iso, include_new=False)[0]
            extra = [slope_from_dem_file(dem_main, d / "_slope_from_dem.tif", _say)]
            if iso == "IND":
                tiles = R.registered_files(settings, "dem_copernicus_glo30", iso)
                extra += slope_from_dem_tiles(tiles, d, _say)
            sp["sources"] = list(extra)   # D-27: the local slope raster is discarded
            sp["note"] = "Horn slope of the local DEM at native resolution (D-27)" + (
                " and of the DL-04 tiles (north edge)" if iso == "IND" else "")

    for s in specs:
        name = s["name"]
        _say(f"-- {iso} {name} ({len(s['sources'])} source file(s), {method})")
        t1 = time.time()
        arr = G.read_to_grid(s["sources"], grid, method, log=_say)
        G.write_raster(d / f"{name}.tif", arr, grid)
        valid = np.isfinite(arr)
        cov = _coverage(valid, inside, area, flags, s["bits"])
        row = {"layer": name, "sources": len(s["sources"]), "resampling": method, **cov,
               "min": float(np.nanmin(arr[inside & valid])) if (inside & valid).any() else None,
               "max": float(np.nanmax(arr[inside & valid])) if (inside & valid).any() else None,
               "status": "PASS" if cov["coverage_excluding_masks"] >= COVERAGE_MIN else "BELOW GATE",
               "note": s.get("note", "")}
        if name == "slope_deg":
            report["slope_validation"] = _validate_slope(
                [r for r in R.registered_files(settings, "slope", iso, include_new=False)] + list(s["sources"]), grid, inside, flags)
        report["layers"].append(row)
        _say(f"   coverage {cov['coverage_total']:.5f}, excluding masks {cov['coverage_excluding_masks']:.5f} ({row['status']}) {time.time() - t1:.0f}s")
        del arr, valid

    if not skip_landcover and (not only or "land_cover_fractions" in only):
        _say(f"-- {iso} land cover class fractions")
        t1 = time.time()
        wc = R.registered_files(settings, "esa_worldcover_2020_v100", iso, verify_hash=verify_hash)
        wc = [p for p in wc if p.suffix.lower() == ".tif"]
        tiles = []
        for p in wc:
            with rasterio.open(p) as ds:
                shift = 360.0 if (grid.lon_convention == "0..360" and ds.bounds.left < 0) else 0.0
            tiles.append((p, shift))
        frac, vshare = LC.class_fractions(tiles, grid, _say)
        names = [LC.CLASS_NAMES[k] for k in LC.CLASS_CODES]
        G.write_raster(d / "land_cover_fractions.tif", frac, grid, descriptions=names)
        G.write_raster(d / "land_cover_valid_share.tif", vshare, grid)
        valid = vshare > 0.5
        cov = _coverage(valid, inside, area, flags, BOTH_BITS)
        sums = np.nansum(frac[:, inside & valid], axis=0)
        row = {"layer": "land_cover_fractions", "sources": len(tiles), "resampling": "class share per cell", **cov,
               "min": float(np.nanmin(frac)), "max": float(np.nanmax(frac)),
               "status": "PASS" if cov["coverage_excluding_masks"] >= COVERAGE_MIN else "BELOW GATE",
               "note": f"valid share >= 0.5; shares sum to 1 (max deviation {float(np.abs(sums - 1).max()):.2e})"}
        report["layers"].append(row)
        _say(f"   coverage {cov['coverage_total']:.5f}, excluding masks {cov['coverage_excluding_masks']:.5f} ({row['status']}) {time.time() - t1:.0f}s")
        del frac, vshare

    if iso == "RUS":
        report["seam_empty_columns_179_181"] = _seam_from_disk(d, grid, inside, flags)
    _add_land_coverage(d, report, inside, area, flags)
    report["elapsed_s"] = time.time() - t0
    _write_report(qc_dir, report)
    return report


def _validate_slope(sources: List[Path], grid: G.Grid, inside: np.ndarray, flags: np.ndarray) -> Dict[str, float]:
    """Compare the slope derived from the DEM (sources after the first) with the local slope raster where both
    have data: same-resolution Horn slope should agree closely."""
    raw = G.read_to_grid(sources[:1], grid, "average")
    der = G.read_to_grid(sources[1:], grid, "average")
    both = np.isfinite(raw) & np.isfinite(der) & inside
    if not both.any():
        return {"cells": 0}
    diff = der[both] - raw[both]
    return {"cells": int(both.sum()), "mean_diff_deg": float(diff.mean()), "mean_abs_diff_deg": float(np.abs(diff).mean()),
            "p95_abs_diff_deg": float(np.percentile(np.abs(diff), 95)), "mean_slope_raw_deg": float(raw[both].mean())}


def _add_land_coverage(d: Path, report: Dict[str, object], inside: np.ndarray, area: np.ndarray, flags: np.ndarray) -> None:
    """Add the coverage over land (cells whose permanent-water share is below 0.5 and outside the scope masks).
    Water is excluded from every eligible domain (hard exclusion, Command 8), so a terrain gap on water, such as
    the DEM over river deltas and coastal waters inside a GADM polygon, does not remove eligible area."""
    lc = d / "land_cover_fractions.tif"
    if not lc.is_file():
        return
    wi = LC.CLASS_CODES.index(80) + 1
    with rasterio.open(lc) as ds:
        water = ds.read(wi)
    land = inside & ~(np.nan_to_num(water, nan=0.0) >= 0.5)
    for x in report["layers"]:
        f = d / f"{x['layer']}.tif"
        if x["layer"] == "land_cover_fractions" or not f.is_file():
            continue
        bits = SOLAR_BITS if x["layer"].startswith("pvout") else WIND_BITS if x["layer"].startswith("wind") else BOTH_BITS
        with rasterio.open(f) as ds:
            v = np.isfinite(ds.read(1))
        dom = land & ((flags & bits) == 0)
        tot = float(area[dom].sum(dtype=np.float64))
        x["coverage_land_excluding_masks"] = float(area[dom & v].sum(dtype=np.float64)) / tot
        x["missing_land_km2"] = tot - float(area[dom & v].sum(dtype=np.float64))
    del water


def _write_report(qc_dir: Path, r: Dict[str, object]) -> None:
    qc_dir.mkdir(parents=True, exist_ok=True)
    iso = r["country"]
    (qc_dir / f"harmonization_{iso}.json").write_text(json.dumps(r, indent=1, default=float), encoding="utf-8")
    g = r["grid"]
    lines = [
        f"# Harmonization report: {iso} (Command 7)", "",
        f"- Grid: {g['height']} x {g['width']} cells of {g['res']} deg, west {g['west']}, north {g['north']}, longitudes {g['lon_convention']}.",
        f"- Cells in the country: {r['cells_in_country']:,}.",
        f"- Grid area {r['grid_area_km2']:,.1f} km2 vs polygon area {r['polygon_area_km2']:,.1f} km2: difference {r['area_diff']:+.4%} (limit {AREA_DIFF_MAX:.0%}): "
        f"{'PASS' if abs(r['area_diff']) <= AREA_DIFF_MAX else 'FAIL'}.",
        "", "## Layers", "",
        "| Layer | Files | Method | Coverage (all) | Coverage (excl. masks) | Missing in domain (km2) | Coverage on land (excl. masks) | Min | Max | Status | Note |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for x in r["layers"]:
        mn = "" if x["min"] is None else f"{x['min']:.4g}"
        mx = "" if x["max"] is None else f"{x['max']:.4g}"
        lines.append(f"| {x['layer']} | {x['sources']} | {x['resampling']} | {x['coverage_total']:.5f} | {x['coverage_excluding_masks']:.5f} | "
                     f"{x['missing_km2_in_domain']:,.1f} | {x['coverage_land_excluding_masks']:.5f} | {mn} | {mx} | {x['status']} | {x['note']} |"
                     if "coverage_land_excluding_masks" in x else
                     f"| {x['layer']} | {x['sources']} | {x['resampling']} | {x['coverage_total']:.5f} | {x['coverage_excluding_masks']:.5f} | "
                     f"{x['missing_km2_in_domain']:,.1f} | n/a | {mn} | {mx} | {x['status']} | {x['note']} |")
    lines += ["", "Coverage is the share of the national area (exact pixel areas, km2) where the layer has data. "
              "The D-24 gate is at least 95% of the area in the domain left after the explicit masks; cells without data leave the domain.", ""]
    if r["masks"]:
        lines += ["## Scope masks (D-08, D-20)", "", "| Decision | Technology | Mask | Cells | Area (km2) | Share of national area |", "|---|---|---|---|---|---|"]
        for m in r["masks"]:
            lines.append(f"| {m['decision']} | {m['technology']} | {m['mask']} | {m['cells']:,} | {m['area_km2']:,.1f} | {m['share_of_national_area']:.4%} |")
        lines.append("")
    if "seam_empty_columns_179_181" in r:
        lines += ["## Seam test (Russia, longitudes 0-360)", "",
                  "Columns between 179 and 181 degrees with national cells but no data, per layer, as `all cells / cells not removed by the "
                  "scope masks of the layer`: " + ", ".join(f"{k}: {v['all']}/{v['domain']}" for k, v in r["seam_empty_columns_179_181"].items()) + ". "
                  "The sources of PVOUT, DEM and land cover have no data east of 180E (D-20 masks that area) and PVOUT none north of about 60N, "
                  "so their `all` count is not a seam; the wind rasters span the antimeridian and show none.", ""]
    if "slope_validation" in r:
        lines += ["## Slope derived from the DEM versus the local slope raster", "",
                  "Where both exist (0.01 degree cells, degrees): `" + json.dumps(r["slope_validation"]) + "`", ""]
    lines.append(f"Elapsed: {r['elapsed_s']:.0f} s.")
    (qc_dir / f"harmonization_{iso}.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(Path(__file__).resolve().parents[3] / "config" / "settings.yaml"))
    ap.add_argument("--countries", default="")
    ap.add_argument("--skip-landcover", action="store_true")
    ap.add_argument("--verify-hash", action="store_true", help="re-hash the land-cover tiles before use")
    ap.add_argument("--layers", default="", help="rerun only these layers (e.g. slope_deg); the report keeps the others")
    a = ap.parse_args(argv)
    s = load_settings(Path(a.config))
    isos = [x for x in a.countries.split(",") if x] or [c.iso3 for c in s.countries]
    out_dir = s.data_dir("interim")
    qc_dir = s.data_dir("outputs") / "qc"
    for iso in isos:
        harmonize_country(s, iso, out_dir, qc_dir, a.skip_landcover, a.verify_hash, only={x for x in a.layers.split(",") if x} or None)
    allm = []
    for f in sorted(qc_dir.glob("harmonization_??*.json")):
        allm += json.loads(f.read_text(encoding="utf-8")).get("masks", [])
    if allm:
        pd.DataFrame(allm).to_csv(qc_dir / "harmonization_masks.csv", index=False)
    _say("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
