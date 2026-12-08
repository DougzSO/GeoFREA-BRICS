"""Distance to the nearest line feature (roads, transmission grid) on the national grid.

Lines are burned on the 0.01 degree grid (cells touched by a line), and the distance of each cell center to the
nearest such cell center is found with a KD-tree on the unit sphere (great-circle distance, no latitude
distortion). The distance is capped: beyond ``cap_km`` it is reported as ``cap_km`` (a proximity score is 0 there
anyway). The burn-in limits the accuracy to about one cell (about 1 km), which is small against the distances of
the proximity criteria (D-34).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable

import numpy as np
from rasterio.features import rasterize
from scipy.spatial import cKDTree

from gfb.harmonize.grid import Grid

R_EARTH_KM = 6371.0088


def burn_lines(presence: np.ndarray, geoms: Iterable, grid: Grid) -> None:
    """Add the cells touched by ``geoms`` to the boolean ``presence`` raster (in place)."""
    shapes = [(g, 1) for g in geoms if g is not None and not g.is_empty]
    if not shapes:
        return
    buf = np.zeros(presence.shape, dtype=np.uint8)
    rasterize(shapes, out=buf, transform=grid.transform, all_touched=True)
    presence |= buf.astype(bool)


def _xyz(lat_deg: np.ndarray, lon_deg: np.ndarray) -> np.ndarray:
    lat, lon = np.radians(lat_deg), np.radians(lon_deg)
    return np.column_stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)])


def distance_to_presence_km(presence: np.ndarray, grid: Grid, targets: np.ndarray, cap_km: float,
                            log: Callable[[str], None] | None = None) -> np.ndarray:
    """Distance (km, float32, capped at ``cap_km``) from every cell in ``targets`` to the nearest cell of
    ``presence``; NaN outside ``targets``. A layer without any cell while there are targets is missing coverage and raises (D-05)."""
    out = np.full(presence.shape, np.nan, dtype=np.float32)
    lat = grid.lat_centers()
    lon = grid.lon_centers()
    rows, cols = np.nonzero(presence)
    if len(rows) == 0:
        if np.any(targets):
            raise ValueError("no line of the layer touches the grid: missing coverage, not a distance of the cap (D-05)")
        return out
    tree = cKDTree(_xyz(lat[rows], lon[cols]))
    chord_cap = 2.0 * np.sin(cap_km / (2.0 * R_EARTH_KM))
    tr, tc = np.nonzero(targets)
    step = 2_000_000
    for i in range(0, len(tr), step):
        sl = slice(i, i + step)
        d, _ = tree.query(_xyz(lat[tr[sl]], lon[tc[sl]]), k=1, distance_upper_bound=chord_cap, workers=-1)
        km = np.where(np.isfinite(d), 2.0 * R_EARTH_KM * np.arcsin(np.minimum(d, 2.0) / 2.0), cap_km)
        out[tr[sl], tc[sl]] = np.minimum(km, cap_km).astype(np.float32)
        if log and len(tr) > step:
            log(f"    distance: {min(i + step, len(tr)):,}/{len(tr):,} cells")
    return out
