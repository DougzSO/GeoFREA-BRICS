"""Commands 12a and 12a-closure: conversions, the proposal builder and the draft diagnostics (nothing economic is active)."""

from pathlib import Path

import numpy as np
import pytest
import yaml

from gfb.economics import draft_closure as K
from gfb.economics import draft_lcoe as D
from gfb.economics import propose as P

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def src():
    return yaml.safe_load((ROOT / "config" / "economics_sources.yaml").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def prop(src):
    return P.build(src)


def test_fisher_roundtrip():
    assert P.real_from_nominal(0.0239, 0.0239) == pytest.approx(0.0)
    assert P.real_from_nominal(0.10, 0.0) == pytest.approx(0.10)
    assert P.real_from_nominal(0.0639, 0.0239) == pytest.approx(1.0639 / 1.0239 - 1)


def test_damodaran_floor_formula():
    assert P.damodaran_floor(0.04, 0.8, 0.0, 0.0, 0.0, 0.05) == pytest.approx(0.8 * 0.04 + 0.2 * 0.09)
    assert P.damodaran_floor(0.04, 0.8, 0.0, 0.02, 0.25, 0.05) == pytest.approx(0.8 * 0.06 * 0.75 + 0.2 * 0.09)


def test_crf_and_lcoe():
    assert D.crf(0.05, 25) == pytest.approx(0.0709525, rel=1e-5)
    assert D.lcoe_usd_mwh(1000.0, 10.0, 0.05, 25, 0.25) == pytest.approx((1000 * D.crf(0.05, 25) + 10) / (0.25 * 8.76))


def test_deflator_brings_to_base_year(src):
    assert P.deflate(100.0, 2024, src) == pytest.approx(100.0)
    assert P.deflate(100.0, 2018, src) == pytest.approx(100.0 * 313.6982 / 251.0995)


def test_wacc_high_admits_the_printed_value_and_central_is_real(prop, src):
    e = prop["economics.wacc_real"]["BRA.solar_pv"]
    printed = max(src["wacc_nominal"]["FRI26"]["values"]["BRA"]["solar_pv"], src["wacc_nominal"]["IRENACOC23"]["values"]["BRA"]["solar_pv"])
    assert e["high"] == pytest.approx(round(printed, 4))
    assert e["low"] <= e["central"] < e["high"]
    assert e["decision"] == "D-44"


def test_proposal_covers_every_country_technology_with_ordered_ranges(prop):
    for label in ("economics.wacc_real", "economics.capex_usd_per_kw", "economics.fixed_om_usd_per_kw_year"):
        assert len(prop[label]) == len(P.ISO) * len(P.TECHS)
        for k, e in prop[label].items():
            assert e["low"] <= e["central"] <= e["high"], k
            assert e["tier"] in ("PARTIAL", "PROPOSED"), k


def test_no_economic_parameter_is_open_and_ranges_are_ordered(prop):
    for t in P.TECHS:
        e = prop["economics.economic_life_years"][t]
        assert e["low"] < e["high"] and e["tier"] == "PROPOSED"
    for iso in P.ISO:
        for f in P.FUELS:
            for block in ("economics.fossil_lcoe_usd_mwh", "economics.fuel_price"):
                e = prop[block][f"{iso}.{f}"]
                assert e["low"] <= e["central"] <= e["high"]
                assert e["tier"] in ("PARTIAL", "AUTHOR_ASSUMPTION")
    sp = prop["economics.connection"]["spur_usd_per_mw_km"]
    assert 0 < sp["low"] < sp["central"] < sp["high"]
    assert prop["economics.value_adjustment"]["capture_rate_scenarios"] == [1.0, 0.85, 0.7]
    for tech, e in prop["economics.efficiency"]["gas"].items():
        assert 0 < e["low"] <= e["central"] <= e["high"] < 1


def test_proxy_countries_use_the_set_of_other_countries(prop):
    pool = [prop["economics.fossil_lcoe_usd_mwh"][f"{i}.coal"] for i in ("BRA", "CHN", "IND")]
    z = prop["economics.fossil_lcoe_usd_mwh"]["ZAF.coal"]
    assert z["tier"] == "AUTHOR_ASSUMPTION"
    assert z["low"] == min(p["low"] for p in pool) and z["high"] == max(p["high"] for p in pool)


def test_proposed_file_is_marked_not_active():
    text = (ROOT / "config" / "economics_proposed.yaml").read_text(encoding="utf-8")
    assert "NOT ACTIVE" in text.splitlines()[0]
    # Command 12 activates the accepted parameters in a separate, generated file
    assert "GENERATED" in (ROOT / "config" / "economics.yaml").read_text(encoding="utf-8").splitlines()[0]


def test_weighted_quantile_and_share():
    v, w = np.array([3.0, 1.0, 2.0]), np.array([1.0, 1.0, 2.0])
    assert K.weighted_quantile(v, w, 0.5) == 2.0
    assert K.weighted_share_at_or_below(v, w, 2.0) == pytest.approx(0.75)


def test_srmc_formula():
    # 10 USD/MMBtu at 50% efficiency: heat rate = 3.6e6 kJ/MWh / 1,055,056 kJ/MMBtu / 0.5 = 6.8243 MMBtu/MWh -> 68.243 USD/MWh, plus 2 of variable O&M
    assert K.srmc_usd_mwh(10.0, 0.5, 2.0, 1055056.0, 3600.0) == pytest.approx(10.0 * 3.6e6 / 1055056.0 / 0.5 + 2.0, rel=1e-9)
    assert K.srmc_usd_mwh(10.0, 0.5, 2.0, 1055056.0, 3600.0) == pytest.approx(70.2428, rel=1e-5)


def test_coal_energy_content_per_tonne(src):
    c = src["conversions"]
    mmbtu_per_t = c["coal_reference_kcal_per_kg"] * 1000.0 * c["kcal_it_to_kj"] / c["kj_per_mmbtu"]
    assert mmbtu_per_t == pytest.approx(23.81, abs=0.01)


def test_lcoe_cells_connection_adds_cost():
    joint = {"area": np.array([[0.0, 5.0], [3.0, 0.0]]), "cf_bin_step": 0.1, "dist_step_km": 10.0}
    c = K.lcoe_cells(joint, capex=1000.0, spur_per_kw_km=4.0, poi=150.0, fom=20.0, rate=0.05, years=25)
    assert len(c["w"]) == 2 and (c["lcoe"] > c["lcoe_no_connection"]).all()
