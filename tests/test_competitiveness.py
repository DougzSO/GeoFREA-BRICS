"""Command 13: joint draws, area by bin, greedy allocation and the absence of benchmark constants outside the config."""

import re
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from gfb.core.config import load_parameters, load_settings
from gfb.core.rng import RunRng
from gfb.economics import competitiveness as K
from gfb.economics import report13
from gfb.economics.propose import ISO, TECHS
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


@pytest.fixture
def level_a_out(monkeypatch, tmp_path):
    """Level (a) of one country and technology with the repository config and synthetic tables of Command 11 (no data root)."""
    s = load_settings(ROOT / "config" / "settings.yaml")
    params, _ = load_parameters(ROOT / "config" / "parameters.yaml")
    ep, _ = load_parameters(ROOT / "config" / "economics.yaml")
    n_cf, n_dist, n = 100, 10, 300
    gen = np.random.default_rng(1)
    tab = {"limits": np.array([0.0, 10.0, 45.0]), "water_km": np.array([0.0, 1.0, 10.0]), "cf_bin_step": np.float64(0.01),
           "area": gen.uniform(1.0, 5.0, (3, 3, len(K.MC.CODES), 3, n_cf))}
    joint = tmp_path / "joint.npz"
    np.savez(joint, area=gen.uniform(1.0, 5.0, (n_cf, n_dist)), cf_bin_step=0.01, dist_step_km=10.0)
    monkeypatch.setattr(K.T, "table_path", lambda *args: None)
    monkeypatch.setattr(K.T, "load_tables", lambda *args: tab)
    monkeypatch.setattr(K.J, "full_path", lambda *args: joint)
    small = SimpleNamespace(potential=SimpleNamespace(mc=SimpleNamespace(n_draws=n, protected_scenario_probabilities=s.potential.mc.protected_scenario_probabilities)),
                            economics=SimpleNamespace(n_draws=n, distribution=s.economics.distribution, percentiles=s.economics.percentiles), competitiveness=s.competitiveness)
    out = K.country_tech(small, params, ep, "BRA", "solar_pv", RunRng(s.rng.root_seed), "a", log=lambda m: None)
    return s, out


def test_level_a_base_never_exceeds_the_sensitivity_with_carbon(level_a_out):
    s, out = level_a_out
    base, carbon = out["level_a"], out["level_a_with_carbon"]
    for key in ("technical_capacity_gw", "technical_energy_twh_yr", "unsupported_area_share_mean", "unsupported_area_share_p95"):
        assert base[key] == carbon[key], key
    rates = [f"{x:.2f}" for x in s.competitiveness.capture_rates]
    assert list(base["by_capture_rate"]) == list(carbon["by_capture_rate"]) == rates
    lower = 0
    for rate in rates:
        for metric, by_pct in base["by_capture_rate"][rate].items():
            for pct, value in by_pct.items():
                other = carbon["by_capture_rate"][rate][metric][pct]
                assert value <= other, (rate, metric, pct)
                lower += value < other
    assert lower > 0          # the carbon column of Brazil is positive: the two blocks cannot coincide


def test_report13_sensitivity_table_reports_the_with_carbon_block(level_a_out):
    s, out = level_a_out
    res = {iso: {"techs": {t: out for t in TECHS}} for iso in ISO}
    rates = [f"{x:.2f}" for x in s.competitiveness.capture_rates]
    mid = f"{s.competitiveness.map_capture_rate:.2f}"
    tables = {key: report13.level_a_table(res, key, rates, mid) for key in ("level_a", "level_a_with_carbon")}
    for key, lines in tables.items():
        assert len(lines) == 2 + len(ISO) * len(TECHS)
        assert len({line.count("|") for line in lines}) == 1
        first = [c.strip() for c in lines[2].split("|")[1:-1]]
        assert first[:2] == [ISO[0], TECHS[0]]
        for cell, rate in zip(first[3:3 + len(rates)], rates, strict=True):
            q = out[key]["by_capture_rate"][rate]["capacity_gw"]
            assert cell == f"{q['p05']:,.0f} / {q['p50']:,.0f} / {q['p95']:,.0f}", (key, rate)
    assert tables["level_a"][:2] == tables["level_a_with_carbon"][:2]
    assert tables["level_a"][2:] != tables["level_a_with_carbon"][2:]
    without = {iso: {"techs": {t: {"level_a": out["level_a"]} for t in TECHS}} for iso in ISO}
    with pytest.raises(KeyError):          # no silent fallback to the base block
        report13.level_a_table(without, "level_a_with_carbon", rates, mid)
