"""Skip of the restrictive scenario per country (owner decision 2026-12-01, L-57)."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from gfb.core import restrictive as R
from gfb.criteria import run as RUN
from gfb.potential import mc as MC


def _cfg(tmp_path, text):
    p = tmp_path / "skip.yaml"
    p.write_text(text, encoding="utf-8")
    return p


@pytest.fixture
def skip_rus(tmp_path, monkeypatch):
    """The skip mechanism is still supported; the shipped config no longer lists RUS, so these tests list it themselves."""
    monkeypatch.setattr(R, "CONFIG", _cfg(tmp_path, "skip_restrictive:\n  RUS: 'L-57 test'\n"))


def test_the_shipped_config_skips_no_country():
    # G32-S4 (owner decision 2026-12-02): the RUS restrictive buffer was reopened, so no country is skipped
    assert set(R.load_skips()) == set()


def test_malformed_entries_are_errors(tmp_path):
    with pytest.raises(R.RestrictiveSkipError):
        R.load_skips(_cfg(tmp_path, "skip_restrictive:\n  rus: reason\n"))
    with pytest.raises(R.RestrictiveSkipError):
        R.load_skips(_cfg(tmp_path, "skip_restrictive:\n  RUS: ''\n"))


def test_empty_config_skips_nothing(tmp_path):
    assert not R.is_skipped("RUS", _cfg(tmp_path, "skip_restrictive: {}\n"))


def test_buffer_stage_is_not_needed_for_a_skipped_country(tmp_path, skip_rus):
    ctx = SimpleNamespace(iso="RUS", protected="restrictive")
    missing = tmp_path / "wdpa_buffer.tif"
    assert RUN.restrictive_buffer_needed(ctx, False, missing, {}) is False
    assert RUN.restrictive_buffer_needed(SimpleNamespace(iso="ZAF", protected="restrictive"), False, missing, {}) is True
    assert RUN.restrictive_buffer_needed(SimpleNamespace(iso="ZAF", protected="central"), False, missing, {}) is False


def test_criteria_run_of_a_skipped_country_returns_without_reading_anything(capsys, skip_rus):
    r = RUN.run_country(None, None, "RUS", False, False, None, protected="restrictive")
    assert r["restrictive"] == R.NOT_COMPUTED and r["correlation"] == {}
    assert "not computed (L-57)" in capsys.readouterr().out


def test_summary_ignores_undefined_draws_and_reports_how_many():
    x = np.array([1.0, 2.0, 3.0, np.nan, np.nan])
    s = MC.summarize(x, [5, 50, 95])
    assert s["n_valid"] == 3 and s["n_draws"] == 5
    assert s["p50"] == 2.0 and np.isfinite(s["mean"])


def test_summary_of_all_undefined_draws_is_not_computed_not_a_number():
    s = MC.summarize(np.array([np.nan, np.nan]), [5, 95])
    assert s["n_valid"] == 0 and s["p05"] is None and s["mean"] is None
