# Figure plan — publication revision (25 November 2026; F2, F4 and table count updated in G34a, 7 December 2026)

All manuscript figures are generated from audited pipeline outputs by `python -m gfb.figures.make`. Export formats are PNG (300 dpi) and vector PDF only: PNG files are saved under `figures/manuscript/png/`, PDFs under `figures/manuscript/pdf/`, and source CSVs under `figures/manuscript/data/`. Existing outputs are not removed by this path-organization patch.

| Figure | Content | Layout | Implementation notes |
|---|---|---|---|
| F1 | GeoFREA-BRICS workflow | Branching framework schematic | Separates AHP–TOPSIS suitability from technical-potential estimation after eligibility/exclusions. |
| F2 | Available land and P(top 25%) | One framed solar/wind map pair per country; no aggregate panel (D-74) | Outside the country white; unavailable/NoData pale sand (D-74); available land with P=0 cool grey; P>0 cividis (D-53); one scale bar per country; shared geometric compass. |
| F3 | Technical potential and annual CO₂ abatement | 2 × 5: potential curves above, benchmark abatement bars below | Solar/wind curves share each country panel; abatement bars show P5–P95 at Current, Official, D-55 1% GDP/year and Paris-compatible benchmarks. Displacement shares appear beneath bar labels. |
| F4 | Spatial LCOE | Portrait 5 × 2 framed maps only | No capacity-share curves; common 20–120 USD/MWh scale (D-73), reversed cividis (D-53), with under/over extensions; unavailable LCOE within eligible land is grey. |
| F5 | Thermal fleet by break-even carbon price | 2 × 3 framed cards; card six is legend and compass | Local Albers projection, admin-1 boundaries, dynamic active tiers with counts, coal/gas symbols and hollow no-estimate symbols. Tiers use six positions of the sequential map, higher price darker (D-53). Individual country maps carry the legend and compass in a column beside the map. |
| F7 | Capacity acquired and mean LCOE | 2 × 5 panels | Country-specific capacity scales, each panel with its own tick values and a footnote saying so; common 30–80 USD/MWh LCOE scale; total GW and median LCOE annotations; regional benchmarks hatched. |
| F8 | Renewable sites acquired and thermal units displaced | 1 × 5 maps | Central-parameter D-55 reference scenario (1% GDP/year for ten years), not an additional displacement simulation. |

**Former F6:** the separate continuous displacement figure is retired. Displacement shares remain visible beneath the F3 abatement benchmark labels and in its source CSV.

The main text has three tables (assumptions, technical potential, D-55 allocation and displacement; D-70, D-75). Detailed inputs, sensitivity and validation results are reserved for the permitted Supplementary Material or the reproducibility repository.

**Official set (G34, 8 December 2026):** the figures of the repeat of G32 (`G32R_FIVE_20261207`). The 36 PNG files are in [figures/manuscript/](figures/manuscript/) with [SHA256SUMS.csv](figures/manuscript/SHA256SUMS.csv), which lists the PNG, PDF and source CSV files of the run; the PDF and CSV files stay in the data root of the run. Relative to the earlier published set only the layout changed (F5, F7 and related corrections): the 41 source CSV files are byte-identical. The maps are rendered images that use third-party layers, among them GADM 4.1 boundaries and WDPA protected areas; no data of those layers is distributed here. The providers set their own terms of use, which a code license of this repository does not replace; anyone reusing a map must check them.
