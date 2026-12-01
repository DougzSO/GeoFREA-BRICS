"""Command 13b: going-forward cost, carbon price, replacement cost, cheapest-first allocation, observed-cost matching."""

from pathlib import Path
from types import SimpleNamespace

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


CLAST = """ NUM  NOME CLASSE  TIPO COMB.  CUSTO   CUSTO   CUSTO   CUSTO   CUSTO 
 XXXX XXXXXXXXXXXX XXXXXXXXXX XXXX.XX XXXX.XX XXXX.XX XXXX.XX XXXX.XX
    1 ANGRA 1      Nuclear      31.17   31.17   31.17   31.17   31.17
  211 BAIXADA FLU  Gas         206.48  218.52  234.93  235.75  232.25
  176 PORTO ITAQUI Carvao      150.00  150.00  150.00  150.00  150.00
 NUM     CUSTO                                  
 XXXX   XXXX.XX  XX XXXX  XX XXXX               
  176   405.28  11 2026  12 2026  PORTO ITAQUI 
  176     0.00   1 2028           PORTO ITAQUI 
"""
TERM = """NUM NOME          POT  FCMX    TEIF   IP
 XXX XXXXXXXXXXXX  XXXX. XXX.  XXX.XX XXX.XX
   1 ANGRA 1        640. 100.    0.92  14.12
 211 BAIXADA FLU    530. 100.    2.46   3.03
 176 PORTO ITAQUI   360. 100.    2.00   3.00
"""


def test_clast_parser_takes_first_year_and_applies_the_modification_of_the_deck_month():
    d = O.parse_clast(CLAST, TERM, 11, 2026)
    assert d.set_index("num").loc[211, "cvu_lcu"] == 206.48
    assert d.set_index("num").loc[176, "cvu_lcu"] == 405.28               # modification 11/2026-12/2026 applies
    assert d.set_index("num").loc[211, "cap_mw"] == 530.0
    later = O.parse_clast(CLAST, TERM, 6, 2028)                           # the open modification from 1/2028 sets the cost to zero
    assert later.set_index("num").loc[176, "cvu_lcu"] == 0.0


def test_capacity_guard_and_best_match_in_the_matching():
    units = pd.DataFrame({"plant_name": ["Baixada Fluminense", "Porto do Itaqui"], "unit_name": ["1", "1"], "latitude": [-22.7, -2.5], "longitude": [-43.2, -44.4], "capacity_mw": [530.0, 360.0]})
    obs = pd.DataFrame({"plant": ["BAIXADA FLU", "PORTO ITAQUI"], "cvu_usd_mwh": [40.0, 60.0], "cap_mw": [530.0, 3600.0]})
    v = O.match(obs, units, 0.8, 25.0, 6371.0, 0.5)
    assert v[0] == 40.0 and np.isnan(v[1])                                # the second plant fails the capacity guard


ADANI = "Korba Power Thermal Power Plant (Adani)"
NTPC = "Korba Super Thermal Power Station (NTPC)"


def _korba_units():
    return pd.DataFrame({"plant_name": [ADANI, NTPC], "unit_name": ["Unit 1", "Unit 1"], "latitude": [22.2, 22.4], "longitude": [82.7, 82.7], "capacity_mw": [300.0, 500.0]})


def test_owner_rule_keeps_the_observed_value_off_the_other_plant():
    obs = pd.DataFrame({"plant": ["Korba"], "cvu_usd_mwh": [88.0]})
    free = O.match(obs, _korba_units(), 0.8, 25.0, 6371.0)
    assert free.tolist() == [88.0, 88.0]                                  # by name alone both plants take the value
    ruled = O.match(obs, _korba_units(), 0.8, 25.0, 6371.0, owners={"Korba": NTPC})
    assert np.isnan(ruled[0]) and ruled[1] == 88.0


@pytest.mark.parametrize("owners", [{"Korba": "Plant that does not exist"}, {"Row that does not exist": NTPC}])
def test_owner_rule_with_a_missing_plant_or_row_raises(owners):
    obs = pd.DataFrame({"plant": ["Korba"], "cvu_usd_mwh": [88.0]})
    with pytest.raises(ValueError):
        O.match(obs, _korba_units(), 0.8, 25.0, 6371.0, owners=owners)


def test_owner_file_missing_or_without_the_country_raises(tmp_path):
    with pytest.raises(ValueError):
        O.read_owners("IND", tmp_path / "absent.yaml")
    f = tmp_path / "owners.yaml"
    f.write_text("BRA: {}\n", encoding="utf-8")
    with pytest.raises(ValueError):
        O.read_owners("IND", f)


def test_repository_owner_file_assigns_korba_to_ntpc():
    assert O.read_owners("IND") == {"Korba": NTPC}


def test_indian_observed_bound_applies_the_owner_rule(monkeypatch):
    monkeypatch.setattr(O, "read_msedcl", lambda s: pd.DataFrame({"plant": ["Korba"], "avg_cost_usd_mwh": [88.0]}))
    monkeypatch.setattr(O, "fx_year", lambda s, iso, year: 1.0)
    settings = SimpleNamespace(retirement=SimpleNamespace(observed_match_min_ratio=0.8, observed_match_max_km=25.0, msedcl_file="x.csv", fx_price_year=2025),
                               competitiveness=SimpleNamespace(constants=SimpleNamespace(earth_radius_km=6371.0)))
    obs, bound, status = O.observed_srmc(settings, "IND", _korba_units())
    assert obs is None and np.isnan(bound[0]) and bound[1] == 88.0
    assert status["units_matched"] == 1


def _file_settings(root):
    """Settings of ``observed_srmc`` with the data root at ``root``."""
    rt = SimpleNamespace(ccee_zip="author/deck.zip", observed_dir="author", msedcl_file="author/msedcl.csv", observed_match_min_ratio=0.8, observed_match_max_km=25.0,
                         observed_capacity_tolerance=0.5, fx_price_year=2025, base_year=2025, usd_cpi_annual_mean={2025: 1.0})
    return SimpleNamespace(retirement=rt, data_dir=lambda name: root / name, competitiveness=SimpleNamespace(constants=SimpleNamespace(earth_radius_km=6371.0)))


def test_brazil_without_deck_and_generic_file_raises(tmp_path):
    with pytest.raises(ValueError, match=r"author/deck\.zip \(CCEE NEWAVE deck.*author/ccee_cvu_BRA\.csv"):
        O.observed_srmc(_file_settings(tmp_path), "BRA", _korba_units())


def test_india_without_the_msedcl_file_raises(tmp_path):
    with pytest.raises(ValueError, match=r"author/msedcl\.csv \(MSEDCL monthly power purchase"):
        O.observed_srmc(_file_settings(tmp_path), "IND", _korba_units())


def test_plant_absent_from_an_existing_file_has_no_observed_value(tmp_path, monkeypatch):
    monkeypatch.setattr(O, "fx_year", lambda s, iso, year: 1.0)
    (tmp_path / "author").mkdir()
    (tmp_path / "author" / "ccee_cvu_BRA.csv").write_text("plant,cvu_usd_mwh\nPorto do Itaqui,60\n", encoding="utf-8")
    (tmp_path / "author" / "msedcl.csv").write_text("plant,actual_mu,actual_cr\nKorba,100,50\n", encoding="utf-8")
    units = pd.DataFrame({"plant_name": ["Porto do Itaqui", "Candiota III"], "unit_name": ["1", "1"], "latitude": [-2.5, -31.5], "longitude": [-44.4, -53.7], "capacity_mw": [360.0, 350.0]})
    obs, _, status = O.observed_srmc(_file_settings(tmp_path), "BRA", units)
    assert obs[0] == 60.0 and np.isnan(obs[1]) and status["units_matched"] == 1
    units = _korba_units().assign(plant_name=["Chandrapur Thermal Power Station", NTPC])
    _, bound, status = O.observed_srmc(_file_settings(tmp_path), "IND", units)
    assert np.isnan(bound[0]) and bound[1] == pytest.approx(5000.0) and status["units_matched"] == 1


def test_prefix_match_respects_word_boundaries():
    units = pd.DataFrame({"plant_name": ["Chandrapur Thermal Power Station", "Chandrapura power station"], "unit_name": ["Unit 3", "Unit 7"], "latitude": [20.0, 23.0], "longitude": [79.0, 86.0],
                          "capacity_mw": [210.0, 250.0]})
    obs = pd.DataFrame({"plant": ["Chandrapur"], "cvu_usd_mwh": [57.0]})
    v = O.match(obs, units, 0.8, 25.0, 6371.0)
    assert v[0] == 57.0 and np.isnan(v[1])
