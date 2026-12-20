# REDD+ activity data and uncertainty: a tested calculation toolkit, with an Indonesian district case

An open, tested Python implementation of the calculations behind a sample-based estimate of
avoided-deforestation emissions, written to follow the logic of Verra's module
**VMD0055, Estimation of Emission Reductions from Avoiding Unplanned Deforestation** (used
with VM0048). It covers:

1. **Activity data**: a stratified random sample of points, interpreted visually, gives an
   unbiased estimate of deforested area and its 90% confidence interval. The map is used to
   build strata, not to count area.
2. **Sample design**: sample size and allocation needed to bring the 90% CI half-width within
   10% of the estimate.
3. **Conservative adjustments**: the inflation factor for a monitored deforestation area and
   the discount factor for an uncertain carbon stock change, when U% is above 10%.
4. **Carbon stock change**: above- and belowground tree biomass in forest and after
   deforestation, with uncertainty, analytically and by Monte Carlo.
5. **A Monte Carlo test of the estimator** against a known truth: bias, confidence interval
   coverage, and how often the 10% rule is met, by sample size and allocation.
6. **An Excel workbook with live formulas** whose results are checked cell by cell against the
   Python package.
7. **A district case study on Earth Engine** (Gunung Mas, Central Kalimantan, 2020 to 2025)
   with public data: Hansen loss strata, a stratified sample ready for visual interpretation,
   JRC TMF as a stand-in label, and GEDI L4B biomass.

> **What this is not.** It is an independent re-implementation for learning and testing. It is
> not a Verra tool, it is not reviewed or approved by Verra, and nothing here is a baseline,
> a verified estimate or a credit. Under VM0048, jurisdictional activity data and the risk map
> come from Verra or a jurisdictional programme; this repository does not reproduce those.
> Equation numbers refer to the VMD0055 v1.1 text; v1.2 (December 2026) should be checked for
> changes before relying on any of it.

## Key results from the simulation

Simulated, illustrative district of 1,000,000 ha with four strata: mapped loss (30,000 ha,
70% of it real deforestation), a 60 m buffer around mapped loss (40,000 ha, 8%), stable forest
(500,000 ha, 0.4%) and non-forest (430,000 ha, 0.1%). True deforested area 26,630 ha. These
error rates are assumptions chosen to be plausible, not measurements.

| Finding | Number |
|---|---|
| Map pixel count against the true area | +12.7% (30,000 vs 26,630 ha) |
| Bias of the stratified estimator (n = 1,500, 10,000 samples) | +0.01% |
| Sample size the planning formula gives for U% = 10% (Neyman allocation) | 1,857 points |
| Points needed for 90% of samples to meet the 10% rule (Neyman, true rates) | about 2,600 |
| Same, without a buffer stratum | about 3,100 |
| Same, with 100 points each in loss and buffer and the rest proportional | about 3,400 |
| Proportional allocation, planning formula | 4,451 points |
| CI coverage at n = 1,000 when omission rates are guessed 4x too low | 82% (nominal 90%) |

What the numbers say:

- **Omission in the big strata drives the uncertainty.** Most of the variance comes from the
  few deforestation points expected in half a million hectares of "stable" forest, not from
  the loss stratum. Allocation that follows that variance (Neyman) needs far fewer points
  than proportional allocation, and the buffer stratum saves about 500 points by isolating
  where omission concentrates.
- **The planning formula gives the sample for an *expected* U% of 10%**, so a sample of that
  size meets the rule only about half the time. Budget for more.
- **Thin sampling of rare-event strata produces false precision.** When a large stratum gets
  few points, it often gets zero deforestation points, its variance is computed as zero, and
  the interval is too narrow: under-planned designs look *more* likely to pass the 10% rule
  at small n, while between 500 and 1,000 points their intervals cover the truth only 77 to
  82% of the time.

![Simulated estimates against the map count](docs/simulation/fig1_estimates_vs_map.png)
![Share of samples meeting the 10% rule](docs/simulation/fig2_share_meeting_10pct.png)
![Confidence interval coverage](docs/simulation/fig3_ci_coverage.png)
![Expected inflation of a monitored area](docs/simulation/fig4_expected_inflation.png)

All numbers are in [`docs/simulation/summary.json`](docs/simulation/summary.json) and
[`docs/simulation/sweep.csv`](docs/simulation/sweep.csv).

## The workbook

[`examples/illustrative_calculation_workbook.xlsx`](examples/illustrative_calculation_workbook.xlsx)
lays out the same calculation for an auditor who does not run Python: inputs in yellow on one
sheet, every other number a formula that points back to them, equation numbers next to each
step, and a **Check** sheet comparing 18 results with the Python package. A test recalculates
the workbook in LibreOffice and asserts that every formula matches Python to 1e-9.

Illustrative example (made-up sample counts and biomass): 26,384 ha deforested
(90% CI 23,624 to 29,144 ha), U% 10.5%, inflation factor 0.027; stock change
567 t CO2e/ha with U% 19.0% and discount factor 0.050.

## District case study (Earth Engine)

```bash
pip install -r requirements.txt
earthengine authenticate                                  # first time only
python run_district.py --project YOUR-EE-PROJECT          # Gunung Mas, 2020-2025, 2,000 points
python run_district.py --from-outputs outputs/gunung_mas_2020_2025   # re-run the local part
```

What Earth Engine does (everything else runs locally from small CSV files):

| Step | Data | Output |
|---|---|---|
| Strata on the Hansen grid: loss in 2020-2025 inside forest (canopy >= 30% and no earlier loss), a 2-pixel buffer of stable forest around it, other stable forest, non-forest | Hansen GFC v1.13 | `strata_areas.csv`, `annual_loss.csv`, `figures/strata.png` |
| Stratified random sample, Neyman allocation from planning guesses in `reddcalc/config.py` | | `sample_key.csv` (strata and labels) and a blind `interpretation_sheet.csv` in random order |
| Stand-in label for each point: forest in December 2019 and deforested or regrowing by December 2025 | JRC TMF v1_2025 | `tmf_label` in `sample_key.csv` |
| Biomass of 1 km cells that are at least 80% forest, or at least 80% deforested land | GEDI L4B v2.1 (2019-2021) | `gedi_cells.csv`, `gedi_classes.csv` |

The local part writes `summary.md`, `results.json`, `design.csv`, figures and a
`calculation_workbook.xlsx` for the district.

**Interpreting the sample.** Open `interpretation_sheet.csv` and, for each point in order,
fill `ref_class` with `deforestation`, `degradation`, `stable_forest` or `non_forest` from
imagery at 10 m or finer (for example Sentinel-2 time series or Planet NICFI basemaps). The
sheet shows coordinates only, so the interpreter does not see the map stratum. Because the rows
are in random order, any first block of rows is a random subsample of every stratum, so
`--from-outputs` gives a valid (wider) estimate from however many rows are done. Until then,
the estimate uses the TMF stand-in labels, which **only demonstrates the calculation**: a
second map is not reference data, and agreement between two maps says nothing about accuracy.

### Results: Gunung Mas, 2020-2025 (run of 20 December 2026)

All outputs are in [`examples/gunung_mas_2020_2025/`](examples/gunung_mas_2020_2025/),
including the district's own [calculation workbook](examples/gunung_mas_2020_2025/calculation_workbook.xlsx)
(its Check sheet passes on recalculation). No point has been visually interpreted yet, so the
area estimate below uses the **TMF stand-in labels and only demonstrates the calculation**.

![Sampling strata, Gunung Mas](docs/figures/gunung_mas/strata.png)

| Quantity | Value |
|---|---|
| District land area (Hansen mapped land) | 1,008,154 ha |
| Hansen loss inside forest, 2020-2025 (the loss stratum) | 46,280 ha, 4,606 to 10,761 ha a year |
| Sample | 2,000 points: 481 loss, 402 buffer, 951 forest, 166 non-forest |
| U% the plan expected, from the planning guesses | 8.0% |
| Deforested area with TMF stand-in labels | 15,769 ha (90% CI 11,377 to 20,161) |
| U% and inflation factor | 27.9%, IF 0.073 |
| Forest biomass, GEDI L4B (2,742 cells at least 80% forest) | 240 Mg/ha, SE 31 |
| Biomass after deforestation (246 cells at least 80% deforested land) | 35 Mg/ha, SE 8 |
| Stock change, above + belowground | 484 t CO2e/ha, U% 25.7%, DF 0.067 |
| Same by Monte Carlo, with R and CF uncertain | 484 t CO2e/ha, U% 26.5% |
| Emissions, central, stand-in labels | 7.6 Mt CO2e over six years, 1.27 Mt a year |

![Annual loss](docs/figures/gunung_mas/annual_loss.png)
![Estimate against the map count](docs/figures/gunung_mas/estimate_vs_map.png)
![GEDI biomass by class](docs/figures/gunung_mas/gedi_agb.png)

What the run shows:

- **Two respected maps disagree on what counts as deforestation.** Of the 481 points in the
  Hansen loss stratum, TMF calls 22% deforestation, 27% degradation, 40% still forest and 10%
  not forest in 2019. Hansen records any loss of tree cover (logging, fire, plantation
  harvest); TMF separates degradation from deforestation. Neither is reference data, which is
  why the method rests on visual interpretation, and why the 46,280 ha map count cannot be
  used as activity data.
- **The planning guesses decide the precision.** The plan assumed 0.1% omission in the
  non-forest stratum and gave it 166 points. The stand-in labels put 3 of those 166 points in
  deforestation (1.8%), and that one stratum then carries 81% of the variance, which is why U%
  came out at 27.9% rather than the 8.0% planned. If interpreted labels showed rates like
  these, a Neyman design would need about 6,500 points, not the 1,283 the planning guesses called for. Two fixes follow:
  interpret a pilot sample first and re-plan, and give areas where the maps disagree (for
  example Hansen non-forest that TMF calls moist forest) a stratum of their own.
- **Biomass model error, not sampling, sets the carbon uncertainty.** Across 2,742 forest
  cells, spread between cells adds an SE of only 2.3 Mg/ha; the cells' shared model error adds
  31. Treating that error as fully correlated is conservative, and it alone pushes U% past 10%.
  A plot inventory under VMD0001 is what would bring it down.

## Repository layout

| Path | What it is |
|---|---|
| `reddcalc/area.py` | Stratified area estimator, user's, producer's and overall accuracy |
| `reddcalc/sampling.py` | Sample size and allocation (proportional, Neyman, minimum per stratum) |
| `reddcalc/conservative.py` | U%, inflation factor, discount factor |
| `reddcalc/carbon.py` | Stocks, stock change and its uncertainty, GEDI class means, emission schedule |
| `reddcalc/simulate.py`, `scripts/run_simulation.py` | Monte Carlo study and figures |
| `reddcalc/workbook.py`, `scripts/make_workbook.py` | Excel workbook with formulas and checks |
| `reddcalc/ee_district.py`, `run_district.py`, `reddcalc/district.py` | District case study |
| `examples/` | Illustrative workbook and the Gunung Mas run outputs |
| `tests/` | 25 tests, run on every push |
| [`METHODS.md`](METHODS.md) | Equations, assumptions and limitations |

## Limitations

- Pools are limited to above- and belowground tree biomass. Dead wood, litter, soil organic
  carbon, wood products and **peat** are left out; on drained or burned peat, which covers much
  of southern Central Kalimantan, peat emissions can exceed biomass emissions. Gunung Mas is the
  default because it lies mostly upland, away from the large southern peat domes; check a peat
  map before relying on that.
- Biomass comes from 1 km GEDI L4B cells, not a forest inventory under VMD0001. Cells are
  mixed, so only cells at least 80% one class are used, which leans towards large blocks of
  forest; forest next to mapped loss, where deforestation actually happens, may hold less.
- Root-to-shoot ratio (0.37) and carbon fraction (0.47) are IPCC 2006 defaults.
- Strata use the Hansen 30% canopy definition with no minimum mapping unit. A project would
  use the national forest definition (for Indonesia, minimum area and canopy thresholds set by
  the Ministry).
- The deforestation risk map, allocation of jurisdictional activity data to a project
  (VT0007), leakage and non-permanence are out of scope.
- The simulation draws stratum counts independently and ignores spatial autocorrelation and
  interpreter error, both of which widen real intervals.

## Data and licences

Hansen et al. (2013) Global Forest Change v1.13 (CC BY 4.0); JRC Tropical Moist Forest
v1_2025 (Vancutsem et al. 2021); GEDI L4B v2.1 (Dubayah et al., ORNL DAAC); geoBoundaries
v6.0.0 (CC BY 4.0). Methods: Cochran (1977) *Sampling Techniques*; Olofsson et al. (2014)
*Remote Sensing of Environment* 148: 42-57; IPCC (2006) Guidelines, Vol. 4; Verra VMD0055 and
VM0048.

Code: MIT licence.
