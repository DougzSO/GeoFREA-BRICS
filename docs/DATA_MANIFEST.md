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
