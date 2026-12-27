"""run_workbook.py — the run workbook that does its own arithmetic.

Every figure on the Output sheet is a spreadsheet formula over the landed inputs and
the declared assumption, and every verdict on the Checks sheet is an IF formula. A
spreadsheet engine (LibreOffice, headless) then recalculates the file and this module
reads the results back — so "the pipeline ran" means the workbook computed it, not that
Python printed numbers into cells.

    wb = run_workbook.build(parsed, factor_rows, path)
    figs = run_workbook.recalculate(path)      # → {figure: value calculated by Excel}

Figures are compared against the engine's own Python values by run_checks.py; the
workbook's own IF verdicts are read from the Checks sheet rather than re-judged here.
"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from urllib.parse import quote
from pathlib import Path

import openpyxl

from . import from_abs

TOL_ABS = 0.5          # deaths: half a death is a rounding difference, a mismatch is not
TOL_PCT = 0.0005       # factors and percentages


def _sheet(wb, name, header, rows, widths=None):
    ws = wb.create_sheet(name)
    ws.append(header)
    for r in rows:
        ws.append(list(r))
    ws.freeze_panes = "A2"
    for i, w in enumerate(widths or [], start=1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    return ws


def monthly_hist_rows(path: Path) -> list:
    """Table 4.1 as (year, month, cause, deaths) — the cause label carries down each block."""
    rows = list(openpyxl.load_workbook(path, read_only=True, data_only=True)["Table 4.1"].iter_rows(values_only=True))
    hdr = next(i for i, r in enumerate(rows) if any(str(v or "").strip() == "January" for v in r))
    months = {}
    for j, v in enumerate(rows[hdr]):
        t = str(v or "").strip()
        if t in ("January", "February", "March", "April", "May", "June", "July", "August",
                 "September", "October", "November", "December"):
            months[j] = t
    out, cause = [], ""
    for r in rows[hdr + 1:]:
        a = str(r[0] or "").strip()
        if a.isdigit() and int(a) >= 2000:
            for j, m in months.items():
                if isinstance(r[j], (int, float)):
                    out.append((int(a), m, cause, float(r[j])))
        elif a:
            cause = a
    return out


def build(parsed: dict, factor_rows: list, out_path: Path, expect: dict) -> dict:
    """Write the workbook: real input rows, real formulas, no pre-cooked answers."""
    root = Path(parsed["dir"])
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    hist_w = next((f for f in parsed["files"] if f["name"].startswith("Deaths by week")), None)
    hist_m = next((f for f in parsed["files"] if f["name"].startswith("Deaths by month")), None)
    dash_w = next((f for f in parsed["files"] if "Weekly Dashboard" in f["name"]), None)
    dash_m = next((f for f in parsed["files"] if "Monthly Dashboard" in f["name"]), None)
    ranges = {}
    if hist_w:
        cells = from_abs.compute(root / hist_w["name"])
        rows = [(y, wk, cause, v) for (y, wk, cause), v in sorted(cells.items())]
        _sheet(wb, "in weekly hist", ["year", "week", "cause", "deaths"], rows, [8, 7, 22, 10])
        ranges["hist_w"] = f"'in weekly hist'!D2:D{len(rows) + 1}"
        ranges["hist_w_cause"] = f"'in weekly hist'!C2:C{len(rows) + 1}"
    hist_m_rows = monthly_hist_rows(root / hist_m["name"]) if hist_m else []
    if hist_m_rows:
        rows = sorted(hist_m_rows)
        _sheet(wb, "in monthly hist", ["year", "month", "cause", "deaths"], rows, [8, 10, 30, 10])
        ranges["hist_m"] = f"'in monthly hist'!D2:D{len(rows) + 1}"
        ranges["hist_m_cause"] = f"'in monthly hist'!C2:C{len(rows) + 1}"
    if dash_w:
        cubes, _ = from_abs.dash_cube(root / dash_w["name"], "Table 1.1")
        year = sorted(cubes)[-1]
        rows = [(s, a, c, v) for (s, a, c), v in sorted(cubes[year].items())]
        _sheet(wb, "in weekly dash", ["sex", "age group", "week ending", "deaths"], rows, [10, 12, 13, 10])
        ranges["dash_w"] = f"'in weekly dash'!D2:D{len(rows) + 1}"
        ranges["dash_w_sex"] = f"'in weekly dash'!A2:A{len(rows) + 1}"
        ranges["dash_w_col"] = f"'in weekly dash'!C2:C{len(rows) + 1}"
    if dash_m:
        cubes, _ = from_abs.dash_cube(root / dash_m["name"], "Table 2.1")
        year = sorted(cubes)[-1]
        rows = [(s, a, c, v) for (s, a, c), v in sorted(cubes[year].items())]
        _sheet(wb, "in monthly dash", ["sex", "age group", "month", "deaths"], rows, [10, 12, 10, 10])
        ranges["dash_m"] = f"'in monthly dash'!D2:D{len(rows) + 1}"
        ranges["dash_m_sex"] = f"'in monthly dash'!A2:A{len(rows) + 1}"
        ranges["dash_m_col"] = f"'in monthly dash'!C2:C{len(rows) + 1}"

    _sheet(wb, "Assumptions", ["dev week", "doctor factor", "coroner factor"],
           [(r[0], r[1], r[2]) for r in factor_rows], [10, 15, 15])
    nfac = len(factor_rows) + 1
    ranges["fac_a"] = f"Assumptions!A2:A{nfac}"
    ranges["fac_b"] = f"Assumptions!B2:B{nfac}"
    ranges["fac"] = f"Assumptions!A2:C{nfac}"

    # ── Calc: every one of these is arithmetic the spreadsheet performs ──────────
    calc = wb.create_sheet("Calc")
    calc.column_dimensions["A"].width = 38
    calc.column_dimensions["B"].width = 18
    calc.append(["figure", "calculated here", "how"])
    f = {}

    def line(name, formula, how):
        calc.append([name, formula, how])
        f[name] = f"Calc!B{calc.max_row}"

    all_ranges = [ranges[k] for k in ("hist_w", "hist_m", "dash_w", "dash_m") if k in ranges]
    line("cells read", "=" + "+".join(f"COUNT({r})" for r in all_ranges), "COUNT over every landed column")
    line("lowest cell", "=" + ("MIN(" + ",".join(f"MIN({r})" for r in
         [ranges[k] for k in ("dash_w", "dash_m") if k in ranges]) + ")") if any(k in ranges for k in ("dash_w", "dash_m")) else "=0",
         "MIN over the release-year dashboard cells")
    line("negative cells", "=" + "+".join(f'COUNTIF({r},"<0")' for r in all_ranges), "COUNTIF for anything below zero")
    line("weeks published", f"=SUMPRODUCT(1/COUNTIF({ranges['dash_w_col']},{ranges['dash_w_col']}))"
         if "dash_w_col" in ranges else "=0", "distinct week-ending columns")
    line("months published", f"=SUMPRODUCT(1/COUNTIF({ranges['dash_m_col']},{ranges['dash_m_col']}))"
         if "dash_m_col" in ranges else "=0", "distinct month columns")
    line("deaths release year, Persons", f"=SUMIF({ranges['dash_w_sex']},\"Persons\",{ranges['dash_w']})"
         if "dash_w" in ranges else "=0", "SUMIF on the sex label")
    line("subtotal delta", f"=SUMIF({ranges['dash_w_sex']},\"Males\",{ranges['dash_w']})"
         f"+SUMIF({ranges['dash_w_sex']},\"Females\",{ranges['dash_w']})"
         f"-SUMIF({ranges['dash_w_sex']},\"Persons\",{ranges['dash_w']})"
         if "dash_w" in ranges else "=0", "Males + Females − Persons, from the same column")
    line("cause history deaths", "=" + "+".join(f"SUM({ranges[k]})" for k in ("hist_w", "hist_m") if k in ranges),
         "SUM over both cause histories")
    line("causes in histories", f"=SUMPRODUCT(1/COUNTIF({ranges.get('hist_w_cause', ranges.get('hist_m_cause'))},{ranges.get('hist_w_cause', ranges.get('hist_m_cause'))}))"
         if ("hist_w_cause" in ranges or "hist_m_cause" in ranges) else "=0", "distinct cause labels")
    line("doctor add-back at oldest dev week", f"=(VLOOKUP(MIN({ranges['fac_a']}),{ranges['fac']},2,FALSE)-1)*100",
         "the share of doctor-certified deaths still to arrive, from the declared factors")
    line("doctor factor at latest dev week", f"=VLOOKUP(MAX({ranges['fac_a']}),{ranges['fac']},2,FALSE)",
         "VLOOKUP on the assumption sheet")
    line("coroner factor at latest dev week", f"=VLOOKUP(MAX({ranges['fac_a']}),{ranges['fac']},3,FALSE)",
         "VLOOKUP on the assumption sheet")
    for r in range(2, calc.max_row + 1):
        calc.cell(row=r, column=3).font = openpyxl.styles.Font(color="808080", size=9)

    # ── Output: references only, never a literal ────────────────────────────────
    out = wb.create_sheet("Output")
    out.column_dimensions["A"].width = 38
    out.column_dimensions["B"].width = 18
    out.append(["figure", "value (formula)"])
    outmap = {}
    for name, ref in f.items():
        sheet, cell = ref.split("!")
        out.append([name, f"={sheet}!{cell}"])
        outmap[name] = f"Output!B{out.max_row}"
    out.freeze_panes = "A2"

    # ── Checks: the workbook judges itself — excel figure vs the engine's number ──
    chk = wb.create_sheet("Checks")
    chk.column_dimensions["A"].width = 38
    for col, w in (("B", 16), ("C", 16), ("D", 12)):
        chk.column_dimensions[col].width = w
    chk.append(["figure", "excel calculated", "engine said", "verdict (formula)"])
    verdicts = {}
    for name in f:
        r = chk.max_row + 1
        tol = TOL_PCT if ("factor" in name or "add-back" in name) else TOL_ABS
        got = float(expect[name]) if expect.get(name) is not None else 0.0
        chk.append([name, f"={outmap[name]}", got, f'=IF(ABS(B{r}-C{r})<={tol},"passed","failed")'])
        verdicts[name] = f"D{r}"
    chk.freeze_panes = "A2"

    # ── App figures: what this build's page shows, carried across as values ──────
    app = wb.create_sheet("App figures")
    app.column_dimensions["A"].width = 40
    app.column_dimensions["B"].width = 20
    app.append(["figure shown on the page", "value"])
    for label, value in (expect.get("__app__") or []):
        app.append([label, value])

    wb.save(out_path)
    return {"path": out_path, "ranges": ranges, "calc": f, "output": outmap, "checks": verdicts,
            "figures": list(f.keys()), "formulas": len(f) * 2}


def add_run_checks(path: Path, checks: list) -> dict:
    """Carry every stage verdict the run produced into the workbook itself.

    The Checks sheet judges numbers against Excel; this sheet carries what the run *said* —
    stage, name, verdict and the plain-English sentence a reader sees on screen — so the file
    can be audited without opening the app. Rewritten on every run, never appended to.
    """
    from openpyxl import load_workbook
    wb = load_workbook(path)
    if "Run checks" in wb.sheetnames:
        del wb["Run checks"]
    ws = wb.create_sheet("Run checks")
    ws.column_dimensions["A"].width = 14
    ws.column_dimensions["B"].width = 34
    ws.column_dimensions["C"].width = 10
    ws.column_dimensions["D"].width = 100
    ws.append(["stage", "check", "verdict", "what the run says about it"])
    for c in checks:
        ws.append([str(c.get("stage", "")), str(c.get("k", "")),
                   "passed" if c.get("ok") else "FAILED", str(c.get("t", ""))])
    ws.freeze_panes = "A2"
    wb.save(path)
    # The verdict sheet lives here, in the run workbook. It is deliberately not written into the
    # recalculated copy: measured on this machine, re-saving that copy with openpyxl discards the
    # cached values LibreOffice just computed (10,579 -> None), which is the only evidence that copy
    # carries. So the record says which sheet and which file, and the app repeats it (D-497).
    return {"rows": len(checks),
            "failed": sum(1 for c in checks if not c.get("ok")),
            "sheet": "Run checks", "inRecalculatedCopy": False}


def recalculate(path: Path, root: Path | None = None, timeout: int = 300) -> dict:
    """Let a spreadsheet engine evaluate the workbook, then read its answers back."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        raise RuntimeError("no spreadsheet engine on this machine (soffice not found) — the workbook was written but not recalculated")
    outdir = path.parent / "recalc"
    outdir.mkdir(exist_ok=True)
    # LibreOffice aborts on a profile path containing spaces, so the profile lives in a
    # plain temp dir and the URL is quoted — the workbook itself can sit anywhere.
    profile = Path(tempfile.mkdtemp(prefix="lo_profile_"))
    url = "file://" + quote(str(profile))
    try:
        subprocess.run([soffice, "--headless", "--norestore", f"-env:UserInstallation={url}",
                        "--convert-to", "xlsx", "--outdir", str(outdir), str(path)],
                       check=True, timeout=timeout, capture_output=True)
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    wb = openpyxl.load_workbook(outdir / path.name, data_only=True)
    vals = {}
    for row in wb["Output"].iter_rows(min_row=2, values_only=True):
        if row and row[0] is not None:
            vals[str(row[0])] = row[1]
    verdicts = {}
    for row in wb["Checks"].iter_rows(min_row=2, values_only=True):
        if row and row[0] is not None:
            verdicts[str(row[0])] = str(row[3])
    app = {}
    for row in wb["App figures"].iter_rows(min_row=2, values_only=True):
        if row and row[0] is not None:
            app[str(row[0])] = row[1]
    formulas = 0
    src = openpyxl.load_workbook(path)
    for sheet in src.sheetnames:
        formulas += sum(1 for r in src[sheet].iter_rows() for c in r
                        if isinstance(c.value, str) and c.value.startswith("="))
    try:
        shown = str((outdir / path.name).relative_to(root)) if root else str(outdir / path.name)
    except ValueError:
        shown = str(outdir / path.name)
    return {"values": vals, "verdicts": verdicts, "app": app, "recalculated": shown,
            "formulas": formulas}
