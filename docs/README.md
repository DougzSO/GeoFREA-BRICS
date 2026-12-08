# GeoFREA-BRICS Documentation Index

This index is the navigation page for the project documentation. Paths below describe the current working tree unless explicitly marked as a future target. The documentation reorganization is being staged to avoid breaking scripts and report generators.

## Active continuity

- [`METHODOLOGY.md`](METHODOLOGY.md) — authoritative formal decision history (D-01…D-70).
- [`OPEN_QUESTIONS.md`](OPEN_QUESTIONS.md) — unresolved methodological/data questions.
- [`LIMITATIONS.md`](LIMITATIONS.md) — limitations, their origin and treatment.
- [`STATUS.md`](STATUS.md) — current operational state (single manual source); points to the official sources.
- [`DOC_SYNC_POLICY.md`](DOC_SYNC_POLICY.md) and [`DOC_SYNC_MAP.json`](DOC_SYNC_MAP.json) — documentation sync rules and impact routing.
- [`RELEASE_METADATA.md`](RELEASE_METADATA.md) — citation and Zenodo metadata, pending confirmations and pre-release conditions.
- [`AUDIT_G37_LICENCES_SECURITY.md`](AUDIT_G37_LICENCES_SECURITY.md) — licence, security and provenance audit of G37 (2026-12-08); release gate open.
- [`archive/PROGRESS_C1-C17_LEGACY.json`](archive/PROGRESS_C1-C17_LEGACY.json) — historical C1–C17 progress record (frozen; not a source of the STATUS).

## Authority hierarchy

| Document | Authority |
|---|---|
| `METHODOLOGY.md` | Methodology and formal decisions (D-01 to D-70) |
| `OPEN_QUESTIONS.md` | Pending questions |
| `LIMITATIONS.md` | Limitations and their treatment |
| `STATUS.md` | Current operational state |
| Master plan G13–G38 (local-only) | Dependencies and execution governance |
| External queue `GFB_PROXIMA_SESSAO.md` | Next operational task and fixed rules |
| External `GFB_COMANDOS_v2.md` | History and specifications of C1–C17 |
| claude-kit registry | External event record |
| `README.md` (this index) | Documentation index |
| `DOCS_CONSOLIDATION_MAP.md` | Plan for a future reorganization |

`STATUS.md` does not replace the master plan, the queue or the scientific sources.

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

Reference audit (G21, 2026-12-03, read-only): no file was moved. Files named in code, configuration or tests (`ECONOMIC_SOURCES.md`, `PARAMETER_SOURCES.md`, `DOWNLOAD_PLAN.md`, `FIGURE_PLAN.md`, `DATA_SOURCE_REGISTER.md`, `RESULTS_C*.md`, `README.md`) cannot move without a code or configuration change, which after G32 forces a repeat of G32 (and a change to `config/parameters.yaml` changes the parameter hash recorded in `manuscript_numbers.json`). The remaining files are named only in dated evidence and handoff records (for example the C15 inventories), whose recorded paths are evidence and are not rewritten. The move batches therefore wait for G31, after the outputs are final.
