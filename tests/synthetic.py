"""A fake district run folder, shaped like the files run_district.py saves."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from reddcalc import config as C
from reddcalc.simulate import DEFAULT_SCENARIO


def make_run(folder: Path, seed: int = 0, with_gedi: bool = True) -> Path:
    rng = np.random.default_rng(seed)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    scn = DEFAULT_SCENARIO
    codes = {v: k for k, v in C.STRATA.items()}
    pd.DataFrame([{"stratum": codes[h], "stratum_name": h, "area_ha": a}
                  for h, a in scn.stratum_areas.items()]).to_csv(folder / "strata_areas.csv",
                                                                 index=False)
    pd.DataFrame({"year": range(2020, 2026), "area_ha": [5000.0] * 6}).to_csv(
        folder / "annual_loss.csv", index=False)
    n_h = {"loss": 300, "buffer": 230, "forest": 680, "nonforest": 290}
    rows = []
    for h, n in n_h.items():
        defo = rng.random(n) < scn.true_p[h]
        for d in defo:
            rows.append({"stratum": codes[h], "stratum_name": h,
                         "tmf_label": 1 if d else (3 if h != "nonforest" else 4),
                         "hansen_lossyear": 22 if h == "loss" else 0,
                         "lon": 113.5 + rng.random(), "lat": -1.0 - rng.random()})
    key = pd.DataFrame(rows).sample(frac=1, random_state=seed).reset_index(drop=True)
    key.insert(0, "plotid", np.arange(1, len(key) + 1))
    key.to_csv(folder / "sample_key.csv", index=False)
    sheet = key[["plotid", "lon", "lat"]].copy()
    for col in ("ref_class", "ref_year", "interpreter", "confidence", "notes"):
        sheet[col] = ""
    sheet.to_csv(folder / "interpretation_sheet.csv", index=False)
    if with_gedi:
        n = 400
        frac_f = np.r_[rng.uniform(0.85, 1, 250), rng.uniform(0, 0.1, 150)]
        frac_d = np.r_[np.zeros(250), rng.uniform(0.85, 1, 150)]
        mu = np.where(frac_f > 0.5, rng.normal(260, 40, n), rng.normal(45, 15, n)).clip(1)
        pd.DataFrame({"MU": mu, "SE": mu * 0.12, "QF": 2, "frac_undisturbed": frac_f * 0.7,
                      "frac_degraded": frac_f * 0.3, "frac_deforested": frac_d,
                      "frac_regrowth": 0.0}).to_csv(folder / "gedi_cells.csv", index=False)
    meta = {"district": "synthetic", "district_label": "Synthetic district",
            "period": [2020, 2025], "expected_p": C.EXPECTED_P}
    (folder / "metadata.json").write_text(json.dumps(meta), encoding="utf-8")
    return folder
