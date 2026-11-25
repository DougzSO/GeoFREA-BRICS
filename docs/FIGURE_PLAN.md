# Figure plan (D-53)

All figures are produced by `python -m gfb.figures.make [--figs 1,...,8]` from pipeline outputs; each figure has a combined PNG (five countries as columns), one PNG per country (`_<ISO>`) and a CSV with its data in `figures/c13c/data`. Style: `docs/METHODOLOGY.md` D-53 and the `figures` block of `config/settings.yaml`.

| Figure | Content | Layout | Data source | Status of the draft |
|---|---|---|---|---|
| 1 | Flow of the framework | schematic, 190 mm | none (text only) | generated |
| 2 | Available area (grey) and probability of belonging to the top 25% of the suitability, solar PV and onshore wind | 2 x 5 maps | `interim/<ISO>/criteria/<tech>/f_avail.tif`, `p_top25.tif` | generated; BRA and ZAF without P(top 25%) (rasters not retained, L-39) |
| 3 | Technical potential versus the minimum capacity factor, literature range of the threshold, installed capacity (Ember) | 2 x 5 curves | `outputs/qc/potential_<ISO>.json` | generated |
| 4 | Median LCOE (central parameters) with the supply curves P5-P95 below each map | 2 x 5 maps and curves | `outputs/lcoe/lcoe_central_*.tif`, `outputs/qc/lcoe_<ISO>.json` | generated |
| 5 | Thermal fleet coloured by the break-even carbon price (cheapest of solar and wind) | 1 x 5 maps | `outputs/qc/retirement_<ISO>.json` (`unit_carbon_price`) | generated after the Command 13b rerun |
| 6 | Fossil generation displaced (%) and MtCO2/yr avoided versus the annual investment (% of GDP), P5-P95, with the three anchors | 1 x 5 curves | `outputs/qc/investment_<ISO>.json` | generated after the investment run |
| 7 | Capacity bought (GW solar and wind) and mean LCOE by anchor | bars by country | `outputs/qc/investment_<ISO>.json` | generated after the investment run |
| 8 | Map of anchor (ii): renewable sites bought and thermal units displaced | 1 x 5 maps | `outputs/narrative_facts_<ISO>.json` | generated after the investment run; CHN and ZAF have no plan value |

Tables of the main text: at most two (key parameters as ranges; validation). Everything else goes to the Supplementary Material (the subsidy results of Command 13b, D-54f).
