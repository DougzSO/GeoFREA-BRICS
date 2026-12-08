"""Downstream of the skipped restrictive scenario (owner decision 2026-12-01, L-57): draws, economics, joint and manuscript numbers."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from gfb.core import restrictive as R
from gfb.economics import competitiveness as K
from gfb.potential import mc as MC
from gfb.potential import numbers as N
from gfb.potential import tables as T


def test_restrictive_index_follows_the_table_order():
    assert T.SCENARIOS[R.RESTRICTIVE_INDEX] == "restrictive"


def test_defined_draws_keep_every_other_scenario(tmp_path):
    cfg = tmp_path / "skip.yaml"
    cfg.write_text("skip_restrictive:\n  RUS: 'L-57 test'\n", encoding="utf-8")
    p = np.array([0, 2, 1, 2, 1, 0])
    assert R.defined_draws("ZAF", {"p": p}, cfg) is None
    idx = R.defined_draws("RUS", {"p": p}, cfg)
    assert idx.tolist() == [0, 2, 4, 5]
    d = {"p": p, "rho": np.arange(6.0), "u": np.ones((6, 3)), "scalar": 7.0}
    t = R.take_draws(d, idx, 6)
    assert t["p"].tolist() == [0, 1, 1, 0] and t["rho"].tolist() == [0.0, 2.0, 4.0, 5.0] and t["u"].shape == (4, 3) and t["scalar"] == 7.0
    assert R.take_draws(d, None, 6) is d
    assert R.conditional_note(4, 6) == {"restrictive": R.NOT_COMPUTED, "conditional_on": ["permissive", "central"], "n_draws_defined": 4, "n_draws_total": 6}


@pytest.fixture
def skip_rus(tmp_path, monkeypatch):
    """The skip mechanism is still supported; the shipped config no longer lists RUS (G32-S4), so these tests list it themselves."""
    cfg = tmp_path / "skip_cfg.yaml"
    cfg.write_text("skip_restrictive:\n  RUS: 'L-57 test'\n", encoding="utf-8")
    monkeypatch.setattr(R, "CONFIG", cfg)


def test_area_by_bin_is_undefined_on_the_missing_slice_and_defined_on_the_kept_draws(skip_rus):
    nb, ncls, nl, nw = 4, 2, 3, 3
    area = np.ones((3, nw, ncls, nl, nb))
    area[2] = np.nan                                           # the restrictive slice of a skipped country
    tab = {"limits": np.array([0.0, 5.0, 10.0]), "water_km": np.array([0.0, 1.0, 2.0]), "area": area}
    n = 6
    d = {"u": np.full((n, ncls), 0.5), "p": np.array([0, 2, 1, 2, 1, 0]), "water": np.full(n, 1.0), "slope": np.full(n, 5.0)}
    full = K.area_by_bin(tab, d["u"], d["p"], d["water"], d["slope"])
    assert np.isnan(full[[1, 3]]).all()                        # without the restriction the two restrictive draws poison any summary
    idx = R.defined_draws("RUS", d)
    kept = R.take_draws(d, idx, n)
    out = K.area_by_bin(tab, kept["u"], kept["p"], kept["water"], kept["slope"])
    assert out.shape == (4, nb) and np.isfinite(out).all()


def test_validation_of_d49_refuses_a_skipped_country(skip_rus):
    with pytest.raises(K.CompetitivenessError, match=R.NOT_COMPUTED.split(" (")[0]):
        K.validate_joint(None, None, None, "RUS", "solar_pv", None, None, None, None, None, None, None, None)


def _qc(tmp_path):
    qc = tmp_path / "qc"
    qc.mkdir()
    crit = {"techs": {t: {"country_km2": 1.0, "available_km2": 1.0, "available_share_of_country": 1.0, "removed_by_cf_min_km2": 0.0, "available_before_cf_min_km2": 1.0} for t in N.TECHS}}
    q = {"p05": 1.0, "p50": 2.0, "p95": 3.0, "mean": 2.0}
    undefined = {"p05": None, "p50": None, "p95": None, "mean": None, "n_valid": 0, "n_draws": 3}
    block = {"gw": q, "twh_yr": q, "area_km2": q}
    pot = {"techs": {t: {"main": block, "alternative": block | {"gw": undefined}, "central": {"area_km2": 1.0, "gw": 1.0, "twh": 1.0}, "ceiling_lopez_style": {"gw": 1.0},
                         "sanity": {"installed_gw": 1.0, "p05_over_installed": 1.0}, "at_literature_theta": {}} for t in N.TECHS}}
    unc = {"techs": {t: {"n_realizations": 1, "acceptance_rate": 1.0, "zones": {}} for t in N.TECHS}}
    for name, doc in (("criteria", crit), ("potential", pot), ("uncertainty", unc)):
        (qc / f"{name}_RUS.json").write_text(json.dumps(doc), encoding="utf-8")
    return SimpleNamespace(data_dir=lambda _: tmp_path)


def test_manuscript_numbers_tolerate_an_undefined_potential_block(tmp_path, monkeypatch):
    monkeypatch.setattr(N, "ISO", ("RUS",))
    settings = _qc(tmp_path)
    doc = N.build(Path(__file__).resolve().parents[1], settings, allow_missing=True)   # partial fixture: only the C8, C10 and C11 reports
    N.validate(doc)                                            # no NaN or None reaches the file
    assert "RUS.solar_pv.potential_gw.main.p50" in doc["numbers"]
    assert "RUS.solar_pv.potential_gw.alternative.p50" not in doc["numbers"]


def test_curve_percentiles_ignore_the_undefined_draws():
    x = np.array([1.0, np.nan, 3.0, np.nan, 5.0])
    q = MC.percentiles_defined(x, [5, 50, 95])
    assert np.isfinite(q).all() and q[1] == 3.0
    assert np.isnan(np.percentile(x, [50])).all()              # the plain call would put NaN in the curve and in the JSON
    assert np.isnan(MC.percentiles_defined(np.array([np.nan, np.nan]), [5, 95])).all()
