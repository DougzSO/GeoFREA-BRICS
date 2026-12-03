#!/usr/bin/env python3
"""G23 external-source validation of the Ember 2023 baseline (decision D-72).

Standard library only, offline, deterministic. It never modifies an input file and refuses to
write into a non-empty output directory unless ``--allow-overwrite`` is given (which needs the
owner's authorization). No absolute path is written to any output; inputs are identified by
file name and SHA-256.

What it does:
  1. reads the Ember yearly CSV (plain or .gz) and an IRENASTAT json-stat2 file;
  2. reads a normalized observations CSV (transcribed national values, each with a locator);
  3. computes ``delta_pct = 100 * (external - ember) / ember`` (signed) and its magnitude;
  4. assigns the D-72 descriptive band; incompatible definitions stay ``NOT_COMPARABLE`` and
     absent data ``NOT_AVAILABLE``;
  5. keeps the source dependency label on every row;
  6. optionally compares the 2023 records of two Ember versions;
  7. writes CSV, JSON and a SHA-256 manifest.

The bands are a presentation convention of G23, not a validation threshold (docs/METHODOLOGY.md D-72).
Downloading is deliberately out of scope: acquisition scripts stay outside the repository.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import itertools
import json
import math
import sys
from pathlib import Path

TOOL_VERSION = "1.0"
VERY_CLOSE_MAX = 2.0
SMALL_MAX = 5.0
CLASSES = ("VERY_CLOSE", "SMALL_DIFFERENCE", "MATERIAL_DIFFERENCE", "NOT_COMPARABLE", "NOT_AVAILABLE")
DEPENDENCIES = ("SAME_SOURCE", "PARTIAL_SHARED_UPSTREAM", "UNKNOWN")
METRIC_UNIT = {"capacity": "GW", "generation": "TWh/yr", "demand": "TWh/yr", "net_imports": "TWh/yr"}
TECHS = ("solar", "wind", "total")
DEFAULT_COUNTRIES = ("BRA", "CHN", "IND", "RUS", "ZAF")
EMBER_LABEL = {"solar": "Solar", "wind": "Wind", "total": "Total generation"}
OBS_COLUMNS = (
    "source_id", "institution", "country", "technology", "metric", "value", "unit", "source_reference",
    "comparable", "not_comparable_reason", "dependency", "definition_check", "explanation",
)
ROW_COLUMNS = (
    "country", "technology", "metric", "year", "source_id", "institution", "external_value", "unit",
    "ember_value", "delta_pct", "abs_delta_pct", "classification", "dependency", "source_reference",
    "source_sha256", "definition_check", "not_comparable_reason", "explanation",
)
# Dependency rules for IRENASTAT against Ember, from the Ember methodology PDF (release page of
# 2026-12-01): Ember takes all non-fossil capacity from IRENASTAT; generation comes from EI/EIA and
# national sources, so IRENASTAT generation shares upstream national data only partially.
IRENA_DEPENDENCY = {"capacity": "SAME_SOURCE", "generation": "PARTIAL_SHARED_UPSTREAM"}
IRENA_TECH = {
    "solar": ("Solar photovoltaic",),
    "wind": ("Onshore wind energy", "Offshore wind energy"),
    "total": ("Total Renewable", "Total Non-Renewable"),
}
IRENA_DTYPE = {"capacity": "Electrical Installed Capacity (MW)", "generation": "Electricity Generation (GWh)"}
IRENA_TOTAL_CAP_REASON = (
    "The Ember total-capacity row mixes IRENASTAT (non-fossil), GEM gross capacity (gas; coal for CHN) and may "
    "omit Other Fossil (Ember methodology); IRENASTAT total is renewable plus non-renewable. Not an equivalent "
    "all-source total; the arithmetic difference is reported, not asserted as divergence."
)
IRENA_DEF = (
    "IRENASTAT year-end capacity (MW) and generation (GWh), grid connection All; solar AC/DC basis differs by "
    "reporting country (Ember methodology) and is not verified here"
)


# --------------------------------------------------------------------------- core arithmetic
def _finite(x: float | None) -> bool:
    return x is not None and isinstance(x, (int, float)) and math.isfinite(x)


def delta_pct(external: float | None, ember: float | None) -> float | None:
    """Signed percent difference ``100 * (external - ember) / ember``; None if undefined."""
    if not _finite(external) or not _finite(ember) or ember == 0:
        return None
    return 100.0 * (external - ember) / ember


def band(abs_delta: float) -> str:
    """D-72 band of a magnitude in percent. Limits are inclusive: 2% is VERY_CLOSE, 5% is SMALL_DIFFERENCE."""
    a = round(abs_delta, 9)
    if a <= VERY_CLOSE_MAX:
        return "VERY_CLOSE"
    if a <= SMALL_MAX:
        return "SMALL_DIFFERENCE"
    return "MATERIAL_DIFFERENCE"


def classify(external: float | None, ember: float | None, comparable: bool = True) -> tuple[str, float | None, str]:
    """Return (class, signed delta or None, reason). Priority: missing external, not comparable, missing denominator."""
    if not _finite(external):
        return "NOT_AVAILABLE", None, "external_value_missing"
    d = delta_pct(external, ember)
    if not comparable:
        return "NOT_COMPARABLE", d, "flagged_not_comparable"
    if d is None:
        return "NOT_AVAILABLE", None, "ember_value_missing_or_zero"
    return band(abs(d)), d, ""


# --------------------------------------------------------------------------- readers
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _open_text(path: Path):
    if str(path).endswith(".gz"):
        return gzip.open(path, "rt", encoding="utf-8", newline="")
    return open(path, encoding="utf-8", newline="")


def read_ember(path: Path, year: int = 2023, countries=DEFAULT_COUNTRIES) -> dict:
    """{(iso3, electricity_source): {"generation": float|None, "capacity": float|None}} for one year."""
    out: dict = {}
    with _open_text(Path(path)) as f:
        rd = csv.DictReader(f)
        need = {"ISO 3 code", "Year", "Area type", "Electricity source", "Generation (TWh)", "Capacity (GW)"}
        missing = need - set(rd.fieldnames or [])
        if missing:
            raise ValueError("Ember file lacks columns: %s" % sorted(missing))
        for r in rd:
            if r["Year"] != str(year) or r["ISO 3 code"] not in countries or r["Area type"] != "Country or economy":
                continue
            key = (r["ISO 3 code"], r["Electricity source"])
            if key in out:
                raise ValueError("duplicate Ember record %s" % (key,))
            out[key] = {
                "generation": float(r["Generation (TWh)"]) if r["Generation (TWh)"] != "" else None,
                "capacity": float(r["Capacity (GW)"]) if r["Capacity (GW)"] != "" else None,
            }
    return out


def ember_value(table: dict, country: str, metric: str, tech: str) -> float | None:
    """Ember baseline value in GW (capacity) or TWh/yr. Demand and net imports are rows of the total."""
    if metric in ("capacity", "generation"):
        rec = table.get((country, EMBER_LABEL[tech]))
        return None if rec is None else rec[metric]
    if metric in ("demand", "net_imports") and tech == "total":
        rec = table.get((country, "Demand" if metric == "demand" else "Net imports"))
        return None if rec is None else rec["generation"]
    return None


def read_irenastat(path: Path) -> dict:
    """json-stat2 table -> {(country_iso3, technology_label, data_type_label, year_label): value|None}."""
    j = json.loads(Path(path).read_text(encoding="utf-8"))
    ids = j["id"]
    codes, labels = [], []
    for i in ids:
        cat = j["dimension"][i]["category"]
        idx = cat["index"]
        order = idx if isinstance(idx, list) else [c for c, _ in sorted(idx.items(), key=lambda kv: kv[1])]
        codes.append(order)
        labels.append(cat["label"])
    pos = {n: k for k, n in enumerate(ids)}
    for need in ("Country/area", "Technology", "Data Type", "Grid connection", "Year"):
        if need not in pos:
            raise ValueError("IRENASTAT dimension missing: %s" % need)
    out = {}
    for flat, comb in enumerate(itertools.product(*[range(len(c)) for c in codes])):
        lab = [labels[k][codes[k][comb[k]]] for k in range(len(ids))]
        if lab[pos["Grid connection"]] != "All":
            continue
        out[(codes[pos["Country/area"]][comb[pos["Country/area"]]], lab[pos["Technology"]], lab[pos["Data Type"]], lab[pos["Year"]])] = j["value"][flat]
    return out


def irenastat_observations(table: dict, source_id: str, year: int = 2023, countries=DEFAULT_COUNTRIES) -> list[dict]:
    """Normalized observations from IRENASTAT. Wind = onshore + offshore; total = renewable + non-renewable."""
    obs = []
    ylab = str(year)
    for c in countries:
        for tech in TECHS:
            for metric in ("capacity", "generation"):
                parts = [table.get((c, t, IRENA_DTYPE[metric], ylab)) for t in IRENA_TECH[tech]]
                present = [p for p in parts if p is not None]
                note_def = IRENA_DEF
                if tech == "wind":
                    value = sum(present) if present else None
                    note_def += "; wind = onshore + offshore (a technology not reported is not added)"
                elif tech == "total":
                    value = sum(parts) if all(p is not None for p in parts) else None
                else:
                    value = parts[0]
                value = None if value is None else value / 1000.0
                comparable, reason = True, ""
                if tech == "total" and metric == "capacity":
                    comparable, reason = False, IRENA_TOTAL_CAP_REASON
                expl = ""
                if metric == "generation" and tech in ("solar", "wind") and value is not None:
                    cap = [table.get((c, t, IRENA_DTYPE["capacity"], ylab)) for t in IRENA_TECH[tech]]
                    cap = sum(p for p in cap if p is not None)
                    if cap > 0:
                        expl = "Implied capacity factor from IRENASTAT's own capacity: %.1f%% (informational)" % (100.0 * value * 1000.0 / (cap * 8760.0))
                obs.append({
                    "source_id": source_id, "institution": "IRENA (IRENASTAT)", "country": c, "technology": tech, "metric": metric,
                    "value": value, "unit": METRIC_UNIT[metric],
                    "source_reference": "IRENASTAT Country_ELECSTAT table, year %s, %s" % (year, IRENA_DTYPE[metric]),
                    "comparable": comparable, "not_comparable_reason": reason, "dependency": IRENA_DEPENDENCY[metric],
                    "definition_check": note_def, "explanation": expl,
                })
    return obs


def read_observations(path: Path) -> list[dict]:
    """Normalized observations CSV. Blank value means the source gave nothing (NOT_AVAILABLE)."""
    obs = []
    with open(path, encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f)
        missing = set(OBS_COLUMNS) - set(rd.fieldnames or [])
        if missing:
            raise ValueError("observations file lacks columns: %s" % sorted(missing))
        for n, r in enumerate(rd, start=2):
            if r["technology"] not in TECHS:
                raise ValueError("line %d: bad technology %r" % (n, r["technology"]))
            if r["metric"] not in METRIC_UNIT:
                raise ValueError("line %d: bad metric %r" % (n, r["metric"]))
            if r["unit"] != METRIC_UNIT[r["metric"]]:
                raise ValueError("line %d: unit %r must be %s for %s" % (n, r["unit"], METRIC_UNIT[r["metric"]], r["metric"]))
            if r["dependency"] not in DEPENDENCIES:
                raise ValueError("line %d: bad dependency %r" % (n, r["dependency"]))
            if r["comparable"].strip().lower() not in ("true", "false"):
                raise ValueError("line %d: comparable must be true or false" % n)
            if r["comparable"].strip().lower() == "false" and not r["not_comparable_reason"].strip():
                raise ValueError("line %d: a not-comparable row needs a reason" % n)
            val = r["value"].strip()
            obs.append(dict(r, value=float(val) if val != "" else None, comparable=r["comparable"].strip().lower() == "true"))
    return obs


def read_sources_manifest(path: Path) -> dict:
    with open(path, encoding="utf-8", newline="") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


# --------------------------------------------------------------------------- comparison
def compare(observations: list[dict], ember: dict, sources: dict, year: int = 2023) -> list[dict]:
    rows = []
    for o in observations:
        e = ember_value(ember, o["country"], o["metric"], o["technology"])
        cls, d, _why = classify(o["value"], e, o["comparable"])
        src = sources.get(o["source_id"], {})
        rows.append({
            "country": o["country"], "technology": o["technology"], "metric": o["metric"], "year": str(year),
            "source_id": o["source_id"], "institution": o["institution"],
            "external_value": "" if o["value"] is None else repr(o["value"]), "unit": o["unit"],
            "ember_value": "" if e is None else repr(e),
            "delta_pct": "" if d is None else "%.4f" % d, "abs_delta_pct": "" if d is None else "%.4f" % abs(d),
            "classification": cls, "dependency": o["dependency"], "source_reference": o["source_reference"],
            "source_sha256": src.get("sha256", ""), "definition_check": o["definition_check"],
            "not_comparable_reason": o["not_comparable_reason"], "explanation": o["explanation"],
        })
    rows.sort(key=lambda r: (r["country"], r["technology"], r["metric"], r["source_id"]))
    return rows


def compare_ember_versions(old_path: Path, new_path: Path, year: int = 2023, countries=DEFAULT_COUNTRIES) -> list[dict]:
    """Record-by-record comparison of two Ember files for the given year; values are not altered."""
    old, new = read_ember(old_path, year, countries), read_ember(new_path, year, countries)
    rows = []
    for key in sorted(set(old) | set(new)):
        for metric in ("generation", "capacity"):
            a = old.get(key, {}).get(metric)
            b = new.get(key, {}).get(metric)
            rows.append({"country": key[0], "electricity_source": key[1], "metric": metric,
                         "old": "" if a is None else repr(a), "new": "" if b is None else repr(b),
                         "identical": "true" if a == b else "false",
                         "present": "both" if key in old and key in new else ("old_only" if key in old else "new_only")})
    return rows


# --------------------------------------------------------------------------- output
def _write_csv(path: Path, rows: list[dict], columns) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(columns), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def write_outputs(out_dir: Path, rows: list[dict], sources: dict, version_rows: list[dict] | None, meta: dict,
                  allow_overwrite: bool = False) -> list[str]:
    out_dir = Path(out_dir)
    if out_dir.exists() and any(out_dir.iterdir()) and not allow_overwrite:
        raise FileExistsError("output directory is not empty; refusing to overwrite (needs owner authorization)")
    out_dir.mkdir(parents=True, exist_ok=True)
    counts = {c: 0 for c in CLASSES}
    for r in rows:
        counts[r["classification"]] += 1
    meta = dict(meta, tool_version=TOOL_VERSION, counts=counts, formula="delta_pct = 100 * (external_value - ember_value) / ember_value",
                bands={"VERY_CLOSE": "<= 2%", "SMALL_DIFFERENCE": "> 2% and <= 5%", "MATERIAL_DIFFERENCE": "> 5%"},
                bands_note="presentation convention of G23 (D-72); not a validation threshold")
    _write_csv(out_dir / "g23_external_comparison_2023.csv", rows, ROW_COLUMNS)
    src_cols = ["id", "institution", "title", "version_release", "url_final", "dest", "bytes", "sha256", "accessed_utc", "license"]
    _write_csv(out_dir / "g23_external_sources_2023.csv", [{k: v.get(k, "") for k in src_cols} for _, v in sorted(sources.items())], src_cols)
    payload = {"meta": meta, "comparisons": rows, "sources": [sources[k] for k in sorted(sources)]}
    if version_rows is not None:
        _write_csv(out_dir / "ember_version_check_2023.csv", version_rows, ["country", "electricity_source", "metric", "old", "new", "identical", "present"])
        payload["ember_version_check"] = version_rows
    with open(out_dir / "g23_external_comparison_2023.json", "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(payload, indent=1, sort_keys=True) + "\n")
    names = sorted(p.name for p in out_dir.iterdir() if p.is_file() and p.name != "manifest_sha256.txt")
    with open(out_dir / "manifest_sha256.txt", "w", encoding="utf-8", newline="\n") as f:  # LF on every platform (sha256sum -c, determinism)
        f.write("".join("%s *%s\n" % (sha256_file(out_dir / n), n) for n in names))
    return names


def verify_outputs(out_dir: Path) -> list[str]:
    """Consistency checks: CSV rows == JSON rows, every row class valid, manifest hashes match. Returns errors."""
    out_dir = Path(out_dir)
    errs = []
    with open(out_dir / "g23_external_comparison_2023.csv", encoding="utf-8", newline="") as f:
        csv_rows = list(csv.DictReader(f))
    js = json.loads((out_dir / "g23_external_comparison_2023.json").read_text(encoding="utf-8"))
    if csv_rows != js["comparisons"]:
        errs.append("CSV rows differ from JSON comparisons")
    for r in csv_rows:
        if r["classification"] not in CLASSES:
            errs.append("bad class %s" % r["classification"])
        if r["classification"] in ("VERY_CLOSE", "SMALL_DIFFERENCE", "MATERIAL_DIFFERENCE") and r["delta_pct"] == "":
            errs.append("banded row without delta")
    for line in (out_dir / "manifest_sha256.txt").read_text(encoding="utf-8").splitlines():
        h, name = line.split(" *", 1)
        if not (out_dir / name).is_file() or sha256_file(out_dir / name) != h:
            errs.append("manifest hash mismatch: %s" % name)
    return errs


def run(args: argparse.Namespace) -> int:
    countries = tuple(args.countries.split(","))
    ember = read_ember(Path(args.ember_baseline), args.year, countries)
    sources = read_sources_manifest(Path(args.sources_manifest))
    obs = irenastat_observations(read_irenastat(Path(args.irenastat)), args.irenastat_source_id, args.year, countries) if args.irenastat else []
    if args.observations:
        obs += read_observations(Path(args.observations))
    rows = compare(obs, ember, sources, args.year)
    version_rows = compare_ember_versions(Path(args.ember_baseline), Path(args.ember_new), args.year, countries) if args.ember_new else None
    inputs = {Path(p).name: sha256_file(Path(p)) for p in (args.ember_baseline, args.ember_new, args.irenastat, args.observations, args.sources_manifest) if p}
    meta = {"year": args.year, "countries": list(countries), "input_sha256": dict(sorted(inputs.items()))}
    names = write_outputs(Path(args.out_dir), rows, sources, version_rows, meta, args.allow_overwrite)
    errs = verify_outputs(Path(args.out_dir))
    for e in errs:
        print("ERROR", e, file=sys.stderr)
    print("wrote %d files, %d comparison rows" % (len(names) + 1, len(rows)))
    return 1 if errs else 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="G23 external-source validation (D-72). Offline; never modifies inputs.")
    p.add_argument("--ember-baseline", required=True, help="Ember yearly CSV or .csv.gz used as the G23 baseline")
    p.add_argument("--ember-new", help="optional newer Ember CSV, compared record by record for the year")
    p.add_argument("--irenastat", help="IRENASTAT json-stat2 file")
    p.add_argument("--irenastat-source-id", default="IRENASTAT", help="source id of the IRENASTAT file in the manifest")
    p.add_argument("--observations", help="normalized observations CSV (see README)")
    p.add_argument("--sources-manifest", required=True, help="acquisition manifest CSV (id, institution, title, version_release, url_final, dest, bytes, sha256, accessed_utc, license)")
    p.add_argument("--out-dir", required=True)
    p.add_argument("--year", type=int, default=2023)
    p.add_argument("--countries", default=",".join(DEFAULT_COUNTRIES))
    p.add_argument("--allow-overwrite", action="store_true", help="write into a non-empty directory (owner authorization required)")
    return p


def main(argv=None) -> int:
    return run(build_parser().parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
