"""Command 13b: going-forward cost, carbon price, replacement cost, cheapest-first allocation, observed-cost matching."""

import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from gfb.core.config import load_parameters
from gfb.economics import observed as O
from gfb.economics import retirement as R
from gfb.economics.propose import ISO, TECHS

ROOT = Path(__file__).resolve().parents[1]


def test_going_forward_adds_fixed_costs_per_mwh():
    # 100 USD/kW-yr at a capacity factor of 0.5 is 100 / (0.5 x 8.76) USD/MWh
    g = R.going_forward(np.array([30.0]), np.array([100.0]), np.array([0.5]), 8760.0)
    assert g[0] == pytest.approx(30.0 + 100.0 / (0.5 * 8.76))


def test_emission_factor_and_carbon_price():
    ef = R.emission_factor(np.array([96.1]), np.array([0.40]), 3600.0)
    assert ef[0] == pytest.approx(96.1 * 3.6 / 0.40 / 1000.0)          # about 0.865 t/MWh
    p = R.carbon_price(np.array([80.0]), np.array([50.0]), ef)
    assert p[0] == pytest.approx(30.0 / ef[0])
    assert R.carbon_price(np.array([40.0]), np.array([50.0]), ef)[0] == 0.0
    assert R.carbon_price(np.array([40.0]), np.array([50.0]), ef, firming=20.0)[0] == pytest.approx(10.0 / ef[0])


def test_unamortized_value():
    v = R.unamortized_value(1000.0, np.array([100.0, 100.0, 100.0]), np.array([0.0, 20.0, 50.0]), 40.0)
    assert v == pytest.approx([1000.0 * 100_000, 0.5 * 1000.0 * 100_000, 0.0])


def test_cost_pass_takes_cheapest_energy_first_and_consumes():
    # two cells, three LCOE bins; bin centres 10, 20, 30 USD/MWh
    He = np.array([[1.0, 1.0, 1.0], [0.0, 2.0, 0.0]])
    Hl = He * np.array([10.0, 20.0, 30.0])
    Hi = He * 100.0
    nbr = [np.array([0, 1]), np.array([0, 1])]
    served, lc, inv = R.cost_pass(He, Hl, Hi, nbr, np.array([0, 1]), np.array([2.0, 5.0]))
    # unit 0 needs 2: bin 0 (1.0 at 10) and half of bin 1 (3.0 available, 1.0 needed) -> mean (10 + 20) / 2
    assert served[0] and lc[0] == pytest.approx(15.0)
    assert inv[0] == pytest.approx(200.0)
    # unit 1 needs 5 but only 5 - 2 = 3 is left: not served and consumes nothing
    assert not served[1] and np.isnan(lc[1])
    assert He.sum() == pytest.approx(3.0)                                # only unit 0 consumed


def test_select_share_and_capacity_by_price():
    gen = np.array([1.0, 2.0, 3.0, 4.0])
    served = np.array([True, True, True, False])
    key = np.array([3.0, 1.0, 2.0, 0.0])
    w = R.select_share(key, served, gen, 2.5)                            # unit 1 (2.0) then half of unit 2 (0.5 of 3.0)
    assert w.tolist() == pytest.approx([0.0, 1.0, 0.5 / 3.0, 0.0])
    assert R.select_share(key, served, gen, 7.0) is None                 # served generation is 6
    p = np.array([10.0, 20.0, 30.0, 5.0])
    c = R.capacity_by_price(p, served, gen, np.array([0.0, 10.0, 25.0, 100.0]))
    assert c.tolist() == [0.0, 1.0, 3.0, 6.0]


def test_cost_per_tco2_of_the_difference_equals_the_carbon_price():
    """Consistency (D-52e): the cost difference per tCO2 of a unit is its break-even carbon price."""
    gen_twh, gfc, ef, lcoe, cr = 2.0, 55.0, 0.9, 70.0, 0.85
    eff_l = lcoe / cr
    a_bn = max(0.0, eff_l - gfc) * gen_twh / 1e3
    co2_mt = gen_twh * ef
    assert a_bn * 1e3 / co2_mt == pytest.approx(R.carbon_price(np.array([eff_l]), np.array([gfc]), np.array([ef]))[0])


def test_retirement_parameters_exist_and_no_benchmark_constants_in_code():
    ep, req = load_parameters(ROOT / "config" / "economics.yaml")
    for iso in ISO:
        for t in TECHS:
            r = R.retirement_ranges(ep, iso, t)
            assert all(lo <= c <= hi for lo, c, hi in r.values())
    assert not [n for n in req["retirement"] if ep[n].is_open]
    for f in ("retirement.py", "observed.py", "report13b.py"):
        code = (ROOT / "src" / "gfb" / "economics" / f).read_text(encoding="utf-8")
        body = "\n".join(l for l in code.splitlines() if not l.strip().startswith("#"))
        for const in ("16.53", "0.126", "5.68", "96.1", "56.1", "36.81", "15.76", "2189", "1148"):
            assert const not in body, (f, const)


def test_observed_matching_by_name_and_distance():
    units = pd.DataFrame({"plant_name": ["Usina Termelétrica Norte Fluminense", "Porto do Pecém I", "Candiota III"], "unit_name": ["Unit 1", "Unit 1", "Unit 1"],
                          "latitude": [-22.3, -3.5, -31.5], "longitude": [-41.7, -38.8, -53.7], "capacity_mw": [800.0, 360.0, 350.0]})
    obs = pd.DataFrame({"plant": ["UTE NORTE FLUMINENSE", "Porto do Pecem I", "Plant that does not exist"], "cvu_usd_mwh": [45.0, 38.0, 99.0],
                        "lat": [-22.3, -3.5, 0.0], "lon": [-41.7, -38.8, 0.0]})
    v = O.match(obs, units, 0.6, 25.0, 6371.0)
    assert v[1] == 38.0 and np.isnan(v[2])
    far = obs.assign(lat=[-10.0, -3.5, 0.0], lon=[-41.7, -38.8, 0.0])
    assert np.isnan(O.match(far, units, 0.6, 25.0, 6371.0)[0])


def test_observed_reader_requires_columns(tmp_path):
    f = tmp_path / "x.csv"
    f.write_text("plant,other\nA,1\n", encoding="utf-8")
    with pytest.raises(ValueError):
        O.read_observed(f)
