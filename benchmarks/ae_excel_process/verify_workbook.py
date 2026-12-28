#!/usr/bin/env python
"""Recalculate AE_excel_process.xlsx headless with LibreOffice and check every recorded
cut-tab AE cell against the python answer key. Exits non-zero on any mismatch."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent
WB = HERE / "AE_excel_process.xlsx"
DATA = HERE / "data"
TOL = 1e-8


def recalc() -> Path:
    out = Path(tempfile.mkdtemp(prefix="aerec_"))
    env = ["soffice", "--headless", f"-env:UserInstallation=file://{tempfile.mkdtemp(prefix='soprofile_')}",
           "--convert-to", "xlsx", "--outdir", str(out), str(WB)]
    subprocess.run(env, check=True, capture_output=True, timeout=900)
    return out / WB.name


def main() -> int:
    checks = json.loads((DATA / "verify_targets.json").read_text())
    key = pd.read_csv(DATA / "answer_key_ALL.csv")
    key["Year"] = key["Year"].astype(str)
    kmap = {(r.Benefit, r.Cut, r.Level, r.Year): r.AE for r in key.itertuples(index=False)}

    print("recalculating with LibreOffice ...")
    rec = recalc()
    wb = load_workbook(rec, data_only=True)

    n_ok = n_bad = n_nan_ok = 0
    failures = []
    for ch in checks:
        ws = wb[ch["sheet"]]
        got = ws[ch["cell"]].value
        exp = kmap.get((ch["benefit"], ch["cut"], ch["level"], str(ch["year"])))
        if exp is None or (isinstance(exp, float) and np.isnan(exp)):
            if got in ("", None) or (isinstance(got, str) and got.startswith("#")):
                n_nan_ok += 1
            else:
                failures.append((ch, got, "nan"))
        else:
            if isinstance(got, (int, float)) and abs(got - exp) <= max(TOL * abs(exp), 1e-10):
                n_ok += 1
            else:
                failures.append((ch, got, exp))

    err_cells = []
    for ws in wb.worksheets:
        if ws.sheet_state != "visible":
            continue
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and c.value.startswith("#") and len(c.value) <= 9:
                    err_cells.append((ws.title, c.coordinate, c.value))

    print(f"checks: {len(checks)} | pass: {n_ok} | nan-consistent: {n_nan_ok} | FAIL: {len(failures)}")
    for ch, got, exp in failures[:15]:
        print("  FAIL", ch["sheet"], ch["cell"], ch["benefit"], ch["cut"], ch["level"],
              ch["year"], "got", got, "want", exp)
    print(f"error-formula cells on visible tabs: {len(err_cells)}")
    for t in err_cells[:10]:
        print("   ", t)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
