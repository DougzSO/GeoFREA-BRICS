# Command 13: competitiveness and thermal screening

Joint uncertainty (D-49): the draws of Command 11, Command 12 and of the benchmarks, paired by index (20,000 draws for level (a); the first 100 for level (b)). Capture rates 1.00, 0.85, 0.70 (D-45). Benchmarks of `config/economics.yaml` (D-47). Level (a) is **not restrictive** (D-48); level (b), against the existing fleet, is the restrictive level and the headline. All values are P5 / P50 / P95.

## Level (a): renewable capacity and energy competitive with new-build fossil

LCOE / capture rate at or below the LCOE of the cheapest new-build fossil technology of the country (coal or gas, central range of `docs/ECONOMIC_SOURCES.md`).

| Country | Tech | Technical capacity GW | Capacity GW at 1.00 | Capacity GW at 0.85 | Capacity GW at 0.70 | Share of the technical capacity at 0.85 (%) | Energy TWh/yr at 0.85 | Unsupported area share (mean) |
|---|---|---|---|---|---|---|---|---|
| BRA | solar_pv | 7,672 / 12,516 / 18,364 | 6,031 / 12,029 / 18,003 | 83 / 11,048 / 17,463 | 0 / 7,717 / 16,056 | 1 / 98 / 100 | 148 / 17,854 / 28,130 | 0.00% |
| BRA | wind_onshore | 742 / 1,345 / 2,684 | 635 / 1,218 / 2,304 | 404 / 1,045 / 1,999 | 110 / 706 / 1,558 | 28 / 92 / 100 | 1,443 / 3,294 / 5,684 | 0.00% |
| RUS | solar_pv | 6,159 / 10,437 / 15,576 | 0 / 49 / 8,529 | 0 / 0 / 3,441 | 0 / 0 / 546 | 0 / 0 / 34 | 0 / 0 / 4,837 | 0.00% |
| RUS | wind_onshore | 7,272 / 11,415 / 16,320 | 5,561 / 9,904 / 14,673 | 3,142 / 8,441 / 13,454 | 53 / 5,822 / 11,385 | 30 / 77 / 100 | 12,896 / 31,834 / 49,018 | 0.00% |
| IND | solar_pv | 3,242 / 7,010 / 11,558 | 3,226 / 6,977 / 11,517 | 3,131 / 6,856 / 11,397 | 2,481 / 6,366 / 10,941 | 90 / 100 / 100 | 5,009 / 10,890 / 18,077 | 0.00% |
| IND | wind_onshore | 205 / 504 / 1,511 | 195 / 476 / 1,321 | 141 / 405 / 1,091 | 33 / 253 / 761 | 26 / 97 / 100 | 429 / 1,135 / 2,687 | 0.00% |
| CHN | solar_pv | 15,610 / 23,908 / 34,388 | 15,563 / 23,839 / 34,318 | 15,314 / 23,596 / 34,073 | 13,599 / 22,435 / 33,042 | 94 / 100 / 100 | 24,441 / 37,621 / 54,300 | 0.00% |
| CHN | wind_onshore | 5,530 / 9,169 / 13,985 | 5,513 / 9,148 / 13,922 | 5,444 / 9,043 / 13,670 | 4,802 / 8,558 / 13,098 | 90 / 100 / 100 | 17,630 / 28,645 / 41,636 | 0.00% |
| ZAF | solar_pv | 2,480 / 3,957 / 5,801 | 248 / 3,583 / 5,559 | 0 / 2,767 / 5,128 | 0 / 32 / 4,127 | 0 / 80 / 100 | 0 / 5,252 / 9,601 | 0.00% |
| ZAF | wind_onshore | 731 / 1,302 / 2,131 | 530 / 1,151 / 1,907 | 219 / 938 / 1,703 | 6 / 511 / 1,342 | 18 / 78 / 100 | 806 / 2,965 / 5,091 | 0.00% |

## Level (b): operating thermal units replaceable in energy (restrictive level)

Units: operating GEM coal and gas units of at least 100 MW. Annual generation = capacity x the Ember capacity factor of the fossil fleet; the unit is replaceable in energy when the renewable energy of the cells within the radius with LCOE / capture rate at or below its SRMC covers its generation (greedy by decreasing SRMC, no double counting; solar and wind screened separately). Radii: AUTHOR_ASSUMPTION (D-48). Share of the fossil **generation** (capacity in the figures and in the JSON) replaceable in energy at the radius of 100 km:

| Country | Tech | Units screened | Fleet GW | Median SRMC USD/MWh | Generation share % at 1.00 | Generation share % at 0.85 | Generation share % at 0.70 |
|---|---|---|---|---|---|---|---|
| BRA | solar_pv | 48 (+0 without generation) | 19.7 | 31 | 0 / 0 / 19 | 0 / 0 / 4 | 0 / 0 / 0 |
| BRA | wind_onshore | 48 (+0 without generation) | 19.7 | 30 | 1 / 3 / 42 | 0 / 1 / 22 | 0 / 1 / 4 |
| RUS | solar_pv | 605 (+0 without generation) | 126.7 | 49 | 0 / 0 / 2 | 0 / 0 / 0 | 0 / 0 / 0 |
| RUS | wind_onshore | 605 (+0 without generation) | 126.7 | 53 | 0 / 64 / 97 | 0 / 41 / 91 | 0 / 4 / 65 |
| IND | solar_pv | 744 (+0 without generation) | 270.8 | 30 | 3 / 3 / 90 | 3 / 3 / 15 | 0 / 3 / 3 |
| IND | wind_onshore | 744 (+0 without generation) | 270.8 | 31 | 1 / 2 / 11 | 1 / 2 / 6 | 0 / 1 / 3 |
| CHN | solar_pv | 3108 (+0 without generation) | 1,386.2 | 50 | 10 / 61 / 82 | 1 / 42 / 74 | 0 / 14 / 52 |
| CHN | wind_onshore | 3108 (+0 without generation) | 1,386.2 | 51 | 25 / 45 / 66 | 11 / 37 / 62 | 2 / 24 / 51 |
| ZAF | solar_pv | 82 (+6 without generation) | 44.5 | 38 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| ZAF | wind_onshore | 82 (+6 without generation) | 44.5 | 38 | 0 / 0 / 24 | 0 / 0 / 6 | 0 / 0 / 0 |

### Share of the fossil generation replaceable in energy by radius (median), capture rate 0.85

| Country | Tech | 25 km | 50 km | 100 km | 150 km | 200 km | 300 km |
|---|---|---|---|---|---|---|---|
| BRA | solar_pv | 0% | 0% | 0% | 0% | 0% | 0% |
| BRA | wind_onshore | 0% | 0% | 1% | 1% | 1% | 3% |
| RUS | solar_pv | 0% | 0% | 0% | 0% | 0% | 0% |
| RUS | wind_onshore | 14% | 29% | 41% | 52% | 53% | 53% |
| IND | solar_pv | 3% | 3% | 3% | 3% | 3% | 3% |
| IND | wind_onshore | 1% | 1% | 2% | 2% | 2% | 2% |
| CHN | solar_pv | 24% | 36% | 42% | 46% | 49% | 54% |
| CHN | wind_onshore | 14% | 26% | 37% | 42% | 47% | 52% |
| ZAF | solar_pv | 0% | 0% | 0% | 0% | 0% | 0% |
| ZAF | wind_onshore | 0% | 0% | 0% | 0% | 0% | 0% |

## Validation D-49: pairing approximation versus full recomputation (ZAF, pixel by pixel)

| Country | Tech | Draws | Capture rate | Median capacity, full GW | Median capacity, pairing GW | Criterion value | Tolerance |
|---|---|---|---|---|---|---|---|
| ZAF | solar_pv | 50 | 1.00 | 3,515 | 3,509 | 0.16% | 2% |
| ZAF | solar_pv | 50 | 0.85 | 2,690 | 2,707 | 0.65% | 2% |
| ZAF | solar_pv | 50 | 0.70 | 40 | 54 | 0.38% | 2% |
| ZAF | wind_onshore | 50 | 1.00 | 1,230 | 1,230 | 0.05% | 2% |
| ZAF | wind_onshore | 50 | 0.85 | 935 | 938 | 0.36% | 2% |
| ZAF | wind_onshore | 50 | 0.70 | 451 | 452 | 0.07% | 2% |

Criterion: relative difference of the median capacity when that median is at least 5% of the median technical capacity; otherwise the absolute difference as a share of the median technical capacity (a relative difference of a median close to zero is ill-conditioned).

Figures: `figures/c13/curve_<ISO>_<tech>.png` (replaceable share x radius, per capture rate, P5-P95) and `figures/c13/map_<ISO>.png` (units coloured by the probability of replacement at 100 km, capture rate 0.85). Statistics in `outputs/qc/competitiveness_<ISO>.json`; streams in `outputs/qc/competitiveness_rng_manifest.json`.
