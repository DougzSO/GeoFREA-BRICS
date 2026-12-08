# D-71: harmonized 2023 comparison with Ember

Generator of `g23_harmonized_2023.csv` (long table), `g23_ratios_2023.csv` (20 ratios, P5/P50/P95) and `g23_harmonized_2023.json`, recovered from the temporary G23 builder
with the same logic; only the input and output paths became arguments.

```
python scripts/validation/g23_harmonized/g23_harmonized_2023.py --outputs <GFB_DATA_ROOT>/outputs --out <new directory>
```

Data: `ember_2023_brics5.csv` is an unchanged five-country, 2023 subset of the Ember Yearly Electricity Data, redistributed under CC BY 4.0 with attribution to Ember.
Origin, access date and SHA-256 of the full file are in `ember_2023_brics5.provenance.json`. The ratios are context, not deployability (L-63).
