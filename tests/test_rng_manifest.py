import json

import pytest

from gfb.core.rng import merge_rng_manifests, write_rng_manifest


def _manifest(streams):
    return {
        "root_seed": 20260623,
        "numpy_version": "2.4.6",
        "python_version": "3.11.9",
        "python_implementation": "CPython",
        "platform_system": "Windows",
        "platform_machine": "AMD64",
        "bit_generator": "PCG64",
        "streams": streams,
    }


def _stream(country, tech="solar_pv", analysis="ahp_perturbation", spawn=(1, 2, 3)):
    return {"country": country, "tech": tech, "analysis": analysis, "spawn_key": list(spawn)}


def test_partial_manifest_merge_preserves_untouched_countries():
    old = _manifest([_stream("BRA"), _stream("RUS")])
    current = _manifest([_stream("ZAF"), _stream("BRA")])
    merged = merge_rng_manifests(old, current)
    assert {x["country"] for x in merged["streams"]} == {"BRA", "RUS", "ZAF"}
    assert len(merged["streams"]) == 3


def test_manifest_merge_rejects_environment_mismatch():
    old = _manifest([_stream("BRA")])
    new = _manifest([_stream("ZAF")])
    new["root_seed"] = 7
    try:
        merge_rng_manifests(old, new)
    except ValueError as exc:
        assert "root_seed" in str(exc)
    else:
        raise AssertionError("Expected root-seed mismatch to be rejected")


def test_manifest_merge_rejects_conflicting_spawn_keys():
    old = _manifest([_stream("BRA", spawn=(1, 2, 3))])
    new = _manifest([_stream("BRA", spawn=(9, 9, 9))])
    try:
        merge_rng_manifests(old, new)
    except ValueError as exc:
        assert "spawn key" in str(exc)
    else:
        raise AssertionError("Expected conflicting spawn key to be rejected")


@pytest.mark.parametrize(
    "field",
    (
        "python_version",
        "python_implementation",
        "platform_system",
        "platform_machine",
    ),
)
def test_manifest_merge_rejects_runtime_mismatch(field):
    old = _manifest([_stream("BRA")])
    new = _manifest([_stream("ZAF")])
    new[field] = "different-runtime"

    with pytest.raises(ValueError, match=field):
        merge_rng_manifests(old, new)


def test_manifest_merge_accepts_legacy_manifest_without_runtime_fields():
    old = _manifest([_stream("BRA")])
    current = _manifest([_stream("ZAF")])
    runtime_fields = (
        "python_version",
        "python_implementation",
        "platform_system",
        "platform_machine",
    )
    for field in runtime_fields:
        old.pop(field)

    merged = merge_rng_manifests(old, current)

    assert {item["country"] for item in merged["streams"]} == {"BRA", "ZAF"}
    assert all(merged[field] == current[field] for field in runtime_fields)


def test_write_rng_manifest_merges_partial_runs_and_writes_atomically(tmp_path):
    path = tmp_path / "qc" / "rng_manifest.json"
    first = _manifest([_stream("BRA"), _stream("RUS")])
    current = _manifest([_stream("ZAF"), _stream("BRA")])

    write_rng_manifest(path, first)
    merged = write_rng_manifest(path, current)
    persisted = json.loads(path.read_text(encoding="utf-8"))

    assert {item["country"] for item in merged["streams"]} == {"BRA", "RUS", "ZAF"}
    assert persisted == merged
    assert path.with_name(path.name + ".lock").is_file()
    assert not list(path.parent.glob(f".{path.name}.*.tmp"))


def test_write_rng_manifest_conflict_preserves_previous_file(tmp_path):
    path = tmp_path / "rng_manifest.json"
    previous = _manifest([_stream("BRA", spawn=(1, 2, 3))])
    conflicting = _manifest([_stream("BRA", spawn=(9, 8, 7))])

    write_rng_manifest(path, previous)
    original_bytes = path.read_bytes()

    with pytest.raises(ValueError, match="spawn key"):
        write_rng_manifest(path, conflicting)

    assert path.read_bytes() == original_bytes
