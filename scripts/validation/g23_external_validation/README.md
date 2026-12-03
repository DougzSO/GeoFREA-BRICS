# G23 external-source validation tool

Compares external statistics for 2023 with the Ember baseline of the G23 harmonized table, using the
descriptive bands of [D-72](../../../docs/METHODOLOGY.md). Standard library only, offline and
deterministic. It never modifies an input and refuses to write into a non-empty output directory unless
`--allow-overwrite` is given (owner authorization required). Outputs carry file names and SHA-256, never
absolute paths.

Out of scope on purpose: downloading or scraping. Acquisition scripts stay outside the repository; raw
files, PDFs, acquisition manifests and results are never committed.

## Run

```
python scripts/validation/g23_external_validation/g23_external_validation.py ^
  --ember-baseline <ember.csv|.gz> --irenastat <json-stat2> --irenastat-source-id <manifest id> ^
  --observations <observations.csv> --sources-manifest <manifest.csv> ^
  [--ember-new <newer ember.csv>] --out-dir <new empty dir>
```

## Convention (D-72)

`delta_pct = 100 * (external_value - ember_value) / ember_value`, signed, with its magnitude.
`VERY_CLOSE` <= 2%, `SMALL_DIFFERENCE` > 2% and <= 5%, `MATERIAL_DIFFERENCE` > 5% (limits inclusive).
`NOT_COMPARABLE` (definition, coverage or basis incompatible; the reason is mandatory) and `NOT_AVAILABLE`
(no external value, or an Ember denominator that is missing or zero). The bands are a presentation
convention of G23, not a validation threshold, and never change model results. A band is not a claim of
independent validation: every row carries a dependency label (`SAME_SOURCE`, `PARTIAL_SHARED_UPSTREAM`,
`UNKNOWN`).

## Observations CSV

Columns: `source_id, institution, country, technology (solar|wind|total), metric (capacity|generation|demand|net_imports),
value (blank = absent), unit (GW for capacity, TWh/yr otherwise), source_reference (locator), comparable (true|false),
not_comparable_reason, dependency, definition_check, explanation`. Values are transcribed from the source with the
locator in `source_reference`; they are converted to GW and TWh/yr before entry.

## Outputs

`g23_external_comparison_2023.csv/.json`, `g23_external_sources_2023.csv`, optional `ember_version_check_2023.csv`,
`manifest_sha256.txt`. Tests: `tests/test_g23_external_validation.py`.
