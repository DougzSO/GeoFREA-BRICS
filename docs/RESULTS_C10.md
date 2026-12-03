# Command 10: weight uncertainty and probabilistic priority zones

Pairwise log-ratios uniform between the P10 and P90 of the studies, reciprocity imposed, CR > 0.10 rejected (D-12, D-17 stream per country x technology). Zones are the top shares of the available area (D-40); capacity and energy use the central power density; domain already filtered by the minimum CF (D-41). Convergence: mean energy in the top-25% zone changes less than 1% between N/2 and N (two consecutive batches, N from 100 in steps of 50). The last two columns are an independent split-half check of the maps (first versus second half of the realizations). Parametric uncertainty (rho, fractions, slope, water buffer, minimum CF) is Command 11.

| Country | Tech | N (acceptance) | Top-25% zone, GW (central rho) | Top-25% zone, TWh/yr median (P5-P95) | Stable priority area P >= 0.9, km2 (share of the zone) | Stable zone TWh/yr | Split-half mean abs diff of P | Split-half diff of stable area |
|---|---|---|---|---|---|---|---|---|
| BRA | solar | 150 (100.0%) | 3,090 | 5,288 (5,272-5,302) | 55,706 (87%) | 4,584 | 0.003 | 1.0% |
| BRA | wind | 150 (90.4%) | 250 | 979 (972-983) | 64,555 (90%) | 889 | 0.004 | 2.5% |
| RUS | solar | 150 (100.0%) | 2,855 | 4,154 (4,106-4,167) | 52,976 (89%) | 3,718 | 0.003 | 0.1% |
| RUS | wind | 150 (90.9%) | 2,899 | 11,834 (11,768-11,921) | 756,809 (91%) | 10,815 | 0.003 | 1.0% |
| IND | solar | 150 (100.0%) | 2,238 | 3,789 (3,765-3,799) | 41,890 (90%) | 3,401 | 0.004 | 0.3% |
| IND | wind | 150 (90.9%) | 80 | 278 (276-279) | 19,254 (84%) | 236 | 0.005 | 2.6% |
| CHN | solar | 150 (100.0%) | 6,433 | 11,730 (11,586-11,866) | 110,642 (83%) | 9,689 | 0.004 | 0.3% |
| CHN | wind | 150 (91.5%) | 2,309 | 9,129 (9,106-9,149) | 629,013 (95%) | 8,718 | 0.002 | 0.1% |
| ZAF | solar | 150 (100.0%) | 1,152 | 2,275 (2,264-2,287) | 19,176 (80%) | 1,824 | 0.009 | 1.8% |
| ZAF | wind | 150 (90.4%) | 293 | 1,086 (1,079-1,091) | 73,840 (88%) | 961 | 0.005 | 0.7% |

## D-41 diagnostic: operating capacity (GEM) in pixels below the minimum CF

Share of the operating capacity (GEM, onshore wind and utility-scale solar) located in pixels whose annual CF is below the low, central and high minimum CF of D-41 (wind 0.162 / 0.300 / 0.301; solar 0.000 / 0.000 / 0.1115). The CF is the one of the layers of Command 8 (wind at 100 m hub height, L-21). The diagnostic does not change any parameter; it is an input of Command 15 and of the Discussion. The last columns give the central-threshold share using exact coordinates only, the capacity share without a CF value (outside the raster) and the capacity share with approximate coordinates.

| Country | Tech | Facilities | Operating GW | Below low | Below central | Below high | Below central (exact coordinates) | Without CF | Approximate coordinates |
|---|---|---|---|---|---|---|---|---|---|
| BRA | solar | 3951 | 24.9 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 21% |
| BRA | wind | 1145 | 36.0 | 0.0% | 3.6% | 3.7% | 3.7% | 0.0% | 1% |
| RUS | solar | 113 | 2.3 | 0.0% | 0.0% | 0.0% | 0.0% | 2.8% | 16% |
| RUS | wind | 33 | 2.6 | 5.8% | 5.8% | 5.8% | 0.0% | 0.0% | 6% |
| IND | solar | 3743 | 99.4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 47% |
| IND | wind | 679 | 38.9 | 11.6% | 58.8% | 58.8% | 41.7% | 0.0% | 91% |
| CHN | solar | 13618 | 614.6 | 0.0% | 0.0% | 1.0% | 0.0% | 0.0% | 88% |
| CHN | wind | 5853 | 497.0 | 9.3% | 36.4% | 36.7% | 20.2% | 0.0% | 64% |
| ZAF | solar | 251 | 5.4 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 4% |
| ZAF | wind | 42 | 4.3 | 0.0% | 7.0% | 7.0% | 6.2% | 0.0% | 20% |
