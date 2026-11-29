"""Command 13: joint draws, area by bin, greedy allocation and the absence of benchmark constants outside the config."""

import re
from pathlib import Path

import numpy as np
import pytest

from gfb.economics import competitiveness as K
from gfb.potential import tables as T

ROOT = Path(__file__).resolve().parents[1]


def _tab(nb=8, ncls=3, K_=4):
    rng = np.random.default_rng(0)
    area = rng.uniform(0.0, 10.0, size=(3, 3, ncls, K_, nb))
    return {"area": area, "energy": area * 0.3, "limits": np.array([1.0, 2.0, 3.0, 4.0]), "water_km": np.array([0.0, 0.5, 1.0]), "cf_bin_step": 0.1}


def test_area_by_bin_sums_to_evaluate_without_threshold():
    tab = _tab()
    cum = T.cumulative(tab)
    n = 6
    rng = np.random.default_rng(1)
    u = rng.uniform(0, 1, (n, 3))
    p = rng.integers(0, 3, n)
    w = rng.uniform(0, 1, n)
    s = rng.uniform(1.0, 4.0, n)
    ev = T.evaluate(tab, cum, u, p, w, s, np.zeros(n))
    a = K.area_by_bin(tab, u, p, w, s)
    np.testing.assert_allclose(a.sum(axis=1), ev["area"], rtol=1e-10)


def test_threshold_mask_matches_cumulative_evaluate():
    tab = _tab()
    cum = T.cumulative(tab)
    n = 5
    u = np.ones((n, 3))
    p = np.ones(n, dtype=int)
    w = np.full(n, 0.5)
    s = np.full(n, 2.5)
    theta = np.array([0.0, 0.13, 0.25, 0.5, 0.79])
    ev = T.evaluate(tab, cum, u, p, w, s, theta)
    a = K.area_by_bin(tab, u, p, w, s) * K.threshold_mask(theta, 0.1, 8)
    np.testing.assert_allclose(a.sum(axis=1), ev["area"], rtol=1e-10)


def test_greedy_pass_consumes_energy_and_does_not_double_count():
    # one cell, cumulative energy by LCOE bin: 10 TWh at or below bin 2
    C = np.array([[0.0, 5.0, 10.0, 10.0]])
    nbr = [np.array([0]), np.array([0]), np.array([0])]
    order = np.array([0, 1, 2])
    kbin = np.array([2, 2, 2])
    gen = np.array([6.0, 6.0, 3.0])
    ok = K.greedy_pass(C.copy(), nbr, order, kbin, gen)
    assert ok.tolist() == [True, False, True]       # 6 TWh used, 4 left: the second unit (6) fails, the third (3) fits
    C2 = C.copy()
    K.greedy_pass(C2, nbr, order, kbin, gen)
    assert C2[0, 2] == pytest.approx(1.0)
    assert (np.diff(C2[0]) >= -1e-12).all()


def test_greedy_pass_respects_the_lcoe_threshold():
    C = np.array([[0.0, 4.0, 4.0, 9.0]])
    ok = K.greedy_pass(C.copy(), [np.array([0])], np.array([0]), np.array([1]), np.array([5.0]))
    assert not ok[0]
    ok = K.greedy_pass(C.copy(), [np.array([0])], np.array([0]), np.array([3]), np.array([5.0]))
    assert ok[0]


def test_neighbours_by_geodesic_distance():
    nb = K.neighbours(np.array([0.0, 0.0, 10.0]), np.array([0.0, 0.2, 0.0]), np.array([0.0]), np.array([0.0]), 30.0, 6371.0088)
    assert sorted(nb[0].tolist()) == [0, 1]          # 0.2 degree is about 22 km; 10 degrees is about 1,111 km


def test_srmc_and_coal_price_conversion():
    class C:
        kj_per_mmbtu = 1055056.0
        kj_per_kwh = 3600.0
        kcal_it_to_kj = 4.1868
        coal_reference_kcal_per_kg = 6000.0
    assert K.srmc_matrix(np.array([10.0]), np.array([0.5]), np.array([2.0]), C)[0] == pytest.approx(70.2428, rel=1e-5)
    assert K.coal_price_per_mmbtu(np.array([100.0]), C)[0] == pytest.approx(100.0 / 23.81, rel=1e-3)


def test_unit_classes_cover_the_gem_technologies():
    assert set(K.COAL_CLASSES) >= {"subcritical", "supercritical", "ultra_supercritical", "igcc", "unknown"}
    assert set(K.GAS_CLASSES) >= {"combined_cycle", "gas_turbine", "steam_turbine", "internal_combustion", "iccc", "unknown"}


def test_no_benchmark_constants_outside_the_config():
    # physical constants and benchmark values live in config/settings.yaml and config/economics.yaml, not in the code of Command 13
    forbidden = [r"1055056", r"4\.1868", r"\b8760\b", r"\b3600\b", r"6371", r"\b23\.81\b", r"\b3\.412\b", r"\b0\.58\b", r"\b675\b", r"\b19\.89\b"]
    for f in ("competitiveness.py", "report13.py"):
        text = (ROOT / "src" / "gfb" / "economics" / f).read_text(encoding="utf-8")
        code = "\n".join(l for l in text.split("\n") if not l.strip().startswith("#"))
        # strip docstrings
        code = re.sub(r'""".*?"""', "", code, flags=re.S)
        for pat in forbidden:
            assert not re.search(pat, code), f"{f}: constant {pat} in the code"
