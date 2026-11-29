import numpy as np
import pytest
from scipy.stats import spearmanr

from gfb.core.rng import RunRng


def test_same_triple_same_stream():
    a = RunRng(7).stream("BRA", "solar_pv", "mc").random(5)
    b = RunRng(7).stream("BRA", "solar_pv", "mc").random(5)
    assert np.array_equal(a, b)


def test_order_of_requests_does_not_matter():
    r1, r2 = RunRng(7), RunRng(7)
    r1.stream("BRA", "solar_pv", "mc")
    x1 = r1.stream("ZAF", "wind_onshore", "mc").random(4)
    x2 = r2.stream("ZAF", "wind_onshore", "mc").random(4)
    assert np.array_equal(x1, x2)


def test_different_triples_are_independent_streams():
    r = RunRng(7)
    a = r.stream("BRA", "solar_pv", "mc").triangular(0.85, 1, 1.15, 20000)
    b = r.stream("BRA", "wind_onshore", "mc").triangular(0.85, 1, 1.15, 20000)
    c = r.stream("ZAF", "solar_pv", "mc").triangular(0.85, 1, 1.15, 20000)
    for x, y in ((a, b), (a, c), (b, c)):
        assert abs(spearmanr(x, y)[0]) < 0.03


def test_the_pattern_of_source_a_is_perfectly_correlated():
    """PORT_MAP G-10: a new default_rng(42) per call gives rank-identical draws."""
    a = np.random.default_rng(42).triangular(85, 100, 115, 5000)
    b = np.random.default_rng(42).triangular(850, 1000, 1150, 5000)
    assert spearmanr(a, b)[0] == pytest.approx(1.0)


def test_manifest_records_seed_and_spawn_keys():
    r = RunRng(11)
    r.stream("RUS", "solar_pv", "weights")
    r.stream("CHN", "wind_onshore", "sobol")
    m = r.manifest()
    assert m["root_seed"] == 11 and len(m["streams"]) == 2
    assert all(len(s["spawn_key"]) == 3 for s in m["streams"])
    assert all(
        m[field]
        for field in (
            "python_version",
            "python_implementation",
            "platform_system",
            "platform_machine",
        )
    )


def test_invalid_seed_rejected():
    with pytest.raises(ValueError):
        RunRng(-1)
