"""G28 figure refinements: F4 common scale (D-73), F2 country-mask classes, scale-bar alignment, ``_groups`` untouched. Synthetic data only."""

from __future__ import annotations

from types import SimpleNamespace

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from gfb.figures import make


def _write(path, array, dtype):
    profile = {"driver": "GTiff", "height": array.shape[0], "width": array.shape[1], "count": 1, "dtype": dtype,
               "crs": "EPSG:4326", "transform": from_origin(0.0, 10.0, 1.0, 1.0)}
    if dtype == "float32":
        profile["nodata"] = float("nan")
    with rasterio.open(path, "w", **profile) as ds:
        ds.write(array.astype(dtype), 1)


def test_f4_common_scale_is_the_author_decision():
    assert make.LCOE_SCALE_USD_MWH == (20.0, 120.0)


def test_groups_unchanged():
    assert list(make._groups(["BRA", "RUS"])) == [("all", ["BRA", "RUS"]), ("BRA", ["BRA"]), ("RUS", ["RUS"])]


def test_country_mask_fraction_keeps_coastal_blocks(tmp_path):
    mask = np.zeros((10, 10), dtype="uint8")
    mask[:, :5] = 1
    mask[:, 5] = [1, 0, 0, 0, 0, 0, 0, 0, 0, 0]          # one inside pixel in a block that is mostly outside
    avail = np.full((10, 10), np.nan, dtype="float32")
    avail[2:4, 1:3] = 0.5
    _write(tmp_path / "country_mask.tif", mask, "uint8")
    _write(tmp_path / "f_avail.tif", avail, "float32")
    frac = make._country_mask_fraction(tmp_path / "country_mask.tif", tmp_path / "f_avail.tif", (5, 5))
    assert frac.shape == (5, 5)
    assert frac[0, 2] > 0                                # block with one inside pixel out of four is not rounded to zero
    assert frac[0, 4] == 0
    assert frac.max() <= 1.0


def test_country_mask_fraction_rejects_available_area_outside_the_country(tmp_path):
    mask = np.zeros((10, 10), dtype="uint8")
    mask[:, :5] = 1
    avail = np.full((10, 10), np.nan, dtype="float32")
    avail[2, 8] = 0.4                                    # available pixel outside the country
    _write(tmp_path / "country_mask.tif", mask, "uint8")
    _write(tmp_path / "f_avail.tif", avail, "float32")
    with pytest.raises(ValueError, match="outside the country mask"):
        make._country_mask_fraction(tmp_path / "country_mask.tif", tmp_path / "f_avail.tif", (5, 5))


def test_country_mask_fraction_rejects_a_different_grid(tmp_path):
    _write(tmp_path / "country_mask.tif", np.ones((10, 10), dtype="uint8"), "uint8")
    _write(tmp_path / "f_avail.tif", np.ones((8, 8), dtype="float32"), "float32")
    with pytest.raises(ValueError, match="does not share the grid"):
        make._country_mask_fraction(tmp_path / "country_mask.tif", tmp_path / "f_avail.tif", (4, 4))


def test_scale_bar_alignment():
    geo = SimpleNamespace(extent=(0.0, 1_000_000.0, 0.0, 500_000.0))
    fig, (left, right) = plt.subplots(1, 2)
    make._scale_bar_inside(left, geo, 200.0)
    make._scale_bar_inside(right, geo, 200.0, align="right")
    x_left = min(line.get_xdata()[0] for line in left.lines)
    x_right = max(max(line.get_xdata()) for line in right.lines)
    assert x_left < 100_000.0                            # lower-left
    assert x_right > 900_000.0                           # lower-right, inside the extent
    assert x_right <= 1_000_000.0
    plt.close(fig)


def test_equal_card_has_the_cell_size():
    fig = plt.figure()
    gs = fig.add_gridspec(2, 3)
    ax = fig.add_subplot(gs[0, 0])
    pos = make._equal_card(fig, gs[0, 0], ax)
    cell = gs[0, 0].get_position(fig)
    assert (pos.x0, pos.y0, pos.width, pos.height) == pytest.approx((cell.x0, cell.y0, cell.width, cell.height))
    plt.close(fig)


# --- F3: independent lower-row y-axes, each labelled (author decision 2026-12-06) -------------------------------------------------------------


def _f3_ctx(scale_by_iso):
    theta = [0.0, 0.5, 1.0]
    curve = {"theta": theta, "gw": [[1.0, 2.0, 3.0], [0.5, 1.0, 2.0], [0.1, 0.2, 0.3]],
             "literature_range": [0.0, 0.1], "central_theta": 0.05}

    def budget(k):
        return {"co2_mt_yr": {"p05": [0.8 * k] * 3, "p50": [k] * 3, "p95": [1.2 * k] * 3}, "disp_share": {"p50": [0.5] * 3}}

    def js(kind, iso):
        if kind == "potential":
            return {"techs": {"solar_pv": {"curve": curve}, "wind_onshore": {"curve": curve}}}
        k = scale_by_iso[iso]
        by_budget = {"grid": budget(k)} | {f"anchor_{a}": budget(k) for a in ("i", "ii", "iii")}
        return {"budgets": {"grid_pct_gdp": [0.5, 1.0, 2.0]}, "by_budget": by_budget,
                "anchors": {a: {"value": 1.0, "region": False} for a in ("i", "ii", "iii")}}

    s = SimpleNamespace(figures=SimpleNamespace(colors={"solar_pv": "#E69F00", "wind_onshore": "#0072B2"},
                                                width_mm={"double": 180.0, "single": 90.0}))
    return SimpleNamespace(s=s, js=js)


def test_f3_lower_row_axes_are_independent_and_labelled(monkeypatch):
    figs = {}
    monkeypatch.setattr(make.S, "save", lambda s, fig, name: figs.setdefault(name, fig))
    monkeypatch.setattr(make.S, "write_csv", lambda *a, **k: None)
    scale = {"BRA": 30.0, "RUS": 400.0, "IND": 1400.0, "CHN": 5000.0, "ZAF": 190.0}
    make.fig3(_f3_ctx(scale))
    fig = figs["fig3_potential_abatement"]
    fig.canvas.draw()
    top, bottom = fig.axes[0::2], fig.axes[1::2]
    assert len({ax.get_ylim() for ax in top}) == 1                       # potential row: one shared axis
    assert len({ax.get_ylim()[1] for ax in bottom}) == 5                 # bars: each country keeps its own scale
    for ax in bottom:                                                    # ... and every panel shows its own tick labels
        assert ax.yaxis.get_major_ticks()[0].label1.get_visible()
        assert any(t.get_text() for t in ax.get_yticklabels())
    assert any("independent" in t.get_text() for t in fig.texts)
    assert not any("independent" in t.get_text() for t in figs["fig3_potential_abatement_BRA"].texts)
    plt.close("all")


def test_f2_unavailable_class_does_not_claim_a_cause():
    # f_avail.tif stores NaN for criterion exclusion, scope masks and missing layers alike: the legend must not name one.
    assert make.F2_UNAVAILABLE_LABEL == "Inside country \u2014 unavailable/NoData (reason unresolved)"
