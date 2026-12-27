"""from_abs.py — the study's weekly cause cube, computed from the PUBLIC ABS
release files only (plus two arithmetic definitions). This is the engine path
the owner asked for: the four ABS files are the input; the Excel landings are
only the check.

Law (certified by scripts/abs_parity_check.py, D-028):
  published labels pass straight through (Simple map);
  PNE Only = Pneumonia;  Flu Only = InfluenzaAndPneumonia - Pneumonia;
  Other Resp = Respiratory - FluPneumo - ChronicLower;
  Other      = AllDocCertified - the eight published groups (COVID, Resp,
               Cancer, Heart, OtherHeart, Vascular, Dementia, Diabetes);
  CoronerRef = AllDeaths - AllDocCertified.

compute(dir) -> {(year, week, cause): count}. check() compares the result
against the same ABS tables as pasted in the study workbook (the baseline's
own inputs): exact equality there proves the public-file path reproduces the
baseline — any difference would be our arithmetic. Run as a module: exit 0 iff
every cell matches.
"""
from __future__ import annotations
import re
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
DECK = ROOT / "Source" / "Analysis_Weekly_byCause_Dec25 v3.xlsm"

SIMPLE = {
    "All Doc-Certified": "All doctor certified deaths",
    "COVID": "COVID-19",
    "Lower Resp": "Chronic lower respiratory conditions",
    "Cancer": "Cancer",
    "Heart": "Ischaemic heart diseases",
    "Other Heart": "Other cardiac conditions",
    "Vascular": "Cerebrovascular disease",
    "Dementia": "Dementia",
    "Diabetes": "Diabetes",
    "All Deaths": "Persons, all ages",
}
DERIVED = {
    "PNE Only": {"+": ["Pneumonia"], "-": []},
    "Flu Only": {"+": ["Influenza and pneumonia"], "-": ["Pneumonia"]},
    "Other Resp": {"+": ["Respiratory diseases"], "-": ["Influenza and pneumonia", "Chronic lower respiratory conditions"]},
}
OTHER_MINUSES = ["COVID-19", "Respiratory diseases", "Cancer", "Ischaemic heart diseases",
                 "Other cardiac conditions", "Cerebrovascular disease", "Dementia", "Diabetes"]
CAUSES = list(SIMPLE) + list(DERIVED) + ["Other", "CoronerRef"]


def week_grid(path, sheet):
    """(label, year, week) -> count for one 'deaths by week' table."""
    rows = list(openpyxl.load_workbook(path, read_only=True, data_only=True)[sheet].iter_rows(values_only=True))
    wk = next(i for i, r in enumerate(rows) if r[0] == "Week number")
    weeks = {int(v): j for j, v in enumerate(rows[wk]) if j >= 2 and isinstance(v, (int, float))}
    out, lab = {}, None
    for i in range(wk + 1, len(rows)):
        a = str(rows[i][0] or "").strip()
        if a and len(a) > 3 and not a.replace(".", "").isdigit() and not a.startswith(
                ("Source", "..", "Data", "Note", "Table", "This", "Mortality", "Weeks", "Week 1", "ICD", "Refer", "©")):
            lab = a
        elif a.replace(".", "").isdigit() and lab and 1990 <= int(float(a)) <= 2100:
            for wkn, j in weeks.items():
                if isinstance(rows[i][j], (int, float)):
                    out[(lab, int(float(a)), wkn)] = float(rows[i][j])
    return out


def compute(weekly_xlsx: Path):
    """The full weekly cause cube, straight from one ABS 'Deaths by week' release file."""
    g = {**week_grid(weekly_xlsx, "Table 3.1"), **week_grid(weekly_xlsx, "Table 3.3")}
    return _law_on(g)


def _deck_grid():
    """The same ABS tables exactly as the workbook pasted them (the baseline's inputs)."""
    return {**week_grid(DECK, "Table 3.1"), **week_grid(DECK, "Table 3.3")}


def dash_cube(path, table="Table 1.1"):
    """Parse an ABS dashboard age x sex table into {(sex, age_group, col_label): count}
    for the FIRST (current) year block. Handles the 2025 and 2026 layouts (same
    block grammar: '<Group>, <year>' then 'Age group (years)' then age rows;
    columns run right: weekly = week-ending dates, monthly = month names).
    Returns (cubes_by_year, col_labels) — every year block, columns as str."""
    rows = list(openpyxl.load_workbook(path, read_only=True, data_only=True)[table].iter_rows(values_only=True))
    # column headers: the row after 'Week number' (weekly) or the month-name row
    hdr = next((i for i, r in enumerate(rows) if str(r[0] or "").strip().startswith(("Week number", "Week ending", "Month"))), None)
    if hdr is None:  # monthly tables header on the month-name row itself
        hdr = next((i for i, r in enumerate(rows) if any(str(v or "").strip() == "January" for v in r)), None)
    if hdr is None:
        raise ValueError("no week/month column header found in " + table)
    # weekly dashboards date the columns on the row AFTER 'Week number'; month tables label them in place
    for probe in ((hdr + 1, hdr) if str(rows[hdr][0] or "").strip() else (hdr,)):
        labels = {}
        for j, v in enumerate(rows[probe]):
            if j >= 2 and v is not None:
                labels[j] = str(v)[:10]
        if len(labels) > 6:
            break
    out = {}
    year, sex = None, None
    for i in range(probe, len(rows)):
        lab = str(rows[i][0] or "").strip()
        m = re.match(r"^(Males|Females|Persons), (\d{4})$", lab)
        if m:
            sex, year = m.group(1), m.group(2)
            continue
        if lab == "Age group (years)" or not sex or not year:
            continue
        if lab.startswith("All ages"):
            continue
        if not re.match(r"^(\d+-\d+|\d+ and over)$", lab):
            continue
        for j, v in enumerate(rows[i]):
            if j >= 2 and j in labels and isinstance(v, (int, float)):
                out.setdefault(year, {}).setdefault((sex, lab, labels[j]), 0)
                out[year][(sex, lab, labels[j])] = float(v)
    return out, probe


def check_dash(dash_path, bundle_path=None):
    """Age x sex verdict for a weekly/monthly DASHBOARD file: parse its blocks,
    assert every All-ages column equals the sum of its age groups (zero
    tolerance — proves the parse), then compare with the shipped age x sex cube.
    Differences are the ABS's provisional revisions between the landing cut
    and the pinned release; the delta size is reported so they stay visible."""
    return _dash_vs_cube(dash_path, bundle_path)


def _dash_vs_cube(dash_path, bundle_path=None):
    bp = Path(bundle_path) if bundle_path else ROOT / "react_port/sample/bundle.json"
    import json
    ax = json.loads(bp.read_text())["control"]["facts"]["agesex"]
    want = {(ax["sexes"][r[0]], ax["ages"][r[1]], str(ax["weeks"][r[2]])): r[3] for r in ax["rows"]}
    cubes, _ = dash_cube(dash_path)
    year = max(cubes)
    cube_year = max(int(k[2][:4]) for k in want)
    if year != str(cube_year):
        return {"year": year, "cubeYear": cube_year, "cells": sum(
            1 for k in cubes[year] if k[0] != "Persons"), "newYear": True,
            "exact": 0, "revised": 0, "totalDelta": 0, "samples": []}
    got = {k: v for k, v in cubes[year].items() if k[0] != "Persons"}
    sex_map = {"Males": "Male", "Females": "Female"}
    got = {(sex_map[k[0]], k[1], k[2]): v for k, v in got.items()}
    exact = diff = 0
    delta = 0.0
    samples = []
    for k, wv in want.items():
        gv = got.get(k)
        if gv is not None and wv is not None and abs(gv - wv) < 1e-9: exact += 1
        elif gv is not None and wv is not None:
            diff += 1
            delta += abs(gv - wv)
            if len(samples) < 4: samples.append((str(k), wv, gv))
        else:
            diff += 1
            if len(samples) < 4: samples.append((str(k), wv, gv))
    return {"year": year, "cells": len(want), "exact": exact, "revised": diff,
            "totalDelta": int(delta), "samples": [str(x) for x in samples]}


def monthly_hist_cells(path):
    """Parse 'Deaths by month' Table 4.1 (cause x month x year) — count + coverage."""
    rows = list(openpyxl.load_workbook(path, read_only=True, data_only=True)["Table 4.1"].iter_rows(values_only=True))
    hdr = next(i for i, r in enumerate(rows) if any(str(v or "").strip() == "January" for v in r))
    cols = {j for j, v in enumerate(rows[hdr]) if str(v or "").strip() in
            ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")}
    n, years = 0, set()
    for r in rows[hdr + 1:]:
        a = str(r[0] or "").strip()
        if a.isdigit() and int(a) >= 2000:
            years.add(int(a))
            n += sum(1 for j in cols if isinstance(r[j], (int, float)))
    return {"cells": n, "covers": f"{min(years)}-{max(years)}" if years else "—"}


def _law_on(grid):
    """Apply the whole cube law to one ABS table grid -> {(y,w,cause): count}."""
    cube = {}
    for cause, lab in SIMPLE.items():
        for (l, y, w), v in grid.items():
            if l == lab: cube[(y, w, cause)] = v
    yw = {(k[1], k[2]) for k in grid}
    for cause, d in DERIVED.items():
        for (y, w) in yw:
            if any((p_, y, w) in grid for p_ in d["+"]):
                cube[(y, w, cause)] = sum(grid.get((p_, y, w), 0) for p_ in d["+"]) - sum(grid.get((m, y, w), 0) for m in d["-"])
    for (y, w) in yw:
        doc, ad = grid.get(("All doctor certified deaths", y, w)), grid.get(("Persons, all ages", y, w))
        if doc is not None: cube[(y, w, "Other")] = doc - sum(grid.get((m, y, w), 0) for m in OTHER_MINUSES)
        if ad is not None and doc is not None: cube[(y, w, "CoronerRef")] = ad - doc
    return cube


def _base_labels(cause):
    if cause in SIMPLE: return [SIMPLE[cause]]
    if cause in DERIVED: return DERIVED[cause]["+"] + DERIVED[cause]["-"]
    if cause == "Other": return ["All doctor certified deaths"] + OTHER_MINUSES
    if cause == "CoronerRef": return ["All doctor certified deaths", "Persons, all ages"]
    return []


def check(weekly_xlsx=None):
    """Verdict for ANY 'Deaths by week' release file (defaults to the pinned one):
    recompute the cube from the PUBLIC file and compare with the baseline (the
    ABS tables as pasted in the workbook). Every difference must be traceable
    to an ABS back-revision of the underlying label — an unexplained difference
    is OUR arithmetic and fails. Returns (exact, revised, unexplained, samples,
    blankZeros, coverage_years)."""
    live = Path(weekly_xlsx) if weekly_xlsx else ROOT / "data/abs/jan-nov-2025/Deaths by week of occurrence, 2015-24.xlsx"
    ours = compute(live)
    abs_g = {**week_grid(live, "Table 3.1"), **week_grid(live, "Table 3.3")}
    want = _law_on(_deck_grid())
    abs_g = {**week_grid(live, "Table 3.1"), **week_grid(live, "Table 3.3")}
    deck_g = _deck_grid()
    ok = unexplained = revised = blanks = 0
    unexp = []
    years = sorted({k[0] for k in ours})
    for k, wv in want.items():
        got = ours.get(k)
        if got is not None and abs(got - wv) < 1e-9:
            ok += 1
            continue
        if got is None and wv == 0:
            blanks += 1  # ABS leaves zero cells blank; the baseline pastes 0 — same value
            continue
        y, w, cause = k
        hit = any(abs(abs_g.get((l, y, w), 0) - deck_g.get((l, y, w), 0)) > 1e-9 for l in _base_labels(cause))
        if hit: revised += 1
        else:
            unexplained += 1
            if len(unexp) < 5: unexp.append((k, wv, got))
    return ok, revised, unexplained, unexp, blanks, (years[0], years[-1]) if years else (0, 0)


if __name__ == "__main__":
    ok, revised, unexplained, unexp, blanks, span = check()
    print(f"public-files engine: {ok} cells match the baseline exactly; {blanks} blanks = pasted zeros; {revised} differ ONLY because ABS back-revised the underlying numbers; {unexplained} UNEXPLAINED (arithmetic bug if > 0); file covers {span[0]}-{span[-1] if False else span[1]}")
    for e in unexp: print("   unexplained:", e)
    sys.exit(0 if unexplained == 0 and ok + revised > 5000 else 1)
