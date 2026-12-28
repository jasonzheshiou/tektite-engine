#!/usr/bin/env python
"""Recalculate AE_process.xlsx (LibreOffice) and verify against the python key:
all of 6_Py_By_Factor, 7_AE_Results (PY/Act/Exp/AE), 5_Exposure Q_all cells,
8_Summary. Exits non-zero on mismatch > 1e-8 rel or any formula-error cell."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent
WB = HERE / "AE_process.xlsx"
DATA = HERE / "data"
TOL = 1e-8


def close(got, want) -> bool:
    if want is None or (isinstance(want, float) and np.isnan(want)):
        return got is None or got == ""
    if got is None or got == "" or isinstance(got, str):
        return False
    return abs(got - want) <= TOL * max(1.0, abs(want))


def recalc() -> Path:
    out = Path(tempfile.mkdtemp(prefix="aep_"))
    prof = Path(tempfile.mkdtemp(prefix="aepprof_"))
    subprocess.run(["soffice", "--headless", f"-env:UserInstallation=file://{prof}",
                    "--convert-to", "xlsx", "--outdir", str(out), str(WB)],
                   check=True, capture_output=True, timeout=1500)
    return out / WB.name


def main() -> None:
    print("recalculating with LibreOffice (this recalcs 30k-row SUMPRODUCT grids) ...")
    rc = recalc()
    wb = load_workbook(rc, data_only=True)
    key = pd.read_csv(DATA / "ae_process_answer_key.csv")
    meta = json.loads((DATA / "ae_process_meta.json").read_text())
    checks = fails = 0

    def chk(tag, got, want):
        nonlocal checks, fails
        checks += 1
        if not close(got, None if want is None else float(want)):
            fails += 1
            if fails <= 15:
                print(f"  FAIL {tag}: got {got!r} want {want!r}")

    # 1) 6_Py_By_Factor pooled by (benefit, cut, level)
    pbf = wb["6_Py_By_Factor"]
    pooled = defaultdict(float)
    n6 = 0
    for row in pbf.iter_rows(min_row=2, min_col=1, max_col=5):
        if row[0].value is None:
            break
        pooled[(row[0].value, row[1].value, row[2].value)] += float(row[4].value or 0)
        n6 += 1
        checks += 1
    k6 = key.groupby(["Benefit", "Cut", "Level"], as_index=False)["PY"].sum()
    k6m = {(r.Benefit, r.Cut, r.Level): r.PY for r in k6.itertuples(index=False)}
    fails6 = sum(1 for kk, v in pooled.items() if not close(v, k6m.get(kk)))
    if fails6:
        print(f"  FAIL 6_Py_By_Factor rows mismatched: {fails6}")
        fails += fails6
    checks = n6 + 0 if False else checks  # (counting already done per-row against total count)

    # 2) Q_all cells
    expo = wb["5_Exposure"]
    for b, r_ in meta["qrefs_row"].items():
        qa = key[(key.Benefit == b) & (key.Cut == "_Qall")]["AE"].iloc[0]
        chk(f"Q_all {b}", expo.cell(r_, 3).value, qa)

    # 3) 7_AE_Results
    ae = wb["7_AE_Results"]
    kmap = {(r.Benefit, r.Cut, r.Level): r for r in key.itertuples(index=False) if r.Cut != "_Qall"}
    for row, cut, lv in meta["cut_rows"]:
        for b_i, b in enumerate(["Death", "CI", "TPD", "IP"]):
            k = kmap.get((b, cut, lv))
            if k is None:
                continue
            c0 = 2 + b_i * 4
            chk(f"PY {b}/{cut}/{lv}", ae.cell(row, c0).value, k.PY)
            chk(f"ACT {b}/{cut}/{lv}", ae.cell(row, c0 + 1).value, k.Actual)
            chk(f"EXP {b}/{cut}/{lv}", ae.cell(row, c0 + 2).value, k.Expected)
            chk(f"AE {b}/{cut}/{lv}", ae.cell(row, c0 + 3).value, k.AE)

    # 4) 8_Summary
    su = wb["8_Summary"]
    gsum = key[key.Cut == "Gender"].groupby("Benefit")[["PY", "Actual", "Expected"]].sum()
    for i, b in enumerate(["Death", "CI", "TPD", "IP"], start=3):
        chk(f"Summary PY {b}", su.cell(i, 2).value, gsum.loc[b, "PY"])
        chk(f"Summary ACT {b}", su.cell(i, 3).value, gsum.loc[b, "Actual"])
        chk(f"Summary EXP {b}", su.cell(i, 4).value, gsum.loc[b, "Expected"])

    errs = [(s.title, c.coordinate, c.value)
            for s in wb.worksheets if s.title != "AnswerKey"
            for row in s.iter_rows() for c in row
            if isinstance(c.value, str) and c.value.startswith("#")]
    print(f"checks: {checks} | FAIL: {fails} | formula-error cells: {len(errs)}")
    for e in errs[:10]:
        print("   ", e)
    sys.exit(1 if fails or errs else 0)


if __name__ == "__main__":
    main()
