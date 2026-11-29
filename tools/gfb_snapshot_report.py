#!/usr/bin/env python3
"""Read-only GeoFREA-BRICS snapshot reporter.

Reads outputs/manuscript_numbers.json and outputs/qc/sobol_*.json.
Writes only reports to the requested output directory. It does not modify
project inputs, parameter files, analysis outputs, or Git state.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

COUNTRIES = ("BRA", "RUS", "IND", "CHN", "ZAF")
TECHNOLOGIES = ("solar_pv", "wind_onshore")
POTENTIAL_FIELDS = (
    "available_area_km2",
    "available_share_of_country",
    "available_area_removed_by_min_cf_share",
    "potential_gw.main.p05",
    "potential_gw.main.p50",
    "potential_gw.main.p95",
    "potential_twh_yr.main.p50",
    "central.gw",
    "installed_gw",
    "potential_p05_over_installed",
)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def record_value(value: Any) -> Any:
    if isinstance(value, dict) and "value" in value:
        return value.get("value")
    return value


def lookup(numbers: dict[str, Any], key: str) -> Any:
    # The supplied diagnostics describe a flat dictionary with dotted keys.
    # A nested-key fallback is retained for compatible future schema versions.
    if key in numbers:
        return record_value(numbers[key])
    cur: Any = numbers
    for part in key.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return record_value(cur)


def fmt(value: Any) -> str:
    if value is None:
        return "NA"
    if isinstance(value, (int, float)):
        return f"{value:.8g}"
    return str(value).replace("\n", " ")[:180]


def load_json(path: Path) -> tuple[Any | None, str | None]:
    try:
        with path.open("r", encoding="utf-8-sig") as f:
            return json.load(f), None
    except Exception as exc:  # report error, do not abort the whole snapshot
        return None, f"{type(exc).__name__}: {exc}"


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=os.environ.get("GFB_DATA_ROOT"),
                        help="GFB data root; defaults to GFB_DATA_ROOT")
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    if args.data_root is None:
        parser.error("provide --data-root or set GFB_DATA_ROOT")
    data_root = Path(args.data_root).expanduser().resolve()
    repo_root = Path(args.repo_root).expanduser().resolve()
    out_dir = Path(args.out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    lines: list[str] = []
    lines.append("GeoFREA-BRICS read-only snapshot")
    lines.append(f"Generated UTC: {datetime.now(timezone.utc).isoformat(timespec='seconds')}")
    lines.append(f"Repository: {repo_root}")
    lines.append(f"Data root: {data_root}")
    lines.append("")

    numbers_path = data_root / "outputs" / "manuscript_numbers.json"
    numbers: dict[str, Any] = {}
    if numbers_path.exists():
        payload, err = load_json(numbers_path)
        if err:
            lines.append(f"ERROR reading manuscript_numbers.json: {err}")
        else:
            if isinstance(payload, dict):
                raw = payload.get("numbers", payload)
                numbers = raw if isinstance(raw, dict) else {}
                lines.append(f"manuscript_numbers.json: {numbers_path}")
                lines.append(f"Records: {len(numbers):,}")
                lines.append(f"Modified: {datetime.fromtimestamp(numbers_path.stat().st_mtime).isoformat()}")
                meta = payload.get("meta")
                if meta is not None:
                    lines.append(f"Meta: {json.dumps(meta, ensure_ascii=False)[:1000]}")
            else:
                lines.append("ERROR: manuscript_numbers.json top-level schema is not an object")
    else:
        lines.append(f"MISSING: {numbers_path}")

    # Potential summary
    potential_rows: list[dict[str, Any]] = []
    for iso in COUNTRIES:
        for tech in TECHNOLOGIES:
            row: dict[str, Any] = {"country": iso, "technology": tech}
            for field in POTENTIAL_FIELDS:
                row[field] = lookup(numbers, f"{iso}.{tech}.{field}")
            potential_rows.append(row)
    potential_csv = out_dir / "potential_summary.csv"
    write_csv(potential_csv, potential_rows, ["country", "technology", *POTENTIAL_FIELDS])
    lines.append(f"Potential summary CSV: {potential_csv}")

    # Family counts from flat dotted-key identifiers
    family_counts: collections.Counter[str] = collections.Counter()
    for key in numbers:
        parts = [p for p in str(key).split(".") if p not in COUNTRIES and p not in TECHNOLOGIES]
        family = re.sub(r"\b(p05|p50|p95|mean)\b", "Q", ".".join(parts), flags=re.I)
        family = re.sub(r"\d+(?:\.\d+)?", "#", family)
        family_counts[family] += 1
    family_csv = out_dir / "number_families.csv"
    write_csv(family_csv, [{"count": n, "family": k} for k, n in family_counts.most_common()], ["count", "family"])
    lines.append(f"Number families CSV: {family_csv}")

    # Sobol output inventory and parse status
    sobol_dir = data_root / "outputs" / "qc"
    sobol_rows: list[dict[str, Any]] = []
    if sobol_dir.exists():
        for path in sorted(sobol_dir.glob("sobol_*.json")):
            payload, err = load_json(path)
            meta_text = ""
            if err:
                status = f"JSON_ERROR: {err}"
            else:
                status = "JSON_OK"
                if isinstance(payload, dict) and "meta" in payload:
                    meta_text = json.dumps(payload["meta"], ensure_ascii=False)[:1000]
            sobol_rows.append({
                "file": path.name,
                "bytes": path.stat().st_size,
                "modified": datetime.fromtimestamp(path.stat().st_mtime).isoformat(),
                "status": status,
                "meta_excerpt": meta_text,
                "sha256": sha256(path),
            })
    sobol_csv = out_dir / "sobol_inventory.csv"
    write_csv(sobol_csv, sobol_rows, ["file", "bytes", "modified", "status", "meta_excerpt", "sha256"])
    lines.append(f"Sobol JSON files: {len(sobol_rows)}")
    lines.append(f"Sobol inventory CSV: {sobol_csv}")

    # Relevant config hashes
    lines.append("")
    lines.append("Parameter/config hashes:")
    for rel in ("config/settings.yaml", "config/parameters.yaml", "config/economics.yaml", "config/anchors.yaml"):
        path = repo_root / rel
        if path.exists():
            lines.append(f"{rel}: {sha256(path)}")
        else:
            lines.append(f"{rel}: MISSING")

    report_path = out_dir / "snapshot.txt"
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(report_path)
    print(potential_csv)
    print(sobol_csv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
