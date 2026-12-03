# Documentation Consolidation Map

**Goal:** reduce duplication and improve navigation without breaking generators, references or scientific provenance.

## 1. Non-negotiable rules

1. The current operational state lives only in `docs/STATUS.md` (no competing handoff panel).
2. Formal D-decisions remain in `METHODOLOGY.md` until all references and any code that writes/reads it are audited.
3. Keep `OPEN_QUESTIONS.md`, `LIMITATIONS.md`, `DATA_MANIFEST.md`, source registers and the eight-figure `FIGURE_PLAN.md` as subject-specific sources of truth.
4. Do not move generated results while report generators still write to `docs/RESULTS_*.md`.
5. Do not delete legacy handoffs/reviewer documents until unique information is transferred and link/reference scans pass.
6. Do not stage/commit/push as part of this migration without explicit approval.

## 2. Target structure (phased, not a blind move)

```text
docs/
├── README.md
├── STATUS.md                          # current operational state (already in place)
├── METHODOLOGY.md                     # formal D-01…D-56 source of truth; keep path initially
├── LIMITATIONS.md                     # keep path initially
├── OPEN_QUESTIONS.md                  # keep path initially
├── archive/PROGRESS_C1-C17_LEGACY.json # historical C1-C17 record (already archived)
├── DATA_MANIFEST.md                   # keep path initially
├── FIGURE_PLAN.md                     # preserve eight-figure plan and path initially
├── RESULTS_C*.md                      # keep at root until generators are changed and tested
├── project/
│   ├── PROJECT_OVERVIEW.md
│   ├── PIPELINE_MAP.md
│   └── PORT_MAP.md                    # historical migration provenance; archive only after reference check
├── methods/
│   ├── PARAMETER_SOURCES.md
│   ├── ECONOMIC_SOURCES.md
│   └── UNCERTAINTY_AND_SENSITIVITY.md
├── data/
│   ├── DATA_SOURCE_REGISTER.md
│   └── DOWNLOAD_PLAN.md
├── manuscript/
│   ├── MANUSCRIPT_PLAN.md
│   ├── ARTICLE_TEXT_BANK.md
│   └── FIGURE_DESIGN_GUIDE.md
├── review/
│   └── REVIEWER_CLOSURE_MATRIX.md      # one consolidated reviewer/A7 matrix
├── operations/
│   ├── RUNBOOK.md
│   └── REPRODUCIBILITY.md
├── quality/
│   └── AUDIT_LOG.md
└── archive/
    └── legacy_sources/                # historical originals after verified migration
```

`DECISION_REGISTER.md` should not duplicate the formal decision ledger. It may be unnecessary; use links to `METHODOLOGY.md` instead. `AUDIT_DECISION_REGISTER.md` findings should be migrated into `quality/AUDIT_LOG.md` and `OPEN_QUESTIONS.md` according to whether they are audit evidence or unresolved questions.

## 3. Source-to-target mapping

| Current file | Target / treatment |
|---|---|
| `HANDOFF.md`, `CHATGPT_HANDOFF_C14_2026-11-25.md`, `PROJECT_HANDOFF.md`, `HANDOFF_ADDENDUM_2026-11-25.md` | Transfer only unique information into `STATUS.md` or the thematic targets (no competing handoff panel); retain originals temporarily under `archive/legacy_sources/` until verification, then keep only one active handoff |
| `A7_REVIEWER_CLOSURE_MATRIX.md`, `A7_STATUS_REGISTER_PRELIMINARY.md`, `REVIEWER_RESPONSE_MATRIX.md`, `REVIEWER_CLOSURE_PROTOCOL.md` | Merge into `review/REVIEWER_CLOSURE_MATRIX.md`; reconcile statuses and evidence requirements |
| `AUDIT_DECISION_REGISTER.md` | Split between `quality/AUDIT_LOG.md` and `OPEN_QUESTIONS.md`; formal decisions link to `METHODOLOGY.md` |
| `C14_REVISION_SPEC.md` | Merge/update into `methods/UNCERTAINTY_AND_SENSITIVITY.md` using `C14_REMEDIATION_PLAN.md` as current implementation scope |
| `ARTICLE_TEXT_BANK.md` | `manuscript/ARTICLE_TEXT_BANK.md` |
| `MANUSCRIPT_SKELETON.md` | `manuscript/MANUSCRIPT_PLAN.md` |
| `FIGURE_DESIGN_GUIDE.md` | `manuscript/FIGURE_DESIGN_GUIDE.md` |
| `DATA_SOURCE_REGISTER.md` | `data/DATA_SOURCE_REGISTER.md` |
| `DOWNLOAD_PLAN.md` | `data/DOWNLOAD_PLAN.md` |
| `PARAMETER_SOURCES.md`, `ECONOMIC_SOURCES.md` | `methods/` (only after reference/path checks) |
| `TERMINAL_PLAYBOOK.md` | `operations/RUNBOOK.md` |
| `DATA_MANIFEST.md`, `METHODOLOGY.md`, `LIMITATIONS.md`, `OPEN_QUESTIONS.md`, `STATUS.md`, `FIGURE_PLAN.md`, `RESULTS_C*.md` | Keep stable paths initially; relocate only with generator/reference updates |
| `PORT_MAP.md` | `project/PORT_MAP.md` or historical archive after reference scan |

## 4. Reviewer matrix canonical fields

The single reviewer matrix must preserve: reviewer ID; verbatim comment (from the original editorial letter); issue interpretation; method decision; implementation; code/config/data evidence; quantitative QC/validation artifact; exact manuscript section/table/figure/line; proposed response; status; closure date.

The preliminary summaries already prepared are not substitutes for the original verbatim reviewer comments. Before final A7 closure, reconcile every row against the original decision letter/reviewer reports.

## 5. Required migration checks

Before moving a file, search all `*.py`, `*.yaml`, `*.yml`, `*.toml`, `*.json`, `*.md`, `*.ps1`, `*.bat` and `*.sh` for:
- the exact filename;
- relative links and Markdown references;
- report output paths;
- CLI help/docstrings and tests;
- external automation/Claude instructions where discoverable.

After each logical move batch:
- verify original hash and target hash;
- update links/references;
- run affected report generators and focused tests;
- check `git status` and diff for accidental line-ending churn;
- only then decide whether the legacy source can be archived or removed.

## 6. First safe implementation batch

The first actual migration should create `docs/README.md`, keep `docs/STATUS.md` as the only current-state panel, and create the consolidated reviewer matrix under `docs/review/`. It should not move the rest of the documents yet. This creates the canonical navigation layer while leaving all existing source paths available.
