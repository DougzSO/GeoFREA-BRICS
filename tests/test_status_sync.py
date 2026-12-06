import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "maintenance" / "status_sync.py"
spec = importlib.util.spec_from_file_location("status_sync", SCRIPT)
status_sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(status_sync)

QUEUE = (
    "# Queue\n\n## Fila\n"
    "- [DONE 2026-12-01] G26 — earlier\n"
    "- [PRÓXIMA] G27 — old projected line\n"
    "- G28 — figures\n"
    "- G29 — tables\n"
    "- G30 — traceability\n\n"
    "## BACKLOG\n"
    "- G17 — post-release, not queue\n"
)
DEFAULT_TASKS = (
    "| G27 | DONE (2026-12-06) | audit closed with evidence |\n"
    "| G28 | NEXT_NOT_STARTED | figures; prepared but not executed |\n"
)


def pointer(queue):
    lines = [x for x in queue.read_text(encoding="utf-8").splitlines() if x.startswith("- [PRÓXIMA]")]
    assert len(lines) == 1
    return lines[0]


def fixture_repo(tmp_path, safe_root=True, task_rows=None, queue_text=None):
    root = tmp_path / "repo"
    docs = root / "docs"
    local = root / ".claude"
    ext = tmp_path / "external"
    docs.mkdir(parents=True)
    local.mkdir()
    ext.mkdir()

    (docs / "STATUS.md").write_text(
        "<!-- status-ledger:begin -->\n"
        "| ID | State | Note |\n|---|---|---|\n"
        "| OQ-50 | CLOSED_WITH_DEVIATION | accepted for one case only |\n"
        + (DEFAULT_TASKS if task_rows is None else task_rows)
        + "<!-- status-ledger:end -->\n",
        encoding="utf-8",
    )
    (docs / "DOC_SYNC_MAP.json").write_text(
        '{"status_projections": {'
        '"OQ-50": ['
        '{"path":"docs/OPEN_QUESTIONS.md","row_key":"OQ-50","mode":"table_or_block"},'
        '{"path":"docs/METHODOLOGY.md","mode":"block"}'
        '],'
        '"@queue_pointer": [{"path":"@external_queue","mode":"queue"}]'
        '}}',
        encoding="utf-8",
    )
    (docs / "OPEN_QUESTIONS.md").write_text(
        "| ID | Status | Question |\n|---|---|---|\n"
        "| OQ-50 | OPEN | D-49 stability |\n",
        encoding="utf-8",
    )
    (docs / "METHODOLOGY.md").write_text("# Methods\n\nD-69 evidence.\n", encoding="utf-8")
    (docs / "LIMITATIONS.md").write_text("# Limitations\n\nUnrelated text.\n", encoding="utf-8")

    queue = ext / "GFB_PROXIMA_SESSAO.md"
    queue.write_text(QUEUE if queue_text is None else queue_text, encoding="utf-8")

    allowed = [str(ext)] if safe_root else [str(tmp_path / "not-allowed")]
    (local / "doc-sync-local.json").write_text(
        json.dumps({"queue_path": str(queue), "external_roots": allowed}),
        encoding="utf-8",
    )
    return root, queue


def test_only_mapped_documents_are_updated_and_projection_is_idempotent(tmp_path):
    root, queue = fixture_repo(tmp_path)
    before = (root / "docs" / "LIMITATIONS.md").read_text(encoding="utf-8")

    first = status_sync.sync_project(root)
    assert "docs/OPEN_QUESTIONS.md" in first
    assert "docs/METHODOLOGY.md" in first
    assert "external:GFB_PROXIMA_SESSAO.md" in first

    oq = (root / "docs" / "OPEN_QUESTIONS.md").read_text(encoding="utf-8")
    methods = (root / "docs" / "METHODOLOGY.md").read_text(encoding="utf-8")
    assert "| OQ-50 | CLOSED_WITH_DEVIATION |" in oq
    assert "accepted for one case only" in methods
    assert (root / "docs" / "LIMITATIONS.md").read_text(encoding="utf-8") == before
    assert pointer(queue).startswith("- [PRÓXIMA] G28 — figures; prepared but not executed")

    assert status_sync.sync_project(root) == []


def test_external_queue_must_be_inside_configured_root(tmp_path):
    root, _queue = fixture_repo(tmp_path, safe_root=False)
    try:
        status_sync.sync_project(root)
    except ValueError as exc:
        assert "outside configured external_roots" in str(exc)
    else:
        raise AssertionError("External queue outside configured roots was accepted.")


def test_conflicting_table_projection_targets_fail_closed(tmp_path):
    root, _queue = fixture_repo(tmp_path)
    map_path = root / "docs" / "DOC_SYNC_MAP.json"
    mapping = json.loads(map_path.read_text(encoding="utf-8"))
    mapping["status_projections"]["G27"] = [
        {
            "path": "docs/OPEN_QUESTIONS.md",
            "row_key": "OQ-50",
            "mode": "table_or_block",
        }
    ]
    map_path.write_text(json.dumps(mapping), encoding="utf-8")

    try:
        status_sync.sync_project(root)
    except ValueError as exc:
        assert "Conflicting status projection target" in str(exc)
        assert "OQ-50 and G27" in str(exc)
    else:
        raise AssertionError("Conflicting ownership of a table cell was accepted.")


# --- the queue pointer follows the ledger (no fixed task) ---------------------------------------------------------------------------------


def run_sync(tmp_path, task_rows, queue_text=None):
    root, queue = fixture_repo(tmp_path, task_rows=task_rows, queue_text=queue_text)
    return root, queue, status_sync.sync_project(root)


def test_pointer_moves_from_done_g27_to_g28(tmp_path):
    _root, queue, changed = run_sync(tmp_path, "| G27 | DONE (2026-12-06) | audit closed |\n| G28 | NEXT_NOT_STARTED | figures |\n")
    assert "external:GFB_PROXIMA_SESSAO.md" in changed
    assert pointer(queue) == "- [PRÓXIMA] G28 — figures [projected from docs/STATUS.md]"


def test_pointer_moves_from_done_g28_to_next_pending_task_without_marking_done(tmp_path):
    queue_text = QUEUE.replace("[PRÓXIMA] G27", "[PRÓXIMA] G28")
    tasks = ("| G27 | DONE (2026-12-06) | audit |\n| G28 | DONE (2026-12-06) | figures |\n"
             "| G29 | NEXT_NOT_STARTED | tables |\n")
    _root, queue, _changed = run_sync(tmp_path, tasks, queue_text)
    assert pointer(queue) == "- [PRÓXIMA] G29 — tables [projected from docs/STATUS.md]"
    # the only DONE entry is the one that was already there: the sync never writes DONE
    assert queue.read_text(encoding="utf-8").count("[DONE") == 1


def test_pointer_skips_entries_closed_in_the_queue_and_uses_queue_text_when_status_is_silent(tmp_path):
    queue_text = QUEUE.replace("- G29 — tables", "- [DONE 2026-12-06] G29 — tables").replace("[PRÓXIMA] G27", "[PRÓXIMA] G28")
    _root, queue, _changed = run_sync(tmp_path, "| G28 | DONE (2026-12-06) | figures |\n", queue_text)
    assert pointer(queue) == "- [PRÓXIMA] G30 — traceability [projected from docs/STATUS.md]"


def test_pointer_stays_while_the_task_is_not_done(tmp_path):
    queue_text = QUEUE.replace("[PRÓXIMA] G27", "[PRÓXIMA] G28")
    root, queue, _changed = run_sync(tmp_path, "| G28 | IN_PROGRESS | figures |\n", queue_text)
    assert pointer(queue) == "- [PRÓXIMA] G28 — figures [projected from docs/STATUS.md]"
    assert status_sync.sync_project(root) == []                      # idempotent
    assert "- G29 — tables" in queue.read_text(encoding="utf-8")


def test_no_unambiguous_next_task_fails_safe_and_writes_nothing(tmp_path):
    queue_text = "# Queue\n\n## Fila\n- [PRÓXIMA] G29 — tables\n\n## BACKLOG\n- G17 — post-release, not queue\n"
    root, queue = fixture_repo(tmp_path, task_rows="| G29 | DONE (2026-12-06) | tables |\n", queue_text=queue_text)
    before_queue = queue.read_text(encoding="utf-8")
    before_oq = (root / "docs" / "OPEN_QUESTIONS.md").read_text(encoding="utf-8")
    try:
        status_sync.sync_project(root)
    except ValueError as exc:
        assert "no unambiguous next task" in str(exc)
    else:
        raise AssertionError("A pointer without a next task was moved or accepted.")
    assert queue.read_text(encoding="utf-8") == before_queue                       # backlog entries are not queue
    assert (root / "docs" / "OPEN_QUESTIONS.md").read_text(encoding="utf-8") == before_oq   # stopped before other writes


def test_ambiguous_next_task_fails_safe(tmp_path):
    queue_text = QUEUE.replace("- G28 — figures", "- [BLOQUEADA] G28 — figures")
    root, queue = fixture_repo(tmp_path, task_rows="| G27 | DONE (2026-12-06) | audit |\n", queue_text=queue_text)
    before = queue.read_text(encoding="utf-8")
    try:
        status_sync.sync_project(root)
    except ValueError as exc:
        assert "ambiguous" in str(exc)
    else:
        raise AssertionError("An entry with an unrecognised tag was chosen.")
    assert queue.read_text(encoding="utf-8") == before


def test_pointer_task_missing_from_status_fails_safe(tmp_path):
    root, queue = fixture_repo(tmp_path, task_rows="| G99 | DONE (2026-12-06) | other |\n")
    before = queue.read_text(encoding="utf-8")
    try:
        status_sync.sync_project(root)
    except ValueError as exc:
        assert "not in the STATUS ledger" in str(exc)
    else:
        raise AssertionError("A pointer whose state is unknown was moved.")
    assert queue.read_text(encoding="utf-8") == before


def test_done_without_evidence_note_is_not_accepted(tmp_path):
    _root, queue, _changed = run_sync(tmp_path, "| G27 | DONE (2026-12-06) |   |\n| G28 | NEXT_NOT_STARTED | figures |\n")
    assert pointer(queue).startswith("- [PRÓXIMA] G27")
