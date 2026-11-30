"""Command 13c: investment scenarios (D-54): per-MWh investment, lazy greedy over (stock, unit) pairs, budgets, anchors, no constants in the code."""

import ast
from pathlib import Path

import numpy as np
import pytest

from gfb.economics import investment as I

ROOT = Path(__file__).resolve().parents[1]


def test_investment_per_annual_mwh_includes_firming_as_investment():
    # 1000 USD/kW at CF 0.25 -> 1000 / (0.25 x 8.76) per annual MWh; firming 20 USD/MWh with CRF 0.1 adds 200
    v = I.investment_per_annual_mwh(np.array([1000.0]), np.array([0.25]), 20.0, 0.1, 8760.0)
    assert v[0] == pytest.approx(1000.0 / (0.25 * 8.76) + 200.0)


def test_cumulative_years_operating():
    assert I.cumulative_years_operating(10, 1.0) == pytest.approx(4.5)       # purchases of year t operate from year t + 1
    assert I.cumulative_years_operating(10, 0.0) == pytest.approx(5.5)


def _stock():
    # 2 cells x 3 bins (bin width 100: centres 50, 150, 250 USD per annual MWh); one technology each
    He = {"solar_pv": np.array([[1.0, 0.0, 0.0], [0.0, 2.0, 0.0]]), "wind_onshore": np.array([[0.0, 1.0, 0.0], [0.0, 0.0, 3.0]])}
    Hi = {k: v * 1e6 * np.array([50.0, 150.0, 250.0]) for k, v in He.items()}
    Hl = {k: v * 40.0 for k, v in He.items()}
    Hg = {k: v * 0.2 for k, v in He.items()}
    return He, Hi, Hl, Hg


def test_lazy_greedy_orders_pairs_by_investment_per_tco2_and_consumes_the_stock():
    He, Hi, Hl, Hg = _stock()
    nbr = [np.array([0, 1]), np.array([0, 1])]
    gen = np.array([2.0, 2.0])
    ef = np.array([1.0, 0.5])                                              # unit 0 displaces twice the CO2 per MWh
    p = I.lazy_greedy(He, Hi, Hl, Hg, nbr, gen, ef, 100.0, 1e12, 1e-9)
    # the cheapest pair is (bin 0 = 50, unit 0: 50 USD per tCO2/yr): 1 TWh; then unit 0 takes bin 1 (150/1 = 150) before unit 1 takes bin 0 stock (empty) or bin 1 (300)
    assert p["unit"][0] == 0
    assert p["disp"][-1] == pytest.approx(4.0)                              # both units fully displaced
    assert p["co2"][-1] == pytest.approx(2.0 * 1.0 + 2.0 * 0.5)
    assert sum(v.sum() for v in He.values()) == pytest.approx(7.0 - 4.0)   # 7 TWh of stock, 4 consumed
    # unit 0 (higher emission factor) is served from the cheaper bins first
    assert p["inv"][1] == pytest.approx(1.0 * 1e6 * 50.0)


def test_budget_cut_and_interpolation():
    He, Hi, Hl, Hg = _stock()
    p = I.lazy_greedy(He, Hi, Hl, Hg, [np.array([0, 1])] * 2, np.array([2.0, 2.0]), np.array([1.0, 0.5]), 100.0, 1e12, 1e-9)
    assert I.at_budget(p, "disp", 0.0) == 0.0
    half_first = p["inv"][1] / 2.0
    assert I.at_budget(p, "disp", half_first) == pytest.approx(p["disp"][1] / 2.0)
    assert I.at_budget(p, "disp", 1e15) == pytest.approx(p["disp"][-1])      # saturates


def test_pass_stops_at_the_largest_budget():
    He, Hi, Hl, Hg = _stock()
    p = I.lazy_greedy(He, Hi, Hl, Hg, [np.array([0, 1])] * 2, np.array([2.0, 2.0]), np.array([1.0, 0.5]), 100.0, 5.0e7, 1e-9)
    assert p["inv"][-1] >= 5.0e7 and p["disp"][-1] < 4.0


def test_no_numeric_constants_of_the_economics_in_the_investment_code():
    for f in ("investment.py", "anchors.py"):
        body = "\n".join(l for l in (ROOT / "src" / "gfb" / "economics" / f).read_text(encoding="utf-8").splitlines() if not l.strip().startswith("#"))
        for const in ("630", "3360594", "41.03", "597", "5.22", "166", "0.126"):
            assert const not in body, (f, const)


def test_observed_cost_stays_out_of_command_13c():
    tree = ast.parse((ROOT / "src" / "gfb" / "economics" / "report13c.py").read_text(encoding="utf-8"))
    generated = [n.value.strip() for n in ast.walk(tree)
                 if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.lstrip().startswith("BRA: the observed CVU")]
    assert len(generated) == 1
    assert "the investment scenarios of Command 13c do not use it" in generated[0]
    # line 10 of the tracked report is the generator's text, so a regeneration does not change it
    assert (ROOT / "docs" / "RESULTS_C13c.md").read_text(encoding="utf-8").splitlines()[9] == generated[0]
    for name in ("investment.py", "anchors.py"):
        code = (ROOT / "src" / "gfb" / "economics" / name).read_text(encoding="utf-8")
        assert not any(call in code for call in ("observed_srmc", "R.screen(", "R.country_tech(")), name
