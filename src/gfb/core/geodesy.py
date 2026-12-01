"""Pixel area A(phi) and area-weighted statistics (decision D-16).

This module is the single implementation of both. Source A had five variants of the pixel-area
formula (PORT_MAP G-04); none is ported.

Pixel area (exact on the WGS84 ellipsoid)
-----------------------------------------
The area of a lat/lon cell between parallels phi1 < phi2 and meridians separated by d_lambda
(radians) is

    A = R_q^2 * d_lambda * (sin(beta2) - sin(beta1))

where beta is the authalic latitude, ``sin(beta) = q(phi) / q(pi/2)``,

    q(phi) = (1 - e^2) * ( sin(phi) / (1 - e^2 sin^2(phi))
                           - 1/(2e) * ln((1 - e sin(phi)) / (1 + e sin(phi))) )

and R_q^2 = a^2 * q(pi/2) / 2 (squared authalic radius). Reference: SNYDER, J. P. Map projections:
a working manual. Washington: U.S. Geological Survey, 1987. (Professional Paper 1395), eqs. 3-11,
3-12 and 3-13. Edges are taken from the raster transform, not cell centers, so the sum over a
band of rows is exact.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from typing import Literal

import numpy as np
import shapely
from affine import Affine
from pyproj import Geod
from shapely.geometry import MultiPolygon, Polygon, box
from shapely.geometry.base import BaseGeometry

from gfb.core.constants import WGS84_A_M, WGS84_INV_F

_F = 1.0 / WGS84_INV_F
_E2 = _F * (2.0 - _F)
_E = math.sqrt(_E2)


def _q(phi: np.ndarray | float) -> np.ndarray | float:
    s = np.sin(phi)
    return (1.0 - _E2) * (s / (1.0 - _E2 * s * s) - (1.0 / (2.0 * _E)) * np.log((1.0 - _E * s) / (1.0 + _E * s)))


_QP: float = float(_q(math.pi / 2.0))
_RQ2_M2: float = WGS84_A_M**2 * _QP / 2.0  # squared authalic radius, m^2
ELLIPSOID_AREA_KM2: float = 4.0 * math.pi * _RQ2_M2 / 1e6


def sin_authalic(lat_deg: np.ndarray | float) -> np.ndarray | float:
    """sin of the authalic latitude for geodetic latitude(s) in degrees."""
    return _q(np.radians(lat_deg)) / _QP


def cell_area_km2(lat_south_deg: np.ndarray | float, lat_north_deg: np.ndarray | float, dlon_deg: float) -> np.ndarray | float:
    """Area (km2) of cell(s) between two parallels and ``dlon_deg`` of longitude."""
    lo = np.asarray(lat_south_deg, dtype=np.float64)
    hi = np.asarray(lat_north_deg, dtype=np.float64)
    if np.any(np.abs(lo) > 90.0) or np.any(np.abs(hi) > 90.0):
        raise ValueError("latitude outside [-90, 90]")
    area = _RQ2_M2 * math.radians(abs(dlon_deg)) * np.abs(sin_authalic(hi) - sin_authalic(lo)) / 1e6
    return area if isinstance(area, np.ndarray) and area.ndim else float(area)


def row_area_km2(transform: Affine, height: int) -> np.ndarray:
    """Area (km2) of one pixel for each row; shape ``(height,)``. Memory O(height)."""
    if transform.b != 0 or transform.d != 0:
        raise ValueError("rotated or sheared transforms are not supported")
    top = transform.f + transform.e * np.arange(height, dtype=np.float64)
    bottom = top + transform.e
    return np.asarray(cell_area_km2(np.minimum(top, bottom), np.maximum(top, bottom), abs(transform.a)), dtype=np.float64)


def pixel_area_array(transform: Affine, height: int, width: int) -> np.ndarray:
    """``(height, width)`` float64 array of pixel areas in km2.

    Returns a read-only broadcast view of the per-row areas (no ``height * width`` allocation).
    Use ``.copy()`` only if a writable array is needed.
    """
    return np.broadcast_to(row_area_km2(transform, height)[:, None], (height, width))


# --------------------------------------------------------------------------------------
# Geodesic polygon area and gridded area of a geometry (used to validate the grid)
# --------------------------------------------------------------------------------------

_GEOD = Geod(ellps="WGS84")


def _ring_area_m2(coords: Iterable[tuple[float, float]]) -> float:
    xs, ys = zip(*coords, strict=True)
    return abs(_GEOD.polygon_area_perimeter(xs, ys)[0])


_RQ_KM: float = math.sqrt(_RQ2_M2) / 1000.0


def equal_area_polygon_km2(geom: BaseGeometry) -> float:
    """Area (km2) of a (Multi)Polygon whose edges are straight in lon/lat (meridians, parallels or
    densely vertexed lines), computed in the exact equal-area cylindrical projection
    ``x = R_q * lambda, y = R_q * sin(beta)``. It is the same model as ``cell_area_km2``, so a
    bounding box gives exactly the band area. Use it for boxes and for intersections with boxes."""
    if geom.is_empty:
        return 0.0
    proj = shapely.transform(
        geom,
        lambda c: np.column_stack((_RQ_KM * np.radians(c[:, 0]), _RQ_KM * sin_authalic(c[:, 1]))),
    )
    return float(proj.area)


def geodesic_polygon_area_km2(geom: BaseGeometry) -> float:
    """Geodesic area (km2) on WGS84 of a (Multi)Polygon in degrees, holes subtracted.

    ``pyproj.Geod`` joins consecutive vertices by geodesics, so the polygon must be densely
    vertexed (as GADM boundaries are). For boxes and other polygons with long straight lon/lat
    edges use ``equal_area_polygon_km2``."""
    if geom.is_empty:
        return 0.0
    if isinstance(geom, Polygon):
        a = _ring_area_m2(geom.exterior.coords) - sum(_ring_area_m2(r.coords) for r in geom.interiors)
        return a / 1e6
    if isinstance(geom, MultiPolygon) or hasattr(geom, "geoms"):
        return sum(geodesic_polygon_area_km2(g) for g in geom.geoms if isinstance(g, (Polygon, MultiPolygon)))
    raise TypeError(f"unsupported geometry type {geom.geom_type}")


LonConvention = Literal["-180..180", "0..360"]


def to_lon_0_360(geom: BaseGeometry) -> BaseGeometry:
    """Shift parts with negative longitudes by +360 (parts are assumed to be split at +/-180, as in
    GADM). Result longitudes lie in [0, 360]."""
    parts = list(geom.geoms) if hasattr(geom, "geoms") else [geom]
    shifted = []
    for p in parts:
        if p.bounds[0] < 0:
            if p.bounds[2] > 0:
                raise ValueError("a polygon part straddles longitude 0; split it before shifting")
            p = shapely.transform(p, lambda c: c + np.array([360.0, 0.0]))
        shifted.append(p)
    return MultiPolygon([q for p in shifted for q in (p.geoms if hasattr(p, "geoms") else [p])])


def geometry_grid_area_km2(
    geom: BaseGeometry,
    resolution_deg: float,
    lon_convention: LonConvention = "-180..180",
    chunk_rows: int = 1000,
) -> tuple[float, int]:
    """Sum of A(phi) over the cells of a ``resolution_deg`` grid whose centers fall inside ``geom``.

    Rasterization is done in strips of ``chunk_rows`` rows to bound memory. Returns
    ``(area_km2, n_cells)``.
    """
    from rasterio.features import rasterize
    from rasterio.transform import from_origin

    if lon_convention == "0..360":
        geom = to_lon_0_360(geom)
    minx, miny, maxx, maxy = geom.bounds
    res = resolution_deg
    west = math.floor(minx / res) * res
    north = math.ceil(maxy / res) * res
    width = int(math.ceil((maxx - west) / res))
    height = int(math.ceil((north - miny) / res))
    base = from_origin(west, north, res, res)

    total = 0.0
    n_cells = 0
    for r0 in range(0, height, chunk_rows):
        rows = min(chunk_rows, height - r0)
        tf = base @ Affine.translation(0, r0)
        strip_top = tf.f
        strip_box = box(west, strip_top - rows * res, west + width * res, strip_top)
        part = geom.intersection(strip_box)
        if part.is_empty:
            continue
        mask = rasterize([(part, 1)], out_shape=(rows, width), transform=tf, fill=0, dtype="uint8", all_touched=False)
        per_row = mask.sum(axis=1, dtype=np.int64)
        total += float((per_row * row_area_km2(tf, rows)).sum())
        n_cells += int(per_row.sum())
    return total, n_cells


# --------------------------------------------------------------------------------------
# Area-weighted statistics (D-16). ``weights`` are pixel areas A(phi) (any positive numbers).
# --------------------------------------------------------------------------------------


def _clean(values: np.ndarray, weights: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    v = np.asarray(values, dtype=np.float64).ravel()
    w = np.asarray(weights, dtype=np.float64).ravel()
    if v.shape != w.shape:
        raise ValueError("values and weights must have the same size")
    if np.any(w < 0):
        raise ValueError("negative weights")
    keep = np.isfinite(v) & np.isfinite(w) & (w > 0)
    v, w = v[keep], w[keep]
    if v.size == 0:
        raise ValueError("no finite values with positive weight")
    return v, w


QuantileMethod = Literal["inverted_cdf", "hazen"]


def weighted_quantile(
    values: np.ndarray,
    weights: np.ndarray,
    q: float | Sequence[float],
    method: QuantileMethod = "inverted_cdf",
) -> np.ndarray:
    """Weighted quantile(s), ``q`` in [0, 1].

    ``inverted_cdf`` (default): smallest value whose cumulative weight reaches ``q * W``. With
    integer weights it equals ``numpy.quantile`` of the values repeated ``weights`` times, and
    ``numpy.quantile(..., weights=..., method="inverted_cdf")``.
    ``hazen``: linear interpolation at cumulative positions ``(C_i - w_i / 2) / W``; with equal
    weights it equals ``numpy.percentile(..., method="hazen")``.
    Non-finite values and zero weights are dropped.
    """
    qs = np.atleast_1d(np.asarray(q, dtype=np.float64))
    if np.any((qs < 0) | (qs > 1)):
        raise ValueError("q must be in [0, 1]")
    v, w = _clean(values, weights)
    order = np.argsort(v, kind="stable")
    v, w = v[order], w[order]
    cw = np.cumsum(w)
    total = cw[-1]
    if method == "inverted_cdf":
        idx = np.searchsorted(cw, qs * total, side="left")
        return v[np.clip(idx, 0, v.size - 1)]
    if method == "hazen":
        return np.interp(qs, (cw - 0.5 * w) / total, v)
    raise ValueError(f"unknown method {method!r}")


def weighted_percentile(values: np.ndarray, weights: np.ndarray, p: float | Sequence[float], method: QuantileMethod = "inverted_cdf") -> np.ndarray:
    return weighted_quantile(values, weights, np.asarray(p, dtype=np.float64) / 100.0, method)


def weighted_mean(values: np.ndarray, weights: np.ndarray) -> float:
    v, w = _clean(values, weights)
    return float(np.sum(v * w) / np.sum(w))


def weighted_sum(values: np.ndarray, weights: np.ndarray) -> float:
    """Sum of ``values * weights`` (for example a per-km2 density times pixel area)."""
    v, w = _clean(values, weights)
    return float(np.sum(v * w))


def weighted_histogram(
    values: np.ndarray,
    weights: np.ndarray,
    bins: int | Sequence[float],
    value_range: tuple[float, float] | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Histogram where each value contributes its weight (km2). Returns ``(counts, edges)``."""
    v, w = _clean(values, weights)
    return np.histogram(v, bins=bins, range=value_range, weights=w)


def weighted_sample_indices(weights: np.ndarray, n: int, rng: np.random.Generator) -> np.ndarray:
    """Indices of ``n`` distinct items drawn without replacement with inclusion probability driven
    by ``weights`` (Efraimidis and Spirakis, 2006: keys ``log(u) / w``, keep the ``n`` largest).
    O(N). For ``n == 1`` the probability of item i is exactly ``w_i / W``. Items with non-finite
    or non-positive weight are never drawn. The returned indices refer to the input array."""
    w = np.asarray(weights, dtype=np.float64).ravel()
    ok = np.flatnonzero(np.isfinite(w) & (w > 0))
    if n < 1:
        raise ValueError("n must be >= 1")
    if n >= ok.size:
        return ok
    u = rng.random(ok.size)
    keys = np.log(np.maximum(u, np.finfo(np.float64).tiny)) / w[ok]
    top = np.argpartition(keys, ok.size - n)[ok.size - n:]
    return ok[top]
