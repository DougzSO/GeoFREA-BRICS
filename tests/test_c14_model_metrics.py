from types import SimpleNamespace

import numpy as np
import pytest

from gfb.sensitivity import model as M
from gfb.sensitivity.model import bounded_displacement_share


def test_potential_outputs_match_c11_area_capacity_and_energy_units(monkeypatch):
    model = object.__new__(M.CountryModel)
    stock = SimpleNamespace(
        j=np.array([1.0, 1.0]), b=np.array([0, 0]),
        cf=np.array([0.2, 0.3]), dist=np.array([100.0, 200.0]),
    )
    model.t = {"solar_pv": {"tab": object(), "cum": object(), "step": 1, "a_cen": 1.0, "stock": stock}}
    monkeypatch.setattr(M.T, "evaluate", lambda *args: {
        "area": np.array([10.0, 20.0]), "energy": np.array([2.0, 3.0]),
    })
    monkeypatch.setattr(M.K, "draw_factors", lambda tab, d11, sl, step, a_cen: (
        np.ones((sl.stop - sl.start, 1)), None
    ))
    monkeypatch.setattr(M.E, "lcoe_matrix", lambda ec, cf, dist: np.full((len(next(iter(ec.values()))), len(cf)), 42.0))
    d11 = {
        "rho": np.array([1000.0, 2000.0]), "u": np.zeros((2, 1)),
        "p": np.zeros(2, dtype=int), "water": np.zeros(2),
        "slope": np.zeros(2), "theta": np.zeros(2),
    }
    out = model.potential_and_lcoe("solar_pv", d11, {"capex": np.ones(2)}, chunk=1)
    np.testing.assert_allclose(out["available_area_km2"], [10.0, 20.0])
    np.testing.assert_allclose(out["gw"], [10.0, 40.0])
    np.testing.assert_allclose(out["twh_yr"], [17.52, 52.56])
    np.testing.assert_allclose(out["lcoe_median"], [42.0, 42.0])


def test_displacement_share_clips_only_small_floating_point_excess():
    assert bounded_displacement_share(1.0 + 5e-11) == 1.0
    assert bounded_displacement_share(-5e-11) == 0.0
    assert bounded_displacement_share(0.45) == 0.45


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -1e-5, 1.00001])
def test_displacement_share_rejects_nonfinite_or_physically_invalid_values(value):
    with pytest.raises(ValueError):
        bounded_displacement_share(value)
