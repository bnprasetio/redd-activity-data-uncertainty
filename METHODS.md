# Methods

Notation and equation numbers follow Verra VMD0055 v1.1 (*Estimation of Emission Reductions
from Avoiding Unplanned Deforestation*). Version 1.2 took effect on 9 December 2026 (annualised
accounting, applicability to projects with harvesting); check equation numbers against it.
This is an independent reading of the published text, not Verra guidance.

## 1. Area of deforestation from a stratified sample

Strata h = 1..H have mapped areas A_h, total A, weights W_h = A_h / A. In stratum h, n_h points
are drawn at random and n_hk of them are interpreted as reference class k.

    p_hk = n_hk / n_h
    p_k  = sum_h W_h p_hk                                         (Eq. 23)
    V(p_k) = sum_h W_h^2 p_hk (1 - p_hk) / (n_h - 1)              (Eq. 26)
    Area_k = A p_k,   SE(Area_k) = A sqrt(V(p_k))                 (Eq. 24, 27)
    U%     = 100 t90 SE(Area_k) / Area_k,   t90 = 1.6449          (Eq. 28)

This is the standard stratified estimator of a proportion (Cochran 1977, ch. 5),
the same one Olofsson et al. (2014) recommend for area estimation from a map-based
stratification. It is design-unbiased whatever the map's errors, because the map only sets
the strata; the reference labels decide the area. Points from different strata are never
pooled without their weights.

Accuracy (``reddcalc.area.accuracy``): user's accuracy of the loss stratum is
n_loss,def / n_loss with variance UA(1 - UA) / (n_loss - 1); producer's accuracy is
p_loss,def / p_def (point estimate); overall accuracy is sum_h W_h n_h,correct / n_h.

## 2. Sample size and allocation

With S_h = sqrt(p_h (1 - p_h)) from planning guesses p_h, and target standard error
V^(1/2) = 0.10 P / t90 for the expected deforested proportion P = sum_h W_h p_h:

    Neyman:        n = (sum_h W_h S_h)^2 / V,   n_h proportional to W_h S_h
    Proportional:  n = sum_h W_h S_h^2 / V,     n_h proportional to W_h

(Cochran 1977, ch. 5, without the finite population correction.) The "minimum"
allocation gives fixed counts to small strata and spreads the rest proportionally. Every
stratum gets at least two points so its variance exists.

These formulas give the size for which U% is 10% *on average*. Section 5 shows what that
means for the chance of passing.

## 3. Conservative adjustments

When U% is above 10%:

    IF = U% / (100 t90) x t66.67,   t66.67 = 0.4307                (Eq. 29, area)
    DF = U% x t66.67 / (100 t90)                                   (Eq. 10-11, stock change)

Both reduce to t66.67 x SE / estimate, the distance from the estimate to its one-sided
66.67% bound. IF inflates a monitored project deforestation area (Eq. 30-31), DF shrinks a
stock change (Eq. 12-14). At U% <= 10 no adjustment is made, which creates a step: an estimate
at U% = 10.1 is adjusted by about 2.6%, one at 10.0 not at all.

## 4. Carbon stock change

    C   = AGB (1 + R) CF 44/12        R = 0.37, CF = 0.47 (IPCC 2006 defaults)
    dC  = C_forest - C_post                                       (Eq. 3)
    U(dC) = sqrt(U(C_forest)^2 + U(C_post)^2), U = t90 x SE         (Eq. 4)

The analytical route treats R and CF as known, as the module's equations do;
``monte_carlo_stock_change`` adds uncertainty for them as a check. Belowground biomass is
emitted evenly over 10 years (``annual_emissions``), following the module's delayed-emission
step; other pools with delayed emissions are not included.

**Biomass from GEDI L4B.** Each 1 km cell has a mean AGBD (MU) and its standard error (SE).
A land class mean is taken over cells at least 80% that class (TMF, December 2020). Its error
combines (a) the spread between cells, sd / sqrt(n), and (b) the cells' model error, taken as
the mean cell SE. Cells share the same GEDI models, so their model errors are correlated and
do not average away; treating them as fully correlated is the conservative end of the range.

## 5. Simulation

``reddcalc.simulate`` fixes the true deforestation share in each stratum, then draws stratum
counts n_hk ~ Binomial(n_h, p_h) (equivalent to simple random sampling within strata much
larger than the sample), estimates the area, and repeats 10,000 times for each sample size
from 200 to 4,000 and each design. It reports relative bias, the share of 90% intervals that
contain the true area, the share of samples with U% <= 10, and the mean inflation factor.

Two things the simulation does not include, both of which widen real intervals: interpreter
error in the reference labels, and spatial clustering of deforestation.

## 6. District case study

- Forest at the start of the period: Hansen treecover2000 >= 30% and no loss before 2020.
- Loss stratum: forest at the start with Hansen loss year 2020 to 2025.
- Buffer stratum: other forest within 2 pixels (about 60 m, square window) of loss.
- Non-forest: everything else on mapped land (datamask = 1).
- Areas: geodesic pixel areas summed on the Hansen grid.
- Sample: Earth Engine ``stratifiedSample`` on the Hansen grid with Neyman allocation.
- Stand-in label: JRC TMF; deforestation when the pixel is undisturbed or degraded moist forest
  in December 2019 and deforested land or regrowth in December 2025. Hansen loss includes
  plantation harvest and fire that are not deforestation, and TMF has its own errors, so the
  stand-in estimate is a demonstration of the calculation only.

## 7. References

- Cochran, W. G. (1977). *Sampling Techniques*, 3rd ed. Wiley.
- Olofsson, P., Foody, G. M., Herold, M., Stehman, S. V., Woodcock, C. E., Wulder, M. A.
  (2014). Good practices for estimating area and assessing accuracy of land change. *Remote
  Sensing of Environment* 148: 42-57.
- IPCC (2006). *Guidelines for National Greenhouse Gas Inventories*, Vol. 4, Ch. 4.
- Verra. VM0048 *Reducing Emissions from Deforestation and Forest Degradation* v1.0; VMD0055
  v1.1 and v1.2.
- Hansen, M. C. et al. (2013). High-resolution global maps of 21st-century forest cover change.
  *Science* 342: 850-853.
- Vancutsem, C. et al. (2021). Long-term (1990-2019) monitoring of forest cover changes in the
  humid tropics. *Science Advances* 7: eabe1603.
- Dubayah, R. et al. GEDI L4B Gridded Aboveground Biomass Density, Version 2.1. ORNL DAAC.
