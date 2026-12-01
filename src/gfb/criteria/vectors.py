"""Vector layers of Command 8: protected areas by IUCN group, lakes, rivers, roads and transmission lines.

Everything is returned in the longitudes of the national grid (0-360 for Russia). Sources are located through the
manifests (D-19); there is no fallback.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Iterator, List, Sequence, Tuple

import numpy as np
import pyogrio
import shapely
import yaml
from rasterio import features

from gfb.core.schemas import Settings
from gfb.criteria import core as C
from gfb.criteria.fine import to_grid_longitudes
from gfb.harmonize.grid import Grid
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


# ---------------------------------------------------------------------------------------------------------------
# Coverage report, scenario filters and indicative gate (G15-S7; D-31, D-66 (h), (o), (q))
# ---------------------------------------------------------------------------------------------------------------

COVERAGE_CONFIG = wdpa.REPO / "config" / "protected_coverage.yaml"
_LEVELS = ("low", "central", "high")


class CoverageError(Exception):
    """The coverage configuration breaks a rule (a missing level, a blocked level enabled, an unknown scenario)."""


def load_coverage_config(path: Path = COVERAGE_CONFIG) -> dict:
    """The coverage configuration, validated. A blocked level (China high, OQ-42) with a value is an error."""
    cfg = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    land = cfg["official_coverage"]["land_pct"]
    for iso, levels in land.items():
        if set(levels) != set(_LEVELS):
            raise CoverageError(f"{iso}: the official coverage needs exactly the levels {', '.join(_LEVELS)}")
    for iso, blocked in cfg["blocked_levels"].items():
        for level, info in blocked.items():
            if iso not in land or level not in land[iso]:
                raise CoverageError(f"blocked level {iso} {level} has no entry in land_pct")
            if land[iso][level] is not None:
                raise CoverageError(f"{iso} {level} is blocked by {info['question']}: it must stay null and is never run")
    return cfg


def scenario_rule(cov: dict, scenario: str) -> dict:
    """Filters of a D-31 scenario (``central``, ``permissive`` or ``restrictive``)."""
    rules = cov["scenarios"]
    if scenario not in rules:
        raise CoverageError(f"unknown protected scenario {scenario!r}; known: {', '.join(rules)}")
    rule = dict(rules[scenario])
    groups = rule.get("iucn_groups")
    unknown = [] if groups is None else [g for g in groups if g not in WDPA_GROUPS]
    if unknown:
        raise CoverageError(f"scenario {scenario}: unknown IUCN group(s) {unknown}")
    return rule


def variants_for(iso: str) -> list[str]:
    """Variants of D-66 (q) that apply to ``iso``, in the order of ``wdpa.VARIANTS``; the base is not one of them."""
    return [v for v in wdpa.VARIANTS if v != wdpa.BASE and wdpa.VARIANT_COUNTRY.get(v, iso) == iso]


def country_gate(cov: dict, iso: str, computed_pct: float, computed_with_oecm_pct: float | None = None) -> dict:
    """The indicative gate (D-66 (o)) of ``iso``: official values and blocked levels come from the configuration."""
    official = cov["official_coverage"]
    if iso not in official["land_pct"]:
        raise CoverageError(f"no official coverage for {iso}")
    blocked = {level: info["question"] for level, info in cov["blocked_levels"].get(iso, {}).items()}
    return C.indicative_gate(computed_pct, official["land_pct"][iso], official["label"], blocked,
                             computed_with_oecm_pct, official["land_pct_with_oecm"].get(iso))


def variant_coverage(iso: str, source: wdpa.Source, variant: str, boundary: Iterable, convention: str,
                     resolution_deg: float, wdpa_cfg: dict | None = None, work_dir: Path | None = None,
                     batch_vertices: int = 1_000_000) -> dict:
    """Terrestrial protected-area cover of one reader variant, read from the pinned zip, no geometry kept.

    The sites are burned (cell centre) into two boolean masks on a grid of ``resolution_deg`` over the boundary:
    every site, and the sites of the hard group (IUCN Ia, Ib, II; the permissive scenario). Only the part inside
    ``boundary`` counts. Cell areas are geodesic. This is one boolean pass, not the fine rasters of the pipeline;
    the bias is that of a cell-centre burn at that resolution (small sites under a cell can be lost or enlarged)."""
    cfg = wdpa_cfg or wdpa.load_config()
    boundary = list(boundary)
    parts = [p for p in (polygonal(g) for g in boundary) if p is not None]
    if not parts:
        raise CoverageError(f"{iso}: the boundary holds no polygon")
    parts = to_grid_longitudes(parts, convention)
    minx, miny, maxx, maxy = (float(v) for v in shapely.total_bounds(parts))
    res = float(resolution_deg)
    west, north = math.floor(minx / res + 1e-9) * res, math.ceil(maxy / res - 1e-9) * res
    grid = Grid(west, north, res, math.ceil((north - miny) / res - 1e-9), math.ceil((maxx - west) / res - 1e-9), convention)
    shape, transform = grid.shape, grid.transform
    inside = features.rasterize([(p, 1) for p in parts], out_shape=shape, transform=transform, fill=0, dtype="uint8")
    covered = np.zeros(shape, dtype=np.uint8)
    hard = np.zeros(shape, dtype=np.uint8)
    pending: dict = {"all": [], "hard": [], "vertices": 0}

    def flush() -> None:
        for key, out in (("all", covered), ("hard", hard)):
            if pending[key]:
                features.rasterize([(g, 1) for g in pending[key]], out=out, transform=transform, default_value=1)
                pending[key] = []
        pending["vertices"] = 0

    def take(site: int, geometry, category: object) -> None:
        g = polygonal(geometry)
        if g is None:
            raise wdpa.WdpaError(f"{iso} site {site}: no polygon is left after the geometry repair")
        g = to_grid_longitudes([g], convention)[0]
        pending["all"].append(g)
        if wdpa_group(category) == "hard":
            pending["hard"].append(g)
        pending["vertices"] += int(shapely.get_num_coordinates(g))
        if pending["vertices"] >= batch_vertices:
            flush()

    read = wdpa.read_sites(cfg, source, take, variant=variant, boundary=boundary, work_dir=work_dir)
    flush()
    rows = grid.row_area_km2().astype(np.float64)

    def area(mask: np.ndarray) -> float:
        return float((mask.sum(axis=1, dtype=np.int64) * rows).sum())

    country_km2 = area(inside)
    cov_km2, hard_km2 = area(covered & inside), area(hard & inside)
    outside = read.pop("outside_boundary", None)
    read["outside_boundary"] = None if outside is None else {"sites": len(outside["site_ids"]),
                                                              "included_sites": len(outside["included_site_ids"])}
    return {"variant": variant, "resolution_deg": res, "grid": {"height": shape[0], "width": shape[1]},
            "country_km2": country_km2, "covered_km2": cov_km2, "hard_km2": hard_km2,
            "pct": 100.0 * cov_km2 / country_km2, "hard_pct": 100.0 * hard_km2 / country_km2,
            "sites_included": read["included"]["sites"], "read": read}


def coverage_by_variant(iso: str, source: wdpa.Source, boundary: Iterable, convention: str, cov: dict,
                        wdpa_cfg: dict | None = None, work_dir: Path | None = None,
                        log: Callable[[str], None] = print) -> dict:
    """Base and every variant of D-66 (q) for ``iso``, plus the indicative gate (D-66 (o)).

    The variants are reported only: each carries its difference to the base in percentage points and none is
    ever the base. The permissive share is the hard-group share of the base."""
    boundary = list(boundary)
    res = cov["coverage_resolution_deg"][cov["coverage_resolution_use"]]
    log(f"-- {iso} coverage, base (release {source.release}, resolution {res} deg)")
    base = variant_coverage(iso, source, wdpa.BASE, boundary, convention, res, wdpa_cfg, work_dir)
    variants: dict = {}
    for name in variants_for(iso):
        log(f"-- {iso} coverage, variant {name}")
        r = variant_coverage(iso, source, name, boundary, convention, res, wdpa_cfg, work_dir)
        r["delta_pp"] = r["pct"] - base["pct"]
        r["role"] = "reported only, never the base"
        variants[name] = r
    gate = country_gate(cov, iso, base["pct"], variants["with_oecm"]["pct"])
    return {"iso3": iso, "release": source.release, "label": cov["official_coverage"]["label"],
            "resolution_deg": res, "base": base, "permissive_pct": base["hard_pct"], "variants": variants, "gate": gate}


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
