# GeoFREA-BRICS Documentation Index

This index is the navigation page for the project documentation. Paths below describe the current working tree unless explicitly marked as a future target. The documentation reorganization is being staged to avoid breaking scripts and report generators.

## Active continuity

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

## Review and quality

- [`PORT_MAP.md`](PORT_MAP.md) — historical architecture-porting provenance.

## Local-only documents

Editorial and working documents (project handoff, manuscript drafts, text and figure design guidance, reviewer registers, working specifications and operational procedures) are kept locally and are not part of this repository.

## Reorganization policy

The target subject folders are `project/`, `methods/`, `data/`, `manuscript/`, `review/`, `operations/`, `quality/` and `archive/`. Supporting documents will be moved only after references and generator output paths are inspected. Do not manually move `RESULTS_C*.md`, `METHODOLOGY.md`, `LIMITATIONS.md`, `OPEN_QUESTIONS.md`, `DATA_MANIFEST.md` or `FIGURE_PLAN.md` as part of a blind cleanup.
