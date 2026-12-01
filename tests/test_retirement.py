"""Command 13b: going-forward cost, carbon price, replacement cost, cheapest-first allocation, observed-cost matching."""

import zipfile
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


def test_brazil_without_the_deck_raises_even_with_a_generic_file(tmp_path):
    (tmp_path / "author").mkdir()
    (tmp_path / "author" / "ccee_cvu_BRA.csv").write_text("plant,cvu_usd_mwh\nPorto do Itaqui,60\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"author/deck\.zip \(CCEE NEWAVE deck"):
        O.observed_srmc(_file_settings(tmp_path), "BRA", _korba_units())


def test_india_without_the_msedcl_file_raises(tmp_path):
    with pytest.raises(ValueError, match=r"author/msedcl\.csv \(MSEDCL monthly power purchase"):
        O.observed_srmc(_file_settings(tmp_path), "IND", _korba_units())


def test_plant_absent_from_an_existing_file_has_no_observed_value(tmp_path, monkeypatch):
    monkeypatch.setattr(O, "fx_year", lambda s, iso, year: 1.0)
    (tmp_path / "author").mkdir()
    (tmp_path / "author" / "msedcl.csv").write_text("plant,actual_mu,actual_cr\nKorba,100,50\n", encoding="utf-8")
    units = _korba_units().assign(plant_name=["Chandrapur Thermal Power Station", NTPC])
    _, bound, status = O.observed_srmc(_file_settings(tmp_path), "IND", units)
    assert np.isnan(bound[0]) and bound[1] == pytest.approx(5000.0) and status["units_matched"] == 1


def test_prefix_match_respects_word_boundaries():
    units = pd.DataFrame({"plant_name": ["Chandrapur Thermal Power Station", "Chandrapura power station"], "unit_name": ["Unit 3", "Unit 7"], "latitude": [20.0, 23.0], "longitude": [79.0, 86.0],
                          "capacity_mw": [210.0, 250.0]})
    obs = pd.DataFrame({"plant": ["Chandrapur"], "cvu_usd_mwh": [57.0]})
    v = O.match(obs, units, 0.8, 25.0, 6371.0)
    assert v[0] == 57.0 and np.isnan(v[1])


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Brazil: reviewed unit table (D-60) and cost month (D-61), synthetic deck
# ---------------------------------------------------------------------------------------------------------------------------------------------

BRA_CLAST = """ NUM  NOME CLASSE  TIPO COMB.  CUSTO   CUSTO   CUSTO   CUSTO   CUSTO
 XXXX XXXXXXXXXXXX XXXXXXXXXX XXXX.XX XXXX.XX XXXX.XX XXXX.XX XXXX.XX
    1 ALFA         Carvao      100.00  100.00  100.00  100.00  100.00
    2 BETA UM      Gas         200.00  200.00  200.00  200.00  200.00
    3 BETA DOIS    Gas         400.00  400.00  400.00  400.00  400.00
    4 GAMA         Gas         300.00  300.00  300.00  300.00  300.00
    5 DELTA        Gas           0.00    0.00    0.00    0.00    0.00
    6 EPSILON      Gas         500.00  500.00  500.00  500.00  500.00
 NUM     CUSTO
 XXXX   XXXX.XX  XX XXXX  XX XXXX
    1    150.00  11 2026  12 2026  ALFA
"""
BRA_TERM = """NUM NOME          POT  FCMX    TEIF   IP
 XXX XXXXXXXXXXXX  XXXX. XXX.  XXX.XX XXX.XX
   1 ALFA           100. 100.    0.00   0.00
   2 BETA UM        300. 100.    0.00   0.00
   3 BETA DOIS      100. 100.    0.00   0.00
   4 GAMA           100. 100.    0.00   0.00
   5 DELTA          100. 100.    0.00   0.00
   6 EPSILON        100. 100.    0.00   0.00
"""
# unit id, deck numbers, grade, decision
BRA_ROWS = [("U1", "1", "A", "accept"), ("U2", "2 + 3", "B", "accept_with_caveat"), ("U3", "4", "C", "accept"), ("U4", "6", "A", "reject"), ("U5", "", "N", "none")]
BRA_YAML = """crosswalk: table.csv
base_variant: base
variants:
  base: {grades: [A, B, C], cost: deck_month}
  first_year: {grades: [A, B, C], cost: first_study_year}
  grade_a: {grades: [A], cost: deck_month}
  grades_ab: {grades: [A, B], cost: deck_month}
  no_observed: {grades: [], cost: deck_month}
"""


def _bra_units(ids=("U1", "U2", "U3", "U4", "U5")):
    n = len(ids)
    # U4 carries the exact deck name of a deck plant: a name match must not assign it a cost
    return pd.DataFrame({"gem_unit_id": list(ids), "plant_name": ["EPSILON"] * n, "unit_name": ["1"] * n, "latitude": [-10.0] * n, "longitude": [-50.0] * n, "capacity_mw": [100.0] * n})


def _bra_setup(tmp_path, monkeypatch, rows=BRA_ROWS, config=BRA_YAML):
    (tmp_path / "author").mkdir(exist_ok=True)
    with zipfile.ZipFile(tmp_path / "author" / "deck.zip", "w") as z:
        z.writestr("CLAST.DAT", BRA_CLAST.encode("latin-1"))
        z.writestr("TERM.DAT", BRA_TERM.encode("latin-1"))
    lines = ["gem_unit_id,gem_plant,gem_unit,deck_num,aneel_ceg,grade,decision,cause"]
    lines += [f"{u},Plant {u},1,{d},CEG,{g},{dec},{'' if dec == 'accept' else 'cause'}" for u, d, g, dec in rows]
    (tmp_path / "table.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (tmp_path / "bra.yaml").write_text(config, encoding="utf-8")
    monkeypatch.setattr(O, "BRA_CONFIG", tmp_path / "bra.yaml")
    monkeypatch.setattr(O, "fx_year", lambda s, iso, year: 1.0)
    settings = _file_settings(tmp_path)
    settings.retirement.ccee_deck_month, settings.retirement.ccee_deck_year = 11, 2026
    return settings


def test_clast_parser_keeps_the_first_study_year_cost_beside_the_deck_month_cost():
    d = O.parse_clast(BRA_CLAST, BRA_TERM, 11, 2026).set_index("num")
    assert d.loc[1, "cvu_lcu"] == 150.0 and d.loc[1, "cvu_first_lcu"] == 100.0
    assert d.loc[4, "cvu_lcu"] == d.loc[4, "cvu_first_lcu"] == 300.0


def test_brazil_takes_the_costs_of_the_reviewed_table_only(tmp_path, monkeypatch):
    settings = _bra_setup(tmp_path, monkeypatch)
    obs, bound, status = O.observed_srmc(settings, "BRA", _bra_units())
    assert bound is None and obs[0] == 150.0 and obs[2] == 300.0
    assert np.isnan(obs[3]) and np.isnan(obs[4])                          # rejected and without cost: modelled, whatever the names say
    assert status["status"] == "matched" and status["variant"] == "base" and status["units_matched"] == 3 and status["units_without_deck_cost"] == []


def test_brazil_composite_row_is_the_capacity_weighted_mean(tmp_path, monkeypatch):
    obs, _, _ = O.observed_srmc(_bra_setup(tmp_path, monkeypatch), "BRA", _bra_units())
    assert obs[1] == pytest.approx((300.0 * 200.0 + 100.0 * 400.0) / 400.0)


def test_brazil_values_follow_the_order_of_the_units(tmp_path, monkeypatch):
    obs, _, _ = O.observed_srmc(_bra_setup(tmp_path, monkeypatch), "BRA", _bra_units(("U3", "U5", "U1", "U4", "U2")))
    assert obs[0] == 300.0 and obs[2] == 150.0 and np.isnan(obs[1]) and np.isnan(obs[3])


@pytest.mark.parametrize("variant, expected", [("base", [150.0, 250.0, 300.0]), ("first_year", [100.0, 250.0, 300.0]), ("grade_a", [150.0, None, None]),
                                               ("grades_ab", [150.0, 250.0, None]), ("no_observed", [None, None, None])])
def test_brazil_variants(tmp_path, monkeypatch, variant, expected):
    obs, _, status = O.observed_srmc(_bra_setup(tmp_path, monkeypatch), "BRA", _bra_units(), variant)
    for got, want in zip(obs[:3], expected, strict=True):
        assert np.isnan(got) if want is None else got == pytest.approx(want)
    assert np.isnan(obs[3:]).all()                                        # never zero: a unit without observed cost is NaN, the screen then uses the modelled cost
    assert status["variant"] == variant and status["units_matched"] == sum(x is not None for x in expected)


def test_brazil_unknown_variant_raises(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="unknown variant"):
        O.observed_srmc(_bra_setup(tmp_path, monkeypatch), "BRA", _bra_units(), "other")


def test_variant_outside_brazil_raises(tmp_path):
    with pytest.raises(ValueError, match="only BRA"):
        O.observed_srmc(_file_settings(tmp_path), "IND", _korba_units(), "base")


@pytest.mark.parametrize("ids", [("U1", "U2", "U3", "U4", "U5", "U6"), ("U1", "U2", "U3", "U4")])
def test_brazil_units_and_table_must_be_the_same_set(tmp_path, monkeypatch, ids):
    settings = _bra_setup(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="U6" if len(ids) == 6 else "U5"):
        O.observed_srmc(settings, "BRA", _bra_units(ids))


@pytest.mark.parametrize("decision", ["accept", "reject"])
def test_brazil_unknown_deck_number_raises(tmp_path, monkeypatch, decision):
    rows = [("U1", "99", "A", decision), *BRA_ROWS[1:]]
    with pytest.raises(ValueError, match="99"):
        O.observed_srmc(_bra_setup(tmp_path, monkeypatch, rows), "BRA", _bra_units())


@pytest.mark.parametrize("deck_num", ["5", "4 + 5"])
def test_brazil_accepted_unit_without_a_positive_deck_cost_is_not_zero(tmp_path, monkeypatch, deck_num):
    rows = [("U1", deck_num, "A", "accept"), *BRA_ROWS[1:]]
    obs, _, status = O.observed_srmc(_bra_setup(tmp_path, monkeypatch, rows), "BRA", _bra_units())
    assert np.isnan(obs[0]) and status["units_without_deck_cost"] == ["U1"] and status["units_matched"] == 2


@pytest.mark.parametrize("rows", [
    [BRA_ROWS[0], *BRA_ROWS],                                             # duplicated unit
    [("U1", "1", "A", "maybe"), *BRA_ROWS[1:]],                           # unknown decision
    [("U1", "1", "Z", "accept"), *BRA_ROWS[1:]],                          # unknown grade
    [("U1", "", "A", "accept"), *BRA_ROWS[1:]],                           # accepted without a deck plant
    [("U1", "1", "N", "accept"), *BRA_ROWS[1:]],                          # accepted without a grade A, B or C
    [("U1", "x", "A", "accept"), *BRA_ROWS[1:]],                          # deck number that is not a number
])
def test_brazil_invalid_table_raises(tmp_path, monkeypatch, rows):
    with pytest.raises(ValueError):
        O.observed_srmc(_bra_setup(tmp_path, monkeypatch, rows), "BRA", _bra_units())


@pytest.mark.parametrize("config", [BRA_YAML.replace("base_variant: base", "base_variant: none"), BRA_YAML.replace("[A],", "[N],"), BRA_YAML.replace("first_study_year", "last_year"),
                                    BRA_YAML.replace("table.csv", "absent.csv")])
def test_brazil_invalid_config_raises(tmp_path, monkeypatch, config):
    with pytest.raises(ValueError):
        O.observed_srmc(_bra_setup(tmp_path, monkeypatch, config=config), "BRA", _bra_units())


def test_repository_brazil_table_and_variants():
    config = O.read_bra_config()
    assert config["base_variant"] == "base" and set(config["variants"]) == {"base", "first_year", "grade_a", "grades_ab", "no_observed"}
    table = O.read_crosswalk(config["crosswalk"])
    assert list(table.columns) == list(O.CROSSWALK_COLUMNS) and not [c for c in table.columns if "cost" in c or "cvu" in c or "usd" in c]
    accepted = table[table["decision"].isin(O.ACCEPTED)]
    assert len(table) == 48 and accepted["grade"].value_counts().to_dict() == {"A": 30, "B": 6, "C": 1}
    assert (table["decision"] == "reject").sum() == 6 and (table["decision"] == "none").sum() == 5


@pytest.mark.parametrize("iso, others", [("BRA", {"first_year", "grade_a", "grades_ab", "no_observed"}), ("IND", None)])
def test_country_tech_keeps_the_base_on_top_and_stores_the_brazilian_variants(monkeypatch, iso, others):
    settings = SimpleNamespace(potential=SimpleNamespace(mc=SimpleNamespace(n_draws=2, protected_scenario_probabilities=None)), economics=SimpleNamespace(n_draws=2, distribution="d"))
    for module, name in ((R.T, "load_tables"), (R.T, "table_path"), (R.MC, "param_ranges"), (R.E, "draw_economics"), (R.E, "economic_ranges"), (R.K, "draw_benchmarks"),
                         (R.K, "benchmark_ranges"), (R.K, "fossil_units"), (R.K, "fleet_cf"), (R, "draw_retirement"), (R, "retirement_ranges")):
        monkeypatch.setattr(module, name, lambda *a: {})
    monkeypatch.setattr(R.MC, "draw_parameters", lambda *a: {"rho": None})
    monkeypatch.setattr(R, "observed_srmc", lambda s, c, u, variant=None: (variant or "base", None, {"variant": variant or "base"}))
    monkeypatch.setattr(R, "screen", lambda *a, **k: {"obs_seen": a[-3]})
    monkeypatch.setattr(R, "brazil_unit_capacity_factors", lambda s, u: (None, {}))
    monkeypatch.setattr(R, "read_cf_config", lambda: {"variants": {}})
    rng =SimpleNamespace(stream=lambda *a: None)
    res = R.country_tech(settings, None, None, iso, "solar_pv", rng, {iso: (2025, 1.0)})
    assert res["obs_seen"] == "base" and res["observed"] == {"variant": "base"}
    if others is None:
        assert "observed_variants" not in res and "capacity_factor" not in res               # D-62 runs for Brazil only
    else:
        assert set(res["observed_variants"]) == others
        assert all(v["obs_seen"] == k and v["observed"] == {"variant": k} for k, v in res["observed_variants"].items())
