"""Terrain criterion at the native DEM resolution (D-27, D-28).

From a DEM and its Horn slope (both on the same native grid) this writes three native rasters, then reduces
them to the national grid with the area-weighted mean ignoring NaN (D-26):

* ``terrain_score``: 0.6 x slope score + 0.4 x TRI score, each ``clip(1 - x / limit, 0, 1)`` (source A);
* ``fslope_<tech>``: 1 where the slope is at or below the technology limit, else 0, so that its mean over a
  coarse cell is the share of the cell under the limit (``f_slope<=limit`` of D-28).

TRI is the Riley index, ``sqrt(sum over the 8 neighbors of (z_i - z_c)^2)``, computed over the valid neighbors
and rescaled to 8 neighbors so that coastal cells are not lost.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict, List, Sequence, Tuple

import numpy as np
import rasterio

from gfb.harmonize import terrain as T


def tri_riley(dem: np.ndarray) -> np.ndarray:
    """TRI with the valid neighbors only, scaled to 8 neighbors; NaN on the array border and where the cell or
    all its neighbors are NaN."""
    z = dem.astype(np.float32)
    h, w = z.shape
    out = np.full((h, w), np.nan, dtype=np.float32)
    c = z[1:-1, 1:-1]
    acc = np.zeros_like(c, dtype=np.float64)
    n = np.zeros_like(c, dtype=np.int8)
    for dy in (0, 1, 2):
        for dx in (0, 1, 2):
            if dy == 1 and dx == 1:
                continue
            nb = z[dy : h - 2 + dy, dx : w - 2 + dx]
            ok = np.isfinite(nb) & np.isfinite(c)
            acc += np.where(ok, (nb - c).astype(np.float64) ** 2, 0.0)
            n += ok
    with np.errstate(invalid="ignore", divide="ignore"):
        out[1:-1, 1:-1] = np.where(n > 0, np.sqrt(acc * 8.0 / np.maximum(n, 1)), np.nan).astype(np.float32)
    return out


def native_products(
    dem_path: Path,
    slope_path: Path,
    out_dir: Path,
    prefix: str,
    slope_score_limit: float,
    tri_limit: float,
    w_slope: float,
    w_tri: float,
    limits: Dict[str, float],
    log: Callable[[str], None],
    step: int = 600,
) -> Dict[str, Path]:
    """Write the native terrain rasters for one DEM/slope pair; returns ``{name: path}``."""
    names = ["terrain_score"] + [f"fslope_{t}" for t in limits]
    paths = {n: out_dir / f"_native_{prefix}_{n}.tif" for n in names}
    with rasterio.open(dem_path) as dem, rasterio.open(slope_path) as sl:
        if (dem.height, dem.width) != (sl.height, sl.width) or not np.allclose(tuple(dem.transform)[:6], tuple(sl.transform)[:6], atol=1e-9):
            raise ValueError(f"{dem_path.name} and {slope_path.name} are not on the same grid")
        h, w, tf = dem.height, dem.width, dem.transform
        profile = dict(driver="GTiff", height=h, width=w, count=1, dtype="float32", crs="EPSG:4326", transform=tf,
                       nodata=np.nan, compress="deflate", predictor=3, tiled=True, blockxsize=256, blockysize=256)
        dsts = {n: rasterio.open(paths[n], "w", **profile) for n in names}
        try:
            for r in range(0, h, step):
                a, b = max(0, r - 2), min(h, r + step + 2)
                z = dem.read(1, window=((a, b), (0, w))).astype(np.float32)
                nd = dem.nodata
                if nd is not None and np.isfinite(nd):
                    z[z == np.float32(nd)] = np.nan
                z = T.fill_one_pixel_gaps(z)
                s = sl.read(1, window=((a, b), (0, w))).astype(np.float32)
                tri = tri_riley(z)
                s_slope = np.clip(1.0 - s / slope_score_limit, 0.0, 1.0)
                s_tri = np.clip(1.0 - tri / tri_limit, 0.0, 1.0)
                score = np.where(np.isfinite(s_slope) & np.isfinite(s_tri), w_slope * s_slope + w_tri * s_tri, s_slope)
                n = min(step, h - r)
                win = ((r, r + n), (0, w))
                o = r - a
                dsts["terrain_score"].write(score[o : o + n].astype(np.float32), 1, window=win)
                for t, lim in limits.items():
                    f = np.where(np.isfinite(s), (s <= lim).astype(np.float32), np.nan)
                    dsts[f"fslope_{t}"].write(f[o : o + n].astype(np.float32), 1, window=win)
        finally:
            for d in dsts.values():
                d.close()
    log(f"    native terrain from {dem_path.name}")
    return paths
