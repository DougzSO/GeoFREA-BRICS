"""Command 12: LCOE Monte Carlo over the bins and the activated economic parameters."""

from pathlib import Path

import numpy as np
import pytest
import yaml

from gfb.core.config import load_parameters
from gfb.economics import activate as A
from gfb.economics import lcoe as E
from gfb.economics import propose as P

ROOT = Path(__file__).resolve().parents[1]


def test_economics_yaml_loads_with_conventions_and_no_open():
    params, req = load_parameters(ROOT / "config" / "economics.yaml")
    assert len(req["lcoe"]) == 35
    assert len(params) == 106 and len(req["competitiveness"]) == 79 and len(req["retirement"]) == 106
    assert not any(p.is_open for p in params.values())
    w = params["economics.wacc_real.wind_onshore.ZAF"]
    assert "real" in w.unit and "after tax" in w.unit and "USD" in w.unit
    assert params["economics.capex_usd_per_kw.solar_pv.BRA"].unit.startswith("USD/kW DC")
    assert params["economics.capex_usd_per_kw.wind_onshore.BRA"].unit.startswith("USD/kW AC")


def test_economics_yaml_matches_the_proposal():
    src = yaml.safe_load((ROOT / "config" / "economics_sources.yaml").read_text(encoding="utf-8"))
    prop = P.build(src)
    doc = A.build(prop, src)
    cur = yaml.safe_load((ROOT / "config" / "economics.yaml").read_text(encoding="utf-8"))
    assert cur["parameters"]["economics"]["wacc_real"]["solar_pv"]["BRA"]["central"] == pytest.approx(doc["parameters"]["economics"]["wacc_real"]["solar_pv"]["BRA"]["central"])
    assert cur["stage_requirements"] == doc["stage_requirements"]


def test_wacc_cites_the_irena_survey_only_where_it_gives_a_value():
    src = yaml.safe_load((ROOT / "config" / "economics_sources.yaml").read_text(encoding="utf-8"))
    prop = P.build(src)
    survey = src["sources"]["IRENACOC23"]["abnt"]
    cur = yaml.safe_load((ROOT / "config" / "economics.yaml").read_text(encoding="utf-8"))["parameters"]["economics"]["wacc_real"]
    built = A.build(prop, src)["parameters"]["economics"]["wacc_real"]
    without = []
    for tech, by_country in built.items():
        for iso, p in by_country.items():
            used = {v["source"].split(" ")[0] for v in prop["economics.wacc_real"][f"{iso}.{tech}"]["values"]}
            assert (survey in p["source_abnt"]) == ("IRENACOC23" in used), f"{iso}.{tech}"
            assert cur[tech][iso]["source_abnt"] == p["source_abnt"], f"{iso}.{tech}"
            if "IRENACOC23" not in used:
                without.append(f"{iso}.{tech}")
    assert without == ["RUS.wind_onshore"]


def test_crf_vectorized_and_lcoe_matrix():
    r, n = np.array([0.05, 0.08]), np.array([25.0, 30.0])
    c = E.crf(r, n)
    assert c[0] == pytest.approx(0.0709525, rel=1e-5)
    e = {"capex": np.array([1000.0, 2000.0]), "fom": np.array([10.0, 20.0]), "wacc": r, "life": n, "spur": np.array([4000.0, 4000.0]), "poi": np.array([100.0, 100.0])}
    L = E.lcoe_matrix(e, np.array([0.25, 0.5]), np.array([0.0, 10.0]))
    assert L.shape == (2, 2)
    assert L[0, 0] == pytest.approx((1100 * c[0] + 10) / (0.25 * 8.76))
    assert L[1, 1] == pytest.approx(((2000 + 40 + 100) * c[1] + 20) / (0.5 * 8.76))


def test_supply_rows_is_monotone_and_median_matches():
    rng = np.random.default_rng(1)
    L = rng.uniform(20, 80, size=(5, 300))
    w = rng.uniform(1, 3, 300)
    s = np.linspace(0, 1, 21)
    sup = E.supply_rows(L, w, s)
    assert (np.diff(sup, axis=1) >= 0).all()
    med = E.weighted_median_rows(L, w)
    np.testing.assert_allclose(sup[:, 10], med, rtol=0.05)


def test_draws_are_reproducible_and_within_ranges():
    ranges = {k: (1.0, 2.0, 4.0) for k in E.ECON_KEYS}
    a = E.draw_economics(np.random.default_rng(3), "triangular", ranges, 1000)
    b = E.draw_economics(np.random.default_rng(3), "triangular", ranges, 1000)
    for k in E.ECON_KEYS:
        np.testing.assert_array_equal(a[k], b[k])
        assert a[k].min() >= 1.0 and a[k].max() <= 4.0


def test_bins_versus_pixels_validation_on_synthetic_data():
    rng = np.random.default_rng(5)
    n = 20000
    cf, dist, w = rng.uniform(0.2, 0.5, n), rng.uniform(0, 80, n), rng.uniform(0.5, 1.0, n)
    nb, nd = 160, 60
    b = np.minimum((cf / 0.005).astype(int), nb - 1)
    d = np.minimum((dist / 2.0).astype(int), nd - 1)
    area = np.bincount(b * nd + d, weights=w, minlength=nb * nd).reshape(nb, nd)
    cells = E.cells_of({"area": area, "cf_bin_step": 0.005, "dist_step_km": 2.0})
    ranges = {"capex": (800, 1000, 1400), "fom": (10, 15, 40), "wacc": (0.03, 0.05, 0.09), "life": (25, 25, 30), "spur": (800, 4000, 8000), "poi": (80, 160, 320)}
    e = E.draw_economics(np.random.default_rng(1), "triangular", ranges, 20)
    v = E.validate_bins_vs_pixels(cells, {"cf": cf, "dist": dist, "w": w}, e, 0.01)
    assert v["max_rel_diff"] < 0.01
    with pytest.raises(E.LcoeError):
        E.validate_bins_vs_pixels(cells, {"cf": cf, "dist": dist, "w": w}, e, 1e-9)
