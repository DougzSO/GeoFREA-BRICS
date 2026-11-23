"""National 0.01 degree grid, area raster and reprojection of source rasters (Command 7).

* The grid is aligned to multiples of the resolution and sized exactly as
  ``core.geodesy.geometry_grid_area_km2`` sizes it, so the grid area and the polygon area are
  comparable.
* Russia uses longitudes 0-360 (D-08). Sources are stored in -180..180, so the grid is read in at most
  two column segments (longitude <= 180 and > 180) and the second one is shifted by -360 before the
  reprojection. This removes the +/-180 seam.
* Continuous layers use ``bilinear`` or ``average`` (setting); NaN source pixels do not contribute.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple

import numpy as np
import rasterio
from affine import Affine
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import reproject
from shapely.geometry import box
from shapely.geometry.base import BaseGeometry

from gfb.core import geodesy

RESAMPLING = {"bilinear": Resampling.bilinear, "average": Resampling.average, "nearest": Resampling.nearest}


@dataclass(frozen=True)
class Grid:
    west: float
    north: float
    res: float
    height: int
    width: int
    lon_convention: str = "-180..180"

    @property
    def transform(self) -> Affine:
        return from_origin(self.west, self.north, self.res, self.res)

    @property
    def east(self) -> float:
        return self.west + self.width * self.res

    @property
    def south(self) -> float:
        return self.north - self.height * self.res

    @property
    def shape(self) -> Tuple[int, int]:
        return (self.height, self.width)

    def lat_centers(self) -> np.ndarray:
        return self.north - (np.arange(self.height) + 0.5) * self.res

    def lon_centers(self) -> np.ndarray:
        return self.west + (np.arange(self.width) + 0.5) * self.res

    def row_area_km2(self) -> np.ndarray:
        return geodesy.row_area_km2(self.transform, self.height)

    def column_split(self) -> int | None:
        """Column index of longitude 180 when it lies strictly inside the grid, else ``None``."""
        c = (180.0 - self.west) / self.res
        k = int(round(c))
        return k if abs(c - k) < 1e-6 and 0 < k < self.width else None


def build_grid(geom: BaseGeometry, res: float, lon_convention: str = "-180..180") -> Tuple[Grid, BaseGeometry]:
    """Grid covering ``geom`` (shifted to 0-360 first when requested). Returns ``(grid, geom_in_grid_longitudes)``."""
    if lon_convention == "0..360":
        geom = geodesy.to_lon_0_360(geom)
    minx, miny, maxx, maxy = geom.bounds
    west = math.floor(minx / res + 1e-9) * res
    north = math.ceil(maxy / res - 1e-9) * res
    width = int(math.ceil((maxx - west) / res - 1e-9))
    height = int(math.ceil((north - miny) / res - 1e-9))
    return Grid(round(west, 10), round(north, 10), res, height, width, lon_convention), geom


def country_mask(grid: Grid, geom: BaseGeometry, chunk_rows: int = 1000) -> np.ndarray:
    """Boolean raster, true where the cell center lies inside ``geom`` (same rule as the area check)."""
    mask = np.zeros(grid.shape, dtype=bool)
    base = grid.transform
    for r0 in range(0, grid.height, chunk_rows):
        rows = min(chunk_rows, grid.height - r0)
        tf = base @ Affine.translation(0, r0)
        part = geom.intersection(box(grid.west, tf.f - rows * grid.res, grid.east, tf.f))
        if part.is_empty:
            continue
        mask[r0 : r0 + rows] = rasterize(
            [(part, 1)], out_shape=(rows, grid.width), transform=tf, fill=0, dtype="uint8", all_touched=False
        ).astype(bool)
    return mask


def area_raster_km2(grid: Grid) -> np.ndarray:
    """Pixel area A(phi) in km2 as float32, shape ``grid.shape`` (D-16: used by every statistic)."""
    return np.ascontiguousarray(np.broadcast_to(grid.row_area_km2().astype(np.float32)[:, None], grid.shape))


def segments(grid: Grid) -> List[Tuple[int, int, float]]:
    """Column ranges ``(col0, col1, shift)`` to read from a -180..180 source: ``shift`` is added to the
    grid longitudes to get source longitudes (0 or -360)."""
    split = grid.column_split()
    if grid.west >= 180.0:
        return [(0, grid.width, -360.0)]
    if split is None:
        return [(0, grid.width, 0.0)]
    return [(0, split, 0.0), (split, grid.width, -360.0)]


def _src_window(ds, left: float, bottom: float, right: float, top: float, margin_px: int = 2):
    """Source pixel window covering a bounding box plus a margin, clipped to the raster; ``None`` if empty."""
    from rasterio.windows import Window, from_bounds

    px = abs(ds.transform.a)
    py = abs(ds.transform.e)
    w = from_bounds(left - margin_px * px, bottom - margin_px * py, right + margin_px * px, top + margin_px * py, ds.transform)
    w = w.round_offsets(op="floor").round_lengths(op="ceil")
    w = w.intersection(Window(0, 0, ds.width, ds.height)) if _overlaps(w, ds) else None
    return w


def _overlaps(w, ds) -> bool:
    return w.col_off < ds.width and w.row_off < ds.height and w.col_off + w.width > 0 and w.row_off + w.height > 0


MAX_SRC_PIXELS = 120_000_000  # per strip read (float32 arrays); bounds the memory of one read


def read_to_grid(
    sources: Sequence[Path | str],
    grid: Grid,
    resampling: str = "bilinear",
    nodata_value: float | None = None,
    dtype=np.float32,
    log=None,
) -> np.ndarray:
    """Reproject ``sources`` onto ``grid`` as float32 with NaN where no source has data.

    Invalid source pixels (NaN, or equal to the declared or given nodata) never contribute: the value and a
    validity indicator are resampled with the same kernel and divided, which renormalizes the weights of the
    valid pixels. (GDAL's own nodata handling lets NaN poison bilinear/average cells when the file declares
    another nodata value, as the local DEMs do.) Sources are filled in order: a later source only fills cells
    that are still NaN, so the first source wins in overlaps. The grid is read in row strips.
    """
    out = np.full(grid.shape, np.nan, dtype=dtype)
    method = RESAMPLING[resampling]
    for src in sources:
        with rasterio.open(src) as ds:
            nd = nodata_value if nodata_value is not None else ds.nodata
            if ds.crs is None or ds.crs.to_epsg() != 4326:
                raise ValueError(f"{src}: expected EPSG:4326, got {ds.crs}")
            ratio = max(1.0, grid.res / abs(ds.transform.a)) * max(1.0, grid.res / abs(ds.transform.e))
            for c0, c1, shift in segments(grid):
                seg_w = c1 - c0
                west = grid.west + c0 * grid.res + shift
                east = grid.west + c1 * grid.res + shift
                # rows per strip such that the source read stays below MAX_SRC_PIXELS
                src_cols = max(1.0, (east - west) / abs(ds.transform.a))
                rows = int(max(10, min(grid.height, MAX_SRC_PIXELS / (src_cols * ratio / max(1.0, grid.res / abs(ds.transform.a))))))
                rows = int(max(10, min(rows, 4000)))
                for r0 in range(0, grid.height, rows):
                    r1 = min(grid.height, r0 + rows)
                    top = grid.north - r0 * grid.res
                    bottom = grid.north - r1 * grid.res
                    win = _src_window(ds, west, bottom, east, top)
                    if win is None or win.width <= 0 or win.height <= 0:
                        continue
                    arr = ds.read(1, window=win, out_dtype="float32")
                    ok = np.isfinite(arr)
                    if nd is not None and np.isfinite(nd):
                        ok &= arr != np.float32(nd)
                    v0 = np.where(ok, arr, 0.0).astype(np.float32)
                    w1 = ok.astype(np.float32)
                    del arr, ok
                    stf = ds.window_transform(win)
                    dtf = from_origin(west, top, grid.res, grid.res)
                    num = np.zeros((r1 - r0, seg_w), dtype=np.float32)
                    den = np.zeros((r1 - r0, seg_w), dtype=np.float32)
                    for srcarr, dst in ((v0, num), (w1, den)):
                        reproject(
                            source=srcarr, destination=dst, src_transform=stf, src_crs="EPSG:4326",
                            dst_transform=dtf, dst_crs="EPSG:4326", resampling=method, init_dest_nodata=False,
                            num_threads=4,
                        )
                    with np.errstate(invalid="ignore", divide="ignore"):
                        val = np.where(den > 1e-6, num / den, np.nan).astype(np.float32)
                    view = out[r0:r1, c0:c1]
                    fill = np.isnan(view) & np.isfinite(val)
                    view[fill] = val[fill]
        if log:
            log(f"    read {Path(src).name}")
    return out


def write_raster(path: Path, array: np.ndarray, grid: Grid, nodata=np.nan, descriptions: Iterable[str] | None = None) -> None:
    """Write a 2-D or 3-D (bands first) array as a tiled, compressed GeoTIFF on the grid."""
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = array if array.ndim == 3 else array[None]
    float_kind = arr.dtype.kind == "f"
    profile = dict(
        driver="GTiff", height=grid.height, width=grid.width, count=arr.shape[0], dtype=arr.dtype,
        crs="EPSG:4326", transform=grid.transform, nodata=nodata, compress="deflate",
        predictor=3 if float_kind else 2, tiled=True, blockxsize=256, blockysize=256, BIGTIFF="IF_SAFER",
    )
    with rasterio.open(path, "w", **profile) as dst:
        for i in range(arr.shape[0]):
            dst.write(arr[i], i + 1)
        if descriptions:
            for i, d in enumerate(descriptions):
                dst.set_band_description(i + 1, d)
