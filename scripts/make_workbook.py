"""Write the illustrative calculation workbook: python scripts/make_workbook.py [path]"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from reddcalc.workbook import ILLUSTRATIVE, build  # noqa: E402

path = sys.argv[1] if len(sys.argv) > 1 else "examples/illustrative_calculation_workbook.xlsx"
Path(path).parent.mkdir(parents=True, exist_ok=True)
build(ILLUSTRATIVE, path)
print(f"Wrote {path}")
