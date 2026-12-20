import shutil
import subprocess

import pytest
from openpyxl import load_workbook

from reddcalc.workbook import ILLUSTRATIVE, build, python_results


def test_workbook_has_formulas(tmp_path):
    path = tmp_path / "wb.xlsx"
    cells = build(ILLUSTRATIVE, str(path))
    wb = load_workbook(path)
    for ref in cells.values():
        sheet, cell = ref.split("!")
        assert str(wb[sheet][cell].value).startswith("="), ref


@pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice not installed")
def test_formulas_match_python(tmp_path):
    src = tmp_path / "wb.xlsx"
    cells = build(ILLUSTRATIVE, str(src))
    out = tmp_path / "calc"
    subprocess.run(["soffice", "--headless", "--calc", "--convert-to", "xlsx", "--outdir",
                    str(out), str(src)], check=True, capture_output=True, timeout=180)
    wb = load_workbook(out / "wb.xlsx", data_only=True)
    py = python_results(ILLUSTRATIVE)
    for key, ref in cells.items():
        sheet, cell = ref.split("!")
        assert wb[sheet][cell].value == pytest.approx(py[key], rel=1e-9), key
