import json

import pandas as pd
import pytest

from reddcalc.district import analyse
from tests.synthetic import make_run


def test_analyse_standin(tmp_path):
    folder = make_run(tmp_path / "run")
    out = analyse(folder)
    e = out["estimates"]["standin_tmf"]
    assert 15_000 < e["area_ha"] < 40_000
    assert (folder / "calculation_workbook.xlsx").exists()
    assert (folder / "figures" / "estimate_vs_map.png").exists()
    assert "stock_change" in out and out["stock_change"]["delta"] > 0
    json.loads((folder / "results.json").read_text())


def test_partial_interpretation_is_used(tmp_path):
    folder = make_run(tmp_path / "run")
    key = pd.read_csv(folder / "sample_key.csv")
    sheet = pd.read_csv(folder / "interpretation_sheet.csv", dtype=str)
    first = key.head(400)
    lab = first.tmf_label.map({1: "deforestation", 3: "stable_forest", 4: "non_forest"})
    sheet.loc[:399, "ref_class"] = lab.values
    sheet.to_csv(folder / "interpretation_sheet.csv", index=False)
    out = analyse(folder)
    assert out["interpreted_points"] == 400
    assert out["emissions"]["based_on"] == "interpreted"


def test_unknown_class_rejected(tmp_path):
    folder = make_run(tmp_path / "run")
    sheet = pd.read_csv(folder / "interpretation_sheet.csv", dtype=str)
    sheet.loc[0, "ref_class"] = "maybe"
    sheet.to_csv(folder / "interpretation_sheet.csv", index=False)
    with pytest.raises(ValueError):
        analyse(folder)
