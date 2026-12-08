"""D-14 and D-70: the competitiveness composite is deterministic, stops on missing or inconsistent sources and detects stale files. Synthetic inputs only."""

from __future__ import annotations

import json

import pytest

from gfb.economics import composite as CP

ISO = ("BRA", "ZAF")


def _write(path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc), encoding="utf-8")


def _sources(qc):
    shared = {"n_draws": 4, "distribution": "triangular", "benchmark_ranges": {"x": 1.0}}
    for iso in ISO:
        a, b = {}, {}
        for t in CP.TECHS:
            a[t] = shared | {"benchmark_ranges_with_carbon": {"x": 2.0}, "level_a": {"v": 1}, "level_a_with_carbon": {"v": 2}}
            b[t] = shared | {"level_b": {"v": 3}}
            if iso == "ZAF":
                a[t]["validation_d49"] = {"d49_status": "PASS"}
        _write(qc / CP.LEVEL_A_DIR / f"competitiveness_{iso}.json", {"country": iso, "techs": a})
        _write(qc / f"competitiveness_{iso}.json", {"country": iso, "techs": b})
    validated = {f"ZAF/{t}": {"status": "PASS"} for t in CP.TECHS}
    _write(qc / CP.LEVEL_A_DIR / CP.MANIFEST_NAME, {"root_seed": 1, "d49_validation": {"validated": validated}})
    _write(qc / CP.MANIFEST_NAME, {"root_seed": 1})


def test_composite_takes_each_block_from_its_level_and_is_deterministic(tmp_path):
    outputs = []
    for run in ("one", "two"):
        qc = tmp_path / run
        _sources(qc)
        out = CP.build(qc, ISO)
        outputs.append({p.name: p.read_bytes() for p in sorted(out.iterdir())})
        docs = CP.load(qc, ISO)
    assert outputs[0] == outputs[1]
    tech = docs["ZAF"]["techs"]["solar_pv"]
    assert (tech["level_a"], tech["level_a_with_carbon"], tech["level_b"], tech["validation_d49"]["d49_status"]) == ({"v": 1}, {"v": 2}, {"v": 3}, "PASS")
    assert sorted(docs["ZAF"]["composition_provenance"]["d49_validation_level_a_manifest_section"]["validated"]) == ["ZAF/solar_pv", "ZAF/wind_onshore"]
    assert "d49_validation_level_a_manifest_section" not in docs["BRA"]["composition_provenance"]


@pytest.mark.parametrize("missing", [f"{CP.LEVEL_A_DIR}/competitiveness_ZAF.json", "competitiveness_BRA.json", CP.MANIFEST_NAME])
def test_composite_stops_when_a_source_is_missing(tmp_path, missing):
    _sources(tmp_path)
    (tmp_path / missing).unlink()
    with pytest.raises(CP.CompositeError, match="missing"):
        CP.build(tmp_path, ISO)
    assert not (tmp_path / CP.COMPOSITE_DIR).exists()


def test_composite_refuses_a_conflict_and_an_overwrite(tmp_path):
    _sources(tmp_path)
    path = tmp_path / "competitiveness_ZAF.json"
    original = path.read_text(encoding="utf-8")
    doc = json.loads(original)
    doc["techs"]["wind_onshore"]["n_draws"] = 5
    path.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(CP.CompositeError, match="n_draws"):
        CP.build(tmp_path, ISO)
    assert not (tmp_path / CP.COMPOSITE_DIR).exists()
    path.write_text(original, encoding="utf-8")
    CP.build(tmp_path, ISO)
    with pytest.raises(CP.CompositeError, match="overwrite"):
        CP.build(tmp_path, ISO)


def test_composite_load_refuses_absent_and_stale_composites(tmp_path):
    _sources(tmp_path)
    with pytest.raises(CP.CompositeError, match="missing"):
        CP.load(tmp_path, ISO)
    CP.build(tmp_path, ISO)
    _write(tmp_path / "competitiveness_BRA.json", {"country": "BRA", "techs": {}})
    with pytest.raises(CP.CompositeError, match="differ"):
        CP.load(tmp_path, ISO)
