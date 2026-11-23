"""Slope from an elevation raster in geographic coordinates (Horn 1981), degrees.

Used only where the local slope raster does not reach: the Indian north edge after DL-04 (the local DEM
and slope stop at 34.5N). The result is validated against the existing slope raster where both exist
(see the harmonization report).
"""

from __future__ import annotations

import numpy as np
from affine import Affine


_R = 6371008.8  # mean Earth radius (m); cell sizes only, the area weights use geodesy.py


def slope_degrees(dem: np.ndarray, transform: Affine) -> np.ndarray:
    """Horn slope in degrees; NaN on the border and where any of the 3x3 neighbors is NaN.

    Cell size follows latitude: dx = R cos(lat) dlon, dy = R dlat.
    """
    h, w = dem.shape
    z = dem.astype(np.float64)
    lat = transform.f + transform.e * (np.arange(h) + 0.5)
    dx = _R * np.cos(np.radians(lat)) * np.radians(abs(transform.a))
    dy = _R * np.radians(abs(transform.e))
    a = z[:-2, :-2]; b = z[:-2, 1:-1]; c = z[:-2, 2:]
    d = z[1:-1, :-2];                  f = z[1:-1, 2:]
    g = z[2:, :-2]; hh = z[2:, 1:-1]; i = z[2:, 2:]
    dzdx = ((c + 2 * f + i) - (a + 2 * d + g)) / (8.0 * dx[1:-1, None])
    dzdy = ((g + 2 * hh + i) - (a + 2 * b + c)) / (8.0 * dy)
    out = np.full((h, w), np.nan, dtype=np.float32)
    out[1:-1, 1:-1] = np.degrees(np.arctan(np.hypot(dzdx, dzdy))).astype(np.float32)
    return out


def fill_one_pixel_gaps(dem: np.ndarray) -> np.ndarray:
    """Fill NaN pixels whose two opposite neighbors (above and below, else left and right) are valid with their
    mean. Only gaps one pixel wide are closed: the local DEMs have single NaN rows at tile seams, and the 3x3
    Horn window would turn each into three rows without slope. Wider gaps (water, no data) stay NaN."""
    z = np.asarray(dem, dtype=np.float32)
    out = z.copy()
    nan = np.isnan(z)
    up, down = z[:-2, 1:-1], z[2:, 1:-1]
    left, right = z[1:-1, :-2], z[1:-1, 2:]
    core = out[1:-1, 1:-1]
    cn = nan[1:-1, 1:-1]
    vert = cn & np.isfinite(up) & np.isfinite(down)
    core[vert] = ((up + down) / 2.0)[vert]
    horiz = cn & ~vert & np.isfinite(left) & np.isfinite(right)
    core[horiz] = ((left + right) / 2.0)[horiz]
    return out
