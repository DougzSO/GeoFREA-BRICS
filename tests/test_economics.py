"""Commands 12a and 12a-closure: conversions, the proposal builder and the draft diagnostics (nothing economic is active)."""

import copy
from pathlib import Path

import numpy as np
import pytest
import yaml

from gfb.core.config import load_parameters, load_settings
from gfb.core.rng import RunRng
from gfb.economics import competitiveness as C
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
    for _, e in prop["economics.efficiency"]["gas"].items():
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


# ---- D-58: new-build fossil LCOE without (base) and with (sensitivity) the carbon column of IEA and NEA 2020 --------------------------

# the ranges that were active before D-58 (USD 2024/MWh, low / central / high): the block with carbon must reproduce them
WITH_CARBON = {
    ("BRA", "coal"): (107.2897453638896, 121.1069855097282, 134.06220976943405),
    ("BRA", "gas"): (59.17926453059444, 78.52465003315419, 108.30167705630636),
    ("RUS", "coal"): (60.0, 96.45832835987326, 134.06220976943405),
    ("RUS", "gas"): (59.17926453059444, 94.27232833199588, 108.30167705630636),
    ("IND", "coal"): (60.0, 94.90919836160565, 131.81347267517458),
    ("IND", "gas"): (85.0, 87.5, 90.0),
    ("CHN", "coal"): (65.0, 90.74903473722567, 98.0074583581409),
    ("CHN", "gas"): (100.0, 103.36694843279258, 107.80195770202648),
    ("ZAF", "coal"): (60.0, 96.45832835987326, 134.06220976943405),
    ("ZAF", "gas"): (59.17926453059444, 94.27232833199588, 108.30167705630636),
}

# base of D-58, one decimal (the carbon column removed from the IEA and NEA 2020 rows; WEO 2025 values as printed)
BASE = {
    ("BRA", "coal"): (67.3, 81.1, 94.0),
    ("BRA", "gas"): (46.1, 63.4, 91.1),
    ("RUS", "coal"): (52.5, 66.9, 103.5),
    ("RUS", "gas"): (46.1, 86.9, 100.0),
    ("IND", "coal"): (52.5, 66.6, 103.5),
    ("IND", "gas"): (85.0, 87.5, 90.0),
    ("CHN", "coal"): (59.9, 65.0, 69.6),
    ("CHN", "gas"): (88.7, 93.3, 100.0),
    ("ZAF", "coal"): (52.5, 66.9, 103.5),
    ("ZAF", "gas"): (46.1, 86.9, 100.0),
}

# keys of the benchmark draws, in the order in which they consume the stream
BENCHMARK_KEYS = ["lcoe_coal", "lcoe_gas", "price_coal", "price_gas", "om_coal", "om_gas", "vshare",
                  "eff_coal.subcritical", "eff_coal.supercritical", "eff_coal.ultra_supercritical", "eff_coal.igcc", "eff_coal.unknown",
                  "eff_gas.combined_cycle", "eff_gas.iccc", "eff_gas.gas_turbine", "eff_gas.steam_turbine", "eff_gas.internal_combustion", "eff_gas.unknown"]

# efficiency ranges that were active before D-58 (they feed level (b), C13b, C13c and C14)
EFFICIENCY = {
    "coal.subcritical": (0.34, 0.36, 0.40), "coal.supercritical": (0.40, 0.40, 0.42), "coal.ultra_supercritical": (0.41, 0.43, 0.45),
    "coal.igcc": (0.40, 0.42, 0.45), "coal.unknown": (0.34, 0.40, 0.45),
    "gas.combined_cycle": (0.48, 0.58, 0.64), "gas.iccc": (0.48, 0.58, 0.64), "gas.gas_turbine": (0.31, 0.40, 0.44),
    "gas.steam_turbine": (0.31, 0.36, 0.44), "gas.internal_combustion": (0.31, 0.36, 0.44), "gas.unknown": (0.31, 0.40, 0.64),
}


def _ranges(block):
    return {(i, f): (block[f"{i}.{f}"]["low"], block[f"{i}.{f}"]["central"], block[f"{i}.{f}"]["high"]) for i in P.ISO for f in P.FUELS}


def test_with_carbon_block_equals_the_ranges_active_before_d58(prop):
    got = _ranges(prop["economics.fossil_lcoe_with_carbon_usd_mwh"])
    for key, expected in WITH_CARBON.items():
        assert got[key] == pytest.approx(expected, rel=1e-12), key


def test_base_block_removes_the_iea_nea_carbon_column(prop):
    got = _ranges(prop["economics.fossil_lcoe_usd_mwh"])
    for key, expected in BASE.items():
        assert got[key] == pytest.approx(expected, abs=0.05), key


def test_india_gas_is_the_same_in_both_blocks(prop):
    base, carbon = prop["economics.fossil_lcoe_usd_mwh"]["IND.gas"], prop["economics.fossil_lcoe_with_carbon_usd_mwh"]["IND.gas"]
    assert (base["low"], base["central"], base["high"]) == (carbon["low"], carbon["central"], carbon["high"])


@pytest.mark.parametrize("source, field", [("IEANEA20", "carbon"), ("WEO25", "includes_carbon")])
def test_a_row_without_its_carbon_field_raises(src, source, field):
    bad = copy.deepcopy(src)
    row = next(r for f in P.FUELS for rows in bad["fossil_lcoe"][f].values() for r in rows if r["source"] == source)
    row.pop(field, None)
    with pytest.raises(ValueError, match=field):
        P.fossil_block(bad)


def test_active_fossil_lcoe_equals_the_proposal_in_both_blocks(prop):
    ep, req = load_parameters(ROOT / "config" / "economics.yaml")
    for block in ("fossil_lcoe_usd_mwh", "fossil_lcoe_with_carbon_usd_mwh"):
        for iso in P.ISO:
            for f in P.FUELS:
                name = f"economics.{block}.{iso}.{f}"
                assert name in req["competitiveness"], name
                p, e = ep[name], prop[f"economics.{block}"][f"{iso}.{f}"]
                assert (p.low, p.central, p.high) == pytest.approx((e["low"], e["central"], e["high"]), rel=1e-12), name


def test_d58_changes_the_base_lcoe_draws_and_no_other_benchmark_draw():
    """Level (b), C13b, C13c and C14 read the other keys of ``benchmark_ranges``: same keys, same order, bit-identical draws."""
    ep, _ = load_parameters(ROOT / "config" / "economics.yaml")
    settings = load_settings(ROOT / "config" / "settings.yaml")
    rng = RunRng(settings.rng.root_seed)
    dist, n = settings.economics.distribution, 2000
    for iso in P.ISO:
        ranges = C.benchmark_ranges(ep, iso)
        assert list(ranges) == BENCHMARK_KEYS
        assert all(high > low for low, _, high in ranges.values()), iso          # every key consumes the stream
        before = ranges | {f"eff_{k}": v for k, v in EFFICIENCY.items()} | {f"lcoe_{f}": WITH_CARBON[(iso, f)] for f in P.FUELS}
        for tech in P.TECHS:
            def gen(iso=iso, tech=tech):
                return rng.stream(iso, tech, f"competitiveness_{dist}")
            new = C.draw_benchmarks(gen(), dist, ranges, n)
            old = C.draw_benchmarks(gen(), dist, before, n)
            assert list(new) == BENCHMARK_KEYS + ["cf_u"]
            changed = {k for k in new if not np.array_equal(new[k], old[k])}
            assert changed == ({"lcoe_coal"} if iso == "IND" else {"lcoe_coal", "lcoe_gas"}), (iso, tech)
            position = gen()
            position.random(len(BENCHMARK_KEYS) * n)
            assert np.array_equal(new["cf_u"], position.uniform(0.0, 1.0, n))
            carbon = C.draw_with_carbon(gen(), dist, C.benchmark_ranges_with_carbon(ep, iso), n)
            assert list(carbon) == ["lcoe_coal", "lcoe_gas"]
            for k in carbon:
                assert np.array_equal(carbon[k], old[k]), (iso, tech, k)         # paired: the draws used before D-58
                assert np.all(new[k] <= carbon[k]), (iso, tech, k)
