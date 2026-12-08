# Data manifest

This file is the human-readable index for the project's data-provenance records. Machine-readable
registries are maintained separately under `GFB_DATA_ROOT/manifests/` and in the external-validation
records described below. This document is a curated summary, not a generated inventory and not a
substitute for the row-level manifests.

## Manifest format

The current `raw_new_manifest.csv` schema has one row per recorded acquisition or extracted
file output, with these columns:

| Column | Meaning |
|---|---|
| `id` | Acquisition batch or source identifier (e.g. `DL-09`); may repeat across outputs |
| `layer` | Data-layer identifier |
| `country` | ISO3 code or `GLOBAL`; blank for non-country-specific source anchors |
| `url_requested` | URL requested by the acquisition workflow |
| `url_final` | Final/resolved resource URL recorded by the workflow |
| `dest` | Destination path relative to `GFB_DATA_ROOT/raw_new/` |
| `bytes` | Size in bytes of the stored or extracted output file |
| `sha256` | SHA-256 of the stored or extracted output file |
| `accessed_utc` | UTC timestamp recorded by the acquisition workflow (ISO 8601) |
| `license` | Source license or terms as recorded by the project |
| `note` | Additional context, substitutions, or acquisition limitations |

Rows written through `gfb.acquisition.http.append_manifest` are keyed by `dest`: recording the same
`sha256` again adds no row, a different `sha256` is an error, and the file is replaced atomically with
the existing bytes unchanged. Earlier rows are not deduplicated or checked against each other. The
Global Solar Atlas downloader (`gfb.acquisition.gsa`) keeps its own append function, which does not
apply these rules.

`python -m gfb.acquisition.generic anchors` completes the budget-anchor documents: sources of mode
`api` are fetched; sources of mode `manual` are never fetched, and the file placed by hand under
`raw_new/anchors/` is registered with the access date given by `--accessed-utc KEY=...`, with a blank
`url_final`.

## Selected data coverage (curated summary)

| Layer | Countries | Source | Version | Status |
|---|---|---|---|---|
| GWA capacity factor IEC1/2/3 | CHN, RUS, ZAF | Global Wind Atlas 3 (DTU / World Bank), `raw_new\gwa_capacity_factor` | v4 CDN files, accessed 2026-11-23 | OK (rasters open; data coverage CHN 0.986, RUS 0.994, ZAF 0.981, nearest 1/8 decimation) |
| GWA capacity factor IEC1/2/3 | BRA, IND | same, reused in place from `GeoFREA_data` by `local_reuse.csv` | accessed 2026-11-17 | OK (IND 0.9732, north edge not available, D-20) |
| GWA wind speed 100 m | ZAF | same, `raw_new\gwa_wind_speed` | accessed 2026-11-23 | OK (needed by D-21) |
| WorldCover 2020 v100, Kaliningrad | RUS | ESA, `raw_new\land_cover\Russia` (N54E018, N54E021) | v100 | OK (native 10 m) |
| Copernicus DEM GLO-30, India north edge | IND | Copernicus, `raw_new\elevation\India` (9 tiles) | GLO-30 COG | OK |
| Ember yearly electricity | GLOBAL | Ember, `raw_new\ember` (stored as `.csv.gz`) | data to 2025 | OK (generation, capacity and demand present) |
| GEM Global Integrated Power Tracker | 5 countries | GEM, reused in place, path from `local_reuse.csv` (D-19) | 2026-08-09 | OK |

## Machine-readable acquisition and reuse registries

The read-only audit dated 2026-11-28 found **48 records** in
`GFB_DATA_ROOT/manifests/raw_new_manifest.csv`. They cover recorded acquisition and extraction
outputs, including wind and solar resource data, elevation, land cover, Ember, World Bank indicators,
and source anchors. These are manifest records, not counts of unique source datasets. The five
records with a blank `country` field are non-country-specific source anchors.

The separate `GFB_DATA_ROOT/manifests/local_reuse.csv` contained **1,406 records** in this audit.
Six records had no SHA-256 value. Its `mtime` field is a local file modification time, not a verified
source-retrieval timestamp. The `coverage_fraction` field was blank in 315 records; blank values
must not be interpreted as zero. Some license entries include explicit qualifications such as
"to confirm"; a non-empty license field does not by itself mean that the licensing review is complete.

Not every file of `raw_new/` is in that CSV. China protected-area datasets, ONS 2023 generation and the G23
validation documents have their own manifests (`china_pa_manifest.csv`, `ons_geracao_usina_2023_manifest.csv`,
`g23_validation_manifest.csv`), and the WDPA downloads are recorded under `manifests/wdpa_2026-11/` and
`manifests/wdpa_2026-12/`. On 2026-12-08 all 105 files of `raw_new/` were hashed: 104 match a record and the
other is a copy log ([AUDIT_G37_LICENCES_SECURITY.md](AUDIT_G37_LICENCES_SECURITY.md), section 3).

## Literature-source registry

The repository's `manifests/literature_manifest.csv` is a distinct 54-row register of literature
files and access outcomes. Eleven `PW_*` records are classified in the manifest as author-supplied
PDFs; their URL fields are intentionally blank and their terms state that they are not versioned
or redistributed. `UYAN13` is marked not supplied and has no file hash, size, or license.
`MIL18_dl` records an unsuccessful IOP PDF request (HTTP 403); the author-supplied `PW_MIL18`
and `PW_MIL18C` records are the documented replacements. Do not fill absent provenance fields
with inferred values.

## External-validation source pilot (C15 Phase 6)

The pilot manifest is stored separately at
`GFB_DATA_ROOT/external_validation/C15_PHASE6_20261126_153303/source_metadata_manifest.json`.
It records four source checks: the current ANEEL SIGA snapshot, one ONS December 2023 monthly
Parquet sample, the ONS data dictionary, and a CCEE metadata/HEAD check. The three downloaded
files have recorded sizes and SHA-256 hashes, but `retrieval_timestamp_exact` is false; the
manifest preserves local file modification times instead. Those modification times must not be
presented as exact retrieval timestamps. The CCEE check returned HTTP 403 and no content was
downloaded, so its size and hash are absent.

This pilot accepted no source as independent and did not perform full-year joins, validation
metrics, or model comparisons. ANEEL SIGA is a current snapshot, not a 2023 historical snapshot;
the ONS December file is one monthly sample, not a full-year dataset. See
`docs/C15_PHASE6_SOURCE_METADATA_PILOT_20261126_153303.md` for the detailed scope and limitations.

A diagnostic rerun of the ONS-SIGA key crosswalk after a restricted suffix normalization (last segment `0N` to `N`,
ONS key only) is stored apart in `GFB_DATA_ROOT/external_validation/C15_G24_ceg_normalized_20261203/`
(`normalized_summary.json`). The literal result of the pilot (0 of 349) is unchanged and stays the literal result;
the normalized result (317 of 349 unique key matches, 32 unmatched, no collisions) is a key-format diagnostic, not a
validation of plants or generation, and C15 stays partial.

## Command 11 — Global Solar Atlas extraction

Command 11 (DL-09, `python -m gfb.acquisition.gsa`): Global Solar Atlas long-term daily GHI and PVOUT of the five country packages
(`raw_new/gsa_country/<ISO>/GHI.tif` and `PVOUT.tif`, 10 files, license CC BY 4.0, World Bank Group / Solargis), extracted by HTTP range
requests from the packages (0.9 to 1.4 GB each, never downloaded whole), listed in `manifests/raw_new_manifest.csv`.
