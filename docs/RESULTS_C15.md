# Command 15: external validation, closed as limited validation (G26)

Status: **CLOSED WITH SCOPE LIMITATION.** C15 is limited validation, not full independent national validation
(owner disposition of 2026-12-05, OQ-08). There is no binary pass/fail: the Command 15 thresholds are withdrawn
(D-76). The evidence labels below describe the evidence, not whether the model passed.

This file is written by hand (no generator exists). Sources: D-62, D-71, D-72, D-76, D-77, L-63 to L-65,
`C15_VALIDATION_PROTOCOL.md`, and the G25 run recorded below.

## Classification of the tests (D-76)

| Test | Scope | Label | State |
|---|---|---|---|
| V1 | BRA, ANEEL SIGA | `CONTEXT-ONLY` | Not run as validation: SIGA is a current snapshot (2026-11-26) and does not establish the 2023 fleet. |
| V2 | BRA, ONS 2023 plant generation | `VALIDATION-LIMITED`, `PARTIAL_OVERLAP` | Run in G25 (D-77); results below. |
| V3 | Investment cost | not run | No source with a compatible cost boundary was identified (unavailability recorded). |
| V4 | Capacity and demand, five countries | `CONTEXT-ONLY` | Reuses the G23 comparison (D-71, D-72); not repeated. |

The other countries enter only as context.

## V2, Brazil: ONS 2023 capacity factor against the modelled pixel capacity factor

Evidence: `outputs/validation/C15/V2/BRA/run_20261206_225447/` in the G32 data root (`v2_metrics.json` with input
SHA-256, `matching_and_plant_table.csv` with every ONS plant and its exclusion reason). Mechanism:
`scripts/validation/c15_v2_bra/c15_v2_bra.py`, `config/c15_v2_bra.yaml`, `tests/test_c15_v2_bra.py`.

Bias is model minus observed capacity factor. No parameter was adjusted to this result.

| | Onshore wind | Solar PV |
|---|---|---|
| ONS plants with an individual CEG (whole year) | 20 | 10 |
| In the comparison (8,760 h, entry up to 2023-01-01) | 12 (734 MW; 3.0% of the SIGA operating fleet) | 2 (36 MW; 0.5%) |
| Observed CF, mean / median | 0.271 / 0.269 | 0.135 / 0.135 |
| Modelled CF, mean / median | 0.438 / 0.446 | 0.200 / 0.200 |
| Bias: mean, median, MW-weighted | +0.166, +0.183, +0.175 | +0.065, +0.065, -0.031 |
| Mean bias, P5-P95 (plant bootstrap) | 0.130 to 0.201 | NA (n < 5) |
| MAE, RMSE | 0.166, 0.182 | 0.108, 0.126 |
| Spearman | 0.22 | NA (n < 3) |
| Model above observed | 12 of 12 | 1 of 2 |

Exclusions: wind, 8 plants entered operation on or after 2023-01-02 (partial year; D-77); solar, 6 plants with incomplete ONS
hours and 2 with a late entry date. All 30 individually coded ONS keys matched uniquely to SIGA.

How to read it:

- Coverage is the dominant limit. Most wind and solar generation in the ONS file is reported as sets of plants,
  small plants and MMGD with no CEG (about 93.7 TWh wind and 42.9 TWh solar over the year); these records are
  only counted and cannot be matched to a plant.
- The boundary is not equivalent (protocol gate G2): ONS is net generation of one weather year, with curtailment
  and losses; the model is a long-term gross resource factor (DC basis for solar). A positive bias is expected
  from the boundary alone. The size of that effect was not estimated and is not claimed.
- Capacity and coordinates come from a 2026 snapshot, not from the 2023 fleet.
- The same ONS file feeds the D-62 treatment of thermal units (`PARTIAL_OVERLAP`); the wind and solar model layers
  do not use ONS.
- One solar plant (CE, 2.0 MW) has an observed CF of 0.036; reported, not explained.

## Crosswalk and supplementary national evidence

- ONS-SIGA crosswalk (G24 diagnostic): 0 of 349 literal CEG matches; 317 of 349 under a restricted suffix
  normalization. The 317 are diagnostic candidates, not verified plant matches (`DATA_MANIFEST.md`).
- Harmonized 2023 comparison (G23, D-71, D-72): 64 cells, of which 26 VERY_CLOSE, 3 SMALL_DIFFERENCE,
  8 MATERIAL_DIFFERENCE, 9 NOT_COMPARABLE and 18 NOT_AVAILABLE. Coverage is unequal: Brazil is best covered and is
  the only country with externally corroborated demand; South Africa rests on IRENASTAT only. IRENASTAT capacity
  and Ember capacity are the same source, and national sources share upstream data, so agreement is not
  independent validation (L-63, L-64).
- Parameter register: 78 rows, four still `AUTHOR_ASSUMPTION`; they remain explicit limitations.

## Disposition

C15 closes as a **formal limitation with one limited plant-level comparison** (V2, Brazil). It supports context
and sanity checks only. It does not validate the technical potential, the national fleets, the demand, or any
country other than Brazil, and Brazil itself is covered by 14 plants.

## Claims to soften or remove

Use this list when the author integrates text into the manuscript and the response (outside the queue).

| Do not write | Write instead | Source |
|---|---|---|
| The model is validated / externally validated. | The model is compared with limited external evidence; C15 is limited validation. | OQ-08, D-76 |
| The five countries are fully validated. | Evidence is uneven; coverage differs by country. | L-64 |
| The model reproduces the Brazilian capacity factors. | For 12 wind plants the modelled factor was above the observed one in all cases (mean +0.166, P5-P95 0.13 to 0.20); the boundaries differ. | L-65, D-77 |
| Solar is validated for Brazil. | Solar rests on 2 plants (36 MW) with no interval; indicative only. | L-65 |
| ONS-SIGA plants were matched (317 of 349, or 91%). | 0 of 349 literal matches; 317 suffix-normalized candidates are diagnostic only. | D-76, OQ-08 |
| Plant-level or full national validation was completed. | One plant-level descriptive comparison covering 3.0% of wind and 0.5% of solar capacity. | L-65 |
| Demand or South Africa is externally validated. | Demand is corroborated only for Brazil; South Africa has IRENASTAT only. | L-64 |
| The solar potential/capacity ratio is a reliable check. | Indicative only; the DC/AC basis is not uniform; the DC/AC warning travels with it. | L-63 |
| The model passed (or failed) the C15 thresholds. | The thresholds were withdrawn; there is no pass/fail. | D-76 |
| Independent of ONS. | Partial overlap: ONS also feeds D-62 for thermal units. | D-77 |
| The bias is a model error. | The bias mixes the boundary difference (net against gross, one year against long term) and model error; the split is not estimated. | D-77 |
| The ZAF wind result at capture 0.70 passed D-49. | Reported as observed: 2.73% against the unchanged 2% tolerance, accepted by the author (D-69); not a PASS. | D-69 |
