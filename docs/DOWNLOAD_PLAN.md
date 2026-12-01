# Download plan (Command 6a)

Decision D-19 (local-first): no download without a search for a valid local copy on drive D: first.
This plan lists only **confirmed gaps**, with source, URL, estimated size, the decision or reviewer
comment that requires them, and an alternative without download when one exists. **Nothing in this
plan has been downloaded.** Command 6b runs only the items the author approves here.

What was actually transferred during Command 6a (no dataset bytes):

- HTTP `HEAD` requests (headers only) to read file sizes: GWA country rasters, WorldCover tiles,
  Copernicus DEM tiles, Ember files.
- Six web pages read as text: five Protected Planet country pages (about 350 KB in total) for the
  site counts, the Ember data page (about 96 KB) for the current links, and none else.

Local search: a name-only index of drive D: (48,677 files outside virtual environments and caches;
185 folders skipped), then header, count and hash checks of the candidates. Registry of the valid
copies, with `sha256`, integrity and coverage: `manifests/local_reuse.csv` in `GFB_DATA_ROOT`
(1,403 rows, 28.10 GB hashed, nothing copied).

## 1. Status of each layer of the original Command 6

| Layer | Status | Detail |
|---|---|---|
| Inventory of inputs already in `database\raw` (original item 1) | reuso local | registered with `sha256` in `local_reuse.csv` (borders, PVOUT, DEM and slope, WorldCover, WDPA, OSM grid, GRIP4 regions 2-6, HydroLAKES and HydroRIVERS) |
| WDPA BRA | reuso local | Jan-2026 copy; 87.0% of the Protected Planet total (Nov 2026); area within 1% of the Oct-2026 API extract. Optional refresh in section 3 (DL-07) |
| WDPA RUS | reuso local | 8,858 unique `SITE_ID` (polygons + points) against 8,856: complete |
| WDPA ZAF | reuso local | 1,731 against 1,769 (97.9%); version Mar-2026, plausible version drift |
| WDPA CHN | reuso local; **download dispensed** | 148 sites against 149 public. China restricts 2,981 sites that "cannot be viewed or downloaded"; nothing more can be obtained (limitation, section 5) |
| WDPA IND | **gap confirmed** | 90 sites against 193,846. Local alternative exists (section 2, L-IND); official download is DL-06 |
| GWA capacity factor BRA | reuso local | `GeoFREA_data\external\gwa_capacity_factor\BRA`, 3 classes, coverage 1.0000, `sha256` equal to its manifest |
| GWA capacity factor IND | reuso local, **north edge not obtainable** | coverage 0.9732 (registry value, exact pixel areas). The CDN file has the same size in bytes as the local one (221,465,925): it is the same product, so a re-download does not close the 2.7% (Ladakh side). See section 5 |
| GWA capacity factor CHN, RUS, ZAF | **download necessário** | DL-01; volume depends on the IEC class rule (section 4) |
| WorldCover RUS, west of 27E and negative longitudes | **download necessário** | DL-02: 11 tiles |
| WorldCover RUS, north of 78N | dispensado por D-20 | 53,241 km2 (0.3146% of Russia) masked |
| WorldCover, five tiny slivers | dispensado | N60E024, N57E024, N69E039, N75E120, N75W180: 13.5, 2.2, 0.16, 0.08 and 0.05 km2 (frontier artifacts) |
| Copernicus DEM above 79.5N | dispensado por D-20 | |
| Copernicus DEM, Chukotka east of 183.6E (new gap) | **download necessário** | DL-03; not in the original Command 6 |
| Copernicus DEM, India north of 34.5N (new gap) | **download necessário** | DL-04; not in the original Command 6 |
| Ember | **download necessário** | DL-05; no copy exists on D: |
| ONS observed generation, Brazil | reuso local | hourly capacity factor per plant group, 2021-01 to 2026-10-24, 59 parquet files with manifests |
| ANEEL generation | reuso local (not needed) | SIGA CSVs exist in other project folders; ONS covers C15 |
| GEM Global Integrated Power Tracker 2026-08-09 | reuso local | one canonical original registered; four identical copies exist; not copied (D-19). `load_gem` must resolve the path from the manifest (Command 6b code change) |
| Observed generation RUS, IND, CHN, ZAF | dispensado | no per-plant public source; the check uses Ember national generation and capacity (D-11) |
| GHI | dispensado | removed from the scope |

## 2. Local reuse decisions that need your confirmation

- **L-IND (WDPA India).** `GeoFREA_data\raw\wdpa\IND\IND_protected_areas_wdpa.geojson` (Oct 2026,
  Protected Planet API, 93.6 MB): 193,478 features, 99.8% of the 193,846 on the Protected Planet
  page. Caveats: fields are only `IUCN_CAT`, `wdpa_id`, `name`; geometry is simplified (median 5
  vertices); 30,387 of 193,457 polygons are invalid and need repair; the category is "Not Reported"
  for 193,384 of them and "Not Applicable" for 94, so under D-18 their score is whatever OQ-02
  assigns to "Not Reported". Its polygon area is 738,858 km2 with overlaps counted twice. The same
  kind of extract for Brazil agrees with the full-resolution raw copy within 1% in area (4.05 M
  against 4.01 M km2), which suggests the simplification bias is small for the area statistic.
  **Option 1 (reuse, 0 bytes)** or **option 2 (official download, DL-06)**.
- **Russian and other land-cover tiles are 100 m, not 10 m.** The tiles in `raw\land_cover` for
  Russia, China, India and South Africa have 3340 x 3340 pixels at 0.0008982 degrees (about 100
  m); only Brazil (and the GeoFREA_data copies) are native 10 m (0.0000833 degrees). The tiles of
  DL-02 are native 10 m and must be reduced to the same resolution in Command 7. This is a
  limitation to state (section 5), not a download.
- **BRA unreadable tiles.** Seven files named `S36W057` to `S36W075` in `raw\land_cover\Brazil`
  cannot be opened (six are empty files, one raises a read error). They lie west of 57W where there is no
  Brazilian land, so they are not a gap.

## 3. Items proposed for download (approval requested)

| ID | Layer | Source and URL pattern | Estimated size | Required by | Alternative without download |
|---|---|---|---|---|---|
| DL-01 | GWA capacity factor CHN, RUS, ZAF | `https://globalwindatlas.info/api/gis/country/{ISO}/capacity-factor_IEC{1,2,3}` (redirects to `gwa.cdn.nazkamapps.com/country_tifs_v4/{ISO}_capacity-factor_IEC{n}.tif`); CC BY 4.0 per the existing manifest | all 3 classes: CHN 1,905.0 MB, RUS 6,940.6 MB, ZAF 331.8 MB, total 9,177.5 MB. One class: IEC1 3,079.5 MB, IEC2 3,056.5 MB, IEC3 3,041.5 MB | D-07 (CF from rasters, replaces the national-mean scaling; R2.1 and R4.4 CF checks) | Compute CF from Weibull A and k plus a power curve: GeoFREA_data holds them for BRA, CHN, IND only; needs a power-curve decision (new OPEN) and differs from the GWA product |
| DL-02 | WorldCover 2020 v100, Russia, 11 tiles | `https://esa-worldcover.s3.eu-central-1.amazonaws.com/v100/2020/map/ESA_WorldCover_10m_2020_v100_{TILE}_Map.tif` | 321.5 MB: Chukotka (N63W171, N63W174, N63W177, N63W180, N66W171, N66W174, N66W177, N66W180, N69W180) 213.9 MB; Kaliningrad (N54E018, N54E021) 107.6 MB | D-09, D-08; Command 7 criterion of coverage at least 99.9% (without them Russia has 99.24% up to 78N) | none (no local copy of these tiles) |
| DL-03 | Copernicus DEM GLO-30, Chukotka | `https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_{TILE}_DEM/..._DEM.tif`, 24 tiles N64-N67, W170-W177 | 315.8 MB (60,465 km2, 0.357% of Russia up to 78N). Sliver tile N54_00_E019_00 (2 km2, 14.1 MB) not proposed | D-08 and Command 7 coverage; the local DEM stops at 183.6E | none |
| DL-04 | Copernicus DEM GLO-30, India north edge | same bucket, tiles N34_00_E073..E078, N35_00_E077..E078, N06_00_E093 | 321.0 MB (15,110 km2, 0.48% of India) | Command 7 coverage | accept NaN and report the area as for D-20 (decision needed, see section 5) |
| DL-05 | Ember electricity data | `https://files.ember-energy.org/public-downloads/generation/outputs/release_generation_yearly_global.csv` (1.96 MB) and `..._lower.csv` (0.61 MB); CC-BY-4.0 | 2.6 MB; the demand and capacity tables are in the yearly full release, whose old URL now returns a 320-byte stub, so 6b must resolve the current link | D-11 (sanity tests, R2.1 and R2.2) | none |
| DL-06 | WDPA India, official extract | Protected Planet country download (form or API token; token read from the environment variable `PROTECTED_PLANET_API_KEY`, or from `.env` when it is not set, header `Authorization: Bearer`) | not measurable before the request. Order of magnitude 0.2 to 1 GB (assumption: 193 k sites, mostly small) | D-04 | **option 1 of L-IND (reuse the API extract)** |
| DL-07 | WDPA Brazil refresh (optional) | same | about 0.06 GB (the Jan-2026 zip is 54.8 MB) | D-04 | reuse the Jan-2026 copy (area within 1% of the Oct-2026 API extract) |
| DL-08 | GWA wind speed 100 m, ZAF (only for class rule A) | `.../country_tifs_v4/ZAF_wind-speed_100m.tif` | 104.7 MB | D-07, rule A only | none |

## 4. IEC class rule of the GWA capacity factor (OPEN in D-07): options and volumes

Not decided. The three GWA layers are capacity factors for three generic turbine classes; the
classes follow the IEC 61400-1 wind classes. The GWA documentation of the exact turbine
assumptions must be confirmed before choosing. [ABNT pending]

| Option | Rule | Download beyond what is local | Local inputs already available |
|---|---|---|---|
| A | class chosen per pixel by the local mean wind speed at 100 m (IEC 61400-1 reference mean speeds) | 9,177.5 MB (all classes, CHN + RUS + ZAF) + 104.7 MB (ZAF wind speed) = 9,282 MB | wind speed 100 m for RUS (`raw`), BRA, CHN, IND (`GeoFREA_data`); BRA and IND capacity factors |
| B | one class for every country (for example IEC2) | 3,056.5 MB (IEC2) or 3,079.5 MB (IEC1) or 3,041.5 MB (IEC3) | BRA and IND capacity factors |
| C | per-pixel maximum over the three classes (best-fitting turbine) | 9,177.5 MB | BRA and IND capacity factors |

## 5. Gaps that no download closes (need a decision, not a transfer)

- **India, north edge (about 2.7% of the area).** GWA's country file ends at 33.28N, DEM at 34.52N
  (DL-04 closes the DEM part). The wind gap remains: either mask the area and report it (as D-20
  does for Russia), or use another wind dataset. A decision is required; D-20 covers Russia only.
- **China WDPA.** Only 149 public sites exist (105 polygons); 2,981 restricted sites are in the
  coverage statistics but not in any download. Entry for `docs/LIMITATIONS.md` (Command 6b or later).
- **Land-cover resolution** differs by country (10 m Brazil, 100 m the others): entry for
  `docs/LIMITATIONS.md`, and Command 7 must aggregate class fractions to 0.01 degrees the same way
  for every country.

## 6. Totals if everything proposed is approved

| Scenario | Items | Size |
|---|---|---|
| Minimum with rule B (IEC2) | DL-01 (IEC2), DL-02, DL-03, DL-04, DL-05 | about 4.0 GB |
| With rule C | DL-01 (3 classes), DL-02, DL-03, DL-04, DL-05 | about 10.1 GB |
| With rule A | as rule C plus DL-08 | about 10.2 GB |
| Add DL-06 (India official extract) | | plus 0.2 to 1 GB (assumption) |

## 7. What you need to decide

1. Approve or strike each of DL-01 to DL-08 (the IEC rule decides the volume of DL-01).
2. India WDPA: reuse the API extract (L-IND option 1) or download (DL-06).
3. India north edge: mask and report, or find another wind source.
4. Whether DL-07 (Brazil refresh) is worth 0.06 GB.

## 8. Execution record (Command 6b, 2026-11-23)

Approved by the author: DL-01 (three classes, CHN, RUS, ZAF), DL-02 only N54E018 and N54E021,
DL-04, DL-05, DL-08. Struck: DL-02 Chukotka, DL-03, DL-06, DL-07. The IEC rule is D-21 (class by local
mean wind speed). India WDPA follows D-22 (API extract, no download), India north-edge wind and eastern
Chukotka follow the D-20 extension (masked, area reported in Command 7).

| Item | Result |
|---|---|
| DL-01 | 9 files, 9,177.5 MB, all open (EPSG:4326, float32); RUS raster spans -180 to 180 and needs the 0-360 wrap of D-08 in Command 7 |
| DL-02 | 2 tiles, 107.6 MB, native 10 m |
| DL-04 | 9 tiles, 321.0 MB |
| DL-05 | 2 files, 2.6 MB. The old `yearly_full_release_long_format.csv` is a 320-byte stub pointing to `release_generation_yearly_global.csv`, which holds generation, capacity (GW) and demand. The server stores it gzip-compressed and HEAD reports the stored size, so it is kept as `.csv.gz` |
| DL-08 | 1 file, 104.7 MB |

Total 23 files, 9.713 GB, 0 size mismatches against HEAD. Free space on D: was 979.9 GB before the run
(required minimum 19.4 GB). Manifest: `manifests/raw_new_manifest.csv`. Nothing outside the approved list
was requested.


## 9. ONS 2023 plant generation: parquet to CSV (D-62, added 2026-12-01)

The twelve monthly parquet files (manifest `manifests/ons_geracao_usina_2023_manifest.csv`) are converted to
one CSV per month. The project environment has no parquet reader, so the converter runs in a separate
environment with `pyarrow` (version used: 24.0.0, Python 3.11.9); the project dependencies are unchanged. The
settings are the entry `ons_generation` of `config/acquisition.yaml`.

```
python -m gfb.acquisition.ons_csv spec --out SPEC.json
<converter python> tools/ons_parquet_to_csv.py --spec SPEC.json --data-root DATA_ROOT --out-dir NEW_DIR
python -m gfb.acquisition.ons_csv verify --out-dir NEW_DIR
```

- Before any parquet is read: free memory and the bytes and sha256 of the twelve files against their manifest.
- CSV: UTF-8, comma, LF, ISO 8601 time without zone; texts copied as they are (`val_geracao` is published as
  text); null and empty text are both written empty and a column holding both is an error.
- Errors: schema other than the declared one, a value that is not a number, an instant outside the month of the
  file, a row count other than the file metadata, an existing output folder.
- Each CSV is read again and compared (rows, digest of all fields, exact sum, minimum and maximum of the value,
  time range, distinct plants). `ons_csv_manifest.csv`, written last, holds relative paths, the sha256 of each
  source and output, types, null and empty counts, versions, license and "converted by this study".

Execution of 2026-12-01: 12 files, 5,748,504 rows, 16,992 empty values of `val_geracao`, no null; 248 s; peak
working set 227 MiB; `verify` and a separate column-by-column comparison with the parquet files (by `pyarrow`)
found no difference. Run folder `G15_N3_20261201_154024`, outside the repository. The CSV files were copied on
2026-12-01 to `interim/ons_geracao_usina_2023_csv/` under the data root, with equal sha256, and passed `verify` there.
