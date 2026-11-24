# Command 12: spatial LCOE with parametric uncertainty

Units and conventions: LCOE in USD/MWh (2024 USD); WACC real, after tax, in USD (D-44); solar CAPEX per kW of DC (D-07, OQ-17); costs of `config/economics.yaml`
(generated from `config/economics_proposed.yaml`). LCOE of a pixel = ((CAPEX + spur x distance to the grid + POI) x CRF + fixed O&M) / (CF x 8.76). Weights: available area of
Command 11 at the central parameters (D-16). Monte Carlo (D-46): 20000 independent draws per country x technology of CAPEX, fixed O&M, WACC, economic life, spur-line cost and POI cost,
triangular between low and high with the mode at the central value (main) and uniform (alternative), D-17 streams `lcoe_<distribution>`; the draws sort the cells of the joint
CF x distance table by LCOE. The capacity of the supply curve is the available area times the central power density; the uncertainty of the potential is Command 11.
Competitiveness against the fossil benchmarks (D-45) is Command 13.


## Median LCOE of the available area, USD/MWh (P5 / P50 / P95 across draws)

| Country | Tech | Central parameters | Without connection | Main (triangular) | Alternative (uniform) | LCOE at 25% / 50% / 75% of the capacity (P50) | Capacity GW (central power density) |
|---|---|---|---|---|---|---|---|
| BRA | solar_pv | 44.4 | 35.2 | 40.7 / 54.0 / 74.5 | 39.8 / 60.2 / 89.2 | 51 / 54 / 57 | 14,579 |
| BRA | wind_onshore | 39.2 | 35.3 | 38.7 / 50.0 / 64.6 | 39.8 / 56.3 / 74.6 | 44 / 50 / 55 | 1,056 |
| RUS | solar_pv | 83.2 | 71.0 | 77.6 / 118.3 / 188.9 | 76.3 / 144.4 / 239.0 | 110 / 118 / 127 | 11,377 |
| RUS | wind_onshore | 47.5 | 39.7 | 42.6 / 55.3 / 70.8 | 41.4 / 59.5 / 81.2 | 49 / 55 / 64 | 11,558 |
| IND | solar_pv | 35.3 | 27.1 | 34.0 / 43.1 / 55.8 | 34.3 / 47.8 / 65.4 | 41 / 43 / 47 | 8,848 |
| IND | wind_onshore | 40.9 | 34.1 | 40.8 / 51.7 / 66.3 | 41.4 / 58.1 / 75.8 | 48 / 52 / 56 | 312 |
| CHN | solar_pv | 34.2 | 26.1 | 31.4 / 39.7 / 51.2 | 31.0 / 43.2 / 59.1 | 36 / 40 / 45 | 25,729 |
| CHN | wind_onshore | 26.5 | 22.5 | 26.4 / 35.9 / 48.7 | 27.1 / 41.9 / 57.4 | 31 / 36 / 41 | 9,242 |
| ZAF | solar_pv | 61.3 | 51.3 | 52.1 / 65.7 / 83.4 | 48.1 / 67.9 / 93.8 | 63 / 66 / 70 | 4,606 |
| ZAF | wind_onshore | 46.5 | 41.4 | 45.4 / 56.9 / 72.0 | 45.2 / 63.4 / 82.4 | 51 / 57 / 63 | 1,173 |

## Validation: Monte Carlo by bins versus by pixels (completion criterion: difference of the median below 1%)

| Country | Tech | Draws | Maximum relative difference of the median | Mean | Tolerance |
|---|---|---|---|---|---|
| ZAF | solar_pv | 200 | 0.403% | 0.111% | 1% |
| ZAF | wind_onshore | 200 | 0.169% | 0.053% | 1% |

Bins: CF 0.005, distance to the grid 2 km (bin centre). Pixels: every pixel of the available area of ZAF (0.01 degree), same draws.

Outputs: maps of the central LCOE (`outputs/lcoe/lcoe_central_<ISO>_<tech>.tif`, `figures/c12/map_*.png`), supply curves with P5-P95 bands (`figures/c12/supply_*.png`), statistics in `outputs/qc/lcoe_<ISO>.json`, streams in `outputs/qc/lcoe_rng_manifest.json`.
