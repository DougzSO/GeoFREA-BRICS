"""Focused tests of scripts/maintenance/doc_sync.py. Synthetic temporary repositories only."""

from __future__ import annotations

import importlib.util
import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("doc_sync", REPO / "scripts" / "maintenance" / "doc_sync.py")
ds = importlib.util.module_from_spec(_spec)
sys.modules["doc_sync"] = ds
_spec.loader.exec_module(ds)

MAP = {
    "exclude_files": list(ds.DEFAULT_EXCLUDE_FILES),
    "rules": [
        {"id": "src", "pattern": "src/**", "docs": ["docs/METHODOLOGY.md", "docs/STATUS.md"]},
        {"id": "tests", "pattern": "tests/**", "docs": [], "stop_relevant": False},
        {"id": "doc", "pattern": "docs/*.md", "docs": ["docs/STATUS.md"]},
        {"id": "results", "pattern": "docs/RESULTS_C*.md", "docs": ["docs/STATUS.md"], "generated": True},
    ],
}


def write(root: Path, rel: str, text: str = "x\n") -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.email=t@example.org", "-c", "user.name=t", *args],
                   cwd=root, check=True, capture_output=True)


@pytest.fixture()
def repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    write(root, "docs/DOC_SYNC_MAP.json", json.dumps(MAP))
    for rel in ("docs/METHODOLOGY.md", "docs/STATUS.md", "src/a.py", "tests/test_a.py"):
        write(root, rel, "base\n")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "base")
    assert ds.main(["--root", str(root), "init"]) == 0
    return root


def run(root, *args):
    return ds.main(["--root", str(root), *args])


def pending(root):
    return json.loads((root / ds.PENDING_REL).read_text(encoding="utf-8"))


def stop(root, payload, log):
    sys.stdin = io.StringIO(json.dumps(payload))
    try:
        return ds.main(["--root", str(root), "--event-log", str(log), "stop-check", "--hook"])
    finally:
        sys.stdin = sys.__stdin__


def test_added_modified_removed_detected(repo):
    write(repo, "src/a.py", "changed\n")
    write(repo, "src/new.py")
    (repo / "docs" / "METHODOLOGY.md").unlink()
    assert run(repo, "impact") == 0
    got = {(c["path"], c["change"]) for c in pending(repo)["changes"]}
    assert got == {("src/a.py", "modified"), ("src/new.py", "added"), ("docs/METHODOLOGY.md", "removed")}


def test_committed_changes_since_sync_are_detected(repo):
    write(repo, "src/a.py", "committed\n")
    git(repo, "commit", "-q", "-am", "change")
    assert run(repo, "impact") == 0
    data = pending(repo)
    assert [c["path"] for c in data["changes"]] == ["src/a.py"]
    assert len(data["commits_since_sync"]) == 1


def test_baseline_is_preserved_and_init_refuses_twice(repo):
    state = json.loads((repo / ds.STATE_REL).read_text(encoding="utf-8"))
    assert run(repo, "init") == 1
    write(repo, "src/a.py", "changed\n")
    run(repo, "impact")
    run(repo, "review", "--path", "src/a.py", "--class", "NO_UPDATE_REQUIRED",
        "--docs", "docs/METHODOLOGY.md,docs/STATUS.md", "--reason", "internal refactor, no behavior change")
    assert run(repo, "finalize") == 0
    after = json.loads((repo / ds.STATE_REL).read_text(encoding="utf-8"))
    assert after["baseline"]["id"] == state["baseline"]["id"]
    assert after["last_sync"]["id"] != state["baseline"]["id"]


def test_routing_and_unmapped_review_required(repo):
    doc_map = ds.load_map(repo)
    assert ds.route("src/x.py", doc_map)["docs"] == ["docs/METHODOLOGY.md", "docs/STATUS.md"]
    odd = ds.route("weird/file.bin", doc_map)
    assert odd["review_required"] and odd["stop_relevant"]
    assert not ds.route("tests/test_a.py", doc_map)["stop_relevant"]


def test_finalize_blocked_until_every_change_is_classified(repo):
    write(repo, "src/a.py", "changed\n")
    write(repo, "weird.bin")
    run(repo, "impact")
    assert run(repo, "finalize") == 1
    run(repo, "review", "--glob", "**", "--class", "EVIDENCE_PENDING", "--evidence", "dated run report absent",
        "--pointer", "docs/STATUS.md#base")
    assert run(repo, "finalize") == 0
    assert pending(repo)["changes"] == []


def test_updated_requires_real_doc_change_and_blocks_generated(repo):
    write(repo, "src/a.py", "changed\n")
    run(repo, "impact")
    assert run(repo, "review", "--path", "src/a.py", "--class", "UPDATED", "--docs", "docs/STATUS.md") == 1
    write(repo, "docs/STATUS.md", "new state\n")
    write(repo, "docs/RESULTS_C99.md", "generated\n")
    run(repo, "impact")
    assert run(repo, "review", "--path", "src/a.py", "--class", "UPDATED", "--docs", "docs/STATUS.md") == 0
    assert run(repo, "review", "--path", "src/a.py", "--class", "UPDATED", "--docs", "docs/RESULTS_C99.md") == 1


OVERRIDE_RULE = {"id": "results-c15", "pattern": "docs/RESULTS_C15.md", "docs": ["docs/STATUS.md"],
                 "manual_override": True}


def _map_with(*extra):
    return {"rules": [*MAP["rules"], *extra]}


def test_manual_override_beats_generic_generated_rule():
    doc_map = _map_with(OVERRIDE_RULE)
    routed = ds.route("docs/RESULTS_C15.md", doc_map)
    assert not routed["generated"] and not ds.is_generated_doc("docs/RESULTS_C15.md", doc_map)
    assert routed["rules"] == ["doc", "results", "results-c15"]
    assert routed["docs"] == ["docs/STATUS.md"]


def test_other_results_stay_generated_and_generic_routing_works():
    doc_map = _map_with(OVERRIDE_RULE)
    for rel in ("docs/RESULTS_C10.md", "docs/RESULTS_C150.md", "docs/RESULTS_C15b.md"):
        assert ds.route(rel, doc_map)["generated"] and ds.is_generated_doc(rel, doc_map)
    assert ds.route("src/x.py", doc_map)["docs"] == ["docs/METHODOLOGY.md", "docs/STATUS.md"]
    assert ds.route("weird/file.bin", doc_map)["review_required"]


def test_review_updated_accepts_override_and_still_rejects_generated(repo):
    doc_map = json.loads((repo / "docs/DOC_SYNC_MAP.json").read_text(encoding="utf-8"))
    doc_map["rules"].append(OVERRIDE_RULE)
    write(repo, "docs/DOC_SYNC_MAP.json", json.dumps(doc_map))
    write(repo, "docs/RESULTS_C15.md", "manual\n")
    write(repo, "docs/RESULTS_C99.md", "generated\n")
    run(repo, "impact")
    assert run(repo, "review", "--path", "docs/RESULTS_C15.md", "--class", "UPDATED",
               "--docs", "docs/RESULTS_C15.md") == 0
    assert run(repo, "review", "--path", "docs/RESULTS_C99.md", "--class", "UPDATED",
               "--docs", "docs/RESULTS_C99.md") == 1


@pytest.mark.parametrize("extra, message", [
    ([{**OVERRIDE_RULE, "generated": True}], "conflicts with generated"),
    ([{**OVERRIDE_RULE, "pattern": "docs/RESULTS_C1*.md"}], "explicit path"),
    ([OVERRIDE_RULE, {**OVERRIDE_RULE, "id": "dup"}], "duplicate override"),
])
def test_conflicting_overrides_fail_safe(extra, message):
    doc_map = _map_with(*extra)
    with pytest.raises(ValueError, match=message):
        ds.is_generated_doc("docs/RESULTS_C15.md", doc_map)
    with pytest.raises(ValueError, match=message):
        ds.route("docs/RESULTS_C15.md", doc_map)


def test_real_map_has_c15_manual_override_only():
    doc_map = ds.load_map(REPO)
    overrides = [r["pattern"] for r in doc_map["rules"] if r.get("manual_override")]
    assert overrides == ["docs/RESULTS_C15.md"]
    assert not ds.route("docs/RESULTS_C15.md", doc_map)["generated"]
    for rel in ("docs/RESULTS_C10.md", "docs/RESULTS_C13c.md"):
        assert ds.route(rel, doc_map)["generated"]


def test_no_update_needs_all_candidates_and_reason(repo):
    write(repo, "src/a.py", "changed\n")
    run(repo, "impact")
    assert run(repo, "review", "--path", "src/a.py", "--class", "NO_UPDATE_REQUIRED",
               "--docs", "docs/STATUS.md", "--reason", "long enough reason here") == 1
    assert run(repo, "review", "--path", "src/a.py", "--class", "NO_UPDATE_REQUIRED",
               "--docs", "docs/METHODOLOGY.md,docs/STATUS.md", "--reason", "short") == 1
    assert run(repo, "review", "--path", "src/a.py", "--class", "NO_UPDATE_REQUIRED",
               "--docs", "docs/METHODOLOGY.md,docs/STATUS.md", "--reason", "long enough reason here") == 0


def test_owner_and_evidence_need_valid_pointer(repo):
    write(repo, "src/a.py", "changed\n")
    run(repo, "impact")
    args = ("review", "--path", "src/a.py", "--class", "OWNER_DECISION_REQUIRED", "--decision", "approve the change")
    assert run(repo, *args) == 1
    assert run(repo, *args, "--pointer", "docs/STATUS.md#missing-anchor") == 1
    assert run(repo, *args, "--pointer", "../outside.md#x") == 1
    assert run(repo, *args, "--pointer", "docs/STATUS.md#base") == 0


def test_classification_is_dropped_when_file_changes_again(repo):
    write(repo, "src/a.py", "v1\n")
    run(repo, "impact")
    run(repo, "review", "--path", "src/a.py", "--class", "EVIDENCE_PENDING", "--evidence", "evidence missing here",
        "--pointer", "docs/STATUS.md#base")
    write(repo, "src/a.py", "v2\n")
    run(repo, "impact")
    assert pending(repo)["changes"][0]["classification"] is None


def test_protected_and_secret_paths_never_entered(repo, monkeypatch):
    for rel in ("data_g32/z.txt", "run_G32_S3_20261202/r.md", "GeoFREA-BRICS_data/q.txt", "outputs/o.txt", ".env"):
        write(repo, rel, "secret\n")
    write(repo, ".claude/doc-sync-events.jsonl", "{}\n")
    entered = []
    real = ds.os.scandir

    def spy(path):
        entered.append(str(path))
        return real(path)

    monkeypatch.setattr(ds.os, "scandir", spy)
    files = ds.scan(repo, ds.Excluder(ds.load_map(repo)))
    assert not any(k.startswith(("data_g32", "run_G32", "GeoFREA", "outputs")) or k == ".env" for k in files)
    assert not any("G32" in p or "data_g32" in p or "outputs" in p for p in entered)
    assert ds.EVENTS_REL not in files


def test_stop_blocks_allows_and_handles_stop_hook_active(repo, tmp_path, capsys):
    log = tmp_path / "events.jsonl"
    write(repo, "tests/test_a.py", "only tests\n")
    assert stop(repo, {"hook_event_name": "Stop"}, log) == 0
    write(repo, "src/a.py", "changed\n")
    assert stop(repo, {"hook_event_name": "Stop", "stop_hook_active": True}, log) == 0
    sys.stdin = io.StringIO("﻿" + json.dumps({"hook_event_name": "Stop", "stop_hook_active": True}))
    try:  # a BOM (added by PowerShell pipes) must not hide stop_hook_active
        assert ds.main(["--root", str(repo), "--event-log", str(tmp_path / "bom.jsonl"), "stop-check", "--hook"]) == 0
    finally:
        sys.stdin = sys.__stdin__
    assert stop(repo, {"hook_event_name": "Stop"}, log) == 2
    assert "src/a.py" in capsys.readouterr().err
    rows = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    assert [r["outcome"] for r in rows] == ["allow", "allow", "block"]
    assert all(set(r) == {"event", "ts", "outcome", "exit_code"} for r in rows)


def test_event_is_written_only_for_a_real_payload_and_log_failure_is_harmless(repo, tmp_path):
    log = tmp_path / "events.jsonl"
    assert stop(repo, {"hook_event_name": "Other"}, log) == 0
    assert not log.exists()
    write(repo, "src/a.py", "changed\n")
    assert stop(repo, {"hook_event_name": "Stop"}, tmp_path) == 2  # log path is a directory: write fails silently


def test_session_start_uses_only_configured_queue(repo, tmp_path, capsys):
    write(repo, "docs/STATUS.md", "head\n<!-- session-start:begin -->\n- Next: S4\n<!-- session-start:end -->\n")
    queue = tmp_path / ds.QUEUE_BASENAME
    queue.write_text("## Regras fixas\n1. Uma tarefa por sessao.\n## Fila\n- G15 decoy mentions [PRÓXIMA] mid-line\n- [PRÓXIMA] G32-S4 — teste\n", encoding="utf-8")
    log = tmp_path / "events.jsonl"

    def start():
        sys.stdin = io.StringIO(json.dumps({"hook_event_name": "SessionStart"}))
        try:
            code = ds.main(["--root", str(repo), "--event-log", str(log), "session-start", "--hook"])
        finally:
            sys.stdin = sys.__stdin__
        return code, json.loads(capsys.readouterr().out)["hookSpecificOutput"]["additionalContext"]

    code, text = start()
    assert code == 0 and "not configured" in text and "Next: S4" in text
    write(repo, ds.LOCAL_CFG_REL, json.dumps({"queue_path": str(queue)}))
    code, text = start()
    assert "G32-S4" in text and "Uma tarefa" in text
    write(repo, ds.LOCAL_CFG_REL, json.dumps({"queue_path": str(tmp_path / "other.md")}))
    code, text = start()
    assert code == 0 and "not consulted" in text and "G32-S4" not in text
    assert [json.loads(x)["event"] for x in log.read_text(encoding="utf-8").splitlines()] == ["SessionStart"] * 3


def test_ingest_external_rules(repo, tmp_path):
    root_ok = tmp_path / "ext"
    root_ok.mkdir()
    write(repo, ds.LOCAL_CFG_REL, json.dumps({"external_roots": [str(root_ok)]}))
    good = root_ok / "note.md"
    good.write_text("evidence\n", encoding="utf-8")
    assert ds.ingest_external(repo, str(good))[0]
    assert pending(repo)["external"][0]["validated"] is False
    assert not ds.ingest_external(repo, str(root_ok / "run_G32_S3_x" / "r.md"))[0]
    assert not ds.ingest_external(repo, str(tmp_path / "elsewhere.md"))[0]
    bad_ext = root_ok / "a.exe"
    bad_ext.write_bytes(b"x")
    assert not ds.ingest_external(repo, str(bad_ext))[0]
    bad_enc = root_ok / "b.txt"
    bad_enc.write_bytes(b"\xff\xfe\x00bad")
    assert not ds.ingest_external(repo, str(bad_enc))[0]
    bad_json = root_ok / "c.json"
    bad_json.write_text("{nope", encoding="utf-8")
    assert not ds.ingest_external(repo, str(bad_json))[0]
    big = root_ok / "d.txt"
    big.write_bytes(b"a" * (ds.EXTERNAL_MAX_BYTES + 1))
    assert not ds.ingest_external(repo, str(big))[0]


def test_event_log_excluded_in_every_layer():
    doc_map = json.loads((REPO / ds.MAP_REL).read_text(encoding="utf-8"))
    assert ds.EVENTS_REL in ds.DEFAULT_EXCLUDE_FILES
    assert ds.EVENTS_REL in doc_map["exclude_files"]
    exclude = REPO / ".git" / "info" / "exclude"
    if not exclude.is_file() or ds.EVENTS_REL not in exclude.read_text(encoding="utf-8"):
        pytest.skip("local .git/info/exclude does not carry the doc_sync entries in this checkout")
    for rel in ds.DEFAULT_EXCLUDE_FILES:
        out = subprocess.run(["git", "check-ignore", "-q", rel], cwd=REPO, check=False)
        assert out.returncode == 0, rel


def test_real_map_routes_required_areas():
    doc_map = ds.load_map(REPO)
    assert "docs/DATA_SOURCE_REGISTER.md" in ds.route("src/gfb/acquisition/x.py", doc_map)["docs"]
    assert "docs/PARAMETER_SOURCES.md" in ds.route("src/gfb/economics/x.py", doc_map)["docs"]
    assert ds.route("docs/RESULTS_C10.md", doc_map)["generated"]
    assert not ds.route("scripts/maintenance/doc_sync.py", doc_map)["review_required"]
    assert ds.route("unmapped/thing.xyz", doc_map)["review_required"]
