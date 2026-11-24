# Data manifest

Empty until Command 6. Machine-readable manifests live in `GFB_DATA_ROOT/manifests/*.csv`; this file
is the human-readable summary.

## Manifest format

One row per file, columns:

| Column | Meaning |
|---|---|
| `layer` | Layer name (e.g. `wdpa`, `gwa_cf_iec1`, `worldcover_2020_v100`) |
| `country` | ISO3 code or `GLOBAL` |
| `path` | Absolute path of the file |
| `url` | Source URL (empty for local copies) |
| `sha256` | SHA-256 of the file |
| `bytes` | File size in bytes |
| `accessed_utc` | UTC timestamp of acquisition (ISO 8601) |
| `license` | License or terms of use |
| `version` | Dataset version or release date |
| `status` | `OK` or `PARCIAL` |
| `notes` | Free text. Substituted sources are recorded here and in METHODOLOGY |

## Summary table (filled from Command 6)

| Layer | Countries | Source | Version | Status |
|---|---|---|---|---|
| GWA capacity factor IEC1/2/3 | CHN, RUS, ZAF | Global Wind Atlas 3 (DTU / World Bank), `raw_new\gwa_capacity_factor` | v4 CDN files, accessed 2026-11-23 | OK (rasters open; data coverage CHN 0.986, RUS 0.994, ZAF 0.981, nearest 1/8 decimation) |
| GWA capacity factor IEC1/2/3 | BRA, IND | same, reused in place from `GeoFREA_data` by `local_reuse.csv` | accessed 2026-11-17 | OK (IND 0.9732, north edge not available, D-20) |
| GWA wind speed 100 m | ZAF | same, `raw_new\gwa_wind_speed` | accessed 2026-11-23 | OK (needed by D-21) |
| WorldCover 2020 v100, Kaliningrad | RUS | ESA, `raw_new\land_cover\Russia` (N54E018, N54E021) | v100 | OK (native 10 m) |
| Copernicus DEM GLO-30, India north edge | IND | Copernicus, `raw_new\elevation\India` (9 tiles) | GLO-30 COG | OK |
| Ember yearly electricity | GLOBAL | Ember, `raw_new\ember` (stored as `.csv.gz`) | data to 2025 | OK (generation, capacity and demand present) |
| GEM Global Integrated Power Tracker | 5 countries | GEM, reused in place, path from `local_reuse.csv` (D-19) | 2026-08-09 | OK |

Acquisitions of Command 6b are listed with `url_requested`, `url_final`, `sha256`, `bytes`, `accessed_utc`
and `license` in `manifests/raw_new_manifest.csv` (23 files, 9.713 GB) in `GFB_DATA_ROOT`. Reused files
are listed with `sha256` in `manifests/local_reuse.csv` (1,403 files).

Command 11 (DL-09, `python -m gfb.acquisition.gsa`): Global Solar Atlas long-term daily GHI and PVOUT of the five country packages
(`raw_new/gsa_country/<ISO>/GHI.tif` and `PVOUT.tif`, 10 files, license CC BY 4.0, World Bank Group / Solargis), extracted by HTTP range
requests from the packages (0.9 to 1.4 GB each, never downloaded whole), listed in `manifests/raw_new_manifest.csv`.
