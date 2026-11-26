# GeoFREA-BRICS Documentation Index

This index is the navigation page for the project documentation. Paths below describe the current working tree unless explicitly marked as a future target. The documentation reorganization is being staged to avoid breaking scripts and report generators.

## Active continuity

- [`HANDOFF.md`](HANDOFF.md) — the single active project handoff. Start here when resuming work.
- [`METHODOLOGY.md`](METHODOLOGY.md) — authoritative formal decision history (D-01…D-56).
- [`OPEN_QUESTIONS.md`](OPEN_QUESTIONS.md) — unresolved methodological/data questions.
- [`LIMITATIONS.md`](LIMITATIONS.md) — limitations, their origin and treatment.
- [`PROGRESS.json`](PROGRESS.json) — project execution status; reconcile against actual outputs before relying on it.

## Data and parameters

- [`DATA_MANIFEST.md`](DATA_MANIFEST.md) — current data-manifest overview.
- [`DATA_SOURCE_REGISTER.md`](DATA_SOURCE_REGISTER.md) — source and validation register.
- [`DOWNLOAD_PLAN.md`](DOWNLOAD_PLAN.md) — acquisition plan and execution record.
- [`PARAMETER_SOURCES.md`](PARAMETER_SOURCES.md) — parameter provenance.
- [`ECONOMIC_SOURCES.md`](ECONOMIC_SOURCES.md) — economic assumptions and sources.

## Results and figures

- `RESULTS_C*.md` — generated command results. These remain at the `docs/` root until report generators and their tests are updated to support a new path.
- [`FIGURE_PLAN.md`](FIGURE_PLAN.md) — canonical eight-figure plan; preserve this file.
- [`FIGURE_DESIGN_GUIDE.md`](FIGURE_DESIGN_GUIDE.md) — publication design guidance.
- [`MANUSCRIPT_SKELETON.md`](MANUSCRIPT_SKELETON.md) — current manuscript outline.
- [`ARTICLE_TEXT_BANK.md`](ARTICLE_TEXT_BANK.md) — approved/reusable English methodological and interpretative wording.

## Review and quality

- [`REVIEWER_RESPONSE_MATRIX.md`](REVIEWER_RESPONSE_MATRIX.md) and A7 documents are legacy working registers pending consolidation into one canonical matrix at `review/REVIEWER_CLOSURE_MATRIX.md`.
- [`C14_REMEDIATION_PLAN.md`](C14_REMEDIATION_PLAN.md) — current C14 correction, provenance and rerun specification.
- [`TERMINAL_PLAYBOOK.md`](TERMINAL_PLAYBOOK.md) — operational PowerShell procedures.
- [`PORT_MAP.md`](PORT_MAP.md) — historical architecture-porting provenance.

## Reorganization policy

The target subject folders are `project/`, `methods/`, `data/`, `manuscript/`, `review/`, `operations/`, `quality/` and `archive/`. Supporting documents will be moved only after references and generator output paths are inspected. Do not manually move `RESULTS_C*.md`, `METHODOLOGY.md`, `LIMITATIONS.md`, `OPEN_QUESTIONS.md`, `DATA_MANIFEST.md` or `FIGURE_PLAN.md` as part of a blind cleanup.
