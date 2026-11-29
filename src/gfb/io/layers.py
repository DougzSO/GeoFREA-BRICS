"""Layer loaders with explicit sources and no silent fallback (decisions D-04, D-05, D-06).

* WDPA: all parts ``shp_0..shp_n`` are read and merged (source A read only the first one).
* Roads: GRIP4 only. The country -> region mapping is explicit in ``config/grip_regions.yaml``;
  a country without a mapping, a missing region file or insufficient coverage raises ``LayerError``.
  There is no OSM fallback.
* GEM Global Integrated Power Tracker: workbook reader with column and country checks.

Where a layer is read from (``raw`` or ``raw_new``) is an explicit setting, never an implicit
precedence.
"""

from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import geopandas as gpd
import pandas as pd
import pyogrio
import yaml
from shapely.geometry import box
from shapely.ops import unary_union

from gfb.core.geodesy import equal_area_polygon_km2
from gfb.core.schemas import Settings

log = logging.getLogger("gfb.io.layers")


class LayerError(Exception):
    """A layer is missing, incomplete or inconsistent."""


def resolve_from_manifest(settings: Settings, layer: str, country: Optional[str] = None) -> Path:
    """Path of a locally reused file, read from ``manifests/local_reuse.csv`` (D-19, nothing is copied).

    Only rows whose status starts with ``reuso local`` count. The first existing file whose size and
    sha256 match the registry is returned; a missing manifest, no candidate or a hash mismatch raises
    ``LayerError`` (no silent fallback).
    """
    mf = settings.data_dir("manifests") / "local_reuse.csv"
    if not mf.is_file():
        raise LayerError(f"local reuse manifest not found: {mf} (run Command 6a)")
    df = pd.read_csv(mf, dtype=str).fillna("")
    rows = df[(df["layer"] == layer) & df["status"].str.startswith("reuso local")]
    if country is not None:
        rows = rows[rows["country"] == country]
    if rows.empty:
        raise LayerError(f"no 'reuso local' entry for layer {layer!r} in {mf}")
    problems = []
    for _, r in rows.iterrows():
        f = Path(r["path"])
        if not f.is_file():
            problems.append(f"{f}: missing")
            continue
        if f.stat().st_size != int(r["bytes"]):
            problems.append(f"{f}: size differs from the registry")
            continue
        h = hashlib.sha256()
        with open(f, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        if h.hexdigest() != r["sha256"]:
            problems.append(f"{f}: sha256 differs from the registry")
            continue
        return f
    raise LayerError(f"no valid copy of {layer!r}: " + "; ".join(problems))


def source_root(settings: Settings, source: str) -> Path:
    if source == "raw":
        return settings.paths.raw_root
    if source == "raw_new":
        return settings.data_dir("raw_new")
    if source == "manifest":
        raise LayerError("source 'manifest' has no root: use resolve_from_manifest")
    raise LayerError(f"unknown layer source {source!r}")


# --------------------------------------------------------------------------------------
# National boundary (GADM level 0; always read from the shared raw root)
# --------------------------------------------------------------------------------------


def country_boundary(settings: Settings, iso3: str) -> gpd.GeoDataFrame:
    c = settings.country(iso3)
    shp = settings.paths.raw_root / "countries_borders" / c.name / f"gadm41_{iso3}_0.shp"
    if not shp.is_file():
        raise LayerError(f"national boundary not found: {shp}")
    return pyogrio.read_dataframe(shp)


# --------------------------------------------------------------------------------------
# WDPA
# --------------------------------------------------------------------------------------

_PART_RE = re.compile(r"^shp_(\d+)$")


def _wdpa_base(settings: Settings, iso3: str) -> Path:
    c = settings.country(iso3)
    root = source_root(settings, settings.layer_sources.wdpa)
    return root / "protected_areas" / c.name if settings.layer_sources.wdpa == "raw" else root / "wdpa" / iso3


def wdpa_part_files(settings: Settings, iso3: str) -> List[Path]:
    """Polygon shapefiles of every WDPA part of the country, ordered by part number."""
    base = _wdpa_base(settings, iso3)
    if not base.is_dir():
        raise LayerError(f"WDPA folder not found for {iso3}: {base}")
    incomplete = [p for p in base.rglob("*") if "incomplete" in p.name.lower()]
    if incomplete:
        raise LayerError(
            f"WDPA for {iso3} has marker(s) of an incomplete download: "
            + ", ".join(p.name for p in incomplete[:3])
        )
    part_dirs = sorted(
        (d for d in base.iterdir() if d.is_dir() and _PART_RE.match(d.name)),
        key=lambda d: int(_PART_RE.match(d.name).group(1)),  # type: ignore[union-attr]
    )
    files: List[Path] = []
    for d in part_dirs:
        found = sorted(d.glob("*polygons.shp"))
        if len(found) != 1:
            raise LayerError(f"expected exactly one *polygons.shp in {d}, found {len(found)}")
        files.append(found[0])
    direct = sorted(base.glob("*polygons.shp"))
    if files and direct:
        raise LayerError(f"ambiguous WDPA layout for {iso3}: parts in shp_* and a shapefile in {base}")
    if not files:
        files = direct
    if not files:
        raise LayerError(f"no WDPA polygon shapefile found for {iso3} under {base}")
    return files


@dataclass(frozen=True)
class WdpaLoad:
    data: pd.DataFrame  # GeoDataFrame when geometry was read
    parts: Tuple[Tuple[str, int], ...]  # (file name, rows read) per part
    n_union: int
    n_duplicates_dropped: int


def load_wdpa(
    settings: Settings,
    iso3: str,
    columns: Optional[Sequence[str]] = None,
    read_geometry: bool = True,
) -> WdpaLoad:
    """Union of all WDPA parts.

    The polygon key is ``SITE_PID`` (for example ``209777_1``). ``SITE_ID`` is NOT unique: a
    protected area made of several polygons repeats it (RUS has such sites). A row repeated across
    parts (same ``SITE_PID``) is kept once and counted in ``n_duplicates_dropped``; a warning is
    logged when that count is not zero. ``SITE_ID`` and ``SITE_PID`` are always returned."""
    files = wdpa_part_files(settings, iso3)
    cols = list(dict.fromkeys(["SITE_ID", "SITE_PID", *(columns or [])]))
    frames: List[pd.DataFrame] = []
    parts: List[Tuple[str, int]] = []
    crs = None
    for f in files:
        df = pyogrio.read_dataframe(f, columns=cols, read_geometry=read_geometry)
        if read_geometry:
            if crs is None:
                crs = df.crs
            elif df.crs != crs:
                raise LayerError(f"WDPA parts of {iso3} have different CRS: {df.crs} vs {crs}")
        frames.append(df)
        parts.append((f.name, len(df)))
    merged = pd.concat(frames, ignore_index=True)
    n_total = len(merged)
    merged = merged.drop_duplicates(subset="SITE_PID", keep="first").reset_index(drop=True)
    dropped = n_total - len(merged)
    if dropped:
        log.warning("WDPA %s: %d duplicated SITE_PID dropped across parts", iso3, dropped)
    if read_geometry:
        merged = gpd.GeoDataFrame(merged, geometry="geometry", crs=crs)
    return WdpaLoad(data=merged, parts=tuple(parts), n_union=len(merged), n_duplicates_dropped=dropped)


# --------------------------------------------------------------------------------------
# Roads (GRIP4)
# --------------------------------------------------------------------------------------


def load_grip_regions(path: Path | str) -> Dict[str, List[str]]:
    doc = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    mapping = doc.get("countries")
    if not isinstance(mapping, dict) or not mapping:
        raise LayerError(f"no 'countries' mapping in {path}")
    return {str(k): [str(r) for r in v] for k, v in mapping.items()}


@dataclass(frozen=True)
class RoadSources:
    paths: Tuple[Path, ...]
    bbox_coverage: float  # share of the national geodesic area inside the union of region bboxes
    region_bounds: Dict[str, Tuple[float, float, float, float]] = field(default_factory=dict)


def grip_region_shapefile(settings: Settings, region: str) -> Path:
    base = source_root(settings, settings.layer_sources.roads) / "infrastructure" / "roads" / region
    if not base.is_dir():
        raise LayerError(f"GRIP region folder not found: {base}")
    shp = sorted(base.glob("*.shp"))
    if len(shp) != 1:
        raise LayerError(
            f"expected exactly one .shp in {base}, found {len(shp)}"
            + (" (is the region zip still unextracted?)" if not shp else "")
        )
    return shp[0]


def road_sources(settings: Settings, iso3: str, check_coverage: bool = True) -> RoadSources:
    """GRIP4 shapefiles that serve ``iso3``. Raises ``LayerError`` if the country is not mapped, a
    region file is absent, or the region bounding boxes cover less than
    ``settings.roads.min_bbox_coverage`` of the national area.

    The bbox test is a necessary condition only: it cannot prove that roads exist everywhere inside
    a region's bounding box. Density-based coverage is checked in Command 7."""
    mapping = load_grip_regions(settings.roads.regions_file)
    if iso3 not in mapping:
        raise LayerError(f"no GRIP region mapping for {iso3} in {settings.roads.regions_file}")
    paths = tuple(grip_region_shapefile(settings, r) for r in mapping[iso3])
    bounds = {r: tuple(float(x) for x in pyogrio.read_info(p)["total_bounds"]) for r, p in zip(mapping[iso3], paths, strict=True)}
    if not check_coverage:
        return RoadSources(paths=paths, bbox_coverage=float("nan"), region_bounds=bounds)
    national = unary_union(list(country_boundary(settings, iso3).geometry))
    union = unary_union([box(*b) for b in bounds.values()])
    cov = equal_area_polygon_km2(national.intersection(union)) / equal_area_polygon_km2(national)
    if cov < settings.roads.min_bbox_coverage:
        raise LayerError(
            f"GRIP regions {mapping[iso3]} cover only {cov:.4f} of the national area of {iso3} "
            f"(minimum {settings.roads.min_bbox_coverage}); add the missing region(s) to "
            f"{settings.roads.regions_file}"
        )
    return RoadSources(paths=paths, bbox_coverage=cov, region_bounds=bounds)


# --------------------------------------------------------------------------------------
# GEM Global Integrated Power Tracker
# --------------------------------------------------------------------------------------

GEM_COLUMNS: Dict[str, str] = {
    "Type": "type",
    "Country/area": "country",
    "Subregion": "subregion",
    "Plant / Project name": "plant_name",
    "Unit / Phase name": "unit_name",
    "Capacity (MW)": "capacity_mw",
    "Status": "status",
    "Start year": "start_year",
    "Retired year": "retired_year",
    "Technology": "technology",
    "Fuel (combustion only)": "fuel",
    "Latitude": "latitude",
    "Longitude": "longitude",
    "Location accuracy": "location_accuracy",
    "GEM location ID": "gem_location_id",
    "GEM unit/phase ID": "gem_unit_id",
}


@dataclass(frozen=True)
class GemInventory:
    data: pd.DataFrame
    summary: pd.DataFrame  # rows per iso3 x type
    n_missing_coordinates: int
    n_missing_capacity: int


def read_gem_tracker(
    workbook: Path | str,
    countries: Mapping[str, str],
    sheet: str = "Power facilities",
) -> GemInventory:
    """Read the tracker and keep ``countries`` (``{iso3: GEM country name}``).

    Raises ``LayerError`` if the workbook or a required column is missing, or if a requested
    country has no rows. Rows without coordinates or capacity are kept (NaN) and counted; the
    caller decides what to do with them.
    """
    wb = Path(workbook)
    if not wb.is_file():
        raise LayerError(f"GEM workbook not found: {wb}")
    raw = pd.read_excel(wb, sheet_name=sheet, engine="openpyxl")
    missing = [c for c in GEM_COLUMNS if c not in raw.columns]
    if missing:
        raise LayerError(f"GEM sheet '{sheet}' lacks column(s): {missing}")
    df = raw[list(GEM_COLUMNS)].rename(columns=GEM_COLUMNS)
    name_to_iso = {v: k for k, v in countries.items()}
    df = df[df["country"].isin(name_to_iso)].copy()
    empty = [iso for iso, name in countries.items() if not (df["country"] == name).any()]
    if empty:
        raise LayerError(f"GEM has no rows for: {empty}")
    df.insert(1, "iso3", df["country"].map(name_to_iso))
    for col in ("capacity_mw", "latitude", "longitude", "start_year", "retired_year"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["status"] = df["status"].astype("string").str.strip().str.lower()
    df["type"] = df["type"].astype("string").str.strip().str.lower()
    df = df.reset_index(drop=True)
    summary = df.groupby(["iso3", "type"]).size().rename("n_rows").reset_index()
    return GemInventory(
        data=df,
        summary=summary,
        n_missing_coordinates=int(df[["latitude", "longitude"]].isna().any(axis=1).sum()),
        n_missing_capacity=int(df["capacity_mw"].isna().sum()),
    )


def load_gem(settings: Settings, workbook: Optional[Path | str] = None, iso3: Optional[Iterable[str]] = None) -> GemInventory:
    """Read the tracker for the configured countries (or the ``iso3`` subset). ``workbook`` overrides
    the configured location. With ``layer_sources.gem: manifest`` the path is resolved from
    ``manifests/local_reuse.csv`` and the file is verified by sha256 (no copy, D-19)."""
    if workbook:
        path = Path(workbook)
    elif settings.layer_sources.gem == "manifest":
        path = resolve_from_manifest(settings, settings.gem.manifest_layer)
    else:
        path = source_root(settings, settings.layer_sources.gem) / settings.gem.workbook
    wanted = list(iso3) if iso3 is not None else [c.iso3 for c in settings.countries]
    return read_gem_tracker(path, {i: settings.country(i).name for i in wanted}, settings.gem.sheet)
