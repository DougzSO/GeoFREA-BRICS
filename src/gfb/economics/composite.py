"""D-14 and D-70: deterministic composite of the competitiveness reports.

``python -m gfb.economics.composite``

Level (a) and level (b) of Command 13 are separate runs with the same file names: level (b) in ``outputs/qc`` and level (a) in ``outputs/qc/competitiveness_level_a``. The reports that need
both (Command 13 and the manuscript numbers) read the composite written here to ``outputs/qc/competitiveness_s5_composite``. No value is computed or changed. A missing source, a shared block
that differs between the two levels, a different root seed or a failed D-49 validation stops the step before anything is written, and an existing composite is never overwritten.
The output holds no time stamp: the same sources give the same bytes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from gfb.core.config import load_settings
from gfb.economics.competitiveness import D49_FAIL, MANIFEST_NAME

ISO = ("BRA", "RUS", "IND", "CHN", "ZAF")
TECHS = ("solar_pv", "wind_onshore")
LEVEL_A_DIR = "competitiveness_level_a"
COMPOSITE_DIR = "competitiveness_s5_composite"
INDEX_NAME = "composite_manifest.json"
SHARED = ("n_draws", "distribution", "benchmark_ranges")
NOTE = "level_a and level_a_with_carbon from the level (a) run, level_b from the level (b) run; the shared blocks are identical in both; the source files are unchanged."


class CompositeError(Exception):
    pass


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _read(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def _rel(qc: Path, p: Path) -> str:
    return "outputs/qc/" + p.relative_to(qc).as_posix()


def _sources(qc: Path, iso: str) -> dict[str, Path]:
    name = f"competitiveness_{iso}.json"
    return {"level_a": qc / LEVEL_A_DIR / name, "level_a_rng_manifest": qc / LEVEL_A_DIR / MANIFEST_NAME,
            "level_b": qc / name, "level_b_rng_manifest": qc / MANIFEST_NAME}


def compose_country(qc: Path, iso: str) -> tuple[dict, dict]:
    """The composite document of one country and the record of its sources."""
    src = _sources(qc, iso)
    a, b = _read(src["level_a"]), _read(src["level_b"])
    man_a, man_b = _read(src["level_a_rng_manifest"]), _read(src["level_b_rng_manifest"])
    if a.get("country") != iso or b.get("country") != iso:
        raise CompositeError(f"{iso}: the sources are of {a.get('country')!r} and {b.get('country')!r}")
    if man_a["root_seed"] != man_b["root_seed"]:
        raise CompositeError(f"{iso}: different root seeds, level (a) {man_a['root_seed']}, level (b) {man_b['root_seed']}")
    techs, d49_state = {}, {}
    for t in TECHS:
        if t not in a["techs"] or t not in b["techs"]:
            raise CompositeError(f"{iso}: technology {t} absent from a source")
        x, y = a["techs"][t], b["techs"][t]
        absent = [k for k in (*SHARED, "benchmark_ranges_with_carbon", "level_a", "level_a_with_carbon") if k not in x] + [k for k in (*SHARED, "level_b") if k not in y]
        if absent:
            raise CompositeError(f"{iso} {t}: blocks absent from the sources: {absent}")
        differ = [k for k in SHARED if x[k] != y[k]]
        if differ:
            raise CompositeError(f"{iso} {t}: level (a) and level (b) differ in {differ}")
        out = {k: y[k] for k in SHARED} | {k: x[k] for k in ("benchmark_ranges_with_carbon", "level_a", "level_a_with_carbon")}
        if "validation_d49" in x:
            status = x["validation_d49"]["d49_status"]
            if status == D49_FAIL:
                raise CompositeError(f"{iso} {t}: the D-49 validation of the level (a) run failed")
            out["validation_d49"] = x["validation_d49"]
            d49_state[f"{iso}/{t}"] = status
        out["level_b"] = y["level_b"]
        techs[t] = out
    record = {name: {"source": _rel(qc, p), "sha256": _sha(p)} for name, p in src.items()} | {"root_seed": man_a["root_seed"], "d49_state": d49_state}
    prov = {"note": NOTE} | {name: record[name] for name in src} | {"root_seed": man_a["root_seed"]}
    if d49_state:
        section = man_a["d49_validation"]
        prov["d49_validation_level_a_manifest_section"] = section | {"validated": {k: v for k, v in section["validated"].items() if k.startswith(iso + "/")}}
    return {"country": iso, "techs": techs, "composition_provenance": prov}, record


def build(qc: Path, countries=ISO) -> Path:
    """Write the composites and their manifest; all sources are checked before the first file is written."""
    missing = sorted({str(p) for iso in countries for p in _sources(qc, iso).values() if not p.is_file()})
    if missing:
        raise CompositeError(f"{len(missing)} source file(s) missing: " + "; ".join(missing))
    out = qc / COMPOSITE_DIR
    targets = [out / f"competitiveness_{iso}.json" for iso in countries] + [out / INDEX_NAME]
    clash = [p.name for p in targets if p.exists()]
    if clash:
        raise CompositeError(f"refusing to overwrite existing files in {out}: {clash}")
    docs = {iso: compose_country(qc, iso) for iso in countries}
    out.mkdir(parents=True, exist_ok=True)
    index = {"decision": "D-14, D-70", "script": "gfb.economics.composite", "script_sha256": _sha(Path(__file__)), "note": NOTE, "countries": {}}
    for iso, (doc, record) in docs.items():
        path = out / f"competitiveness_{iso}.json"
        path.write_text(json.dumps(doc, indent=1), encoding="utf-8")
        index["countries"][iso] = {"composite_file": path.name, "composite_sha256": _sha(path)} | record
    (out / INDEX_NAME).write_text(json.dumps(index, indent=1), encoding="utf-8")
    return out


def load(qc: Path, countries=ISO) -> dict[str, dict]:
    """The composites, refused when absent or when a file no longer matches the hashes of the manifest (stale composite)."""
    out = qc / COMPOSITE_DIR
    if not (out / INDEX_NAME).is_file():
        raise CompositeError(f"{out / INDEX_NAME} missing; run python -m gfb.economics.composite")
    index = _read(out / INDEX_NAME)["countries"]
    docs = {}
    for iso in countries:
        if iso not in index:
            raise CompositeError(f"{iso}: not in {out / INDEX_NAME}")
        path = out / index[iso]["composite_file"]
        pairs = [(path, index[iso]["composite_sha256"])] + [(p, index[iso][name]["sha256"]) for name, p in _sources(qc, iso).items()]
        stale = [str(p) for p, sha in pairs if not p.is_file() or _sha(p) != sha]
        if stale:
            raise CompositeError(f"{iso}: files differ from the composite manifest: {stale}")
        docs[iso] = _read(path)
    return docs


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[3]
    argparse.ArgumentParser().parse_args(argv)
    s = load_settings(root / "config" / "settings.yaml")
    out = build(s.data_dir("outputs") / "qc")
    print(f"composites written | {out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
