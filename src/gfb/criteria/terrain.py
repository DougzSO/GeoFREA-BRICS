"""Terrain criterion at the native DEM resolution (D-27, D-35).

From the Horn slope of a DEM (computed by the harmonization stage on the native grid) this writes, per technology,
two native rasters, then reduces them to the national grid with the area-weighted mean ignoring NaN (D-26):

* ``terrain_<tech>``: ``clip(1 - slope / limit, 0, 1)`` with the technology's exclusion limit (D-35);
* ``fslope_<tech>``: 1 where the slope is at or below the limit, else 0, so that its mean over a coarse cell is
  the share of the cell under the limit (``f_slope<=limit`` of D-28).

The TRI and the 0.6/0.4 weights of Command 8 were removed by D-35.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import numpy as np
import rasterio


def terrain_score(slope_deg: np.ndarray, limit_deg: float) -> np.ndarray:
    """``clip(1 - slope / limit, 0, 1)``; NaN where the slope is NaN (D-35)."""
    return np.clip(1.0 - slope_deg / limit_deg, 0.0, 1.0).astype(np.float32)


def native_products(
    slope_path: Path,
    out_dir: Path,
    prefix: str,
    limits: dict[str, float],
    log: Callable[[str], None],
    step: int = 1200,
) -> dict[str, Path]:
    """Write the native terrain rasters of one slope raster; returns ``{name: path}``."""
    names = [f"terrain_{t}" for t in limits] + [f"fslope_{t}" for t in limits]
    paths = {n: out_dir / f"_native_{prefix}_{n}.tif" for n in names}
    with rasterio.open(slope_path) as sl:
        h, w = sl.height, sl.width
        profile = dict(driver="GTiff", height=h, width=w, count=1, dtype="float32", crs="EPSG:4326", transform=sl.transform,
                       nodata=np.nan, compress="deflate", predictor=3, tiled=True, blockxsize=256, blockysize=256)
        dsts = {n: rasterio.open(paths[n], "w", **profile) for n in names}
        try:
            for r in range(0, h, step):
                n = min(step, h - r)
                win = ((r, r + n), (0, w))
                s = sl.read(1, window=win).astype(np.float32)
                for t, lim in limits.items():
                    dsts[f"terrain_{t}"].write(terrain_score(s, lim), 1, window=win)
                    f = np.where(np.isfinite(s), (s <= lim).astype(np.float32), np.nan)
                    dsts[f"fslope_{t}"].write(f.astype(np.float32), 1, window=win)
        finally:
            for d in dsts.values():
                d.close()
    log(f"    native terrain from {slope_path.name}")
    return paths
