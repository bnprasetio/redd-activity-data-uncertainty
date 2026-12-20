"""Datasets, definitions and defaults for the district run. Every output records the values
it was made with (metadata.json)."""

# Hansen / UMD / GLAD Global Forest Change v1.13: treecover2000 (%), lossyear 1..25 =
# 2001..2025 (masked where no loss), datamask 1 = mapped land. ~30 m.
HANSEN_ID = "UMD/hansen/global_forest_change_2025_v1_13"
FOREST_CANOPY_PCT = 30   # canopy threshold used for "forest at the start of the period"

# JRC Tropical Moist Forest annual change v1_2025: bands DecYYYY, classes 1 undisturbed,
# 2 degraded, 3 deforested land, 4 regrowth, 5 water, 6 other land cover.
TMF_ID = "projects/JRC/TMF/v1_2025/AnnualChanges"

# GEDI L4B gridded aboveground biomass density v2.1, 1 km, mission weeks 19-138
# (April 2019 to August 2021). MU mean AGBD (Mg/ha), SE its standard error, QF quality.
GEDI_ID = "LARSE/GEDI/GEDI04_B_002"

# geoBoundaries v6.0.0 ADM2 (CC BY 4.0).
BOUNDARIES_ID = "WM/geoLab/geoBoundaries/600/ADM2"
BOUNDARIES_COUNTRY_FIELD = "shapeGroup"
BOUNDARIES_COUNTRY = "IDN"
BOUNDARIES_NAME_FIELD = "shapeName"
DISTRICTS = {
    "gunung_mas": {"label": "Gunung Mas, Central Kalimantan",
                   "names": ["Gunung Mas", "Kabupaten Gunung Mas", "Kab. Gunung Mas"]},
    "kapuas": {"label": "Kapuas, Central Kalimantan",
               "names": ["Kapuas", "Kabupaten Kapuas", "Kab. Kapuas"]},
    "barito_utara": {"label": "Barito Utara, Central Kalimantan",
                     "names": ["Barito Utara", "Kabupaten Barito Utara", "North Barito"]},
}
DEFAULT_DISTRICT = "gunung_mas"

# Reference period: deforestation mapped by Hansen in these calendar years forms the loss
# stratum. Six years by default; the period that applies to a real project comes from
# Verra's activity data rules, not from this repository.
PERIOD_START = 2020
PERIOD_END = 2025

# Stable forest within this distance of mapped loss forms the buffer stratum, where most
# omitted deforestation is expected.
BUFFER_PIXELS = 2  # ~60 m on the Hansen grid

STRATA = {1: "loss", 2: "buffer", 3: "forest", 4: "nonforest"}

# Planning guesses for the sample design: expected share of points in each stratum that the
# interpreter will call deforestation. Replace with a pilot sample's numbers when you have them.
EXPECTED_P = {"loss": 0.70, "buffer": 0.08, "forest": 0.004, "nonforest": 0.001}
DEFAULT_SAMPLE_SIZE = 2000

# GEDI cells count towards a land class when at least this share of their area is that class.
GEDI_PURITY = 0.8
GEDI_MIN_QF = 1

MAX_PIXELS = 1e11
SEED = 2026
