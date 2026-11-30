"""Fine-resolution rasterization of vector layers, aggregated to the 0.01 degree grid (D-28).

Protected areas, lakes and river setbacks are burned on a grid ``factor`` times finer than the national grid
(factor 10 gives 0.001 degree) one strip of coarse rows at a time, then reduced to the share of each coarse
cell. Only one strip exists at fine resolution at any moment, so Russia (about 7e9 fine cells) fits in memory.
"""

from __future__ import annotations

import math
from typing import Callable, List, Optional, Sequence, Tuple

import numpy as np
from rasterio.features import rasterize
from rasterio.transform import from_origin
from shapely import STRtree
from shapely.geometry import box
from shapely.geometry.base import BaseGeometry

from gfb.harmonize.grid import Grid

KM_PER_DEG = 111.195  # mean length of one degree of latitude (km); only used for the width of a setback


def to_grid_longitudes(geoms: Sequence[BaseGeometry], convention: str) -> List[BaseGeometry]:
    """Shift coordinates with negative longitude by +360 for the 0-360 grid (Russia). Geometries are assumed
    to be split at +/-180 (WDPA and GADM are), so no part straddles longitude 0 of the shifted frame."""
    if convention != "0..360":
        return list(geoms)
    import shapely

    def shift(c: np.ndarray) -> np.ndarray:
        c = c.copy()
        c[:, 0] = np.where(c[:, 0] < 0, c[:, 0] + 360.0, c[:, 0])
        return c

    return [shapely.transform(g, shift) if g is not None and not g.is_empty else g for g in geoms]


def _strips(grid: Grid, strip_rows: int):
    for r0 in range(0, grid.height, strip_rows):
        yield r0, min(grid.height, r0 + strip_rows)


def _strip_geometry(grid: Grid, r0: int, r1: int) -> BaseGeometry:
    return box(grid.west, grid.north - r1 * grid.res, grid.east, grid.north - r0 * grid.res)


def _block_counts(fine: np.ndarray, factor: int, value: int) -> np.ndarray:
    h, w = fine.shape
    return (fine == value).reshape(h // factor, factor, w // factor, factor).sum(axis=(1, 3), dtype=np.float32)


def polygon_class_fractions(
    items: Sequence[Tuple[BaseGeometry, int]],
    codes: Sequence[int],
    grid: Grid,
    factor: int = 10,
    strip_rows: int = 100,
    log: Optional[Callable[[str], None]] = None,
) -> np.ndarray:
    """Share of each coarse cell covered by each class of ``items`` = ``[(polygon, code)]``.

    Where polygons of different classes overlap, the class that comes **later in** ``codes`` wins, so ``codes``
    must be ordered from the least to the most restrictive. The result has shape ``(len(codes), H, W)``;
    the shares of the classes of one cell never add up to more than 1 (the remainder is uncovered area).
    An empty layer raises (a missing exclusion layer must not read as "nothing excluded").
    """
    order = {c: i for i, c in enumerate(codes)}
    items = sorted(((g, c) for g, c in items if g is not None and not g.is_empty and c in order), key=lambda x: order[x[1]])
    geoms = [g for g, _ in items]
    vals = np.array([c for _, c in items], dtype=np.int32)
    out = np.zeros((len(codes),) + grid.shape, dtype=np.float32)
    if not geoms:
        raise ValueError("empty polygon layer: no non-empty geometry with a known class code")
    tree = STRtree(geoms)
    fres = grid.res / factor
    n_strips = math.ceil(grid.height / strip_rows)
    for k, (r0, r1) in enumerate(_strips(grid, strip_rows)):
        idx = tree.query(_strip_geometry(grid, r0, r1))
        if len(idx) == 0:
            continue
        idx = np.sort(idx)  # keeps the restrictiveness order
        rows = r1 - r0
        ftf = from_origin(grid.west, grid.north - r0 * grid.res, fres, fres)
        fine = rasterize(
            [(geoms[i], int(vals[i])) for i in idx], out_shape=(rows * factor, grid.width * factor), transform=ftf,
            fill=0, dtype="int32", all_touched=False,
        )
        for ci, code in enumerate(codes):
            out[ci, r0:r1] = _block_counts(fine, factor, code) / (factor * factor)
        if log and (k % 10 == 0 or k == n_strips - 1):
            log(f"    fine polygons: strip {k + 1}/{n_strips}")
    return out


def _ellipse(ry: float, rx: float) -> np.ndarray:
    ny, nx = int(math.ceil(ry)), int(math.ceil(rx))
    yy, xx = np.mgrid[-ny : ny + 1, -nx : nx + 1]
    return (yy / max(ry, 1e-9)) ** 2 + (xx / max(rx, 1e-9)) ** 2 <= 1.0 + 1e-9


def buffered_fraction(
    layers: Sequence[Tuple[Sequence[BaseGeometry], bool]],
    grid: Grid,
    buffer_km: float,
    factor: int = 10,
    strip_rows: int = 100,
    log: Optional[Callable[[str], None]] = None,
    label: str = "buffer",
) -> np.ndarray:
    """Share of each coarse cell within ``buffer_km`` of any geometry of ``layers`` = ``[(geometries, all_touched)]``
    (D-31 restrictive scenario, D-33 water exclusion).

    The geometries are burned on the fine grid (``all_touched`` True for lines, False for polygons, whose interior is
    burned) and dilated with an ellipse whose semi-axes in fine cells follow the strip's central latitude (a degree
    of longitude is shorter by cos(lat)); at ``buffer_km = 0`` there is no dilation. Geometries outside a strip but
    closer than the buffer to it are included by enlarging the query box. All layers are burned into one raster, so
    overlaps are not double counted. No layer, or any layer without a non-empty geometry, raises.
    """
    from scipy.ndimage import binary_dilation

    out = np.zeros(grid.shape, dtype=np.float32)
    trees = []
    for i, (geoms, touched) in enumerate(layers):
        g = [x for x in geoms if x is not None and not x.is_empty]
        if not g:
            raise ValueError(f"empty vector layer: {label} layer {i} has no non-empty geometry")
        trees.append((g, touched, STRtree(g)))
    if not trees:
        raise ValueError(f"empty vector layer: {label} received no layer")
    fres = grid.res / factor
    n_strips = math.ceil(grid.height / strip_rows)
    pad_deg = max(buffer_km, 0.0) / KM_PER_DEG * 1.5
    for k, (r0, r1) in enumerate(_strips(grid, strip_rows)):
        lat_c = grid.north - (r0 + r1) / 2 * grid.res
        cos = max(math.cos(math.radians(lat_c)), 0.05)
        ry = buffer_km / (KM_PER_DEG * fres)
        rx = buffer_km / (KM_PER_DEG * cos * fres)
        pad_x = pad_deg / cos
        q = box(grid.west - pad_x, grid.north - r1 * grid.res - pad_deg, grid.east + pad_x, grid.north - r0 * grid.res + pad_deg)
        shapes_t, shapes_f = [], []
        for g, touched, tree in trees:
            idx = tree.query(q)
            (shapes_t if touched else shapes_f).extend((g[i], 1) for i in idx)
        if not shapes_t and not shapes_f:
            continue
        rows = r1 - r0
        # pad the fine strip by the structuring element so geometries just outside the strip still count
        py, px = int(math.ceil(ry)) + 1, int(math.ceil(rx)) + 1
        ftf = from_origin(grid.west - px * fres, grid.north - r0 * grid.res + py * fres, fres, fres)
        shape = (rows * factor + 2 * py, grid.width * factor + 2 * px)
        fine = np.zeros(shape, dtype=np.uint8)
        if shapes_f:
            fine |= rasterize(shapes_f, out_shape=shape, transform=ftf, fill=0, dtype="uint8", all_touched=False)
        if shapes_t:
            fine |= rasterize(shapes_t, out_shape=shape, transform=ftf, fill=0, dtype="uint8", all_touched=True)
        if buffer_km > 0:
            fine = binary_dilation(fine, structure=_ellipse(ry, rx)).astype(np.uint8)
        core = fine[py : py + rows * factor, px : px + grid.width * factor]
        out[r0:r1] = core.reshape(rows, factor, grid.width, factor).sum(axis=(1, 3), dtype=np.float32) / (factor * factor)
        if log and (k % 10 == 0 or k == n_strips - 1):
            log(f"    fine {label}: strip {k + 1}/{n_strips}")
    return out


def line_buffer_fraction(
    lines: Sequence[BaseGeometry],
    grid: Grid,
    buffer_km: float,
    factor: int = 10,
    strip_rows: int = 100,
    log: Optional[Callable[[str], None]] = None,
) -> np.ndarray:
    """Share of each coarse cell within ``buffer_km`` of any of ``lines`` (Command 8 riparian setback)."""
    return buffered_fraction([(lines, True)], grid, buffer_km, factor, strip_rows, log, "setback")
