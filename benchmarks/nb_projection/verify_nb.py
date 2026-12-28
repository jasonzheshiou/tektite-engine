#!/usr/bin/env python
"""Recalculate NB_projection.xlsx headless (LibreOffice) and check EVERY formula
cell in 5_Projection plus the Summary/Sensitivity metrics against the python key.
Exits non-zero on any mismatch beyond 1e-9 relative."""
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
WB = HERE / "NB_projection.xlsx"
DATA = HERE / "data"
TOL = 1e-9

KEYCOLS = ["t", "age", "Index", "SA_pp", "Prem_pp", "Lapse", "qx", "PartRate",
           "Full_in", "Part_in", "Claims", "Full_out", "Part_out", "SA_pol",
           "Premiums", "ClaimCost", "Commission", "Expenses", "PBT", "DF", "PV", "CumPV"]


def recalc() -> Path:
    out = Path(tempfile.mkdtemp(prefix="nbrec_"))
    prof = tempfile.mkdtemp(prefix="nbprof_")
    subprocess.run(["soffice", "--headless", f"-env:UserInstallation=file://{prof}",
                    "--convert-to", "xlsx", "--outdir", str(out), str(WB)],
                   check=True, capture_output=True, timeout=600)
    return out / WB.name


def close(got, want) -> bool:
    if want is None or (isinstance(want, float) and np.isnan(want)):
        return got is None
    if got is None:
        return False
    if isinstance(want, str):
        return str(got) == want
    if isinstance(got, str):
        return False
    return abs(got - want) <= TOL * max(1.0, abs(want))


def main() -> None:
    print("recalculating with LibreOffice ...")
    rc = recalc()
    wb = load_workbook(rc, data_only=True)
    key = pd.read_csv(DATA / "nb_answer_key.csv")
    meta = json.loads((DATA / "nb_meta.json").read_text())
    first, last = meta["first_row"], meta["last_row"]

    pj = wb["5_Projection"]
    checks = fails = 0
    for i, t in enumerate(range(1, meta["term"] + 1)):
        r = first + i
        for j, col in enumerate(KEYCOLS, start=1):
            checks += 1
            got = pj.cell(r, j).value
            want = key.iloc[i][col]
            if isinstance(want, (int, np.integer)):
                want = float(want)
            if not close(got if not isinstance(got, str) else got, float(want) if not isinstance(want, str) else want):
                fails += 1
                if fails <= 10:
                    print(f"  FAIL {col} t={t}: got {got!r} want {want!r}")

    # summary oracle
    df_ = key["DF"]
    su = wb["6_Summary"]
    want_sum = {
        "B2": (key["Premiums"] * df_).sum(), "B3": (key["ClaimCost"] * df_).sum(),
        "B4": (key["Commission"] * df_).sum(), "B5": (key["Expenses"] * df_).sum(),
        "B6": key["PV"].sum(), "B7": key["PV"].sum() / (key["Premiums"] * df_).sum(),
        "B8": float(int((key["CumPV"] < 0).sum()) + 1),
        "B9": key.iloc[-1]["Full_out"] + key.iloc[-1]["Part_out"],
    }
    for cell, want in want_sum.items():
        checks += 1
        if not close(su[cell].value, float(want)):
            fails += 1
            print(f"  FAIL Summary {cell}: got {su[cell].value!r} want {float(want)!r}")

    se = wb["7_Sensitivity"]
    for i, r in zip(range(3, 6), (0.05, 0.06, 0.07)):
        checks += 1
        want = float((key["PBT"] / (1 + r) ** key["t"]).sum())
        if not close(se.cell(i, 2).value, want):
            fails += 1
            print(f"  FAIL Sensitivity r={r}: got {se.cell(i, 2).value!r} want {want!r}")

    # errors anywhere on the visible tabs
    errs = [(s.title, c.coordinate, c.value)
            for s in wb.worksheets if not s.title.startswith("AnswerKey")
            for row in s.iter_rows() for c in row
            if isinstance(c.value, str) and c.value.startswith("#")]
    print(f"checks: {checks} | FAIL: {fails} | formula-error cells: {len(errs)}")
    for e in errs[:8]:
        print("   ", e)
    sys.exit(1 if fails or errs else 0)


if __name__ == "__main__":
    main()
