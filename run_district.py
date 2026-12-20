"""Run the district case study.

    pip install -r requirements.txt
    earthengine authenticate                     # first time only
    python run_district.py --project YOUR-EE-PROJECT
    python run_district.py --from-outputs outputs/gunung_mas_2020_2025   # local part only

Earth Engine builds the sampling strata from Hansen loss, sums their areas, draws the
stratified sample, labels it with JRC TMF as a stand-in, and samples GEDI L4B biomass.
Everything else happens locally in ``reddcalc.district``.
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from reddcalc import config as C
from reddcalc.district import analyse
from reddcalc.sampling import allocate


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", help="Google Cloud project registered for Earth Engine")
    ap.add_argument("--district", default=C.DEFAULT_DISTRICT, choices=sorted(C.DISTRICTS))
    ap.add_argument("--start", type=int, default=C.PERIOD_START)
    ap.add_argument("--end", type=int, default=C.PERIOD_END)
    ap.add_argument("--canopy", type=int, default=C.FOREST_CANOPY_PCT)
    ap.add_argument("--buffer-pixels", type=int, default=C.BUFFER_PIXELS)
    ap.add_argument("--n", type=int, default=C.DEFAULT_SAMPLE_SIZE,
                    help="total sample points (Neyman allocation from config.EXPECTED_P)")
    ap.add_argument("--seed", type=int, default=C.SEED)
    ap.add_argument("--out", default="outputs")
    ap.add_argument("--from-outputs", help="skip Earth Engine; re-analyse this folder")
    return ap.parse_args(argv)


def run_ee(args) -> Path:
    import ee

    from reddcalc import ee_district as E

    ee.Initialize(project=args.project)
    folder = Path(args.out) / f"{args.district}_{args.start}_{args.end}"
    folder.mkdir(parents=True, exist_ok=True)
    region = E.district(args.district)
    proj_info = E.hansen_projection().getInfo()
    strata = E.strata_image(args.start, args.end, args.canopy, args.buffer_pixels)

    print("Stratum areas ...", flush=True)
    raw = E.stratum_areas(strata, region, proj_info)
    areas = pd.DataFrame([{"stratum": k, "stratum_name": C.STRATA[k], "area_ha": v}
                          for k, v in sorted(raw.items())])
    areas.to_csv(folder / "strata_areas.csv", index=False)

    print("Annual loss ...", flush=True)
    loss = E.annual_loss(args.start, args.end, args.canopy, region, proj_info)
    pd.DataFrame(sorted(loss.items()), columns=["year", "area_ha"]).to_csv(
        folder / "annual_loss.csv", index=False)

    a = dict(zip(areas.stratum_name, areas.area_ha))
    n_named = allocate(a, args.n, method="neyman", expected_p=C.EXPECTED_P)
    n_codes = {k: n_named[name] for k, name in C.STRATA.items() if name in n_named}
    print(f"Sample {n_named} ...", flush=True)
    pts = E.sample_points(strata, E.tmf_label(args.start, args.end), region, n_codes, args.seed)
    write_sample(pts, folder, args.seed)

    print("GEDI biomass cells ...", flush=True)
    E.gedi_cells(region, args.start, C.GEDI_MIN_QF).to_csv(folder / "gedi_cells.csv",
                                                          index=False)
    print("Preview map ...", flush=True)
    try:
        E.strata_preview(E.strata_image(args.start, args.end, args.canopy, args.buffer_pixels,
                                        on_grid=False), region, folder / "figures" / "strata.png")
    except Exception as exc:  # a preview is optional
        print(f"Preview skipped: {exc}")

    meta = {
        "district": args.district, "district_label": C.DISTRICTS[args.district]["label"],
        "period": [args.start, args.end], "canopy_pct": args.canopy,
        "buffer_pixels": args.buffer_pixels, "expected_p": C.EXPECTED_P,
        "n_planned": n_named, "seed": args.seed,
        "datasets": {"hansen": C.HANSEN_ID, "tmf": C.TMF_ID, "gedi": C.GEDI_ID,
                     "boundaries": C.BOUNDARIES_ID},
        "grid": proj_info, "run_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (folder / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return folder


def write_sample(pts: pd.DataFrame, folder: Path, seed: int) -> None:
    """Two files: the key (with strata and the TMF stand-in label), and a blind sheet for
    interpreters in random order, with only coordinates and empty answer columns."""
    pts = pts.copy()
    rng = np.random.default_rng(seed)
    pts = pts.iloc[rng.permutation(len(pts))].reset_index(drop=True)
    pts.insert(0, "plotid", np.arange(1, len(pts) + 1))
    pts["stratum_name"] = pts.stratum.map(C.STRATA)
    pts["lon"], pts["lat"] = pts.lon.round(6), pts.lat.round(6)
    pts[["plotid", "stratum", "stratum_name", "tmf_label", "hansen_lossyear", "lon", "lat"]] \
        .to_csv(folder / "sample_key.csv", index=False)
    sheet = pts[["plotid", "lon", "lat"]].copy()
    for col in ("ref_class", "ref_year", "interpreter", "confidence", "notes"):
        sheet[col] = ""
    path = folder / "interpretation_sheet.csv"
    if path.exists():
        path = folder / "interpretation_sheet_new.csv"
        print("interpretation_sheet.csv already exists and may hold your answers, so the new "
              f"blank sheet was written to {path.name}. Its plot ids follow the new sample_key.")
    sheet.to_csv(path, index=False)


def main(argv=None):
    args = parse_args(argv)
    if args.from_outputs:
        folder = Path(args.from_outputs)
    else:
        if not args.project:
            sys.exit("--project is required for an Earth Engine run")
        folder = run_ee(args)
    out = analyse(folder)
    print((folder / "summary.md").read_text(encoding="utf-8"))
    print(f"Outputs in {folder}")
    return out


if __name__ == "__main__":
    main()
