from gfb.core.rng import merge_rng_manifests


def _manifest(streams):
    return {
        "root_seed": 20260623,
        "numpy_version": "2.4.6",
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
