"""Author-approved exception to the D-49 validation (D-69, G32-S4): one case accepted, everything else still blocked, raw values kept."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from gfb.economics import competitiveness as K

REPO = Path(__file__).resolve().parents[1]
EXC_FILE = REPO / "config" / "d49_exception_g32s4.yaml"
TOL = 0.02


@pytest.fixture
def exc():
    e = K.load_d49_exception(EXC_FILE)
    e["_config_paths"] = {}
    return e


def _v(c100=0.011, c085=0.007, c070=0.02725793627342706, tol=TOL, exc=None):
    medians = (exc["medians"] if exc else {"median_full_gw": 82.20534240020078, "median_pairing_gw": 79.96459441572085, "median_technical_gw_full": 1464.3132747789705})
    cap = {f"capture_{r:.2f}": {"criterion_value": x, **medians} for r, x in ((1.0, c100), (0.85, c085), (0.7, c070))}
    worst = max(c100, c085, c070)
    return {"n_draws": 50, "tolerance": tol, "worst_rel_diff_median": worst, "passed": bool(worst < tol), **cap}


def _decide(v, iso, tech, exc, fp=None):
    return K.d49_decide(v, iso, tech, exc, lambda: copy.deepcopy(exc["fingerprint"]) if fp is None else fp)


def test_record_is_the_one_authorized_case(exc):
    assert (exc["country"], exc["technology"], exc["capture_rate"], exc["tolerance"]) == ("ZAF", "wind_onshore", 0.70, 0.02)
    assert exc["observed_criterion_value"] == 0.02725793627342706
    assert exc["status"] == "ACCEPTED_WITH_AUTHOR_APPROVED_DEVIATION" and exc["id"] == "D-69"


def test_authorized_case_is_accepted_not_passed(exc):
    status, d = _decide(_v(exc=exc), "ZAF", "wind_onshore", exc)
    assert status == K.D49_ACCEPTED != K.D49_PASS
    assert d["raw_criterion_value"] == 0.02725793627342706 and d["tolerance"] == 0.02 and d["original_validation"] == "NOT_MET" and d["generalizable"] is False
    assert d["excess_percentage_points"] == pytest.approx(0.7258, abs=1e-3)
    assert d["exception_file_sha256"] == exc["_file_sha256"]


def test_lower_value_over_tolerance_is_accepted_but_higher_is_refused(exc):
    assert _decide(_v(c070=0.0210, exc=exc), "ZAF", "wind_onshore", exc)[0] == K.D49_ACCEPTED
    status, d = _decide(_v(c070=0.02725793627342707, exc=exc), "ZAF", "wind_onshore", exc)
    assert status == K.D49_FAIL and "above the recorded ceiling" in d["reason"]


def test_within_tolerance_is_pass_without_exception():
    assert K.d49_decide(_v(c070=0.0150), "ZAF", "solar_pv", None, lambda: {})[0] == K.D49_PASS


def test_solar_zaf_stays_pass_even_with_the_exception_loaded(exc):
    assert _decide(_v(c070=0.0, c085=0.0016, c100=0.0017, exc=exc), "ZAF", "solar_pv", exc)[0] == K.D49_PASS


@pytest.mark.parametrize("iso,tech", [("BRA", "wind_onshore"), ("CHN", "wind_onshore"), ("ZAF", "solar_pv"), ("IND", "solar_pv")])
def test_other_country_or_technology_is_refused(exc, iso, tech):
    status, d = _decide(_v(exc=exc), iso, tech, exc)
    assert status == K.D49_FAIL and "exception is for ZAF wind_onshore" in d["reason"]


@pytest.mark.parametrize("which", ["c100", "c085"])
def test_other_capture_rate_over_tolerance_is_refused(exc, which):
    status, d = _decide(_v(exc=exc, **{which: 0.021}), "ZAF", "wind_onshore", exc)
    assert status == K.D49_FAIL and "covers only capture_0.70" in d["reason"]


def test_violation_only_at_another_capture_rate_is_refused(exc):
    status, d = _decide(_v(c070=0.001, c085=0.03, exc=exc), "ZAF", "wind_onshore", exc)
    assert status == K.D49_FAIL and "covers only capture_0.70" in d["reason"]


def test_different_tolerance_is_refused(exc):
    status, d = _decide(_v(tol=0.015, exc=exc), "ZAF", "wind_onshore", exc)
    assert status == K.D49_FAIL and "tolerance" in d["reason"]


def test_no_exception_means_fail():
    status, d = K.d49_decide(_v(), "ZAF", "wind_onshore", None, lambda: {})
    assert status == K.D49_FAIL and "no exception supplied" in d["reason"]


@pytest.mark.parametrize("mutate", [lambda fp: fp.update(root_seed=1), lambda fp: fp["input_sha256"].update(tables="0" * 64),
                                    lambda fp: fp["config_sha256"].update(parameters="0" * 64), lambda fp: fp.update(benchmark_ranges_sha256="0" * 64),
                                    lambda fp: fp.update(n_draws=19999)])
def test_changed_fingerprint_is_refused(exc, mutate):
    fp = copy.deepcopy(exc["fingerprint"])
    mutate(fp)
    status, d = _decide(_v(exc=exc), "ZAF", "wind_onshore", exc, fp)
    assert status == K.D49_FAIL and "fingerprint differs" in d["reason"]


def test_changed_medians_are_refused(exc):
    v = _v(exc=exc)
    v["capture_0.70"]["median_full_gw"] *= 1.001
    status, d = _decide(v, "ZAF", "wind_onshore", exc)
    assert status == K.D49_FAIL and "median_full_gw" in d["reason"]


@pytest.mark.parametrize("edit", [lambda t: t.replace("ACCEPTED_WITH_AUTHOR_APPROVED_DEVIATION", "PASS"), lambda t: t.replace("authorized_by:", "authorised_by:"),
                                  lambda t: t.replace("observed_criterion_value: 0.02725793627342706", "observed_criterion_value: 0.01")])
def test_malformed_record_is_refused(tmp_path, edit):
    p = tmp_path / "e.yaml"
    p.write_text(edit(EXC_FILE.read_text(encoding="utf-8")), encoding="utf-8")
    with pytest.raises(K.CompetitivenessError):
        K.load_d49_exception(p)


def test_fingerprint_reads_files(tmp_path, monkeypatch):
    for n in ("tables", "joint_full", "cells"):
        (tmp_path / f"{n}.npz").write_bytes(n.encode())
    cfg = {k: tmp_path / f"{k}.yaml" for k in ("settings", "parameters", "economics")}
    for k, p in cfg.items():
        p.write_text(k, encoding="utf-8")
    monkeypatch.setattr(K.T, "table_path", lambda s, i, t: tmp_path / "tables.npz")
    monkeypatch.setattr(K.J, "full_path", lambda s, i, t: tmp_path / "joint_full.npz")
    monkeypatch.setattr(K.J, "cells_path", lambda s, i, t: tmp_path / "cells.npz")
    s = SimpleNamespace(rng=SimpleNamespace(root_seed=7), potential=SimpleNamespace(mc=SimpleNamespace(n_draws=10)),
                        competitiveness=SimpleNamespace(validation_draws=5, capture_rates=[1.0, 0.7]))
    a = K.d49_fingerprint(s, "ZAF", "wind_onshore", cfg, {"x": [1.0]})
    assert a["root_seed"] == 7 and a["input_sha256"]["tables"] == K._sha_file(tmp_path / "tables.npz") and len(a["config_sha256"]) == 3
    (tmp_path / "cells.npz").write_bytes(b"changed")
    assert K.d49_fingerprint(s, "ZAF", "wind_onshore", cfg, {"x": [1.0]}) != a


# ---- main(): manifest and blocking ---------------------------------------------------------------------------------------------------------------

@pytest.fixture
def run(tmp_path, monkeypatch, exc):
    s = SimpleNamespace(rng=SimpleNamespace(root_seed=1), countries=[SimpleNamespace(iso3="ZAF")], competitiveness=SimpleNamespace(validation_tolerance=TOL),
                        data_dir=lambda k: tmp_path / k)
    monkeypatch.setattr(K, "load_settings", lambda p: s)
    monkeypatch.setattr(K, "load_parameters", lambda p: ({}, {"competitiveness": []}))
    state = {"wind": dict(), "solar": dict()}

    def fake(settings, params, ep, iso, tech, rng, level, log=K._say, d49_exception=None):
        v = _v(exc=exc, **(state["wind"] if tech == "wind_onshore" else state["solar"]))
        K.d49_apply(v, iso, tech, d49_exception, lambda: copy.deepcopy(exc["fingerprint"]), lambda m: None)
        return {"n_draws": 1, "validation_d49": v}

    monkeypatch.setattr(K, "country_tech", fake)
    monkeypatch.setattr(K, "TECHS", ("solar_pv", "wind_onshore"))
    qc = tmp_path / "outputs" / "qc" / "lvl_a"
    argv = ["--countries", "ZAF", "--level", "a", "--out-subdir", "lvl_a", "--config", "c", "--parameters", "p", "--economics", "e"]
    return SimpleNamespace(state=state, qc=qc, argv=argv)


def test_main_with_exception_writes_manifest_with_raw_divergence(run):
    run.state["solar"].update(c070=0.0, c085=0.0016, c100=0.0017)
    assert K.main(run.argv + ["--d49-exception", str(EXC_FILE)]) == 0
    man = json.loads((run.qc / K.MANIFEST_NAME).read_text(encoding="utf-8"))
    sec = man["d49_validation"]
    assert sec["tolerance"] == 0.02 and sec["exceptions_used"] == ["ZAF/wind_onshore"]
    w, sol = sec["validated"]["ZAF/wind_onshore"], sec["validated"]["ZAF/solar_pv"]
    assert w["status"] == "ACCEPTED_WITH_AUTHOR_APPROVED_DEVIATION" and w["passed_original_rule"] is False
    assert w["worst_criterion_value"] == 0.02725793627342706 and w["per_capture_criterion_value"]["capture_0.70"] == 0.02725793627342706
    assert w["exception"]["raw_criterion_value"] == 0.02725793627342706 and w["exception"]["tolerance"] == 0.02
    assert sol["status"] == "PASS" and sol["exception"] is None
    res = json.loads((run.qc / "competitiveness_ZAF.json").read_text(encoding="utf-8"))
    v = res["techs"]["wind_onshore"]["validation_d49"]
    assert v["passed"] is False and v["d49_status"] == "ACCEPTED_WITH_AUTHOR_APPROVED_DEVIATION" and v["worst_rel_diff_median"] == 0.02725793627342706 and v["tolerance"] == 0.02
    assert res["techs"]["solar_pv"]["validation_d49"]["d49_status"] == "PASS"


def test_main_without_exception_stops_and_writes_no_manifest(run):
    with pytest.raises(K.CompetitivenessError, match="D-49 validation failed"):
        K.main(run.argv)
    assert not (run.qc / K.MANIFEST_NAME).exists()


@pytest.mark.parametrize("state", [{"wind": {"c070": 0.02725793627342707}}, {"wind": {"c085": 0.0205}}, {"solar": {"c100": 0.03}}, {"solar": {"c070": 0.0201}}])
def test_main_with_exception_still_blocks_other_violations(run, state):
    for k, val in state.items():
        run.state[k].update(val)
    with pytest.raises(K.CompetitivenessError, match="D-49 validation failed"):
        K.main(run.argv + ["--d49-exception", str(EXC_FILE)])
    assert not (run.qc / K.MANIFEST_NAME).exists()
