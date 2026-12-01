"""Vector layers of Command 8: protected areas by IUCN group, lakes, rivers, roads and transmission lines.

Everything is returned in the longitudes of the national grid (0-360 for Russia). Sources are located through the
manifests (D-19); there is no fallback.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Iterator, List, Sequence, Tuple

import numpy as np
import pyogrio
import shapely

from gfb.core.schemas import Settings
from gfb.criteria.fine import to_grid_longitudes
from gfb.io import layers as L
from gfb.io import registry as R
from gfb.io import wdpa

# Protected-area groups, ordered from the least to the most restrictive (the later group wins where polygons
# overlap, see fine.polygon_class_fractions). D-18: Ia, Ib and II are the hard group.
WDPA_GROUPS: Tuple[str, ...] = ("not_applicable", "not_reported", "iucn_vi", "iucn_v", "iucn_iv", "iucn_iii", "hard")
WDPA_CODES: Tuple[int, ...] = tuple(range(1, len(WDPA_GROUPS) + 1))
_CAT_TO_GROUP = {
    "ia": "hard", "ib": "hard", "ii": "hard", "iii": "iucn_iii", "iv": "iucn_iv", "v": "iucn_v", "vi": "iucn_vi",
    "not reported": "not_reported", "not assigned": "not_reported", "not applicable": "not_applicable",
}


def wdpa_group(cat: object) -> str:
    """Group of an IUCN_CAT value; unknown or empty values are treated as ``not_reported`` (OQ-02)."""
    return _CAT_TO_GROUP.get(str(cat).strip().lower(), "not_reported")


def polygonal(g):
    """Valid polygonal version of ``g`` (empty if nothing polygonal is left). ``make_valid`` can return a
    collection that mixes polygons with lines and points, or fail on a degenerate ring; both cases are handled
    (the failure falls back to ``buffer(0)``)."""
    if g is None or g.is_empty:
        return None
    if not g.is_valid:
        try:
            g = shapely.make_valid(g)
        except shapely.errors.GEOSException:
            g = g.buffer(0)
    if g.geom_type == "GeometryCollection":
        parts = [x for x in g.geoms if x.geom_type in ("Polygon", "MultiPolygon") and not x.is_empty]
        g = shapely.union_all(parts) if parts else None
    elif g.geom_type not in ("Polygon", "MultiPolygon"):
        g = None
    return None if g is None or g.is_empty else g


def load_wdpa_items(settings: Settings, iso: str, convention: str, variant: str = wdpa.BASE,
                    source: wdpa.Source | None = None, work_dir: Path | None = None,
                    report: dict | None = None) -> tuple[list[tuple[object, int]], dict[str, int]]:
    """``[(polygon, group_code)]`` for the country, plus counts by group, from the zip pinned by the release marks
    (D-63, D-66; ``gfb.io.wdpa``). A point with area enters as its circle. ``variant`` is one of D-66 (q).

    A ``report`` dict receives the counts by rule, including the sites outside the national boundary."""
    cfg = wdpa.load_config()
    source = source or wdpa.release_source(cfg, settings.paths.data_root, iso)
    geoms: list = []
    groups: list[str] = []

    def take(site: int, geometry, category: object) -> None:
        g = polygonal(geometry)
        if g is None:
            raise wdpa.WdpaError(f"{iso} site {site}: no polygon is left after the geometry repair")
        geoms.append(g)
        groups.append(wdpa_group(category))

    boundary = None if report is None else L.country_boundary(settings, iso).geometry
    counted = wdpa.read_sites(cfg, source, take, variant=variant, boundary=boundary, work_dir=work_dir)
    if report is not None:
        report.update(counted)
    geoms = to_grid_longitudes(geoms, convention)
    code = dict(zip(WDPA_GROUPS, WDPA_CODES, strict=True))
    items = [(g, code[k]) for g, k in zip(geoms, groups, strict=True)]
    return items, dict(Counter(groups).most_common())


def _bbox_list(settings: Settings, iso: str) -> List[Tuple[float, float, float, float]]:
    """Boxes (in -180..180) used to filter global sources; Russia crosses 180, so it gets two boxes."""
    geom = L.country_boundary(settings, iso).geometry.union_all()
    minx, miny, maxx, maxy = geom.bounds
    if iso == "RUS":
        return [(0.0, miny, 180.0, maxy), (-180.0, miny, -150.0, maxy)]
    return [(minx, miny, maxx, maxy)]


def _read_global(path, boxes, convention: str, keep_types: Sequence[str]):
    frames = []
    for b in boxes:
        df = pyogrio.read_dataframe(path, bbox=b, columns=[])
        frames.append(df)
    geoms: List = []
    for df in frames:
        geoms += [g for g in df.geometry.values if g is not None and not g.is_empty and g.geom_type in keep_types]
    return to_grid_longitudes(geoms, convention)


def load_lakes(settings: Settings, iso: str, convention: str) -> List:
    """HydroLAKES polygons (lakes and reservoirs) intersecting the country box."""
    path = [p for p in R.registered_files(settings, "hydrolakes", "GLOBAL") if p.suffix.lower() == ".shp"][0]
    geoms = _read_global(path, _bbox_list(settings, iso), convention, ("Polygon", "MultiPolygon"))
    return [v for v in (polygonal(g) for g in geoms) if v is not None]


def load_rivers(settings: Settings, iso: str, convention: str) -> List:
    """HydroRIVERS lines intersecting the country box."""
    path = [p for p in R.registered_files(settings, "hydrorivers", "GLOBAL") if p.suffix.lower() == ".shp"][0]
    return _read_global(path, _bbox_list(settings, iso), convention, ("LineString", "MultiLineString"))


def _overlaps_any(geoms: np.ndarray, boxes: Sequence[Tuple[float, float, float, float]]) -> np.ndarray:
    b = shapely.bounds(geoms)  # (n, 4): minx, miny, maxx, maxy
    keep = np.zeros(len(geoms), dtype=bool)
    for x0, y0, x1, y1 in boxes:
        keep |= (b[:, 0] <= x1) & (b[:, 2] >= x0) & (b[:, 1] <= y1) & (b[:, 3] >= y0)
    return keep


def iter_road_chunks(settings: Settings, iso: str, convention: str, chunk: int = 250_000) -> Iterator[List]:
    """GRIP4 road lines of the country's regions in chunks of ``chunk`` features (D-05).

    The shapefiles are read by consecutive feature ids (constant time per chunk) and filtered by the country
    box afterwards: ``skip_features`` with a ``bbox`` makes GDAL rescan the file from the start for every chunk,
    which is quadratic and took hours for China.
    """
    rs = L.road_sources(settings, iso)
    boxes = _bbox_list(settings, iso)
    for shp in rs.paths:
        n = pyogrio.read_info(shp)["features"]
        for start in range(0, n, chunk):
            df = pyogrio.read_dataframe(shp, columns=[], fids=np.arange(start, min(n, start + chunk)))
            arr = np.array([g for g in df.geometry.values], dtype=object)
            ok = np.array([g is not None and not g.is_empty for g in arr], dtype=bool)
            arr = arr[ok]
            if len(arr) == 0:
                continue
            geoms = list(arr[_overlaps_any(arr, boxes)])
            if geoms:
                yield to_grid_longitudes(geoms, convention)


def iter_grid_chunks(settings: Settings, iso: str, convention: str, chunk: int = 250_000) -> Iterator[List]:
    """OSM transmission lines (registered file of the country)."""
    path = R.registered_files(settings, "osm_transmission_grid", iso)[0]
    start = 0
    while True:
        df = pyogrio.read_dataframe(path, columns=[], skip_features=start, max_features=chunk)
        if len(df) == 0:
            break
        geoms = [g for g in df.geometry.values if g is not None and not g.is_empty and "Line" in g.geom_type]
        yield to_grid_longitudes(geoms, convention)
        start += chunk
