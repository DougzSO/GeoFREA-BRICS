"""D-57 (e): sensitivities of the available area of China to the protected areas that the public data lack.

``python -m gfb.criteria.report_china_pa --reserves <extracted layer directory> --out <new directory>``

Central protection scenario only. Cases: (1) official coverage as a uniform reduction, factor (1 - o) / (1 - p),
where o is the official terrestrial coverage as a fraction of the territory and p is the share of the national grid
area covered by the public WDPA polygons; (2) upper bound, with and without the assumption that protection inside a
cell falls on available and unavailable land in equal proportion, as in the pipeline; (3) candidate nature reserve
layer added to the public WDPA polygons. Read-only on the data root; no pipeline output changes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from collections.abc import Mapping
from pathlib import Path

import numpy as np
import pyogrio
import rasterio
import shapely
import yaml
from rasterio.windows import Window

from gfb.core.config import load_settings
from gfb.criteria import core as C
from gfb.criteria import fine, vectors
from gfb.criteria.run import FINE_FACTOR, TECHS
from gfb.harmonize.grid import Grid

ISO = "CHN"
LEVELS = ("low", "central", "high")
ROWS = 100


class ChinaPaError(Exception):
    """A required input is missing or differs from what the sensitivity declares."""


def uniform_factor(official: float, public: float) -> float:
    """Factor on the available area when the missing coverage falls evenly on the unprotected territory."""
    if not 0.0 <= public < official < 1.0:
        raise ChinaPaError(f"the official share ({official}) must be above the public share ({public}) and below 1")
    return (1.0 - official) / (1.0 - public)


def upper_bound_removed(available: np.ndarray, unprotected: np.ndarray, budget_km2: float) -> float:
    """Largest available area (km2) removed by ``budget_km2`` of new protection, spread inside each cell in the
    proportion of the pipeline (one km2 protected removes ``available / unprotected``)."""
    if budget_km2 <= 0 or (unprotected <= 0).any() or (available > unprotected * (1 + 1e-5)).any():
        raise ChinaPaError("upper bound needs a positive budget and 0 <= available <= unprotected area in every cell")
    order = np.argsort(-(available / unprotected), kind="stable")
    cum = np.cumsum(unprotected[order])
    k = int(np.searchsorted(cum, budget_km2))
    if k >= len(order):
        return float(available.sum())
    before = float(cum[k - 1]) if k else 0.0
    part = (budget_km2 - before) / unprotected[order[k]]
    return float(available[order[:k]].sum() + available[order[k]] * part)


def added_layer_area(available: np.ndarray, f_old: np.ndarray, f_new: np.ndarray) -> np.ndarray:
    """Available area after the protected share of each cell rises to ``max(f_old, f_new)``."""
    if ((available > 0) & (f_old >= 1)).any():
        raise ChinaPaError("available area in a fully protected cell")
    used = np.maximum(f_new, f_old)
    free_old = np.where(f_old < 1, 1.0 - f_old, 1.0)
    return available * (1.0 - used) / free_old


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def check_sha256(path: Path, expected: str) -> None:
    if not path.is_file():
        raise ChinaPaError(f"file not found: {path.name}")
    if sha256(path) != expected:
        raise ChinaPaError(f"SHA-256 differs from the declared value: {path.name}")


def reserve_layer(directory: Path, members: Mapping[str, str]) -> Path:
    """The only shapefile under ``directory``, after the hash check of each declared file."""
    found = sorted(directory.rglob("*.shp"))
    if len(found) != 1:
        raise ChinaPaError(f"expected one shapefile in the reserve directory, found {len(found)}")
    for ext, digest in members.items():
        check_sha256(found[0].with_suffix(ext), digest)
    return found[0]


def read_polygons(path: Path) -> list:
    raw = pyogrio.read_dataframe(path, columns=[]).geometry.values
    out = [vectors.polygonal(shapely.force_2d(g)) for g in raw if g is not None]
    return [g for g in out if g is not None]


def evaluate(interim: Path, grid: Grid, f_added: np.ndarray, tolerance: float, f_wdpa_check: np.ndarray) -> dict:
    """One pass over the rasters of the country: public share, available area, reserve case and the arrays of the
    upper bound. ``f_wdpa_check`` (WDPA polygons recomputed) must reproduce the pipeline fraction."""
    row_area = grid.row_area_km2()
    names = {"mask": "country_mask.tif", "prot": "wdpa_fractions.tif", **{t: f"criteria/{t}/f_avail.tif" for t in TECHS}}
    missing = [n for n in names.values() if not (interim / n).is_file()]
    if missing:
        raise ChinaPaError(f"pipeline rasters not found: {', '.join(missing)}")
    src = {k: rasterio.open(interim / n) for k, n in names.items()}
    try:
        for k, s in src.items():
            if s.shape != grid.shape:
                raise ChinaPaError(f"raster {names[k]} does not match the harmonized grid")
        nat = prot = prot_new = max_diff = 0.0
        parts = {t: ([], []) for t in TECHS}
        with_layer = {t: 0.0 for t in TECHS}
        for r0 in range(0, grid.height, ROWS):
            win = Window(0, r0, grid.width, min(ROWS, grid.height - r0))
            inside = src["mask"].read(1, window=win).astype(bool)
            if not inside.any():
                continue
            r1 = r0 + inside.shape[0]
            area = np.broadcast_to(row_area[r0:r1, None], inside.shape)
            groups = src["prot"].read(window=win)
            f_old = C.protected_share({g: groups[i] for i, g in enumerate(vectors.WDPA_GROUPS)}, "central")
            max_diff = max(max_diff, float(np.abs(f_wdpa_check[r0:r1] - f_old)[inside].max()))
            f_new = np.maximum(f_added[r0:r1], f_old)
            nat += float(area[inside].sum())
            prot += float((area[inside] * f_old[inside]).sum())
            prot_new += float((area[inside] * f_new[inside]).sum())
            for t in TECHS:
                fa = np.nan_to_num(src[t].read(1, window=win))
                m = inside & (fa > 0)
                avail = fa[m] * area[m]
                parts[t][0].append(avail.astype(np.float32))
                parts[t][1].append(((1.0 - f_old[m]) * area[m]).astype(np.float32))
                with_layer[t] += float(added_layer_area(avail, f_old[m], f_new[m]).sum())
    finally:
        for s in src.values():
            s.close()
    if max_diff > tolerance:
        raise ChinaPaError(f"the recomputed WDPA fraction differs from the pipeline raster by {max_diff:.3g}")
    arrays = {t: tuple(np.concatenate(p).astype(np.float64) for p in parts[t]) for t in TECHS}
    return {"national_km2": nat, "public_share": prot / nat, "share_with_layer": prot_new / nat, "max_abs_cell_diff": max_diff,
            "arrays": arrays, "available_with_layer_km2": with_layer}


def summarize(ev: Mapping[str, object], shares: Mapping[str, object]) -> dict:
    nat, public = ev["national_km2"], ev["public_share"]
    out = {k: ev[k] for k in ("national_km2", "public_share", "share_with_layer", "max_abs_cell_diff")}
    out["official"] = {}
    for level in LEVELS:
        share = shares[level]
        if share is None:
            out["official"][level] = None
            continue
        factor = uniform_factor(float(share), public)
        budget = (float(share) - public) * nat
        case = {"share": float(share), "uniform_factor": factor, "missing_km2": budget, "techs": {}}
        for t, (avail, free) in ev["arrays"].items():
            total = float(avail.sum())
            case["techs"][t] = {"uniform_km2": total * factor,
                                "upper_bound_proportional_km2": total - upper_bound_removed(avail, free, budget),
                                "upper_bound_unrestricted_km2": max(total - budget, 0.0)}
        out["official"][level] = case
    out["techs"] = {t: {"available_km2": float(a.sum()), "with_layer_km2": ev["available_with_layer_km2"][t]} for t, (a, _) in ev["arrays"].items()}
    return out


def markdown(out: Mapping[str, object], cfg: Mapping[str, object]) -> str:
    def row(case: str, tech: str, km2: float) -> str:
        base = out["techs"][tech]["available_km2"]
        return f"| {case} | {tech} | {km2:,.0f} | {100 * (km2 / base - 1):+.1f}% |"

    nr = cfg["nature_reserves"]
    intro = (f"Central protection scenario. Public WDPA polygons cover {100 * out['public_share']:.2f}% of the national grid area "
             f"({out['national_km2']:,.0f} km2). Sensitivity only: no pipeline output changes.\n\n"
             "Uniform reduction: factor (1 - o) / (1 - p), where o is the official terrestrial coverage as a fraction of the territory "
             "and p is the share of the national grid area covered by the public WDPA polygons.\n")
    lines = ["# China: sensitivity of the available area to the missing protected areas (D-57)\n", intro,
             "| Case | Technology | Available area (km2) | Change |", "|---|---|---|---|"]
    lines += [row("Public data (base)", t, v["available_km2"]) for t, v in out["techs"].items()]
    for level in LEVELS:
        case = out["official"][level]
        if case is None:
            continue
        label = f"{level}: official share {100 * case['share']:.1f}%"
        for t, v in case["techs"].items():
            lines.append(row(f"{label}, uniform reduction, factor (1 - o) / (1 - p)", t, v["uniform_km2"]))
            lines.append(row(f"{label}, upper bound of the effect assuming proportional protection within each cell", t,
                             v["upper_bound_proportional_km2"]))
            lines.append(row(f"{label}, upper bound of the effect without the proportional assumption (all new protection on available land)", t,
                             v["upper_bound_unrestricted_km2"]))
    lines += [row(f"Reserve layer added (coverage {100 * out['share_with_layer']:.2f}%)", t, v["with_layer_km2"]) for t, v in out["techs"].items()]
    skipped = [level for level in LEVELS if out["official"][level] is None]
    assumption = ("Proportional assumption: as in the pipeline, protection inside a cell falls on available and unavailable land in equal "
                  "proportion. The second upper bound drops it.")
    lines += ["",
              f"Official share: {cfg['official_share']['source']}" + (f" Levels not run (no verified value): {', '.join(skipped)}." if skipped else ""),
              assumption,
              f"Reserve layer: {nr['record']}; license: {nr['license']}; origin {nr['origin']}.",
              f"National park layers ({cfg['national_parks']['record']}): {cfg['national_parks']['status']}.",
              f"Check: the public polygons recomputed here reproduce the pipeline raster (largest cell difference {out['max_abs_cell_diff']:.2g}).", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--reserves", type=Path, required=True, help="directory with the extracted reserve layer")
    ap.add_argument("--out", type=Path, required=True, help="output directory; it must not exist")
    a = ap.parse_args(argv)
    if a.out.exists():
        raise ChinaPaError("the output directory already exists")
    s = load_settings(root / "config" / "settings.yaml")
    cfg = yaml.safe_load((root / "config" / "china_pa.yaml").read_text(encoding="utf-8"))
    nr = cfg["nature_reserves"]
    t0 = time.time()

    def say(msg: str) -> None:
        print(f"{msg} ({time.time() - t0:.0f}s)", flush=True)

    check_sha256(s.data_dir("raw_new") / nr["archive"], nr["archive_sha256"])
    layer = reserve_layer(a.reserves, nr["members_sha256"])
    qc = s.data_dir("outputs") / "qc" / f"harmonization_{ISO}.json"
    g = json.loads(qc.read_text(encoding="utf-8"))["grid"]
    grid = Grid(g["west"], g["north"], g["res"], g["height"], g["width"], g["lon_convention"])
    items, _ = vectors.load_wdpa_items(s, ISO, grid.lon_convention)
    wdpa = [geom for geom, _ in items]
    reserves = fine.to_grid_longitudes(read_polygons(layer), grid.lon_convention)
    say(f"polygons: {len(wdpa)} WDPA, {len(reserves)} reserves")

    def union_fraction(geoms: list) -> np.ndarray:
        return fine.polygon_class_fractions([(x, 1) for x in geoms], [1], grid, FINE_FACTOR, strip_rows=40)[0]

    check = union_fraction(wdpa)
    say("WDPA fraction recomputed")
    added = union_fraction(wdpa + reserves)
    say("fraction with the reserve layer")
    interim = s.data_dir("interim") / ISO
    ev = evaluate(interim, grid, added, float(cfg["reproduction_tolerance"]), check)
    say("rasters read")
    out = summarize(ev, cfg["official_share"])
    inputs = [qc, *(interim / n for n in ("country_mask.tif", "wdpa_fractions.tif")), *(interim / "criteria" / t / "f_avail.tif" for t in TECHS)]
    out["inputs_sha256"] = {p.relative_to(s.paths.data_root).as_posix(): sha256(p) for p in inputs}
    a.out.mkdir(parents=True)
    (a.out / "china_pa_sensitivity.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    (a.out / "china_pa_sensitivity.md").write_text(markdown(out, cfg), encoding="utf-8")
    say("written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
