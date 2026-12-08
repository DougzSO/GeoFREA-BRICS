# Changelog

No version has been tagged or released. Everything below is unreleased; the package metadata
declares `0.0.1`. Entries summarize the Git history; decisions (`D-xx`), limitations (`L-xx`) and open
questions (`OQ-xx`) are defined in [docs/](docs/README.md).

## [Unreleased]

### Added

- Repository bootstrap, port of the core modules and layer loaders, data inventory and approved
  downloads with manifests (2026-11-23).
- Harmonization of rasters onto national 0.01 degree grids, criteria and availability domain,
  AHP and TOPSIS suitability, probabilistic priority zones (2026-11-23 to 2026-11-24).
- Technical potential with parametric uncertainty, spatial LCOE, competitiveness and thermal-fleet
  screening, transition-investment scenarios and figure engine (2026-11-24 to 2026-11-25).
- Global sensitivity analysis (Sobol) and bounded AHP sampler, manuscript table generator and
  Windows lock file (2026-11-29).
- Protected-area acquisition from WDPA with release checks, coverage report and sensitivities
  (2026-11-30 to 2026-12-01).
- Observed Brazilian costs and ONS 2023 capacity factors (2026-12-01).
- Documentation sync tooling and a single operational status file (2026-12-03).
- External-source comparison for 2023 and limited Brazilian validation against ONS (2026-12-03 to
  2026-12-06).
- Automated competitiveness composite and published manuscript figure set with checksums and map
  attribution (2026-12-08).
- `CITATION.cff`, `.zenodo.json`, this changelog, CI workflow, pre-commit configuration and
  installation instructions (2026-12-08).

### Changed

- Exclusions applied through the availability fraction, with four TOPSIS criteria (D-31 to D-37).
- Protected areas read from pinned release files; the previous loader was removed (D-65, D-66).
- Figures refined and tables printed at the exact thresholds (D-70, D-73 to D-75).

### Fixed

- Missing coverage, empty vector layers, missing provenance or observed-cost files and shape
  mismatches now raise errors instead of continuing.
- Memory limits for large countries in the full run (D-68).

### Known limitations

- Validation against independent observations is limited (D-76, D-77, L-65).
- The D-49 validation of South African onshore wind at capture rate 0.70 did not pass and was
  accepted by author exception (D-69).
- The full run was repeated with identical numeric values on the same machine; it is not a
  reproduction from raw data.
- The complete list is in [docs/LIMITATIONS.md](docs/LIMITATIONS.md).
