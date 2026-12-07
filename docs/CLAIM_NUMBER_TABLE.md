# Claim and number table (draft, G31)

Status: **DRAFT, not frozen.** The frozen version is a C16/G33 deliverable (master plan, freeze item 9). This draft maps each
family of reportable values to its source file, producer and the limitation that governs how the claim is worded. It carries no
numeric value: the values live in `outputs/manuscript_numbers.json` (D-14) and are quoted from there, never typed by hand.

Basis (read-only, G31, 2026-12-06): `data_g32/outputs/manuscript_numbers.json`, generated 2026-12-03T15:34:06Z, 11,476 numbers,
SHA-256 prefix `1b5ca2f6b257f695`. Every entry has `value`, `unit`, `source` and `command`. The generator is
`src/gfb/potential/numbers.py` (`python -m gfb.potential.numbers --c14-dir <run directory>`). `source` is a path relative to the
data root plus a key. Paths below are relative to the data root of the G32 run.

| Family (command) | Key pattern (example) | Source file | Entries | Wording limit |
|---|---|---|---|---|
| Country area, usable area (C8) | `<ISO>.<tech>.country_area_km2` | `outputs/qc/criteria_<ISO>.json` | 30 | L-05 (land-cover resolution), L-09 (no-data areas), L-11 and L-16 (factors combined as independent) |
| Area removed by the minimum CF (C8, D-41) | `<ISO>.<tech>.available_area_removed_by_min_cf_km2` | `outputs/qc/criteria_<ISO>.json` | 20 | L-20 (threshold mixes sources) |
| Priority-zone and weight uncertainty (C10) | `<ISO>.<tech>.weights.realizations` | `outputs/qc/uncertainty_<ISO>.json` | 200 | L-19 (wind grid weight, n = 2), L-61 (weight percentiles) |
| Technical potential, GW, TWh/yr, km2 (C11) | `<ISO>.<tech>.potential_gw.main.p05` | `outputs/qc/potential_<ISO>.json` | 280 | L-17 and L-18 (usable fractions), L-21 (100 m hub height), L-22 (triangular draws) |
| Minimum-CF scenarios and GEM check (C11, D-41) | `<ISO>.<tech>.min_cf.low.theta`, `<ISO>.<tech>.gem_operating_capacity_mw` | `outputs/qc/potential_<ISO>.json`, `outputs/qc/gem_threshold.json` | 250 | L-20; the GEM diagnostic is a diagnostic, not a validation |
| GHI to PVOUT conversion (C11, OQ-26) | `solar_pv.ryberg_ghi_min_kwh_m2_day` | `outputs/qc/ghi_conversion.json` | 3 | L-20 |
| LCOE (C12) | `<ISO>.<tech>.lcoe.central_median_usd_mwh` | `outputs/qc/lcoe_<ISO>.json` | 242 | L-23 to L-26 (WACC basis, regional CAPEX proxies, value adjustment, connection cost) |
| Competitiveness against new fossil and the existing fleet (C13) | `<ISO>.<tech>.competitive_a.technical_capacity_gw.p05` | `outputs/qc/competitiveness_<ISO>.json` | 1,412 | L-27 and L-28 (benchmarks, fuel prices), L-29 and L-30 (upper bound, bins), L-43 (carbon cost) |
| Going-forward cost, carbon price, replacement (C13b) | `<ISO>.<tech>.retirement.gfc_median_usd_mwh.p50` | `outputs/qc/retirement_<ISO>.json` | 4,726 | L-31 to L-35, L-37, L-66 (AUTHOR_ASSUMPTION parameters); the D-56 errata on the fleet capacity factor |
| Investment scenarios, 0 to 2% of GDP (C13c) | `<ISO>.investment.grid_0.25pct_gdp.gw_solar_pv.p05` | `outputs/qc/investment_<ISO>.json` | 1,061 | L-36 and L-38 (bound only, constant budget), OQ-35 to OQ-40 (anchors); the reference budget is 1% of GDP |
| Sobol indices, variance shares (C14) | `<ISO>.<tech>.lcoe_variance_share.econ` | `outputs/qc/sobol_<ISO>.json` (see below), `outputs/qc/sobol_independence.json` | 3,252 | L-62: shares of the variance of the output, never percentages of cost; D-69 (ZAF wind at capture 0.70) |

Entries per country are the same shape for BRA, CHN, IND, RUS and ZAF; the counts above are the totals over the five countries.
The total is 11,476.

## Known gaps in the lineage (documentation only, nothing changed)

1. **Sobol source path.** The 3,250 per-country entries (5 x 650) of `sobol_<ISO>.json` (3,252 Sobol entries in the file with the two of `sobol_independence.json`; 3,190 in the pre-G32 file, BRA 588) name a path that does not exist under the G32 data root: the
   run records are in the protected C14 run directory: run `G32S4_FIVE_20261203`, at
   `outputs/qc/c14_runs/G32S4_FIVE_20261203/sobol_<ISO>.json` under the G32 data root (METHODOLOGY, G31 note 11, provenance
   paragraph). The entries are not rewritten; at the freeze, cite the run identifier next to these sources.
2. **C15 is outside this file.** The C15 V2 comparison for Brazil (limited validation, D-77, L-65) is reported in
   `docs/RESULTS_C15.md`, generated from its own script; no number of it is in `manuscript_numbers.json`. Claims to soften are
   listed there.
3. **Reference outputs.** The G32 run `G32S4_FIVE_20261203` is the main reference of the manuscript results; the earlier official
   run `C14_FIXED_20261126_A` is the historical reference (D-79, owner decision of 2026-12-07, with the recorded differences).
4. **No producer script per row.** The producer column of the frozen table (script and commit per value) is a C16 item; here the
   producer is the command that wrote the source file, as recorded in the `command` field.
