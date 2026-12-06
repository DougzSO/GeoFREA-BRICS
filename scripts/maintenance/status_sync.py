from __future__ import annotations

import argparse
import json
import os
import re
import shutil
from datetime import UTC, datetime
from pathlib import Path

LEDGER_BEGIN = "<!-- status-ledger:begin -->"
LEDGER_END = "<!-- status-ledger:end -->"
PROJECTION_BEGIN = "<!-- status-projections:begin -->"
PROJECTION_END = "<!-- status-projections:end -->"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".status-sync.tmp")
    tmp.write_text(content, encoding="utf-8", newline="")
    os.replace(tmp, path)


def backup(path: Path, root: Path) -> None:
    base = root / ".claude" / "doc-sync-external" / "status-sync-backups"
    base.mkdir(parents=True, exist_ok=True)

    try:
        rel = path.resolve().relative_to(root.resolve())
        label = str(rel).replace("/", "__").replace("\\", "__")
    except ValueError:
        label = "external__" + path.name

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    dest = base / f"{label}.{stamp}.bak"
    shutil.copy2(path, dest)


def parse_ledger(root: Path) -> dict[str, dict[str, str]]:
    path = root / "docs" / "STATUS.md"
    text = path.read_text(encoding="utf-8-sig")

    match = re.search(
        re.escape(LEDGER_BEGIN) + r"(.*?)" + re.escape(LEDGER_END),
        text, re.DOTALL
    )
    if not match:
        raise ValueError("STATUS.md sem bloco de estados estruturados.")

    result = {}
    for line in match.group(1).splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3:
            continue
        if cells[0].lower() == "id" or set(cells[0]) <= {"-", ":"}:
            continue
        result[cells[0]] = {"state": cells[1], "note": cells[2]}

    if not result:
        raise ValueError("Ledger de STATUS vazio.")
    return result


def replace_table_status(path: Path, row_key: str, state: str, root: Path) -> bool | None:
    if not path.is_file():
        return False

    text = path.read_text(encoding="utf-8-sig")
    lines = text.splitlines(keepends=True)

    for hi, header_line in enumerate(lines):
        if not header_line.lstrip().startswith("|"):
            continue

        header = [
            x.strip().lower()
            for x in header_line.strip().strip("|").split("|")
        ]
        if not header or header[0] not in {"id", "key", "item"}:
            continue

        status_idx = next(
            (i for i, x in enumerate(header)
             if x in {"status", "state", "disposition"}),
            None
        )
        if status_idx is None:
            continue

        for ri in range(hi + 1, len(lines)):
            line = lines[ri]
            if not line.lstrip().startswith("|"):
                break

            cells = [x.strip() for x in line.strip().strip("|").split("|")]
            if not cells or cells[0] != row_key or status_idx >= len(cells):
                continue

            if cells[status_idx] == state:
                return False

            cells[status_idx] = state
            ending = "\r\n" if line.endswith("\r\n") else "\n"
            new_line = "| " + " | ".join(cells) + " |" + ending

            backup(path, root)
            lines[ri] = new_line
            write_atomic(path, "".join(lines))
            return True

    return None


def update_projection_block(path: Path, entries: list[tuple[str, dict]], root: Path) -> bool:
    if not entries or not path.is_file():
        return False

    ordered = sorted(entries, key=lambda x: x[0])
    rows = [
        "## Automatically projected states from STATUS.md",
        "",
        "| ID | State | Current owner note |",
        "|---|---|---|",
    ]
    for key, item in ordered:
        note = item["note"].replace("|", "/").replace("\n", " ").strip()
        rows.append(f"| {key} | {item['state']} | {note} |")

    block = (
        PROJECTION_BEGIN + "\n"
        + "\n".join(rows) + "\n"
        + PROJECTION_END
    )

    text = path.read_text(encoding="utf-8-sig")
    pattern = re.escape(PROJECTION_BEGIN) + r".*?" + re.escape(PROJECTION_END)

    if re.search(pattern, text, re.DOTALL):
        new = re.sub(pattern, lambda _: block, text, count=1, flags=re.DOTALL)
    else:
        new = text.rstrip() + "\n\n" + block + "\n"

    if new == text:
        return False

    backup(path, root)
    write_atomic(path, new)
    return True


def within(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


QUEUE_ENTRY = re.compile(
    r"^-\s+(?:\[(?P<tag>[^\]]+)\]\s+)?(?P<id>G\d+[A-Za-z]?(?:-[A-Za-z0-9]+)?)(?![\w-])(?P<rest>.*)$"
)
POINTER_TAG = "PRÓXIMA"
CLOSED_QUEUE_TAGS = {"DONE", "SUBSTITUÍDO", "VERSIONADO"}   # tags already written in the queue by the task procedure
PENDING_STATE = re.compile(r"(NEXT|PENDING)", re.IGNORECASE)


def ledger_done(ledger: dict[str, dict[str, str]], task_id: str) -> bool:
    """DONE only when STATUS says so, with a non-empty evidence note; nothing is ever inferred."""
    item = ledger.get(task_id)
    return bool(item) and re.match(r"DONE\b", item["state"]) is not None and bool(item["note"].strip())


def queue_entries(lines: list[str]) -> list[dict]:
    """Task entries of the ``## Fila`` section, in file order (other sections, e.g. the backlog, are not queue)."""
    start = next((i for i, line in enumerate(lines) if re.match(r"##\s+Fila\b", line)), None)
    if start is None:
        raise ValueError("Queue has no '## Fila' section.")
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    entries = []
    for i in range(start + 1, end):
        m = QUEUE_ENTRY.match(lines[i].rstrip("\r\n"))
        if m:
            tag = m.group("tag")
            entries.append({"index": i, "tag": tag.split()[0] if tag else None, "id": m.group("id"),
                            "rest": m.group("rest").strip().lstrip("—-").strip()})
    return entries


def choose_queue_target(entries: list[dict], pointer: dict, ledger: dict[str, dict[str, str]]) -> dict:
    """The pointer stays while STATUS does not say DONE; then it moves to the first later entry that is still pending."""
    if pointer["id"] not in ledger:
        raise ValueError(f"State of {pointer['id']} is not in the STATUS ledger; the pointer is not moved.")
    if not ledger_done(ledger, pointer["id"]):
        return pointer
    for entry in (e for e in entries if e["index"] > pointer["index"]):
        if entry["tag"] in CLOSED_QUEUE_TAGS or ledger_done(ledger, entry["id"]):
            continue
        if entry["tag"] is not None:
            raise ValueError(f"Next task is ambiguous: {entry['id']} carries the unrecognised tag [{entry['tag']}].")
        state = ledger.get(entry["id"], {}).get("state")
        if state is not None and not PENDING_STATE.search(state):
            raise ValueError(f"Next task is ambiguous: STATUS gives {entry['id']} the state '{state}'.")
        return entry
    raise ValueError(f"{pointer['id']} is DONE and the queue has no unambiguous next task; the pointer is not moved.")


def update_external_queue(root: Path, ledger: dict[str, dict[str, str]]) -> bool:
    config_path = root / ".claude" / "doc-sync-local.json"
    if not config_path.is_file():
        raise ValueError("The external queue is mapped but doc-sync-local.json is missing.")

    config = read_json(config_path)
    raw = config.get("queue_path")
    if not raw:
        raise ValueError("External queue path is not configured.")

    queue = Path(raw)
    if queue.name != "GFB_PROXIMA_SESSAO.md" or queue.is_symlink() or not queue.is_file():
        raise ValueError("External queue path failed name/symlink/file validation.")

    roots = [Path(x).resolve() for x in config.get("external_roots", [])]
    resolved = queue.resolve()
    if not any(within(resolved, base) for base in roots):
        raise ValueError("External queue is outside configured external_roots.")

    text = queue.read_text(encoding="utf-8-sig")
    matches = list(re.finditer(r"(?m)^-\s*\[PRÓXIMA\].*$", text))
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one [PRÓXIMA] entry; found {len(matches)}.")

    lines = text.splitlines(keepends=True)
    entries = queue_entries(lines)
    pointers = [e for e in entries if e["tag"] == POINTER_TAG]
    if len(pointers) != 1:
        raise ValueError("The [PRÓXIMA] entry is not a task entry inside the '## Fila' section.")
    target = choose_queue_target(entries, pointers[0], ledger)
    note = (ledger[target["id"]]["note"] if target["id"] in ledger else target["rest"])
    note = note.replace("|", "/").replace("\n", " ").strip()
    replacement = f"- [PRÓXIMA] {target['id']} — {note} [projected from docs/STATUS.md]"
    current = matches[0].group(0)

    if current == replacement:
        return False

    new = text[:matches[0].start()] + replacement + text[matches[0].end():]
    backup(queue, root)
    write_atomic(queue, new)
    return True


def sync_project(root: Path) -> list[str]:
    ledger = parse_ledger(root)
    doc_map = read_json(root / "docs" / "DOC_SYNC_MAP.json")
    projections = doc_map.get("status_projections", {})

    # A table cell may have exactly one authoritative STATUS owner.
    table_claims: dict[tuple[str, str], str] = {}
    for owner, targets in projections.items():
        for target in targets:
            if target.get("mode", "table_or_block") != "table_or_block":
                continue
            signature = (
                target.get("path", ""),
                target.get("row_key", owner),
            )
            previous = table_claims.get(signature)
            if previous is not None and previous != owner:
                raise ValueError(
                    f"Conflicting status projection target "
                    f"{signature[0]}#{signature[1]}: {previous} and {owner}"
                )
            table_claims[signature] = owner

    blocks: dict[str, list[tuple[str, dict]]] = {}
    changed: list[str] = []

    # The queue pointer follows the ledger instead of a fixed task. It runs first: when the next task is
    # ambiguous the whole sync stops here, before any other document is written.
    queue_mapped = any(t.get("path") == "@external_queue" for targets in projections.values() for t in targets)
    if queue_mapped and update_external_queue(root, ledger):
        changed.append("external:GFB_PROXIMA_SESSAO.md")

    for key, item in ledger.items():
        targets = projections.get(key, [])
        for target in targets:
            path = target.get("path")
            if path == "@external_queue":
                continue                                   # the queue pointer is handled once, below, from the whole ledger

            if not path:
                raise ValueError(f"Missing target path for {key}")

            target_path = root / path
            mode = target.get("mode", "table_or_block")
            row_key = target.get("row_key", key)

            if mode == "table_or_block":
                result = replace_table_status(target_path, row_key, item["state"], root)
                if result is True:
                    changed.append(path)
                elif result is None:
                    blocks.setdefault(path, []).append((key, item))
            elif mode == "block":
                blocks.setdefault(path, []).append((key, item))
            else:
                raise ValueError(f"Unsupported projection mode: {mode}")

    for rel, entries in blocks.items():
        if update_projection_block(root / rel, entries, root):
            changed.append(rel)

    return sorted(set(changed))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    args = parser.parse_args()
    changed = sync_project(Path(args.root).resolve())
    print("status_sync: " + (
        "updated " + ", ".join(changed) if changed else
        "already consistent; no unrelated documents touched"
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
