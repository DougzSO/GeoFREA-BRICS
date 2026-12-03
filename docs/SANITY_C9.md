# Sanity table, Command 9 redone with D-41 (deterministic, central parameters, D-39 and D-41 applied)

Technical capacity = available area (sum of A x f_avail) x rho (low/central/high of `power_density`). Installed: Ember, latest year. Minimum CF (D-41): wind 0.30; solar 0 (central; high 0.1115 from the GHI conversion, OQ-26 closed), so solar capacity is unblocked. TWh/yr = rho x sum(A f_avail CF) x 8760 h / 1e6 with the central rho. Criterion: technical(low) / installed >= 1 in the ten pairs. The Lopez-style ceiling uses solar usable fractions of 1.0 on the classes that are not structural zeros (Command 8d run, same slope, water and protection settings); no wind ceiling was run.

| Country | Tech | Available km2 | % of country | Technical capacity GW, central (rho low-high) | Ember installed GW (year) | Technical low / central over installed | % of available area removed by min CF (D-41) | Central TWh/yr | Lopez-style ceiling GW (before D-41) |
|---|---|---|---|---|---|---|---|---|---|
| BRA | solar | 257,275 | 3.0% | 12,349 (9,288-18,755) | 64.7 (2025) | 144x / 191x | 0.0% | 19,848 | 123,492 (10.0x central) |
| BRA | wind | 285,513 | 3.4% | 999 (799-1,428) | 34.9 (2025) | 23x / 29x | 86.1% | 3,276 | n/a |
| RUS | solar | 237,548 | 1.4% | 11,402 (8,575-17,317) | 2.4 (2025) | 3529x / 4692x | 0.0% | 14,250 | 114,023 (10.0x central) |
| RUS | wind | 3,311,035 | 19.6% | 11,589 (9,271-16,555) | 2.9 (2025) | 3219x / 4024x | 31.1% | 42,574 | n/a |
| IND | solar | 186,374 | 5.9% | 8,946 (6,728-13,587) | 135.5 (2025) | 50x / 66x | 0.0% | 14,178 | 89,459 (10.0x central) |
| IND | wind | 91,576 | 2.9% | 321 (256-458) | 54.5 (2025) | 5x / 6x | 93.4% | 964 | n/a |
| CHN | solar | 535,429 | 5.7% | 25,701 (19,329-39,033) | 1202.2 (2025) | 16x / 21x | 0.0% | 40,604 | 257,006 (10.0x central) |
| CHN | wind | 2,637,415 | 28.1% | 9,231 (7,385-13,187) | 640.6 (2025) | 12x / 14x | 51.0% | 30,823 | n/a |
| ZAF | solar | 95,823 | 7.9% | 4,600 (3,459-6,986) | 11.3 (2025) | 307x / 408x | 0.0% | 8,594 | 45,995 (10.0x central) |
| ZAF | wind | 334,866 | 27.5% | 1,172 (938-1,674) | 4.3 (2025) | 217x / 271x | 55.0% | 3,756 | n/a |

Values refreshed on 2026-12-03 (G32b) from the G32 run keys of `manuscript_numbers.json` (`central.area_km2`, `central.gw`, `central.twh`, `installed_gw`, `available_area_removed_by_min_cf_share`, `ceiling_lopez_style_gw` for solar); the rho low and high capacities scale the central capacity by the power-density ratios of `config/parameters.yaml` (solar 36.1/48/72.9, wind 2.8/3.5/5). This is a read-only recomputation, not a rerun of Command 9. The wind ceiling column stays n/a: `potential_<ISO>.json` also holds a `ceiling_lopez_style` value for wind (BRA 9,917 GW, 9.9x the central value), but `gfb.potential.mc.ceiling_eval` sets the usable fraction to 1.0 on the classes 20, 30, 40 and 60 only, the classes that are not structural zeros for solar (`CEILING_CLASSES`), and keeps every other class at its central value; wind also has non-zero fractions on classes 10 and 100, so the wind value is not an exclusion-only ceiling. The check against the ceiling (P95 not above it) is applied to solar only (`mc.py`, line 163), and METHODOLOGY states the ceiling for solar. The wind value must not be quoted.

All ten pairs have technical(low)/installed >= 1.
