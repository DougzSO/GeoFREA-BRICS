"""Command 11: tables evaluation, slope grid, Monte Carlo draws (synthetic)."""
from itertools import pairwise

import numpy as np
import pytest

from gfb.potential import fslope as FS
from gfb.potential import mc
from gfb.potential import tables as T


def _tab(ncls=2, K=3, nb=10, step=0.1):
    rng = np.random.default_rng(0)
    area = rng.random((3, 3, ncls, K, nb))
    # one pixel class mix: area increases with the slope limit, as a real f_slope would
    area = area * np.array([1.0, 2.0, 3.0])[None, None, None, :, None]
    return {"area": area, "energy": area * (np.arange(nb) + 0.5)[None, None, None, None, :] * step, "limits": np.array([5.0, 10.0, 15.0]),
            "water_km": np.array([0.0, 0.5, 1.0]), "cf_bin_step": np.float64(step)}


def test_limits_grid_includes_high_and_step():
    g = FS.limits_grid(1.72, 16.7, 0.5)
    assert g[0] == pytest.approx(1.72) and g[-1] == pytest.approx(16.7) and np.all(np.diff(g) <= 0.5 + 1e-9) and len(g) == 31
    assert FS.limits_grid(8.5, 19.0, 0.5)[-1] == 19.0 and len(FS.limits_grid(8.5, 19.0, 0.5)) == 22


def test_evaluate_matches_direct_sum_at_grid_points_and_interpolates():
    tab = _tab()
    cum = T.cumulative(tab)
    u = np.array([[1.0, 0.5]])
    r = T.evaluate(tab, cum, u, np.array([1]), np.array([0.5]), np.array([10.0]), np.array([0.3]))
    direct = (tab["area"][1, 1, 0, 1, 3:] * 1.0 + tab["area"][1, 1, 1, 1, 3:] * 0.5).sum()
    assert r["area"][0] == pytest.approx(direct)
    # half way between the slope limits 10 and 15 and the water levels 0.5 and 1.0: the mean of the four corner values
    r2 = T.evaluate(tab, cum, u, np.array([2]), np.array([0.75]), np.array([12.5]), np.array([0.3]))
    corners = [(tab["area"][2, w, 0, L, 3:] * 1.0 + tab["area"][2, w, 1, L, 3:] * 0.5).sum() for w in (1, 2) for L in (1, 2)]
    assert r2["area"][0] == pytest.approx(np.mean(corners))
    # inside a bin the cumulative loses the share of the bin below the threshold
    r3 = T.evaluate(tab, cum, u, np.array([1]), np.array([0.5]), np.array([10.0]), np.array([0.35]))
    part = tab["area"][1, 1, 0, 1, 3] * 0.5 + tab["area"][1, 1, 1, 1, 3] * 0.25
    assert r3["area"][0] == pytest.approx(direct - part)


def test_potential_decreases_with_threshold_and_increases_with_slope_limit():
    tab = _tab()
    cum = T.cumulative(tab)
    u = np.ones((1, 2))
    base = dict(p=np.array([1]), water_km=np.array([0.5]))
    a = [T.evaluate(tab, cum, u, slope_deg=np.array([10.0]), theta=np.array([th]), **base)["area"][0] for th in (0.0, 0.2, 0.5, 0.9)]
    assert all(x >= y for x, y in pairwise(a))
    s = [T.evaluate(tab, cum, u, slope_deg=np.array([L]), theta=np.array([0.0]), **base)["area"][0] for L in (5.0, 10.0, 15.0)]
    assert s[0] < s[1] < s[2]


def test_draws_are_reproducible_and_respect_ranges():
    ranges = {"rho": (1.0, 2.0, 3.0), "slope": (5.0, 10.0, 15.0), "water": (0.0, 0.5, 1.0), "theta": (0.1, 0.3, 0.4)}
    for c in mc.CODES:
        ranges[f"u{c}"] = (0.0, 0.0, 0.0) if c % 20 else (0.1, 0.2, 0.3)
    probs = {"permissive": 0.2, "central": 0.5, "restrictive": 0.3}
    a = mc.draw_parameters(np.random.default_rng(4), "triangular", ranges, probs, 5000)
    b = mc.draw_parameters(np.random.default_rng(4), "triangular", ranges, probs, 5000)
    assert np.array_equal(a["theta"], b["theta"]) and np.array_equal(a["p"], b["p"])
    assert a["slope"].min() >= 5 and a["slope"].max() <= 15 and abs(np.median(a["slope"]) - 10) < 0.5
    assert np.bincount(a["p"], minlength=3).tolist() == pytest.approx([1000, 2500, 1500], abs=150)
    assert np.all(a["u"][:, 1] == 0.0 if mc.CODES[1] % 20 else True)
    u = mc.draw_parameters(np.random.default_rng(4), "uniform", ranges, probs, 5000)
    assert u["rho"].min() >= 1 and u["rho"].max() <= 3 and abs(np.median(u["rho"]) - 2) < 0.1


def test_manuscript_numbers_validation():
    from gfb.potential import numbers as N
    good = {"numbers": {"a": {"value": 1.5, "unit": "GW", "source": "x.json: a", "command": "C11"}}}
    N.validate(good)
    for bad in ({"value": float("nan"), "unit": "GW", "source": "s", "command": "C"}, {"value": "1", "unit": "GW", "source": "s", "command": "C"},
                {"value": 1.0, "unit": "GW", "source": "", "command": "C"}, {"value": 1.0, "unit": "GW", "source": "s"}):
        with pytest.raises(N.NumbersError):
            N.validate({"numbers": {"a": bad}})
    with pytest.raises(N.NumbersError):
        N.validate({"numbers": {}})
