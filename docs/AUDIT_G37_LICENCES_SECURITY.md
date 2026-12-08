# G37 audit: licences, security and provenance (2026-12-08)

Audit of the repository at `7790f4f`. It is a project record, not a legal opinion. Nothing was published,
no PNG, code, configuration or data file was changed, and no rights holder was contacted.

**Result:** the technical audit is done and the credit texts are prepared. The **external publication gate
stays open** (section 7): the terms for the map images are not settled. No tag, release or deposit was made.

## 1. Cartographic products (mandatory gate)

### 1.1 Inventory

36 PNG files in [figures/manuscript/](figures/manuscript/); 36 of 36 SHA-256 equal to `SHA256SUMS.csv`.
None draws a source credit (thumbnails inspected; no credit string in the figure code; PNG metadata holds only
the Matplotlib version). The credit is in [ATTRIBUTION.md](figures/manuscript/ATTRIBUTION.md).

| Files | N | GADM 4.1 geometry | WDPA release 2026-12 | Other third-party content shown |
|---|---|---|---|---|
| `fig1_framework` | 1 | No | No | None (own diagram) |
| `fig2_available_ptop25_<ISO>` | 5 | Yes (levels 0 and 1) | Yes: available area after exclusions | Layers behind availability and suitability (section 4) |
| `fig3_potential_abatement[_<ISO>]` | 6 | No | Through the analysis | Resource, fleet and emission inputs |
| `fig4_lcoe[_<ISO>]` | 6 | Yes | Yes: available area | Resource and infrastructure layers |
| `fig5_thermal_carbon_price[_<ISO>]` | 6 | Yes | Through the analysis (price of nearby available cells) | GEM unit locations |
| `fig7_mix_and_lcoe_by_anchor[_<ISO>]` | 6 | No | Through the analysis | Investment anchors |
| `fig8_d55_spatial_allocation[_<ISO>]` | 6 | Yes | Yes: allocated sites lie in available cells | GEM unit locations |

Maps: 23 (`fig2`, `fig4`, `fig5`, `fig8`). Charts and diagram: 13.

GADM version 4.1; the month of the original download is not recorded (the project holds only local file times).
WDPA release December 2026, acquired in December 2026. The China datasets of
`config/china_pa.yaml` serve a sensitivity run and are not drawn in these figures.

### 1.2 Terms read on 2026-12-08

**GADM** (<https://gadm.org/license.html>): "freely available for academic use and other non-commercial use.
Redistribution or commercial use is not allowed without prior permission." Maps for academic research articles
are allowed, Elsevier named among the publishers, and the articles may be under CC-BY. The page does not
mention public code repositories or data archives and gives no credit wording. Only country exception:
Austria (not used).

**WDPA** (<https://www.protectedplanet.net/en/legal>):

- No commercial use of the materials or of derived works without written permission. "Commercial Use" includes
  any use "by, on behalf of, or to inform or assist the activities of" a for-profit entity.
- No redistribution of the data; no sub-licensing, "including within Derivative Works", without permission.
- Publication, including on-line, is allowed if the data are not downloadable, the attribution is clearly
  visible, the month and year of release are shown and on-line material links to Protected Planet.
- A required citation, "in any publication or analysis involving the Protected Planet Materials in any
  derived form".
- UNEP-WCMC review before publication is strongly recommended; two free copies of published materials are
  required.
- Superseded releases should not be used "unless required to do so for specific analyses".
- No country exception is stated. A general disclaimer on boundaries and legal status applies to their maps.

### 1.3 Classification

| Class | Figures | Conditions |
|---|---|---|
| Publishable | `fig1` | None found. |
| Publishable with attribution | `fig3`, `fig7` (12) | WDPA citation in the publication; credits of the input data. |
| Conditional | `fig2`, `fig4`, `fig5`, `fig8` (23) | Academic article: GADM and WDPA credit in the caption, release month and year, link; `fig5` and `fig8` also credit GEM; `fig2` and `fig4` also credit the layers of section 4. The three points below are open (OQ-55). |
| Not released until regularized | none | |

Open points ([OPEN_QUESTIONS.md](OPEN_QUESTIONS.md), OQ-55):

1. **Open access under CC-BY:** allowed by GADM; the WDPA ban on sub-licensing inside derived works would need
   permission for the 23 maps and possibly for the other WDPA-derived figures.
2. **Commercial publisher:** the WDPA definition of commercial use can be read to cover a for-profit journal.
   UNEP-WCMC reserves the right to decide.
3. **Public repository and archive:** the maps are already in the public repository. A GitHub release archived
   by Zenodo would copy them under a deposit labelled MIT. GADM does not address this; WDPA allows on-line
   publication with visible attribution. The MIT licence does not cover the figures.

D-82 stands as the author's clearance of the academic, non-commercial use of the maps; it claims no
authorization of GADM or UNEP-WCMC and this audit does not add one. Not assessed: journal policy on territorial
boundaries and national mapping rules (China, India).

### 1.4 Spatial files in the repository

No shapefile, GeoPackage, GeoJSON, raster, array, archive or office file is tracked or was ever committed.
No WDPA site table is tracked (`OPEN_QUESTIONS.md` quotes single site identifiers and areas as diagnostics).

## 2. Security (P4-22)

| Check | Result |
|---|---|
| Pattern scan of every blob, commit and tag object reachable from all refs at `7790f4f` (128 commits, 975 objects) | No private key, provider token, credential URL, token query parameter, netrc or CDS key, bearer token or local drive path. |
| Generic "secret = value" hits | 16, all an environment variable **name** (`token_env`) or a synthetic test token. |
| E-mail addresses | Commit metadata (the author's), `example.org` in tests, one UNEP-WCMC contact in the history of the docs. |
| GitHub secret scanning (repository is public) | Enabled, with push protection; 0 alerts. |
| `.env` | Ignored and never committed. Its content was not read, so its values were not searched for in the history. |
| `pip-audit` of `requirements-win-py311.lock` (47 packages) | No known vulnerability. |
| Dependency licences | MIT, BSD, Apache, PSF and similar; `certifi` and `tqdm` carry MPL-2.0 (file-level, not vendored). No conflict with MIT found. |
| Bandit 1.9.4 on `src/` and `scripts/` | 23 findings: 4 medium, 19 low (below). |
| Refs | `main` equal to `origin/main`; no other branch, tag or stash. |

The scan is a project script with fixed patterns, not a dedicated scanner (none is installed); it does not
detect secrets of unknown form.

Bandit, read at the flagged lines: B608 (3, `acquisition/lowmem.py`) builds SQLite table names from an internal
`api`/`zip` label, values are bound; B610 (1, same file) is a method named `extra`, not Django; B105
(`economics/competitiveness.py`) is the constant `"PASS"`; B404/B603/B607 call `git` with fixed arguments
(`sensitivity/sobol.py`, already accepted in P3-18, `doc_sync.py`, `build_c16_freeze.py`); B101 (6, G23
validation script) uses `assert` as a check, lost under `python -O`; B110 (`doc_sync.py`). No change was made.

## 3. Provenance of `raw_new` (item 07)

105 files (12.07 GB), all hashed:

| Records | Files |
|---|---|
| `raw_new_manifest.csv`, `china_pa_manifest.csv`, `ons_geracao_usina_2023_manifest.csv`, with URL, access time, licence and equal size and hash | 65 |
| `g23_validation_manifest.csv` (paths relative to its own folder), hash found | 11 |
| WDPA records of the 2026-11 and 2026-12 rounds, hash found | 28 |
| No record | 1: `wdpa_zips_copia_2026-12-01.csv`, a copy log, not a source |

No hash mismatch. Open: the `license` field of the WDPA December manifests still reads
`[pending, owner to confirm]`; the manifests were not edited. Reused files listed in `local_reuse.csv` are
outside this item; many of its licence entries still say "to confirm".

## 4. Source licences and data DOI plan (P4-21)

"Read" means the licence page was read on 2026-12-08; "recorded" means only the project manifest supports it.

| Source | Terms | Basis |
|---|---|---|
| GADM 4.1 | Academic and non-commercial; no redistribution | Read |
| WDPA 2026-12 | Non-commercial; no redistribution or sub-licensing | Read |
| OpenStreetMap grid extract (2026-03/04) | ODbL: credit; share-alike for derived databases | Read |
| ESA WorldCover 2020 v100 | CC BY 4.0, with a map attribution text | Read |
| GRIP4 roads | CC0 | Read |
| HydroLAKES v10 | CC BY 4.0 | Read |
| HydroRIVERS v10 | HydroSHEDS licence agreement (redistribution conditions) | Page read, agreement not |
| ONS open data | Free reuse and redistribution | Read |
| GEM Integrated Power Tracker (file of 2026-08-09) | CC BY 4.0 | Recorded; GEM publishes a CC BY 4.0 page, not matched to this file |
| Global Wind Atlas 3, Global Solar Atlas 2.0, Ember, World Bank, China protected-area datasets | CC BY 4.0 | Recorded |
| Copernicus DEM GLO-30 (and slope) | Copernicus DEM licence | Recorded; text not read |
| Anchor, statistics and literature documents | Per document | Recorded; not to be redistributed |

Proposal for a separate data deposit (author decides, G38):

- **Include:** national and technology-level result tables and figure data, manifests (URL, hash, licence),
  parameter files, with the attributions above. The WDPA citation is required.
- **Exclude:** all raw third-party files; every WDPA-derived raster or site table (D-66 (e)); GADM geometry and
  country masks; documents and literature.
- **Exclude until checked:** pixel-level rasters (they combine GADM, WDPA, OSM, DEM and HydroRIVERS
  conditions); unit-level tables from GEM (confirm its terms); distance-to-grid layers (ODbL share-alike).
- **Licence of the deposit:** CC BY 4.0 is plausible for the aggregate tables only after OQ-55; do not label
  it MIT.

## 5. GeoWorld DOI (OQ-07b)

The two numbers are two versions of one earlier software record, **GeoWorld**, not DOIs of GeoFREA-BRICS
(Zenodo API, 2026-12-08):

| DOI | Version | Published |
|---|---|---|
| `10.5281/zenodo.20184266` | tag `GeoWorld` (described as v1.0.0) | 2026-05-14 |
| `10.5281/zenodo.20344634` | v1.1.0 (adds `main.py`) | 2026-05-22 |

Common concept DOI: `10.5281/zenodo.20184265`.

Provenance of GeoFREA-BRICS: its code was ported from the GeoWorld repository at commit `fc7b43d`
(2026-08-19, D-03, [PORT_MAP.md](PORT_MAP.md)). That commit is 59 commits after tag `v1.1.0` and 68 after tag
`GeoWorld`, and no Zenodo version contains it. Neither DOI therefore identifies the code that was used, and no
result of GeoFREA-BRICS comes from an archived GeoWorld release. The inconsistency came from the first
submission, which cited the `v1.1.0` DOI in the text and the first-version DOI in the data availability
statement. GeoFREA-BRICS has no DOI, and its metadata cite no GeoWorld DOI.

For the article: cite the GeoFREA-BRICS deposit for code and results. If the earlier framework is mentioned,
`10.5281/zenodo.20344634` (`v1.1.0`) is the latest archived ancestor of the ported commit; it is not the version
used. This choice stays with the author.

## 6. Not done

No dedicated secret scanner; no licence text for the sources marked "recorded"; no legal review; no check of
the final manuscript captions (the manuscript is outside the repository).

## 7. External publication gate

Author decision of 2026-12-08: the credits go in the figure captions
([ATTRIBUTION.md](figures/manuscript/ATTRIBUTION.md)); the PNG files are not changed.

Standing conditions for any publication of a figure or result derived from the WDPA:

- visible attribution with the release (December 2026) and a link to Protected Planet;
- no redistribution of WDPA data, vector or raster, including derived rasters (D-66 (e)), in the repository or
  in a deposit;
- copies of published material to UNEP-WCMC, as its terms require.

Not settled (OQ-55): a written answer of UNEP-WCMC on (1) whether publication in *Renewable Energy* is
commercial use, (2) the static map images in the article, (3) the maps in the public repository and in a Zenodo
deposit, (4) the attribution and delivery obligations. An enquiry was drafted and **not sent**; it is kept
outside the repository.

Inventory for the deposit decision (outside the repository, `wdpa_derived_inventory.csv`):

| Class | Public repository | Freeze `C16_v2_20261208` | Proposed handling |
|---|---|---|---|
| WDPA source data | 0 | 0 | Exclude |
| Spatial derivatives (rasters, arrays) | 0 | 0 (232 files in the data root of the repeat) | Exclude |
| Map images (PNG, PDF) | 23 | 46 | Author decision (OQ-55) |
| Charts from the analysis | 12 | 24 | With the WDPA citation |
| WDPA records or quality-control files | 0 | 1 | Review before including |
| Numeric result files | 1 | 168 | With the citation; review unit- or point-level files |

The classification is by path and pipeline lineage, not by reading each file.

Still for the author: OQ-55 (send the enquiry; keep or exclude the maps from the archive), the citation of the
earlier framework (section 5) and the content of the data deposit (section 4).

Evidence (outside the repository): audit folder `GFB_G37_20261208` (licence pages with SHA-256, secret scan,
`pip-audit`, Bandit, dependency licences, `raw_new` provenance table, WDPA inventory and enquiry draft).
