"""Local analysis of a district run: everything after Earth Engine.

Reads the small tables that ``run_district.py`` saved and writes the estimates, a workbook
and figures. Re-run it any time, for example after interpreting more sample points:

    python run_district.py --from-outputs outputs/gunung_mas_2020_2025
"""

import json
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import pandas as pd

from . import area as A
from . import carbon as Cb
from . import config as C
from . import plotting as P
from .constants import T_90_TWO_SIDED
from .sampling import predicted_se
from .workbook import WorkedExample, build as build_workbook

REF_CLASSES = ["deforestation", "degradation", "stable_forest", "non_forest"]
TMF_NAMES = {1: "deforestation", 2: "degradation", 3: "stable_forest", 4: "non_forest"}


def read_run(folder: Path) -> Dict:
    folder = Path(folder)
    meta = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
    areas = pd.read_csv(folder / "strata_areas.csv")
    key = pd.read_csv(folder / "sample_key.csv")
    sheet_path = folder / "interpretation_sheet.csv"
    sheet = pd.read_csv(sheet_path, dtype={"ref_class": "string"}) if sheet_path.exists() else None
    gedi = pd.read_csv(folder / "gedi_cells.csv") if (folder / "gedi_cells.csv").exists() else None
    loss = pd.read_csv(folder / "annual_loss.csv") if (folder / "annual_loss.csv").exists() else None
    return {"meta": meta, "areas": areas, "key": key, "sheet": sheet, "gedi": gedi,
            "annual_loss": loss}


def stratum_area_map(areas: pd.DataFrame) -> Dict[str, float]:
    return {r.stratum_name: float(r.area_ha) for r in areas.itertuples()}


def design_table(areas: pd.DataFrame, n_h: Dict[str, int],
                 expected_p: Dict[str, float]) -> pd.DataFrame:
    a = stratum_area_map(areas)
    total = sum(a.values())
    rows = []
    for h, ha in a.items():
        rows.append({"stratum": h, "area_ha": ha, "weight": ha / total, "n": n_h.get(h, 0),
                     "expected_p": expected_p[h]})
    df = pd.DataFrame(rows)
    se = predicted_se(a, expected_p, n_h)
    big_p = float((df.weight * df.expected_p).sum())
    df.attrs["predicted_u_pct"] = 100 * T_90_TWO_SIDED * se / big_p
    return df


def interpreted_counts(key: pd.DataFrame, sheet: pd.DataFrame) -> Optional[pd.DataFrame]:
    """Counts from the rows interpreted so far. The sheet is in random order, so any first
    block of rows is a random subsample within every stratum."""
    if sheet is None:
        return None
    done = sheet.dropna(subset=["ref_class"])
    done = done[done.ref_class.str.strip() != ""]
    if done.empty:
        return None
    bad = set(done.ref_class.str.strip()) - set(REF_CLASSES)
    if bad:
        raise ValueError(f"Unknown ref_class values {sorted(bad)}; use {REF_CLASSES}.")
    merged = done.merge(key[["plotid", "stratum_name"]], on="plotid", how="left")
    return pd.crosstab(merged.stratum_name, merged.ref_class.str.strip())


def standin_counts(key: pd.DataFrame) -> pd.DataFrame:
    lab = key.tmf_label.map(TMF_NAMES)
    return pd.crosstab(key.stratum_name, lab)


def gedi_classes(gedi: pd.DataFrame, purity: float) -> pd.DataFrame:
    """AGB by land class from cells that are at least ``purity`` that class."""
    gedi = gedi.copy()
    gedi["frac_forest"] = gedi.frac_undisturbed + gedi.frac_degraded
    groups = {
        "forest (TMF undisturbed + degraded)": "frac_forest",
        "undisturbed forest": "frac_undisturbed",
        "degraded forest": "frac_degraded",
        "deforested land (post-deforestation)": "frac_deforested",
    }
    rows = []
    for name, col in groups.items():
        cells = gedi[gedi[col] >= purity]
        if len(cells) < 2:
            rows.append({"class": name, "n_cells": len(cells)})
            continue
        r = Cb.class_mean_agb(cells)
        rows.append({"class": name, "mean_agb": r["mean"], "se": r["se"],
                     "sampling_se": r["sampling_se"], "model_se": r["model_se"],
                     "n_cells": r["n_cells"], "median_cell_pe_pct": float(
                         (100 * cells.SE / cells.MU.replace(0, np.nan)).median())})
    return pd.DataFrame(rows)


def analyse(folder: Path, purity: float = C.GEDI_PURITY) -> Dict:
    folder = Path(folder)
    run = read_run(folder)
    meta, areas, key = run["meta"], run["areas"], run["key"]
    a = stratum_area_map(areas)
    map_loss = a["loss"]
    out: Dict = {"district": meta["district_label"], "period": meta["period"],
                 "strata_ha": a, "map_loss_ha": map_loss}

    n_h = key.stratum_name.value_counts().to_dict()
    design = design_table(areas, n_h, meta["expected_p"])
    design.to_csv(folder / "design.csv", index=False)
    out["sample_n"] = n_h
    out["predicted_u_pct"] = design.attrs["predicted_u_pct"]

    estimates = {}
    counts_tmf = standin_counts(key)
    estimates["standin_tmf"] = A.estimate_area(a, counts_tmf, "deforestation",
                                               map_area_ha=map_loss)
    acc = A.accuracy(a, counts_tmf, {"loss": "deforestation"})
    out["standin_users_accuracy_loss"] = acc.iloc[0].to_dict()
    counts_ref = interpreted_counts(key, run["sheet"])
    if counts_ref is not None:
        estimates["interpreted"] = A.estimate_area(a, counts_ref, "deforestation",
                                                   map_area_ha=map_loss)
        out["interpreted_points"] = int(counts_ref.values.sum())
        out["interpreted_counts"] = counts_ref.to_dict()
    out["estimates"] = {k: v.as_dict() for k, v in estimates.items()}

    stock = None
    if run["gedi"] is not None:
        gc = gedi_classes(run["gedi"], purity)
        gc.to_csv(folder / "gedi_classes.csv", index=False)
        out["gedi_classes"] = gc.to_dict(orient="records")
        f = gc[gc["class"].str.startswith("forest")].iloc[0]
        p = gc[gc["class"].str.startswith("deforested")].iloc[0]
        if pd.notna(f.get("mean_agb")) and pd.notna(p.get("mean_agb")):
            stock = Cb.stock_change(f.mean_agb, f.se, p.mean_agb, p.se)
            out["stock_change"] = stock.as_dict()
            out["stock_change_mc"] = Cb.monte_carlo_stock_change(
                f.mean_agb, f.se, p.mean_agb, p.se, r_sd=0.05, cf_sd=0.01)

    use = "interpreted" if "interpreted" in estimates else "standin_tmf"
    counts = counts_ref if use == "interpreted" else counts_tmf
    if stock is not None:
        years = meta["period"][1] - meta["period"][0] + 1
        est = estimates[use]
        out["emissions"] = {
            "based_on": use,
            "period_tco2e": est.area_ha * stock.delta,
            "per_year_tco2e": est.area_ha * stock.delta / years,
        }
        ex = WorkedExample(
            title=f"{meta['district_label']}, {meta['period'][0]}-{meta['period'][1]} "
                  f"({'interpreted sample' if use == 'interpreted' else 'TMF stand-in labels'})",
            strata=list(a), stratum_area_ha=a,
            n_h={h: int(counts.loc[h].sum()) if h in counts.index else 0 for h in a},
            n_deforestation={h: int(counts.loc[h].get("deforestation", 0))
                             if h in counts.index else 0 for h in a},
            map_loss_stratum="loss", agb_forest=float(f.mean_agb),
            agb_forest_se=float(f.se), agb_post=float(p.mean_agb), agb_post_se=float(p.se),
            period_years=years,
            source_note=("Strata areas: Hansen GFC v1.13 on Earth Engine. Sample labels: "
                         + ("visual interpretation." if use == "interpreted" else
                            "JRC TMF used as a STAND-IN for visual interpretation, to show "
                            "the calculation only.")
                         + " Biomass: GEDI L4B v2.1 1 km cells; root-to-shoot 0.37 and "
                         "carbon fraction 0.47 are IPCC defaults."))
        build_workbook(ex, str(folder / "calculation_workbook.xlsx"))

    (folder / "results.json").write_text(json.dumps(out, indent=2, default=float),
                                         encoding="utf-8")
    write_summary(folder, out)
    figures(folder, run, out)
    return out


def _fmt(x, d=0):
    return f"{x:,.{d}f}"


def write_summary(folder: Path, out: Dict) -> None:
    lines = [f"# {out['district']}, {out['period'][0]}-{out['period'][1]}", ""]
    lines += ["| Stratum | Mapped area (ha) | Sample points |", "|---|---:|---:|"]
    for h, ha in out["strata_ha"].items():
        lines.append(f"| {h} | {_fmt(ha)} | {out['sample_n'].get(h, 0)} |")
    lines += ["", f"Predicted U% for the planned sample: {out['predicted_u_pct']:.1f}%", ""]
    for k, e in out["estimates"].items():
        name = ("Interpreted sample" if k == "interpreted"
                else "TMF stand-in labels (demonstration only, not reference data)")
        lines += [f"## Deforested area: {name}", "",
                  f"- Estimate: {_fmt(e['area_ha'])} ha (90% CI {_fmt(e['ci90_low_ha'])} to "
                  f"{_fmt(e['ci90_high_ha'])})",
                  f"- U%: {e['uncertainty_pct']:.1f}%, inflation factor if monitored: "
                  f"{e['inflation_factor']:.3f}",
                  f"- Map pixel count of the loss stratum: {_fmt(e['map_area_ha'])} ha", ""]
    if "stock_change" in out:
        s = out["stock_change"]
        lines += ["## Carbon stock change (above + belowground tree biomass)", "",
                  f"- Forest {s['c_forest']:.0f}, after deforestation {s['c_post']:.0f}, "
                  f"change {s['delta']:.0f} t CO2e/ha (U% {s['uncertainty_pct']:.1f}%, "
                  f"DF {s['discount_factor']:.3f})", ""]
    if "emissions" in out:
        e = out["emissions"]
        lines += [f"Emissions, central ({e['based_on']}): {_fmt(e['period_tco2e'])} t CO2e over "
                  f"the period, {_fmt(e['per_year_tco2e'])} t CO2e per year.", ""]
    (folder / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def figures(folder: Path, run: Dict, out: Dict) -> None:
    import matplotlib.pyplot as plt
    P.style()
    figdir = folder / "figures"
    figdir.mkdir(exist_ok=True)
    loss = run["annual_loss"]
    if loss is not None and len(loss):
        fig, ax = plt.subplots(figsize=(6.4, 3.4))
        ax.bar(loss.year, loss.area_ha / 1000, color=P.SERIES[0], width=0.7)
        for x, y in zip(loss.year, loss.area_ha / 1000):
            ax.text(x, y, f"{y:,.1f}", ha="center", va="bottom", fontsize=8.5, color=P.INK)
        ax.set_ylabel("Thousand ha")
        ax.set_title(f"Hansen tree cover loss in forest, {out['district']}")
        ax.grid(axis="x", visible=False)
        fig.savefig(figdir / "annual_loss.png")
        plt.close(fig)
    if out["estimates"]:
        fig, ax = plt.subplots(figsize=(6.8, 2.6 + 0.4 * len(out["estimates"])))
        labels, y = [], 0
        ax.axvline(out["map_loss_ha"] / 1000, color=P.SERIES[1], lw=1.6)
        ax.text(out["map_loss_ha"] / 1000, len(out["estimates"]) - 0.4,
                " map pixel count", color=P.INK, fontsize=9)
        for k, e in out["estimates"].items():
            ax.errorbar(e["area_ha"] / 1000, y,
                        xerr=[[(e["area_ha"] - e["ci90_low_ha"]) / 1000],
                              [(e["ci90_high_ha"] - e["area_ha"]) / 1000]],
                        fmt="o", color=P.SERIES[0], ms=7, capsize=4, lw=2)
            labels.append("Interpreted sample" if k == "interpreted" else "TMF stand-in labels")
            y += 1
        ax.set_yticks(range(len(labels)), labels)
        ax.set_ylim(-0.6, len(labels) - 0.2)
        ax.set_xlabel("Deforested area, thousand ha, with 90% CI")
        ax.set_title("Sample-based estimate against the map count")
        fig.savefig(figdir / "estimate_vs_map.png")
        plt.close(fig)
    gedi = run["gedi"]
    if gedi is not None and len(gedi):
        g = gedi.copy()
        g["frac_forest"] = g.frac_undisturbed + g.frac_degraded
        fig, ax = plt.subplots(figsize=(6.8, 3.6))
        bins = np.linspace(0, max(1.0, float(g.MU.quantile(0.995))), 50)
        for col, name, c in [("frac_forest", "Forest cells", P.SERIES[2]),
                             ("frac_deforested", "Deforested-land cells", P.SERIES[1])]:
            sel = g[g[col] >= C.GEDI_PURITY].MU
            if len(sel):
                ax.hist(sel, bins=bins, color=c, alpha=0.75, label=f"{name} (n = {len(sel)})",
                        edgecolor="white", linewidth=0.4)
        ax.set_xlabel("GEDI L4B mean aboveground biomass, Mg/ha (1 km cells)")
        ax.set_ylabel("Cells")
        ax.set_title(f"Biomass of cells that are at least {C.GEDI_PURITY:.0%} one class")
        ax.legend()
        fig.savefig(figdir / "gedi_agb.png")
        plt.close(fig)
