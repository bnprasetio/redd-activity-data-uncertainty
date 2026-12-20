"""Constants and default parameters. Every default here is an assumption that a real project
replaces with its own, documented value."""

from statistics import NormalDist

# t-values used by VMD0055 (v1.1). With the large samples typical of area estimation, the
# normal quantiles are used.
T_90_TWO_SIDED = NormalDist().inv_cdf(0.95)        # 1.6449: two-sided 90% interval
T_66_67_ONE_SIDED = NormalDist().inv_cdf(2.0 / 3)  # 0.4307: one-sided 66.67% bound

# An estimate whose 90% CI half-width is within 10% of the estimate is used unmodified.
UNCERTAINTY_THRESHOLD_PCT = 10.0

# Biomass to CO2e.
CARBON_FRACTION = 0.47            # IPCC 2006 GL, Vol. 4, Ch. 4 default carbon fraction of dry matter
CO2_PER_C = 44.0 / 12.0
# Root-to-shoot ratio for tropical rain forest, IPCC 2006 GL, Vol. 4, Table 4.4.
# A placeholder: a project derives belowground biomass with VMD0001 and its own data.
ROOT_TO_SHOOT_TROPICAL_RAINFOREST = 0.37

# Belowground biomass is emitted over 10 years after deforestation in VMD0055 (v1.1, Step 6).
BELOWGROUND_DECAY_YEARS = 10
