"""An Excel calculation workbook with live formulas, and a check sheet that compares every
formula result with the Python result for the same inputs.

The workbook is meant to be read and audited by someone who does not run Python: every
number on the Area, Carbon and Emissions sheets is a formula that points back to Inputs.
"""

from dataclasses import dataclass
from typing import Dict, List

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from . import area as A
from . import carbon as Cb
from .constants import (CARBON_FRACTION, CO2_PER_C, ROOT_TO_SHOOT_TROPICAL_RAINFOREST,
                        T_66_67_ONE_SIDED, T_90_TWO_SIDED, UNCERTAINTY_THRESHOLD_PCT)


@dataclass
class WorkedExample:
    title: str
    strata: List[str]
    stratum_area_ha: Dict[str, float]
    n_h: Dict[str, int]
    n_deforestation: Dict[str, int]
    map_loss_stratum: str
    agb_forest: float
    agb_forest_se: float
    agb_post: float
    agb_post_se: float
    period_years: int
    source_note: str = ""


ILLUSTRATIVE = WorkedExample(
    title="Illustrative worked example (made-up sample counts and biomass values)",
    strata=["loss", "buffer", "forest", "nonforest"],
    stratum_area_ha={"loss": 30_000, "buffer": 40_000, "forest": 500_000, "nonforest": 430_000},
    n_h={"loss": 300, "buffer": 230, "forest": 680, "nonforest": 290},
    n_deforestation={"loss": 207, "buffer": 20, "forest": 3, "nonforest": 0},
    map_loss_stratum="loss",
    agb_forest=280.0, agb_forest_se=25.0, agb_post=40.0, agb_post_se=12.0,
    period_years=6,
    source_note=("All inputs are illustrative. Replace them with the strata areas, the "
                 "interpreted sample and the biomass estimates from your own run."),
)

BOLD = Font(bold=True)
INPUT_FILL = PatternFill("solid", fgColor="FFF4D6")
HEAD_FILL = PatternFill("solid", fgColor="E8EEF7")


def python_results(ex: WorkedExample) -> Dict[str, float]:
    import pandas as pd
    counts = pd.DataFrame(
        {"deforestation": [ex.n_deforestation[h] for h in ex.strata],
         "other": [ex.n_h[h] - ex.n_deforestation[h] for h in ex.strata]}, index=ex.strata)
    est = A.estimate_area(ex.stratum_area_ha, counts, "deforestation",
                          map_area_ha=ex.stratum_area_ha[ex.map_loss_stratum])
    sc = Cb.stock_change(ex.agb_forest, ex.agb_forest_se, ex.agb_post, ex.agb_post_se)
    return {
        "proportion": est.proportion, "proportion_se": est.proportion_se,
        "area_ha": est.area_ha, "area_se_ha": est.area_se_ha,
        "ci90_low_ha": est.ci90_low_ha, "ci90_high_ha": est.ci90_high_ha,
        "area_u_pct": est.uncertainty_pct, "inflation_factor": est.inflation_factor,
        "inflated_area_ha": est.inflated_area_ha,
        "c_forest": sc.c_forest, "c_post": sc.c_post, "delta_c": sc.delta,
        "delta_c_u_pct": sc.uncertainty_pct, "discount_factor": sc.discount_factor,
        "delta_c_discounted": sc.delta_discounted,
        "emissions_period_tco2e": est.area_ha * sc.delta,
        "emissions_per_year_tco2e": est.area_ha * sc.delta / ex.period_years,
        "emissions_conservative_monitoring_tco2e": est.inflated_area_ha * sc.delta_discounted,
    }


def _head(ws, row, values):
    for j, v in enumerate(values, start=1):
        c = ws.cell(row=row, column=j, value=v)
        c.font, c.fill = BOLD, HEAD_FILL


def build(ex: WorkedExample, path: str) -> Dict[str, str]:
    """Write the workbook. Returns {result name: 'Sheet!Cell'} for the check sheet."""
    wb = Workbook()
    ws0 = wb.active
    ws0.title = "Read me"
    lines = [
        ex.title,
        "",
        "Stratified estimate of deforested area, carbon stock change and conservative "
        "adjustments, following the logic of Verra VMD0055 (v1.1 equation numbers).",
        "Independent re-implementation for learning and testing. Not a Verra tool, not "
        "approved by Verra, and not a verified estimate.",
        "",
        "Yellow cells on 'Inputs' are inputs. Every other number is a formula.",
        "Sheet 'Check' compares each formula result with the Python package (reddcalc) "
        "for the same inputs.",
        "",
        ex.source_note,
    ]
    for i, t in enumerate(lines, start=1):
        ws0.cell(row=i, column=1, value=t)
    ws0["A1"].font = Font(bold=True, size=13)
    ws0.column_dimensions["A"].width = 110

    # --- Inputs --------------------------------------------------------------------
    wi = wb.create_sheet("Inputs")
    _head(wi, 1, ["Stratum", "Mapped area (ha)", "Sample points n_h",
                  "Points interpreted as deforestation"])
    first = 2
    for i, h in enumerate(ex.strata):
        r = first + i
        wi.cell(row=r, column=1, value=h)
        for col, val in ((2, ex.stratum_area_ha[h]), (3, ex.n_h[h]),
                         (4, ex.n_deforestation[h])):
            c = wi.cell(row=r, column=col, value=val)
            c.fill = INPUT_FILL
    last = first + len(ex.strata) - 1
    r0 = last + 2
    params = [
        ("t90 (two-sided 90%)", T_90_TWO_SIDED, "t90"),
        ("t66.67 (one-sided)", T_66_67_ONE_SIDED, "t66"),
        ("Uncertainty threshold (%)", UNCERTAINTY_THRESHOLD_PCT, "thr"),
        ("Carbon fraction", CARBON_FRACTION, "cf"),
        ("Root-to-shoot ratio", ROOT_TO_SHOOT_TROPICAL_RAINFOREST, "rs"),
        ("CO2 per C (44/12)", CO2_PER_C, "co2"),
        ("AGB forest, mean (t/ha)", ex.agb_forest, "agbf"),
        ("AGB forest, SE (t/ha)", ex.agb_forest_se, "agbf_se"),
        ("AGB after deforestation, mean (t/ha)", ex.agb_post, "agbp"),
        ("AGB after deforestation, SE (t/ha)", ex.agb_post_se, "agbp_se"),
        ("Reference period (years)", ex.period_years, "years"),
        ("Stratum the map calls deforestation", ex.map_loss_stratum, "mapstr"),
    ]
    ref = {}
    for i, (label, val, key) in enumerate(params):
        r = r0 + i
        wi.cell(row=r, column=1, value=label)
        c = wi.cell(row=r, column=2, value=val)
        c.fill = INPUT_FILL
        ref[key] = f"Inputs!$B${r}"
    wi.column_dimensions["A"].width = 38
    for col in "BCD":
        wi.column_dimensions[col].width = 22

    # --- Area ----------------------------------------------------------------------
    wa = wb.create_sheet("Area")
    _head(wa, 1, ["Stratum", "Weight W_h", "p_h = n_def / n_h", "W_h x p_h",
                  "W_h^2 p_h (1 - p_h) / (n_h - 1)"])
    for i, h in enumerate(ex.strata):
        r, ri = 2 + i, first + i
        wa.cell(row=r, column=1, value=f"=Inputs!A{ri}")
        wa.cell(row=r, column=2, value=f"=Inputs!B{ri}/SUM(Inputs!$B${first}:$B${last})")
        wa.cell(row=r, column=3, value=f"=Inputs!D{ri}/Inputs!C{ri}")
        wa.cell(row=r, column=4, value=f"=B{r}*C{r}")
        wa.cell(row=r, column=5, value=f"=B{r}^2*C{r}*(1-C{r})/(Inputs!C{ri}-1)")
    lr = 1 + len(ex.strata)
    out_rows = [
        ("Total area (ha)", f"=SUM(Inputs!B{first}:B{last})", None),
        ("Deforested proportion p (Eq. 23)", f"=SUM(D2:D{lr})", "proportion"),
        ("SE of p (Eq. 26)", f"=SQRT(SUM(E2:E{lr}))", "proportion_se"),
        ("Deforested area (ha) (Eq. 24)", "=B{tot}*B{p}", "area_ha"),
        ("SE of area (ha) (Eq. 27)", "=B{tot}*B{se}", "area_se_ha"),
        ("90% CI low (ha)", f"=B{{a}}-{ref['t90']}*B{{sea}}", "ci90_low_ha"),
        ("90% CI high (ha)", f"=B{{a}}+{ref['t90']}*B{{sea}}", "ci90_high_ha"),
        ("U% (Eq. 28)", f"=100*{ref['t90']}*B{{sea}}/B{{a}}", "area_u_pct"),
        ("Inflation factor IF (Eq. 29)",
         f"=IF(B{{u}}<={ref['thr']},0,B{{u}}/(100*{ref['t90']})*{ref['t66']})",
         "inflation_factor"),
        ("Inflated area (ha) (Eq. 30)", "=B{a}*(1+B{if_})", "inflated_area_ha"),
        ("Map pixel count of the loss stratum (ha)",
         f"=SUMIF(Inputs!A{first}:A{last},{ref['mapstr']},Inputs!B{first}:B{last})", None),
        ("Map count vs estimate (%)", "=100*(B{map}-B{a})/B{a}", None),
    ]
    start = lr + 2
    rows = {}
    names = ["tot", "p", "se", "a", "sea", "lo", "hi", "u", "if_", "infl", "map", "bias"]
    for k, nm in enumerate(names):
        rows[nm] = start + k
    cells = {}
    for k, (label, formula, key) in enumerate(out_rows):
        r = start + k
        wa.cell(row=r, column=1, value=label).font = BOLD
        wa.cell(row=r, column=2, value=formula.format(**rows))
        if key:
            cells[key] = f"Area!B{r}"
    wa.column_dimensions["A"].width = 44
    for col in "BCDE":
        wa.column_dimensions[col].width = 22

    # --- Carbon --------------------------------------------------------------------
    wc = wb.create_sheet("Carbon")
    k = f"(1+{ref['rs']})*{ref['cf']}*{ref['co2']}"
    crow = [
        ("Biomass to CO2e factor, (1+R) x CF x 44/12", f"={k}", None),
        ("C forest (t CO2e/ha)", f"={ref['agbf']}*B2", "c_forest"),
        ("C after deforestation (t CO2e/ha)", f"={ref['agbp']}*B2", "c_post"),
        ("U(C forest) = t90 x SE", f"={ref['t90']}*{ref['agbf_se']}*B2", None),
        ("U(C post) = t90 x SE", f"={ref['t90']}*{ref['agbp_se']}*B2", None),
        ("Stock change dC (Eq. 3)", "=B3-B4", "delta_c"),
        ("U(dC) (Eq. 4)", "=SQRT(B5^2+B6^2)", None),
        ("U% of dC (Eq. 9)", "=100*B8/B7", "delta_c_u_pct"),
        ("Discount factor DF (Eq. 10-11)",
         f"=IF(B9<={ref['thr']},0,B9*{ref['t66']}/(100*{ref['t90']}))", "discount_factor"),
        ("dC x (1 - DF)", "=B7*(1-B10)", "delta_c_discounted"),
    ]
    _head(wc, 1, ["Quantity", "Value"])
    for i, (label, formula, key) in enumerate(crow):
        r = 2 + i
        wc.cell(row=r, column=1, value=label).font = BOLD
        wc.cell(row=r, column=2, value=formula)
        if key:
            cells[key] = f"Carbon!B{r}"
    wc.column_dimensions["A"].width = 46
    wc.column_dimensions["B"].width = 20

    # --- Emissions -----------------------------------------------------------------
    we = wb.create_sheet("Emissions")
    _head(we, 1, ["Quantity", "Value"])
    a, ia = cells["area_ha"], cells["inflated_area_ha"]
    erow = [
        ("Emissions over the period, central (t CO2e)", f"={a}*Carbon!B7",
         "emissions_period_tco2e"),
        ("Emissions per year, central (t CO2e/yr)", f"=B2/{ref['years']}",
         "emissions_per_year_tco2e"),
        ("If this were monitored project deforestation: inflated area x dC x (1 - DF)",
         f"={ia}*Carbon!B11", "emissions_conservative_monitoring_tco2e"),
    ]
    for i, (label, formula, key) in enumerate(erow):
        r = 2 + i
        we.cell(row=r, column=1, value=label).font = BOLD
        we.cell(row=r, column=2, value=formula)
        cells[key] = f"Emissions!B{r}"
    we.column_dimensions["A"].width = 74
    we.column_dimensions["B"].width = 22

    # --- Check ---------------------------------------------------------------------
    py = python_results(ex)
    wk = wb.create_sheet("Check")
    _head(wk, 1, ["Result", "Workbook formula", "Python (reddcalc)", "Relative difference",
                  "OK?"])
    for i, (key, cell) in enumerate(cells.items()):
        r = 2 + i
        wk.cell(row=r, column=1, value=key)
        wk.cell(row=r, column=2, value=f"={cell}")
        wk.cell(row=r, column=3, value=float(py[key]))
        wk.cell(row=r, column=4, value=f"=IF(C{r}=0,ABS(B{r}),ABS(B{r}-C{r})/ABS(C{r}))")
        wk.cell(row=r, column=5, value=f'=IF(D{r}<1E-9,"PASS","FAIL")')
    rlast = 1 + len(cells)
    wk.cell(row=rlast + 2, column=1, value="All checks").font = BOLD
    wk.cell(row=rlast + 2, column=2,
            value=f'=IF(COUNTIF(E2:E{rlast},"PASS")={len(cells)},"ALL PASS","CHECK FAILED")')
    for col, wdt in zip("ABCDE", (40, 20, 20, 20, 8)):
        wk.column_dimensions[col].width = wdt
    for sheet in (wa, wc, we, wk):
        for row in sheet.iter_rows(min_row=2):
            for c in row[1:]:
                c.number_format = "#,##0.000000"
                c.alignment = Alignment(horizontal="right")
    wb.save(path)
    return cells
