#!/usr/bin/env python3
"""Documentation sync for GeoFREA-BRICS: snapshots, impact routing, review, finalize, hooks.

Standard library only. Read-only with respect to project documents: this tool never edits a
document, a decision or a result. It detects content changes (SHA-256 snapshots, not only
``git status``), routes each change to candidate documents through ``docs/DOC_SYNC_MAP.json``,
and enforces that every change carries exactly one classification before ``finalize``.

The tool validates the technical cycle and the structure of the classifications. It does not
prove that a document is semantically, methodologically or scientifically correct; that review
stays with the reviewer (see docs/DOC_SYNC_POLICY.md).

Event log (``.claude/doc-sync-events.jsonl``): local, never versioned, never part of a snapshot.
Each line holds only ``event``, ``ts`` (UTC), ``outcome`` (allow | block | error) and
``exit_code``. It is written only for a real hook payload (stdin JSON whose ``hook_event_name``
matches the command) and is best-effort: a write failure never changes the hook exit code.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

STATE_REL = ".claude/doc-sync-state.json"
PENDING_REL = ".claude/doc-sync-pending.json"
EVENTS_REL = ".claude/doc-sync-events.jsonl"
LOCAL_CFG_REL = ".claude/doc-sync-local.json"
EXTERNAL_DIR_REL = ".claude/doc-sync-external"
MAP_REL = "docs/DOC_SYNC_MAP.json"
QUEUE_BASENAME = "GFB_PROXIMA_SESSAO.md"

DEFAULT_EXCLUDE_FILES = (STATE_REL, PENDING_REL, EVENTS_REL, LOCAL_CFG_REL)
DEFAULT_EXCLUDE_DIRS = (
    ".git", ".claude", ".venv", "venv", "__pycache__", ".pytest_cache",
    ".ruff_cache", ".mypy_cache", "node_modules", ".vscode", "_diag",
)
DEFAULT_ROOT_DIRS = ("data_g32", "GeoFREA-BRICS_data", "outputs", "raw", "raw_new", "interim")
DEFAULT_PATTERNS = (
    ".env", ".env.*", "*.pem", "*.key", ".cdsapirc", ".netrc", "_netrc", "*.log", "*.tmp", "*.lock",
)
DEFAULT_SUFFIXES = (
    ".pyc", ".tif", ".tiff", ".zip", ".gpkg", ".shp", ".parquet", ".nc", ".npy", ".npz", ".gz",
    ".7z", ".pkl", ".feather",
)
DEFAULT_INCLUDE_OVERRIDES = (".env.example",)
DEFAULT_PROTECTED_MARKERS = ("G32_S3", "GeoFREA-BRICS_data", "data_g32")
CLASSES = ("UPDATED", "NO_UPDATE_REQUIRED", "OWNER_DECISION_REQUIRED", "EVIDENCE_PENDING")
EXTERNAL_SUFFIXES = (".md", ".txt", ".json", ".csv")
EXTERNAL_MAX_BYTES = 1024 * 1024
CHUNK = 1024 * 1024
REPARSE_POINT = 0x400


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------------- map and exclusions


def load_map(root: Path) -> dict:
    path = root / MAP_REL
    if not path.is_file():
        return {"rules": [], "exclude_files": [], "exclude_dirs": [], "exclude_root_dirs": [],
                "exclude_patterns": [], "exclude_suffixes": [], "protected_markers": [],
                "include_overrides": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    for key in ("rules", "exclude_files", "exclude_dirs", "exclude_root_dirs",
                "exclude_patterns", "exclude_suffixes", "protected_markers", "include_overrides"):
        data.setdefault(key, [])
    check_manual_overrides(data)
    return data


class Excluder:
    """Decides, before any directory is entered or file is opened, what is out of scope."""

    def __init__(self, doc_map: dict):
        self.files = set(DEFAULT_EXCLUDE_FILES) | set(doc_map["exclude_files"])
        self.dirs = set(DEFAULT_EXCLUDE_DIRS) | set(doc_map["exclude_dirs"])
        self.root_dirs = set(DEFAULT_ROOT_DIRS) | set(doc_map["exclude_root_dirs"])
        self.patterns = list(DEFAULT_PATTERNS) + list(doc_map["exclude_patterns"])
        self.suffixes = {s.lower() for s in (*DEFAULT_SUFFIXES, *doc_map["exclude_suffixes"])}
        self.markers = [m.lower() for m in set(DEFAULT_PROTECTED_MARKERS) | set(doc_map["protected_markers"])]
        self.overrides = set(DEFAULT_INCLUDE_OVERRIDES) | set(doc_map["include_overrides"])

    def dir_excluded(self, rel: str, name: str) -> bool:
        if name in self.dirs or rel in self.root_dirs:
            return True
        return any(m in name.lower() for m in self.markers)

    def file_excluded(self, rel: str, name: str) -> bool:
        if rel in self.overrides:
            return False
        if rel in self.files:
            return True
        if any(fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(name, p) for p in self.patterns):
            return True
        return os.path.splitext(name)[1].lower() in self.suffixes

    def path_protected(self, text: str) -> bool:
        low = text.lower().replace("\\", "/")
        return any(m in low for m in self.markers)


def _is_link(entry: os.DirEntry) -> bool:
    if entry.is_symlink():
        return True
    attrs = getattr(entry.stat(follow_symlinks=False), "st_file_attributes", 0)
    return bool(attrs & REPARSE_POINT)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            block = handle.read(CHUNK)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def scan(root: Path, excl: Excluder) -> dict[str, dict]:
    """Deterministic content snapshot. Excluded directories are never entered."""
    files: dict[str, dict] = {}
    stack = [(root, "")]
    while stack:
        directory, prefix = stack.pop()
        with os.scandir(directory) as it:
            entries = sorted(it, key=lambda e: e.name)
        for entry in entries:
            rel = prefix + entry.name
            if _is_link(entry):
                continue
            if entry.is_dir(follow_symlinks=False):
                if not excl.dir_excluded(rel, entry.name):
                    stack.append((Path(entry.path), rel + "/"))
            elif entry.is_file(follow_symlinks=False):
                if excl.file_excluded(rel, entry.name):
                    continue
                files[rel] = {"sha256": sha256_file(Path(entry.path)),
                              "size": entry.stat(follow_symlinks=False).st_size}
    return dict(sorted(files.items()))


def snapshot_id(files: dict[str, dict]) -> str:
    digest = hashlib.sha256()
    for rel, meta in sorted(files.items()):
        digest.update(f"{rel}\0{meta['sha256']}\n".encode())
    return digest.hexdigest()[:16]


def diff_snapshots(old: dict[str, dict], new: dict[str, dict]) -> list[dict]:
    changes = []
    for rel in sorted(set(old) | set(new)):
        if rel not in old:
            changes.append({"path": rel, "change": "added", "sha256": new[rel]["sha256"]})
        elif rel not in new:
            changes.append({"path": rel, "change": "removed", "sha256": None})
        elif old[rel]["sha256"] != new[rel]["sha256"]:
            changes.append({"path": rel, "change": "modified", "sha256": new[rel]["sha256"]})
    return changes


# --------------------------------------------------------------------------- routing

_RX_CACHE: dict[str, re.Pattern] = {}


def glob_match(pattern: str, rel: str) -> bool:
    rx = _RX_CACHE.get(pattern)
    if rx is None:
        out, i = [], 0
        while i < len(pattern):
            ch = pattern[i]
            if pattern.startswith("**/", i):
                out.append("(?:.*/)?")
                i += 3
                continue
            if pattern.startswith("**", i):
                out.append(".*")
                i += 2
                continue
            out.append("[^/]*" if ch == "*" else "[^/]" if ch == "?" else re.escape(ch))
            i += 1
        rx = re.compile("^" + "".join(out) + "$")
        _RX_CACHE[pattern] = rx
    return bool(rx.match(rel))


def check_manual_overrides(doc_map: dict) -> None:
    """Fail safe on ambiguous manual overrides; an override is an explicit single path, never a pattern."""
    seen: set[str] = set()
    for rule in doc_map["rules"]:
        if not rule.get("manual_override"):
            continue
        rid, pattern = rule.get("id", "?"), rule["pattern"]
        if any(ch in pattern for ch in "*?"):
            raise ValueError(f"manual_override rule {rid!r}: pattern {pattern!r} must be an explicit path, not a glob")
        if rule.get("generated"):
            raise ValueError(f"manual_override rule {rid!r} conflicts with generated: true")
        if pattern in seen:
            raise ValueError(f"manual_override rule {rid!r}: duplicate override for {pattern!r}")
        seen.add(pattern)


def is_generated_doc(rel: str, doc_map: dict) -> bool:
    """Generated unless an explicit manual_override rule names this exact path."""
    check_manual_overrides(doc_map)
    if any(r.get("manual_override") and glob_match(r["pattern"], rel) for r in doc_map["rules"]):
        return False
    return any(rule.get("generated") and glob_match(rule["pattern"], rel) for rule in doc_map["rules"])


def route(rel: str, doc_map: dict) -> dict:
    docs: list[str] = []
    matched: list[str] = []
    stop_relevant = False
    for rule in doc_map["rules"]:
        if glob_match(rule["pattern"], rel):
            matched.append(rule["id"])
            for doc in rule.get("docs", []):
                if doc not in docs:
                    docs.append(doc)
            stop_relevant = stop_relevant or bool(rule.get("stop_relevant", True))
    generated = is_generated_doc(rel, doc_map)
    review_required = not matched
    return {"docs": docs, "rules": matched, "stop_relevant": True if review_required else stop_relevant,
            "generated": generated, "review_required": review_required}


# --------------------------------------------------------------------------- state and git


def _read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def git_text(root: Path, *args: str) -> str | None:
    try:
        out = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=20, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def head_of(root: Path) -> str | None:
    return git_text(root, "rev-parse", "HEAD")


def commits_since(root: Path, sync_head: str | None) -> list[str]:
    if not sync_head:
        return []
    out = git_text(root, "log", "--format=%h", f"{sync_head}..HEAD")
    return out.split() if out else []


def load_state(root: Path) -> dict | None:
    return _read_json(root / STATE_REL, None)


def cmd_init(root: Path) -> int:
    if (root / STATE_REL).exists():
        print("doc_sync init refused: state already exists and is preserved (no second baseline).")
        return 1
    files = scan(root, Excluder(load_map(root)))
    snap = {"id": snapshot_id(files), "utc": utc_now(), "head": head_of(root),
            "file_count": len(files), "files": files}
    _write_json(root / STATE_REL, {"version": 1, "baseline": snap, "last_sync": snap, "history": []})
    print(f"baseline {snap['id']} files={snap['file_count']} head={snap['head']}")
    return 0


# --------------------------------------------------------------------------- pending / impact


def build_pending(root: Path, doc_map: dict, state: dict) -> tuple[dict, dict[str, dict]]:
    current = scan(root, Excluder(doc_map))
    changes = diff_snapshots(state["last_sync"]["files"], current)
    old = _read_json(root / PENDING_REL, {}).get("changes", [])
    previous = {(c["path"], c["change"], c["sha256"]): c.get("classification") for c in old}
    for change in changes:
        change["route"] = route(change["path"], doc_map)
        change["classification"] = previous.get((change["path"], change["change"], change["sha256"]))
    pending = {"generated_utc": utc_now(), "base_snapshot": state["last_sync"]["id"],
               "head": head_of(root), "commits_since_sync": commits_since(root, state["last_sync"].get("head")),
               "changes": changes, "external": _read_json(root / PENDING_REL, {}).get("external", [])}
    return pending, current


def _doc_matches(candidate: str, doc: str) -> bool:
    return candidate == doc or fnmatch.fnmatch(doc, candidate)


def classification_errors(root: Path, change: dict, changed_paths: set[str], doc_map: dict) -> list[str]:
    cls = change.get("classification")
    where = change["path"]
    if not cls:
        return [f"{where}: unclassified"]
    errors = []
    kind = cls.get("class")
    if kind not in CLASSES:
        return [f"{where}: invalid class {kind!r}"]
    docs = cls.get("docs") or []
    candidates = change["route"]["docs"]
    if kind == "UPDATED":
        if not docs:
            errors.append(f"{where}: UPDATED needs the documents actually changed")
        for doc in docs:
            if doc not in changed_paths:
                errors.append(f"{where}: UPDATED lists {doc}, which has no real change since the last sync")
            if is_generated_doc(doc, doc_map):
                errors.append(f"{where}: {doc} is generated content and must not be updated by hand")
            if doc != where and not any(_doc_matches(c, doc) for c in candidates):
                errors.append(f"{where}: {doc} is not a routed candidate")
    elif kind == "NO_UPDATE_REQUIRED":
        if len((cls.get("reason") or "").strip()) < 15:
            errors.append(f"{where}: NO_UPDATE_REQUIRED needs a reason (15+ chars)")
        for cand in candidates:
            if not any(_doc_matches(cand, d) for d in docs):
                errors.append(f"{where}: candidate {cand} not recorded as examined")
    else:
        field = "decision" if kind == "OWNER_DECISION_REQUIRED" else "evidence"
        if len((cls.get(field) or "").strip()) < 10:
            errors.append(f"{where}: {kind} needs {field} text (10+ chars)")
        errors.extend(_pointer_errors(root, where, cls.get("pointer"), doc_map))
    return errors


def _pointer_errors(root: Path, where: str, pointer: str | None, doc_map: dict) -> list[str]:
    if not pointer or "#" not in pointer:
        return [f"{where}: pointer must be 'path#anchor' (where the pending item is recorded)"]
    rel, anchor = pointer.split("#", 1)
    target = (root / rel).resolve()
    try:
        target.relative_to(root.resolve())
    except ValueError:
        return [f"{where}: pointer outside the repository"]
    if Excluder(doc_map).path_protected(rel) or not target.is_file() or not anchor:
        return [f"{where}: pointer target missing or not allowed"]
    try:
        text = target.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return [f"{where}: pointer target unreadable"]
    return [] if anchor in text else [f"{where}: anchor {anchor!r} not found in {rel}"]


def unresolved(root: Path, pending: dict, doc_map: dict) -> list[str]:
    changed = {c["path"] for c in pending["changes"]}
    out: list[str] = []
    for change in pending["changes"]:
        out.extend(classification_errors(root, change, changed, doc_map))
    return out


def cmd_impact(root: Path, as_json: bool = False) -> int:
    state, doc_map = load_state(root), load_map(root)
    if state is None:
        print("no doc-sync state; run init first")
        return 1
    pending, _ = build_pending(root, doc_map, state)
    _write_json(root / PENDING_REL, pending)
    open_items = sum(1 for c in pending["changes"] if not c["classification"])
    if as_json:
        print(json.dumps(pending, indent=1, ensure_ascii=False))
    else:
        print(f"changes={len(pending['changes'])} unclassified={open_items} "
              f"commits_since_sync={len(pending['commits_since_sync'])} base={pending['base_snapshot']}")
    return 0


def cmd_report(root: Path, as_json: bool = False) -> int:
    pending = _read_json(root / PENDING_REL, None)
    if pending is None:
        print("no pending file; run impact first")
        return 1
    if as_json:
        print(json.dumps(pending, indent=1, ensure_ascii=False))
        return 0
    print("| path | change | route | class | docs/pointer |")
    print("|---|---|---|---|---|")
    for c in pending["changes"]:
        cls = c.get("classification") or {}
        flag = "REVIEW_REQUIRED" if c["route"]["review_required"] else ",".join(c["route"]["rules"])
        detail = ",".join(cls.get("docs", [])) or cls.get("pointer", "")
        print(f"| {c['path']} | {c['change']} | {flag} | {cls.get('class', '-')} | {detail} |")
    for item in pending.get("external", []):
        print(f"external: {item['name']} sha256={item['sha256'][:12]} validated={item['validated']}")
    return 0


def _apply_entry(pending: dict, entry: dict) -> list[str]:
    errors = []
    wanted = set(entry.get("paths", []))
    for pattern in entry.get("globs", []):
        wanted |= {c["path"] for c in pending["changes"] if glob_match(pattern, c["path"])}
    if not wanted:
        return ["entry matches no pending change"]
    known = {c["path"] for c in pending["changes"]}
    errors.extend(f"{p}: not in pending changes" for p in sorted(wanted - known))
    base = {"class": entry.get("class"), "docs": entry.get("docs", []), "reason": entry.get("reason"),
            "decision": entry.get("decision"), "evidence": entry.get("evidence"), "pointer": entry.get("pointer")}
    for change in pending["changes"]:
        if change["path"] in wanted:
            change["classification"] = {**base, "reviewed_utc": utc_now()}
    return errors


def cmd_review(root: Path, entries: list[dict]) -> int:
    state, doc_map = load_state(root), load_map(root)
    if state is None:
        print("no doc-sync state; run init first")
        return 1
    pending, _ = build_pending(root, doc_map, state)
    errors: list[str] = []
    for entry in entries:
        errors.extend(_apply_entry(pending, entry))
    changed = {c["path"] for c in pending["changes"]}
    touched = set()
    for entry in entries:
        touched |= set(entry.get("paths", []))
        for pattern in entry.get("globs", []):
            touched |= {p for p in changed if glob_match(pattern, p)}
    for change in pending["changes"]:
        if change["path"] in touched:
            bad = classification_errors(root, change, changed, doc_map)
            if bad:
                change["classification"] = None
                errors.extend(bad)
    _write_json(root / PENDING_REL, pending)
    for line in errors:
        print("REJECTED:", line)
    left = sum(1 for c in pending["changes"] if not c["classification"])
    print(f"accepted={len(touched) - len({e.split(':')[0] for e in errors})} rejected={len(errors)} unclassified={left}")
    return 1 if errors else 0


def cmd_validate(root: Path) -> int:
    ok, errors, _, _ = validate(root)
    for line in errors:
        print("INVALID:", line)
    print("validate:", "OK" if ok else f"FAILED ({len(errors)} problems)")
    return 0 if ok else 1


def validate(root: Path):
    state, doc_map = load_state(root), load_map(root)
    if state is None:
        return False, ["no doc-sync state"], None, None
    pending, current = build_pending(root, doc_map, state)
    _write_json(root / PENDING_REL, pending)
    errors = unresolved(root, pending, doc_map)
    for rel in DEFAULT_EXCLUDE_FILES:
        if rel in current:
            errors.append(f"{rel} must be excluded from snapshots")
        if rel not in doc_map["exclude_files"]:
            errors.append(f"{rel} missing from exclude_files of the map")
    return not errors, errors, pending, current


def cmd_finalize(root: Path) -> int:
    ok, errors, pending, current = validate(root)
    if not ok:
        for line in errors:
            print("INVALID:", line)
        print("finalize refused")
        return 1
    state = load_state(root)
    summary = [{"path": c["path"], "change": c["change"], "class": c["classification"]["class"]}
               for c in pending["changes"]]
    sync = {"id": snapshot_id(current), "utc": utc_now(), "head": head_of(root),
            "file_count": len(current), "files": current}
    state["history"].append({"utc": sync["utc"], "from": state["last_sync"]["id"], "to": sync["id"],
                             "head": sync["head"], "changes": summary})
    state["last_sync"] = sync
    _write_json(root / STATE_REL, state)
    _write_json(root / PENDING_REL, {"generated_utc": utc_now(), "base_snapshot": sync["id"],
                                      "head": sync["head"], "commits_since_sync": [], "changes": [],
                                      "external": pending.get("external", [])})
    print(f"finalized {len(summary)} changes; last_sync={sync['id']}")
    return 0


# --------------------------------------------------------------------------- ingest-external


def ingest_external(root: Path, file: str, label: str = "") -> tuple[bool, str]:
    cfg = _read_json(root / LOCAL_CFG_REL, {})
    excl = Excluder(load_map(root))
    if excl.path_protected(file):
        return False, "refused: path points to a protected location (not opened)"
    path = Path(file)
    if not path.is_absolute() or path.is_symlink():
        return False, "refused: absolute non-link file path required"
    resolved = path.resolve()
    if excl.path_protected(str(resolved)):
        return False, "refused: resolved path is protected (not opened)"
    roots = [Path(r).resolve() for r in cfg.get("external_roots", [])]
    if not any(resolved == r or r in resolved.parents for r in roots):
        return False, "refused: outside the external roots configured for this checkout"
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", resolved.name):
        return False, "refused: unsafe file name"
    if resolved.suffix.lower() not in EXTERNAL_SUFFIXES:
        return False, "refused: format not allowed"
    if not resolved.is_file():
        return False, "refused: not a regular file"
    size = resolved.stat().st_size
    if size == 0 or size > EXTERNAL_MAX_BYTES:
        return False, "refused: size outside 1 byte..1 MiB"
    raw = resolved.read_bytes()
    try:
        text = raw.decode("utf-8")
        if resolved.suffix.lower() == ".json":
            json.loads(text)
    except (UnicodeDecodeError, ValueError):
        return False, "refused: not valid UTF-8 text/JSON"
    digest = hashlib.sha256(raw).hexdigest()
    target = root / EXTERNAL_DIR_REL / f"{digest[:16]}-{resolved.name}"
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        target.write_bytes(raw)
    record = {"name": resolved.name, "sha256": digest, "bytes": size, "ingested_utc": utc_now(),
              "label": label[:80], "source": str(resolved), "validated": False,
              "note": "accepted as an input only; no scientific or dependency validation implied"}
    pending = _read_json(root / PENDING_REL, {"changes": [], "external": []})
    pending.setdefault("external", [])
    if not any(e["sha256"] == digest for e in pending["external"]):
        pending["external"].append(record)
    _write_json(root / PENDING_REL, pending)
    return True, f"ingested {resolved.name} sha256={digest[:12]} (validated=false)"


# --------------------------------------------------------------------------- hooks


def log_event(root: Path, event: str, outcome: str, exit_code: int, log_path: Path | None = None) -> None:
    try:
        path = log_path or (root / EVENTS_REL)
        path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps({"event": event, "ts": utc_now(), "outcome": outcome, "exit_code": exit_code})
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except Exception:  # noqa: BLE001, S110 - best-effort by design: never alter the hook semantics
        pass


def read_payload() -> dict:
    try:
        stream = getattr(sys.stdin, "buffer", None)  # PowerShell 5.1 pipes may prepend a UTF-8 BOM
        raw = stream.read().decode("utf-8-sig", errors="replace") if stream else sys.stdin.read()
        data = json.loads(raw.lstrip("\ufeff").strip() or "{}")
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def read_queue(queue_path: str | None, excl: Excluder) -> list[str]:
    if not queue_path:
        return ["External queue not consulted (path not configured)."]
    path = Path(queue_path)
    if (path.name != QUEUE_BASENAME or excl.path_protected(queue_path) or path.is_symlink()
            or not path.is_file() or path.stat().st_size > 2 * CHUNK):
        return ["External queue not consulted (path missing, inaccessible or invalid)."]
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    rules, nxt, mode = [], None, None
    for line in lines:
        if line.startswith("## "):
            mode = "rules" if "Regras fixas" in line else None
            continue
        if mode == "rules" and re.match(r"^\d+\.", line):
            rules.append(line[:110])
        if line.startswith("- [PRÓXIMA]") and nxt is None:
            nxt = line[:420]
    out = ["External queue, fixed rules (truncated):"] + rules
    out.append("Current task: " + (nxt or "no [PRÓXIMA] block found (task not inferred)"))
    return out


def status_summary(root: Path) -> list[str]:
    path = root / "docs" / "STATUS.md"
    if not path.is_file():
        return ["docs/STATUS.md not found."]
    text = path.read_text(encoding="utf-8")
    m = re.search(r"<!-- session-start:begin -->(.*?)<!-- session-start:end -->", text, re.DOTALL)
    body = m.group(1).strip() if m else "\n".join(text.splitlines()[:25])
    return ["docs/STATUS.md (summary):"] + body.splitlines()


def pending_summary(root: Path, doc_map: dict) -> str:
    state = load_state(root)
    if state is None:
        return "doc_sync: no state (run init)."
    current = scan(root, Excluder(doc_map))
    changes = diff_snapshots(state["last_sync"]["files"], current)
    old = {(c["path"], c["change"], c["sha256"]): c.get("classification")
           for c in _read_json(root / PENDING_REL, {}).get("changes", [])}
    open_items = [c for c in changes if not old.get((c["path"], c["change"], c["sha256"]))]
    return f"doc_sync: {len(changes)} change(s) since last sync, {len(open_items)} unclassified."


def cmd_session_start(root: Path, hook: bool, log_path: Path | None) -> int:
    payload = read_payload() if hook else {}
    code, outcome = 0, "allow"
    try:
        doc_map = load_map(root)
        cfg = _read_json(root / LOCAL_CFG_REL, {})
        parts = status_summary(root) + read_queue(cfg.get("queue_path"), Excluder(doc_map))
        parts.append(pending_summary(root, doc_map))
        text = "\n".join(parts)[:4000]
    except Exception as exc:  # noqa: BLE001 - session must start normally even if the summary fails
        text, outcome = f"doc_sync session-start failed: {type(exc).__name__}", "error"
    if hook:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))
        if payload.get("hook_event_name") == "SessionStart":
            log_event(root, "SessionStart", outcome, code, log_path)
    else:
        print(text)
    return code


def cmd_stop_check(root: Path, hook: bool, log_path: Path | None) -> int:
    payload = read_payload() if hook else {}
    logged = hook and payload.get("hook_event_name") == "Stop"
    outcome, code, message = "allow", 0, ""
    try:
        if not payload.get("stop_hook_active"):
            state, doc_map = load_state(root), load_map(root)
            if state is not None:
                current = scan(root, Excluder(doc_map))
                changes = diff_snapshots(state["last_sync"]["files"], current)
                old = {(c["path"], c["change"], c["sha256"]): c.get("classification")
                       for c in _read_json(root / PENDING_REL, {}).get("changes", [])}
                open_items = [c["path"] for c in changes
                              if route(c["path"], doc_map)["stop_relevant"]
                              and not old.get((c["path"], c["change"], c["sha256"]))]
                if open_items:
                    outcome, code = "block", 2
                    shown = ", ".join(open_items[:5]) + (" ..." if len(open_items) > 5 else "")
                    message = (f"doc_sync: {len(open_items)} change(s) not synced: {shown}. "
                               "Run impact, review, validate, finalize (docs/DOC_SYNC_POLICY.md).")
    except Exception:  # noqa: BLE001 - a tool failure must never block the Stop
        outcome, code, message = "error", 0, ""
    if logged:
        log_event(root, "Stop", outcome, code, log_path)
    if message:
        sys.stderr.write(message[:600] + "\n")
    return code


# --------------------------------------------------------------------------- CLI


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="doc_sync", description=__doc__.split("\n")[0])
    p.add_argument("--root", default=".", help="repository root")
    p.add_argument("--event-log", default=None, help="override event log path (tests)")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    for name in ("session-start", "stop-check"):
        s = sub.add_parser(name)
        s.add_argument("--hook", action="store_true", help="read the hook payload from stdin")
    for name in ("impact", "report"):
        s = sub.add_parser(name)
        s.add_argument("--json", action="store_true")
    s = sub.add_parser("review")
    s.add_argument("--path", action="append", default=[])
    s.add_argument("--glob", action="append", default=[])
    s.add_argument("--class", dest="cls", choices=CLASSES)
    s.add_argument("--docs", default="")
    s.add_argument("--reason")
    s.add_argument("--decision")
    s.add_argument("--evidence")
    s.add_argument("--pointer")
    s.add_argument("--batch", help="JSON file with a list of review entries")
    sub.add_parser("validate")
    sub.add_parser("finalize")
    s = sub.add_parser("ingest-external")
    s.add_argument("file")
    s.add_argument("--label", default="")
    return p


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    root = Path(args.root).resolve()
    log_path = Path(args.event_log) if args.event_log else None
    if args.cmd == "init":
        return cmd_init(root)
    if args.cmd == "session-start":
        return cmd_session_start(root, args.hook, log_path)
    if args.cmd == "stop-check":
        return cmd_stop_check(root, args.hook, log_path)
    if args.cmd == "impact":
        return cmd_impact(root, args.json)
    if args.cmd == "report":
        return cmd_report(root, args.json)
    if args.cmd == "review":
        if args.batch:
            entries = json.loads(Path(args.batch).read_text(encoding="utf-8"))
        else:
            entries = [{"paths": args.path, "globs": args.glob, "class": args.cls,
                        "docs": [d for d in args.docs.split(",") if d], "reason": args.reason,
                        "decision": args.decision, "evidence": args.evidence, "pointer": args.pointer}]
        return cmd_review(root, entries)
    if args.cmd == "validate":
        return cmd_validate(root)
    if args.cmd == "finalize":
        return cmd_finalize(root)
    ok, message = ingest_external(root, args.file, args.label)
    print(message)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
