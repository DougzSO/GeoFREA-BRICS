"""Reader of the protected-area zips of one release (D-63, D-66 and its two amendments).

Each country zip is pinned by the SHA-256 of the release marks in the data root: a missing country, a missing
file or a different hash is an error. The zips are validated and read by the acquisition module, in batches and
with the parts streamed to a temporary folder (``acquisition.lowmem``). The rules are in ``config/wdpa.yaml``.

The base holds the protected areas whose status counts; the variants of D-66 (q) are selected by ``variant`` and
are for reporting only. No site is filtered by its position against the boundary: sites outside it are reported.
"""

from __future__ import annotations

import csv
import math
import re
import shutil
import tempfile
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import numpy as np
import shapely
import yaml
from pyproj import Geod
from shapely.affinity import translate
from shapely.errors import GEOSException
from shapely.geometry import MultiPolygon, Polygon, box

from gfb.acquisition import acquire as aq
from gfb.acquisition import http as net
from gfb.acquisition import lowmem
from gfb.io.layers import LayerError

REPO = Path(__file__).resolve().parents[3]
BASE = "base"
VARIANTS = (BASE, "with_proposed", "ind_with_eco_sensitive", "with_oecm", "bra_without_point_circles",
            "with_mab_point_circles", "ind_without_forest_law")          # D-66 (q)
VARIANT_COUNTRY = {"ind_with_eco_sensitive": "IND", "ind_without_forest_law": "IND",
                   "bra_without_point_circles": "BRA"}
LAYERS = ("polygons", "points")
_GEOD = Geod(ellps="WGS84")


class WdpaError(LayerError):
    """The pinned release is missing or changed, or a feature falls outside the rules."""


def load_config(path: Path = REPO / "config" / "wdpa.yaml") -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


# --------------------------------------------------------------------------------------
# Pinned source
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Source:
    iso3: str
    release: str
    path: Path
    relative: str        # path relative to the data root, as in the release marks
    sha256: str
    bytes: int


def release_source(cfg: dict, data_root: Path, iso3: str) -> Source:
    """The zip of ``iso3``, checked against the release marks (D-66 (d) and (f))."""
    marks = Path(data_root) / cfg["marks_manifest"]
    if not marks.is_file():
        raise WdpaError(f"WDPA release marks not found: {marks}")
    with open(marks, encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r.get("iso") == iso3]
    if not rows:
        raise WdpaError(f"WDPA release marks hold no row for {iso3}: {marks.name}")
    if len(rows) > 1:
        raise WdpaError(f"WDPA release marks hold {len(rows)} rows for {iso3}: {marks.name}")
    row = rows[0]
    if row.get("release") != cfg["release"]:
        raise WdpaError(f"{iso3}: the marks state release {row.get('release')!r}, expected {cfg['release']}")
    relative = PurePosixPath(row.get("zip_path") or "")
    folder = PurePosixPath(cfg["zip_dir"])
    if ".." in relative.parts or relative.parts[:len(folder.parts)] != folder.parts:
        raise WdpaError(f"{iso3}: {relative} is outside the release layout {folder}/")
    path = Path(data_root) / relative
    if not path.is_file():
        raise WdpaError(f"{iso3}: WDPA zip not found: {relative}")
    size = path.stat().st_size
    if str(size) != row.get("zip_bytes"):
        raise WdpaError(f"{iso3}: size differs from the release marks: {relative}")
    digest = net.sha256_file(path)
    if digest != row.get("zip_sha256"):
        raise WdpaError(f"{iso3}: sha256 differs from the release marks: {relative}")
    return Source(iso3, cfg["release"], path, relative.as_posix(), digest, size)


def check_single_release(cfg: dict, data_root: Path) -> list[Source]:
    """One release for the five countries (D-63): every country present, no other country, one release label and
    one internal label in the marks, and every zip matching its size and SHA-256. Any difference is an error."""
    countries = list(cfg["countries"])
    sources = [release_source(cfg, data_root, iso) for iso in countries]       # also raises on a missing row
    marks = Path(data_root) / cfg["marks_manifest"]
    with open(marks, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    outside = sorted({r.get("iso") for r in rows} - set(countries))
    if outside:
        raise WdpaError(f"WDPA release marks hold countries outside the five: {', '.join(map(str, outside))}")
    if rows and "zip_internal_release" not in rows[0]:
        raise WdpaError(f"WDPA release marks lack the column zip_internal_release: {marks.name}")
    for row in rows:
        if row["zip_internal_release"] != cfg["internal_release"]:
            raise WdpaError(f"{row['iso']}: the zip states release {row['zip_internal_release']!r}, "
                            f"expected {cfg['internal_release']}")
    return sources


# --------------------------------------------------------------------------------------
# Geodesic circle of a point with area
# --------------------------------------------------------------------------------------


def geodesic_circle(lon: float, lat: float, area_km2: float, vertices: int):
    """Polygon around (lon, lat) on WGS84 whose geodesic area is ``area_km2``; split at +/-180 when it crosses.

    The common radius of the vertices is solved by rescaling. A circle that reaches a pole is an error.
    """
    to_pole = _GEOD.inv(lon, lat, lon, math.copysign(90.0, lat))[2]
    azimuths = np.linspace(360.0, 0.0, vertices, endpoint=False)
    start_lon, start_lat = np.full(vertices, lon), np.full(vertices, lat)
    radius = math.sqrt(area_km2 * 1e6 / math.pi)
    for _ in range(5):
        if radius >= to_pole:
            raise WdpaError(f"a circle of {area_km2:g} km2 at latitude {lat:g} reaches a pole; not handled")
        lons, lats, _back = _GEOD.fwd(start_lon, start_lat, azimuths, np.full(vertices, radius))
        got = abs(_GEOD.polygon_area_perimeter(lons, lats)[0])
        if abs(got / (area_km2 * 1e6) - 1.0) < 1e-9:
            break
        radius *= math.sqrt(area_km2 * 1e6 / got)
    unwrapped = lon + (np.asarray(lons) - lon + 180.0) % 360.0 - 180.0
    circle = Polygon(np.column_stack([unwrapped, lats]))
    if unwrapped.min() >= -180.0 and unwrapped.max() <= 180.0:
        return circle
    pieces = []
    for shift in (-360.0, 0.0, 360.0):
        cut = circle.intersection(box(-180.0 + shift, -90.0, 180.0 + shift, 90.0))
        pieces += [translate(p, xoff=-shift) for p in shapely.get_parts(cut) if p.geom_type == "Polygon" and p.area > 0]
    return MultiPolygon(pieces) if len(pieces) > 1 else pieces[0]


# --------------------------------------------------------------------------------------
# Rules
# --------------------------------------------------------------------------------------


def _check_values(record: dict, iso3: str, cfg: dict) -> None:
    """Every feature, included or not, must hold values that the rules name."""
    site = record["site_id"]
    status, mab, india = cfg["status"], cfg["mab"], cfg["india"]
    if record["legal_status"] not in (*status["counted"], status["proposed"], status["not_reported"]):
        raise WdpaError(f"{iso3} site {site}: status {record['legal_status']!r} is named by no rule")
    if record["site_type"] not in cfg["site_types"].values():
        raise WdpaError(f"{iso3} site {site}: site type {record['site_type']!r} is named by no rule")
    guards = [(mab["guard_pattern"], mab["designations"])]
    if iso3 == "IND":
        guards.append((india["eco_sensitive_guard_pattern"], india["eco_sensitive"]))
    for pattern, listed in guards:
        text = str(record["desig_eng"] or "")
        if text not in listed and re.search(pattern, text):
            raise WdpaError(f"{iso3} site {site}: unlisted designation {text!r} matches {pattern!r}")


def _has_area(record: dict) -> bool:
    area = record["rep_area"]
    return area is not None and math.isfinite(area) and area > 0


def exclusion(record: dict, layer: str, iso3: str, variant: str, cfg: dict) -> str | None:
    """The first rule that leaves the feature out, or None when it enters (D-66 (g) to (q))."""
    status, kinds = cfg["status"], cfg["site_types"]
    designation = record["desig_eng"]
    if record["legal_status"] == status["not_reported"]:
        return "not_reported"
    if record["legal_status"] == status["proposed"] and variant != "with_proposed":
        return "proposed"
    oecm = record["site_type"] == kinds["oecm"]
    biosphere = designation in cfg["mab"]["designations"] and not oecm
    if biosphere:
        if not (layer == "points" and variant == "with_mab_point_circles"):
            return "mab"
    elif oecm and variant != "with_oecm":
        return "oecm"
    if iso3 == "IND":
        if designation in cfg["india"]["eco_sensitive"] and variant != "ind_with_eco_sensitive":
            return "eco_sensitive"
        if designation in cfg["india"]["forest_law"] and variant == "ind_without_forest_law":
            return "forest_law"
    if layer == "points":
        if not _has_area(record):
            return "point_without_area"
        if variant == "bra_without_point_circles":
            return "point_circle_removed"
    return None


def _one_point(geometry, iso3: str, site: int) -> tuple[float, float]:
    xy = shapely.get_coordinates(geometry)
    if geometry.geom_type not in ("Point", "MultiPoint") or len(xy) != 1:
        raise WdpaError(f"{iso3} site {site}: a point feature must hold one point, found "
                        f"{geometry.geom_type} with {len(xy)}")
    return float(xy[0, 0]), float(xy[0, 1])


class _Boundary:
    """Whether geometries touch any part of the boundary."""

    def __init__(self, parts: Iterable):
        self.parts = [p if p.is_valid else shapely.make_valid(p) for p in parts]
        for p in self.parts:
            shapely.prepare(p)

    def touches(self, geometry) -> bool:
        try:
            return any(bool(shapely.intersects(p, geometry)) for p in self.parts)
        except GEOSException:
            repaired = shapely.make_valid(geometry)
            return any(bool(shapely.intersects(p, repaired)) for p in self.parts)


# --------------------------------------------------------------------------------------
# Reading
# --------------------------------------------------------------------------------------


class _Run:
    """What ``lowmem.ZipStore`` asks of a run: a folder, a batch size, a streamed copy and a checkpoint."""

    def __init__(self, folder: Path, batch: int, chunk: int, checkpoint: Callable[[], None]):
        self.folder, self.batch, self.chunk, self.checkpoint = folder, batch, chunk, checkpoint

    def copy(self, source, dest: Path) -> None:
        with open(dest, "wb") as out:
            shutil.copyfileobj(source, out, self.chunk)
        self.checkpoint()


def read_sites(cfg: dict, source: Source, take: Callable[[int, object, object], None], variant: str = BASE,
               boundary: Iterable | None = None, work_dir: Path | None = None, batch_features: int | None = None,
               checkpoint: Callable[[], None] | None = None) -> dict:
    """Read the zip and hand every feature that enters to ``take(site_id, geometry, iucn_category)``.

    Polygons are handed over as read (they may be invalid); a point with area arrives as its geodesic circle.
    ``boundary`` (polygons in -180..180) only adds the report of the sites that do not touch it. Temporary files
    go to a new folder under ``work_dir`` (the system temporary folder by default) and are removed. Returns the
    counts by rule.
    """
    iso3 = source.iso3
    if variant not in VARIANTS:
        raise WdpaError(f"unknown variant {variant!r}; known: {', '.join(VARIANTS)}")
    if VARIANT_COUNTRY.get(variant, iso3) != iso3:
        raise WdpaError(f"variant {variant} applies to {VARIANT_COUNTRY[variant]} only, not to {iso3}")
    acquisition = aq.load_config()
    reading = acquisition["low_memory"]
    batch = batch_features or reading["batch_features"][reading["use"]]
    vertices = cfg["circle"]["vertices"][cfg["circle"]["use"]]
    columns = cfg["columns"]
    frontier = None if boundary is None else _Boundary(boundary)

    read, included, status = Counter(), Counter(), Counter()
    with_area = Counter()
    excluded: dict[str, Counter] = defaultdict(Counter)
    excluded_sites: dict[str, set] = defaultdict(set)
    sites, included_sites, inside = set(), set(), set()
    biosphere, biosphere_polygon_sites = Counter(), set()

    def handle(records: list[dict]) -> None:
        for r in records:
            layer = r["layer"]
            absent = [column for key, column in columns.items() if key not in r]
            if absent:
                raise WdpaError(f"{iso3}: the {layer} layer lacks the column(s) {', '.join(absent)}")
            site = int(r["site_id"])
            geometry = r["geometry"]
            if r.get("geometry_error") or geometry is None or geometry.is_empty:
                raise WdpaError(f"{iso3} site {site}: unreadable or empty geometry in the {layer} layer")
            _check_values(r, iso3, cfg)
            read[layer] += 1
            sites.add(site)
            status[f"{layer}|{r['legal_status']}"] += 1
            lonlat = _one_point(geometry, iso3, site) if layer == "points" else None
            if layer == "points":
                with_area[_has_area(r)] += 1
            if r["desig_eng"] in cfg["mab"]["designations"] and r["site_type"] != cfg["site_types"]["oecm"]:
                biosphere[layer] += 1
                if layer == "polygons":
                    biosphere_polygon_sites.add(site)
            if frontier is not None and site not in inside and frontier.touches(geometry):
                inside.add(site)
            rule = exclusion(r, layer, iso3, variant, cfg)
            if rule is not None:
                excluded[rule][layer] += 1
                excluded_sites[rule].add(site)
                continue
            if lonlat is not None:
                geometry = geodesic_circle(*lonlat, float(r["rep_area"]), vertices)
            included[layer] += 1
            included_sites.add(site)
            take(site, geometry, r["iucn_category"])

    if work_dir is not None:
        Path(work_dir).mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"gfb_wdpa_{iso3}_", dir=work_dir, ignore_cleanup_errors=True) as tmp:
        run = _Run(Path(tmp), batch, reading["stream_chunk_bytes"], checkpoint or (lambda: None))
        aq.read_site_zip(source.path, acquisition, iso3, source.release, lowmem.ZipStore(run, handle, columns))

    outside = sites - inside
    return {
        "iso3": iso3, "release": source.release, "variant": variant,
        "zip": {"path": source.relative, "sha256": source.sha256, "bytes": source.bytes},
        "features_read": {layer: read[layer] for layer in LAYERS}, "sites_read": len(sites),
        "status": dict(sorted(status.items())),
        "points": {"read": read["points"], "with_area": with_area[True], "without_area": with_area[False]},
        "mab_non_oecm": {"polygons": biosphere["polygons"], "points": biosphere["points"],
                         "polygon_sites": len(biosphere_polygon_sites)},
        "excluded": {rule: {**{layer: n[layer] for layer in LAYERS}, "sites": len(excluded_sites[rule])}
                     for rule, n in sorted(excluded.items())},
        "included": {**{layer: included[layer] for layer in LAYERS}, "sites": len(included_sites)},
        "outside_boundary": None if frontier is None else {
            "site_ids": sorted(outside), "included_site_ids": sorted(outside & included_sites)},
    }
