# Documentation Sync Policy

Permanent rules for keeping documents in step with the code, configuration and decisions. Tool:
`scripts/maintenance/doc_sync.py` (standard library only). Routing: [DOC_SYNC_MAP.json](DOC_SYNC_MAP.json).
Current state: [STATUS.md](STATUS.md). Authority order: [README.md](README.md#authority-hierarchy).

## What the tool does and does not do

- Detects added, modified and removed files by SHA-256 snapshots (streamed, bounded memory), not only
  by `git status`; commits made since the last sync are listed and their content changes are caught.
- Routes each change to candidate documents. **A route is a list to examine, not a list to edit.**
- Requires exactly one classification per change before `finalize`.
- Never edits a document, a decision, a parameter or a generated result.
- Validates the technical cycle and the structure of the classifications. It does **not** prove that a
  document is semantically, methodologically or scientifically correct; that review belongs to the
  person or agent doing the task, under the authority order.

## Classifications

| Class | Requirement |
|---|---|
| `UPDATED` | Document(s) actually changed since the last sync, routed for that path; never a generated file. Show and check the diff. |
| `NO_UPDATE_REQUIRED` | Every candidate document examined and a reason (15+ characters). |
| `OWNER_DECISION_REQUIRED` | The specific decision, and a pointer `path#anchor` to where it is recorded. |
| `EVIDENCE_PENDING` | The missing evidence, and a pointer `path#anchor` to where it must be recorded. |

Paths with no rule are `REVIEW_REQUIRED` in the route and still need a classification. A classification
is dropped if the file changes again afterwards.

Generated documents (rules with `generated: true`, such as `docs/RESULTS_C*.md`) are never `UPDATED` by hand.
A hand-written document inside such a pattern needs a separate rule with `manual_override: true` and an
explicit single path (no glob). A path named by a manual override is treated as manual even if a generic
generated rule also matches; the override keeps its own routing. An override that is a glob, also carries
`generated: true`, or is declared twice makes `doc_sync` fail with an error. Current override:
`docs/RESULTS_C15.md` (G26). `UPDATED` records synchronization only, not scientific approval.

## Cycle

`impact` (refresh pending) → `review` (classify; `--path`, `--glob` or `--batch`) → `validate` →
`finalize` (moves the last-sync snapshot; the baseline is never reset). `report` prints the table.
`init` refuses to run if a state exists. Read the changed content before classifying; do not classify by
inference from file names. Update `STATUS.md` only when the operational state actually changes.

## Local state (never versioned, never in a snapshot)

`.claude/doc-sync-state.json`, `.claude/doc-sync-pending.json`, `.claude/doc-sync-local.json` (optional:
`queue_path`, `external_roots`), `.claude/doc-sync-external/`, and the event log below. All are listed in
`.git/info/exclude`. Directories and files in the map's exclusion lists (data roots, rasters, archives,
secrets, logs, temporary files, the protected G32-S3 run directory) are pruned **before** any traversal,
hashing or metadata read; links are not followed.

## Event log

`.claude/doc-sync-events.jsonl` is local evidence that the hooks really ran. A line holds only `event`,
`ts` (UTC), `outcome` (`allow`, `block`, `error`) and `exit_code`; never prompts, commands, paths or
content. It is written only for a real hook payload (stdin JSON with the matching `hook_event_name`),
best-effort: a write failure never changes the hook exit code. It is excluded in `.git/info/exclude`,
`DEFAULT_EXCLUDE_FILES` of the script and `exclude_files` of the map, and checked by tests. A manual
wrapper run or a synthetic payload is not proof of automatic dispatch.

## Hooks (installed in the local, unversioned `.claude/settings.local.json`)

- **SessionStart**: `session-start` prints a compact summary: the `session-start` block of `STATUS.md`,
  the fixed rules and `[PRÓXIMA]` block of the external queue, and the count of unsynced changes. The
  queue is opened only from the configured path in `.claude/doc-sync-local.json` (never searched for). If
  it is missing or invalid the task is not inferred, the session starts normally and Stop is not blocked
  for that reason.
- **Stop**: `stop-check` is light (no tests, pipelines or data). It blocks (exit 2, short message) only
  when relevant changes are unclassified, and always allows when `stop_hook_active` is true.

## External evidence

`ingest-external FILE` takes one file named by the owner. It is refused unless it is under a configured
external root, is not a protected location (checked before opening), has a safe name, an allowed format
(`.md`, `.txt`, `.json`, `.csv`), 1 byte to 1 MiB, and valid UTF-8 (and valid JSON for `.json`). It is
copied by hash with its provenance and marked `validated: false`: acceptance is not scientific or
dependency validation. Nothing external is watched or traversed.

## Not monitored

The external queue, the master plan, `GFB_COMANDOS_v2.md`, the claude-kit registry and Claude Code memory
are updated manually under their own rules. Memory is only a compact index of paths, permanent rules and
how to resume; it never holds operational state, the queue, the plan, run history or CI results.

## CI evidence

Record CI only as the exact SHA checked, the query date and the workflow results, obtained read-only.
Never infer CI status of the current HEAD from another SHA.

## STATUS-driven selective projection (2026-12-05)

`docs/STATUS.md` is the sole manually edited source of task states. Its
`status-ledger` block is the structured state register. `scripts/maintenance/status_sync.py`
reads `status_projections` from `docs/DOC_SYNC_MAP.json` and updates only explicitly mapped
documents and fields. It runs at SessionStart and Stop, but writes nothing when the mapped
targets are already consistent.

A task absent from the projection map does not trigger edits in unrelated documents.
Mapped state cells and generated projection blocks are machine-maintained. Scientific prose,
equations, evidence claims and limitations remain subject to semantic review; the projector
never invents or rewrites them. The existing `doc_sync.py` continues to detect changes,
route candidate documents, and require review/classification before finalization.

For the GFB, only the configured `[PR?XIMA]` line of `GFB_PROXIMA_SESSAO.md` is projected,
from the STATUS ledger and the `## Fila` section of the queue (no task is fixed in the code).
While the task under the pointer is not `DONE` in the ledger (with an evidence note) the pointer
stays on it. When it is `DONE`, the pointer moves to the first later `## Fila` entry that is not
closed in the queue (`DONE`, `SUBSTITUÍDO`, `VERSIONADO`) and not `DONE` in the ledger. The sync
never writes `DONE`. If the pointer task is absent from the ledger, no pending entry follows, or
the next entry is ambiguous (unrecognised tag, or a ledger state other than NEXT/PENDING), it
stops with an error before writing anything. The remainder of the historical queue is preserved.

## Projection ownership and collision prevention

Each status table cell has one authoritative STATUS ledger owner. The synchronizer
validates this rule before writing and fails closed if two ledger entries claim the
same document row. Multiple related decisions may be projected together into a
generated status block, rather than competing for one reviewer-matrix status cell.
