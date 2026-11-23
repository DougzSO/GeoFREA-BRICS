"""ESA WorldCover class fractions on the 0.01 degree grid (D-09, L-05, Command 7).

Land cover is categorical, but nearest-neighbor would sample a 10 m pixel in Brazil and a 100 m pixel
elsewhere. Every tile is instead reduced to the share of each class inside each 0.01 degree cell, the
same way for every country. Cells straddling two tiles accumulate the pixel counts of both.

* Tile pixels aligned to the grid by an integer factor (the 10 m tiles) are counted in blocks.
* Other tiles (about 100 m, misaligned with the grid) use ``Resampling.average`` of the class indicator,
  weighted by the share of the cell that the tile covers.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Callable, Dict, Optional, Sequence, Tuple

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.warp import reproject

from gfb.harmonize.grid import Grid

# ESA WorldCover 2020 v100 legend. 0 is "no data" in the tiles.
CLASS_CODES: Tuple[int, ...] = (10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100)
CLASS_NAMES: Dict[int, str] = {
    10: "tree_cover", 20: "shrubland", 30: "grassland", 40: "cropland", 50: "built_up", 60: "bare_sparse",
    70: "snow_ice", 80: "permanent_water", 90: "herbaceous_wetland", 95: "mangroves", 100: "moss_lichen",
}


def _aligned_factor(res_src: float, res_grid: float, tol: float = 1e-6) -> Optional[int]:
    f = res_grid / res_src
    k = int(round(f))
    return k if k >= 1 and abs(f - k) < tol else None


def _tile_cells(grid: Grid, west: float, east: float, south: float, north: float):
    """Grid index ranges ``(r0, r1, c0, c1)`` of the cells fully or partly covered by a tile, or ``None``."""
    r0 = max(0, int(math.floor((grid.north - north) / grid.res + 1e-9)))
    r1 = min(grid.height, int(math.ceil((grid.north - south) / grid.res - 1e-9)))
    c0 = max(0, int(math.floor((west - grid.west) / grid.res + 1e-9)))
    c1 = min(grid.width, int(math.ceil((east - grid.west) / grid.res - 1e-9)))
    if r1 <= r0 or c1 <= c0:
        return None
    return r0, r1, c0, c1


def add_tile_counts(tile: Path, grid: Grid, counts: np.ndarray, valid: np.ndarray, shift: float = 0.0) -> float:
    """Add the class pixel counts of ``tile`` into ``counts`` (``(n_classes, H, W)`` float32) and the valid
    pixel count into ``valid`` (``(H, W)``), both divided by the tile's nominal pixels per cell so that
    tiles of different resolution add up in units of cell share. ``shift`` is added to the tile
    longitudes (360 for Russia). Returns the nominal number of source pixels per grid cell."""
    with rasterio.open(tile) as ds:
        b = ds.bounds
        west, east = b.left + shift, b.right + shift
        win = _tile_cells(grid, west, east, b.bottom, b.top)
        px = abs(ds.transform.a)
        pxy = abs(ds.transform.e)
        per_cell = (grid.res / px) * (grid.res / pxy)
        if win is None:
            return per_cell
        r0, r1, c0, c1 = win
        k = _aligned_factor(px, grid.res)
        ky = _aligned_factor(pxy, grid.res)
        off_x = (west - grid.west) / grid.res
        off_y = (grid.north - b.top) / grid.res
        aligned = (
            k is not None and ky is not None and abs(off_x - round(off_x)) < 1e-6 and abs(off_y - round(off_y)) < 1e-6
            and abs((b.right - b.left) / grid.res - round((b.right - b.left) / grid.res)) < 1e-6
        )
        if aligned:
            # tile origin is the cell (row_t, col_t); read it in strips of whole cells
            row_t, col_t = int(round(off_y)), int(round(off_x))
            ncell_y, ncell_x = ds.height // ky, ds.width // k
            strip = max(1, 4000 // ky)
            for s0 in range(0, ncell_y, strip):
                n = min(strip, ncell_y - s0)
                gr0 = row_t + s0
                if gr0 + n <= 0 or gr0 >= grid.height or col_t + ncell_x <= 0 or col_t >= grid.width:
                    continue
                a = ds.read(1, window=((s0 * ky, (s0 + n) * ky), (0, ncell_x * k)))
                gc0 = max(0, col_t)
                gc1 = min(grid.width, col_t + ncell_x)
                sl_x = slice(gc0 - col_t, gc1 - col_t)
                vsum = np.zeros((n, ncell_x), dtype=np.float32)
                for ci, code in enumerate(CLASS_CODES):
                    m = (a == code)
                    cnt = m.reshape(n, ky, ncell_x, k).sum(axis=(1, 3), dtype=np.float32)
                    vsum += cnt
                    rr0, rr1 = max(gr0, 0), min(gr0 + n, grid.height)
                    counts[ci, rr0:rr1, gc0:gc1] += cnt[rr0 - gr0 : rr1 - gr0, sl_x] / per_cell
                rr0, rr1 = max(gr0, 0), min(gr0 + n, grid.height)
                valid[rr0:rr1, gc0:gc1] += vsum[rr0 - gr0 : rr1 - gr0, sl_x] / per_cell
            return per_cell
        # general case: share of each class among the tile's pixels inside the cell (Resampling.average;
        # Resampling.sum is about 200 times slower in GDAL 3.10), weighted by the share of the cell the
        # tile covers (exact, from the tile bounds) so that cells split between tiles add up.
        a = ds.read(1)
        h = r1 - r0
        w = c1 - c0
        tf = from_origin(grid.west + c0 * grid.res, grid.north - r0 * grid.res, grid.res, grid.res)
        src_tf = ds.transform
        if shift:
            src_tf = rasterio.Affine.translation(shift, 0) @ src_tf
        cell_w = grid.west + (c0 + np.arange(w)) * grid.res
        cell_n = grid.north - (r0 + np.arange(h)) * grid.res
        fx = np.clip(np.minimum(cell_w + grid.res, east) - np.maximum(cell_w, west), 0, None) / grid.res
        fy = np.clip(np.minimum(cell_n, b.top) - np.maximum(cell_n - grid.res, b.bottom), 0, None) / grid.res
        cover = (fy[:, None] * fx[None, :]).astype(np.float32)

        def avg(ind: np.ndarray) -> np.ndarray:
            dst = np.zeros((h, w), dtype=np.float32)
            reproject(
                source=ind, destination=dst, src_transform=src_tf, src_crs="EPSG:4326",
                dst_transform=tf, dst_crs="EPSG:4326", resampling=Resampling.average, init_dest_nodata=False,
            )
            return dst

        for ci, code in enumerate(CLASS_CODES):
            counts[ci, r0:r1, c0:c1] += avg((a == code).astype(np.float32)) * cover
        valid[r0:r1, c0:c1] += avg((a != 0).astype(np.float32)) * cover
        return per_cell


def class_fractions(
    tiles: Sequence[Tuple[Path, float]], grid: Grid, log: Optional[Callable[[str], None]] = None
) -> Tuple[np.ndarray, np.ndarray]:
    """Class shares and valid share for each cell.

    ``tiles`` is ``[(path, longitude_shift)]``. Returns ``(fractions, valid_share)``: ``fractions`` has
    shape ``(n_classes, H, W)`` and sums to 1 over valid pixels (NaN where the cell has no valid pixel);
    ``valid_share`` is the share of the cell covered by valid pixels (0 to 1).
    """
    counts = np.zeros((len(CLASS_CODES),) + grid.shape, dtype=np.float32)
    valid = np.zeros(grid.shape, dtype=np.float32)
    for i, (tile, shift) in enumerate(tiles, 1):
        add_tile_counts(tile, grid, counts, valid, shift)
        if log and (i % 10 == 0 or i == len(tiles)):
            log(f"    land cover tiles {i}/{len(tiles)}")
    nodata = valid <= 0
    valid[nodata] = 1.0
    for ci in range(counts.shape[0]):  # in place: one extra copy of the array would double the memory
        counts[ci] /= valid
        counts[ci][nodata] = np.nan
    valid[nodata] = 0.0
    return counts, np.clip(valid, 0.0, 1.0)
