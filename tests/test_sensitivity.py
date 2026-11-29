"""Command 14: the pure parts of the global sensitivity analysis."""

from types import SimpleNamespace

import numpy as np

from gfb.sensitivity import model as M
from gfb.sensitivity import sobol as S


def test_tri_ppf_matches_the_triangular_distribution():
    u = (np.arange(200000) + 0.5) / 200000
    x = M.tri_ppf(u, 1.0, 2.0, 5.0)
    assert abs(x.mean() - (1 + 2 + 5) / 3) < 1e-3
    assert x.min() >= 1.0 and x.max() <= 5.0
    assert abs(M.tri_ppf(np.array([(2.0 - 1.0) ** 2 / ((5 - 1) * (2 - 1))]), 1.0, 2.0, 5.0)[0] - 2.0) < 1e-9      # the CDF at the mode is (c - a) / (b - a)
    assert (M.tri_ppf(np.array([0.1, 0.9]), 3.0, 3.0, 3.0) == 3.0).all()


def test_tri_ppf_rows_equals_columnwise():
    rng3 = np.array([[1.0, 2.0, 5.0], [0.0, 0.0, 1.0], [4.0, 4.0, 4.0]])
    u = np.array([0.05, 0.4, 0.97])
    X = M.tri_ppf_rows(u, rng3)
    for j in range(3):
        assert np.allclose(X[:, j], M.tri_ppf(u, *rng3[j]))


def test_weighted_median_per_row():
    L = np.array([[3.0, 1.0, 2.0], [3.0, 1.0, 2.0]])
    W = np.array([[1.0, 1.0, 1.0], [0.0, 0.0, 0.0]])
    out = M.weighted_median_per_row(L, W)
    assert out[0] == 2.0 and np.isnan(out[1])
    W2 = np.array([[1.0, 1.0, 5.0], [5.0, 1.0, 1.0]])
    assert (M.weighted_median_per_row(L, W2) == np.array([2.0, 3.0])).all()


def _st(**kw):
    base = dict(bootstrap_resamples=50, confidence_level=0.95, convergence_tolerance=0.05, sum_s1_tolerance=0.1)
    base.update(kw)
    return SimpleNamespace(**base)


def test_sobol_recovers_analytic_indices_and_converges_by_doubling():
    # Y = a + 2 b + 0.5 a c: S1(a) and ST(c) are known; d is inert
    names = ["a", "b", "c", "d"]

    def f(q):
        y = q["a"] + 2.0 * q["b"] + 0.5 * q["a"] * q["c"]
        return {"y": y}
    r = S.run_design(names, f, ("y",), _st(), 128, 4096, seed=7, label="test", log=lambda m: None)
    o = r["outputs"]["y"]
    assert o["converged"] and o["sum_S1"] <= 1.1
    assert o["ST"]["d"] < 0.02 and abs(o["S1"]["d"]) < 0.05
    assert o["ST"]["b"] > o["ST"]["c"]
    assert o["ST"]["a"] >= o["S1"]["a"] - 0.02                                       # the interaction a x c raises ST of a above S1
    assert r["evaluations"] == r["n_final"] * (len(names) + 2)


def test_first_half_of_the_design_is_a_design():
    from SALib.sample import sobol as SS

    pr = {"num_vars": 3, "names": list("abc"), "bounds": [[0, 1]] * 3}
    big = SS.sample(pr, 64, calc_second_order=False, seed=3)
    small = SS.sample(pr, 32, calc_second_order=False, seed=3)
    assert np.allclose(big[: len(small)], small)


def test_non_finite_output_stops_the_run():
    import pytest

    def f(q):
        y = q["a"].copy()
        y[3] = np.nan
        return {"y": y}
    with pytest.raises(S.SobolError):
        S.run_design(["a", "b"], f, ("y",), _st(), 16, 16, seed=1, label="t", log=lambda m: None)



def test_constant_output_is_reported_non_estimable_without_sobol_indices():
    def f(q):
        return {"constant": np.ones_like(q["a"])}
    result = S.run_design(["a", "b"], f, ("constant",), _st(), 16, 32, seed=4, label="constant", log=lambda _: None)
    output = result["outputs"]["constant"]
    assert result["n_final"] == 32
    assert output["estimability_status"] == "non_estimable_low_variance"
    assert output["convergence_status"] == "not_applicable"
    assert "ST" not in output and "sum_S1" not in output
    assert output["variance"] == 0.0


def test_bounded_share_boundary_pileup_is_not_ranked():
    def f(q):
        return {"share": np.ones_like(q["a"])}
    result = S.run_design(["a", "b"], f, ("share",), _st(), 16, 32, seed=5, label="boundary", log=lambda _: None,
                         output_bounds={"share": (0.0, 1.0)})
    output = result["outputs"]["share"]
    assert output["estimability_status"] == "non_estimable_boundary_pileup"
    assert output["boundary"]["upper_mass"] == 1.0
    assert "ST" not in output


def test_near_constant_output_is_detected_by_relative_spread():
    def f(q):
        return {"near": 1.0 + 1e-12 * q["a"]}
    result = S.run_design(["a", "b"], f, ("near",), _st(), 16, 32, seed=6, label="near", log=lambda _: None)
    output = result["outputs"]["near"]
    assert output["estimability_status"] == "non_estimable_low_variance"
    assert "S1" not in output


def test_diagnostic_only_output_is_summarized_without_sobol_indices():
    def f(q):
        return {"y": q["a"] + q["b"], "saturated": (q["a"] > 0.5).astype(float)}
    result = S.run_design(["a", "b"], f, ("y",), _st(), 16, 32, seed=7, label="diag", log=lambda _: None,
                          diagnostic_outputs=("saturated",))
    sat = result["diagnostics"]["saturated"]
    assert sat["n_final"] == result["n_final"]
    assert sat["count_true"] + sat["count_false"] == result["evaluations"]
    assert "S1" not in sat


def test_run_design_rejects_wrong_output_shape():
    import pytest
    def f(q):
        return {"y": np.ones(1)}
    with pytest.raises(S.SobolError, match="expected output shape"):
        S.run_design(["a", "b"], f, ("y",), _st(), 16, 16, seed=8, label="shape", log=lambda _: None)
