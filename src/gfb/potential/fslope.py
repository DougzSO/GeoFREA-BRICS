"""Command 11: ``f_slope<=limit`` for a grid of slope limits, so that the Monte Carlo interpolates without reprocessing the DEM.

``python -m gfb.potential.fslope [--countries ZAF,BRA] [--technologies solar_pv,wind_onshore]``

For each technology the limits go from the low to the high of ``terrain.slope_exclusion_limit_deg`` in steps of
``potential.slope_grid_step_deg`` (the high is always included). One multi-band raster per country and technology,
``interim/<ISO>/fslope_grid_<tech>.tif`` (uint8: round(254 f), 255 = no data; band descriptions are the limits in degrees), holds the share of
each 0.01 degree cell whose native slope is at or below the limit. Same reduction as the terrain stage of Command 8 (D-26: area-weighted
mean of the native indicator ignoring cells without DEM, here through the ratio of the averaged indicator to the averaged validity).
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import List

import numpy as np
import rasterio
from rasterio.transform import from_origin
from rasterio.warp import reproject
from rasterio.windows import Window

from gfb.core.config import load_parameters, load_settings
from gfb.criteria.run import TECHS, Ctx
from gfb.harmonize import grid as G

SCALE = 254.0
NODATA = 255


def limits_grid(low: float, high: float, step: float) -> np.ndarray:
    """Limits from ``low`` to ``high`` every ``step`` degrees; ``high`` is always the last one."""
    pts = list(np.arange(low, high - 1e-9, step))
    if abs(pts[-1] - high) > 1e-9:
        pts.append(high)
    return np.array(pts, dtype=np.float64)


def native_slope_files(ctx: Ctx) -> List[Path]:
    """Slope rasters in the order of Command 8 (the first source wins in overlaps)."""
    files = [ctx.path("_slope_from_dem.tif")]
    k = 0
    while ctx.path(f"_slope_from_dem_group{k}.tif").is_file():
        files.append(ctx.path(f"_slope_from_dem_group{k}.tif"))
        k += 1
    missing = [f for f in files if not f.is_file()]
    if missing:
        raise FileNotFoundError(f"native slope raster missing: {missing}")
    return files


def build(ctx: Ctx, tech: str, limits: np.ndarray, log) -> Path:
    grid = ctx.grid
    out = ctx.path(f"fslope_grid_{tech}.tif")
    K = len(limits)
    prof = dict(driver="GTiff", height=grid.height, width=grid.width, count=K, dtype="uint8", crs="EPSG:4326", transform=grid.transform,
                nodata=NODATA, compress="deflate", predictor=2, tiled=True, blockxsize=256, blockysize=256, BIGTIFF="IF_SAFER")
    with rasterio.open(out, "w", **prof) as dst:
        for b, lim in enumerate(limits, start=1):
            dst.set_band_description(b, f"{lim:.4f}")
    t0 = time.time()
    with rasterio.open(out, "r+") as dst:
        # initialize every band with no data (strip by strip, memory bound)
        for r0 in range(0, grid.height, 512):
            r1 = min(grid.height, r0 + 512)
            dst.write(np.full((K, r1 - r0, grid.width), NODATA, dtype=np.uint8), window=Window(0, r0, grid.width, r1 - r0))
        for src_path in native_slope_files(ctx):
            with rasterio.open(src_path) as ds:
                ratio = max(1.0, grid.res / abs(ds.transform.a)) * max(1.0, grid.res / abs(ds.transform.e))
                for c0, c1, shift in G.segments(grid):
                    seg_w = c1 - c0
                    west = grid.west + c0 * grid.res + shift
                    east = grid.west + c1 * grid.res + shift
                    src_cols = max(1.0, (east - west) / abs(ds.transform.a))
                    rows = int(max(10, min(grid.height, G.MAX_SRC_PIXELS / (src_cols * ratio / max(1.0, grid.res / abs(ds.transform.a))))))
                    rows = int(max(10, min(rows, 4000)))
                    for r0 in range(0, grid.height, rows):
                        r1 = min(grid.height, r0 + rows)
                        top = grid.north - r0 * grid.res
                        bottom = grid.north - r1 * grid.res
                        win = G._src_window(ds, west, bottom, east, top)
                        if win is None or win.width <= 0 or win.height <= 0:
                            continue
                        s = ds.read(1, window=win, out_dtype="float32")
                        ok = np.isfinite(s)
                        w1 = ok.astype(np.float32)
                        stf = ds.window_transform(win)
                        dtf = from_origin(west, top, grid.res, grid.res)
                        den = np.zeros((r1 - r0, seg_w), dtype=np.float32)
                        reproject(source=w1, destination=den, src_transform=stf, src_crs="EPSG:4326", dst_transform=dtf, dst_crs="EPSG:4326",
                                  resampling=G.RESAMPLING["average"], init_dest_nodata=False, num_threads=4)
                        valid = den > 1e-6
                        s0 = np.where(ok, s, np.inf)
                        window = Window(c0, r0, seg_w, r1 - r0)
                        cur = dst.read(window=window)
                        for b, lim in enumerate(limits):
                            num = np.zeros((r1 - r0, seg_w), dtype=np.float32)
                            reproject(source=(s0 <= lim).astype(np.float32), destination=num, src_transform=stf, src_crs="EPSG:4326",
                                      dst_transform=dtf, dst_crs="EPSG:4326", resampling=G.RESAMPLING["average"], init_dest_nodata=False, num_threads=4)
                            with np.errstate(invalid="ignore", divide="ignore"):
                                f = np.where(valid, num / np.where(valid, den, 1.0), np.nan)
                            q = np.where(np.isfinite(f), np.round(np.clip(f, 0, 1) * SCALE), NODATA).astype(np.uint8)
                            fill = (cur[b] == NODATA) & (q != NODATA)
                            cur[b][fill] = q[fill]
                        dst.write(cur, window=window)
                        del s, s0, ok, w1, den
            log(f"    {ctx.iso} {tech}: {src_path.name} done ({time.time() - t0:.0f}s)")
    return out


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(root / "config" / "settings.yaml"))
    ap.add_argument("--parameters", default=str(root / "config" / "parameters.yaml"))
    ap.add_argument("--countries", default="")
    ap.add_argument("--technologies", default="")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    s = load_settings(Path(a.config))
    params, _ = load_parameters(Path(a.parameters))
    step = s.potential.slope_grid_step_deg
    techs = [x for x in a.technologies.split(",") if x] or list(TECHS)
    for iso in [x for x in a.countries.split(",") if x] or [c.iso3 for c in s.countries]:
        ctx = Ctx(s, iso)
        for t in techs:
            p = params[f"terrain.slope_exclusion_limit_deg.{t}"]
            lim = limits_grid(p.low, p.high, step)
            if ctx.path(f"fslope_grid_{t}.tif").is_file() and not a.force:
                print(f"{iso} {t}: exists", flush=True)
                continue
            print(f"== {iso} {t}: {len(lim)} limits {lim[0]:.2f}..{lim[-1]:.2f}", flush=True)
            build(ctx, t, lim, lambda m: print(m, flush=True))
    print("DONE", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
