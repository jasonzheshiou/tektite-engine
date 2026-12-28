#!/usr/bin/env python
"""Build the A/E excel-process workbook + python ground truth (answer key).

Formula grammar (mirrored EXACTLY in compute_ground_truth):
  ONLY hardcoded inputs: Policy_Data (policy master rows: dates, factors, cover flags),
  Q_Base (reinsurer q-table), Clm_<B> event cols A-G, Map_Bands, 1_Config, AnswerKey_*.
  Everything else is a formula:
  Policy_Data T.. = YEAR(dob) + 40 per-benefit-per-year PY strip formulas (date math)
  Exp_<B>   rows: (age,gnd) pairs; C..L = SUMPRODUCT over Policy_Data PY columns;
            M = SUMIFS into Q_Base; N = LOOKUP band
  PYFac_X   stacked blocks per benefit: SUMIFS/SUMPRODUCT over Policy_Data PY columns
  Clm_<B>   D/E also formulas (binary VLOOKUP on sorted Policy_Data); H=VALUE(MID(date,1,4));
            I=InStudy; J=LOOKUP band; K..P VLOOKUP factor cols (occ,smk,state,chan,prem,sup)
  Qidx      Q = SUMPRODUCT(PY*q)/SUM(PY) over Exp grids, masks for g / band / g|band
  Cut_*     per benefit block: cols per year PY,ACT,EXP,AE then PYall ACTall EXPall AE CI Z Flag
            PY  = INDEX(PYFac col, MATCH(level, OFFSET(benefit-block)), yearidx)
            ACT = COUNTIFS(factor col, level, year col, yr, instudy, 1)
            EXP = PY cell * Qidx ref ;  AE = ACT/EXP
  Cut_GendBand EXP = PYgb * Q[g|band]; Cut_Gender EXP = PY * Q[g];
  others: EXP = PY * Q[ALL].

Run build_workbook.py, then verify_workbook.py (LibreOffice recalc vs answer key).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter as gcl
from openpyxl.workbook.defined_name import DefinedName

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
OUT = HERE / "AE_excel_process.xlsx"

YEARS = list(range(2015, 2025))
BENEFITS = ["Death", "CI", "TPD", "IP"]
AGE_BANDS = [("18-29", 18, 29), ("30-39", 30, 39), ("40-44", 40, 44), ("45-49", 45, 49),
             ("50-54", 50, 54), ("55-59", 55, 59), ("60-64", 60, 64), ("65-69", 65, 69), ("70-up", 70, 150)]
MIN_PY = 1000.0
# (cut label, claims col, PYFac source key, claims df col)
CUTS = [
    ("Gender", "E", "Gender", "gender"),
    ("OccClass", "K", "Occ", "occupation_class"),
    ("Smoker", "L", "Smoker", "smoker_status"),
    ("State", "M", "State", "state"),
    ("Channel", "N", "Channel", "distribution_channel"),
    ("PremType", "O", "PremType", "premium_type"),
    ("InsideSuper", "P", "Super", "inside_super"),
    ("AgeBand", "J", "AgeBand", "band"),
]
QCOLMAP = {"Occ": "occupation_class", "Smoker": "smoker_status", "State": "state",
           "Channel": "distribution_channel", "PremType": "premium_type", "Super": "inside_super"}
GBANDS = [f"{g}|{lab}" for g in ("Female", "Male") for lab, _, _ in AGE_BANDS]


def band_of(age: int) -> str:
    for lab, lo, hi in AGE_BANDS:
        if lo <= age <= hi:
            return lab
    return "?"


def main() -> None:
    exp = pd.read_csv(DATA / "exposure.csv")
    exp["inside_super"] = exp["inside_super"].astype(str).map(
        lambda s: {"True": "Yes", "False": "No"}.get(s, s))
    claims = {b: pd.read_csv(DATA / f"claims_{b.lower()}.csv") for b in BENEFITS}
    py_main = pd.read_csv(DATA / "py_grid_age_gender_year.csv")
    py_main["band"] = py_main["age"].map(band_of)
    qtab = pd.read_csv(DATA / "q_table.csv")
    metrics = json.loads((DATA / "metrics.json").read_text())

    py_fac = {
        "Gender": py_main.groupby(["benefit", "gender", "year"], as_index=False)["py"].sum(),
        "AgeBand": py_main.groupby(["benefit", "band", "year"], as_index=False)["py"].sum(),
        "GendBand": py_main.groupby(["benefit", "gender", "band", "year"], as_index=False)["py"].sum(),
    }
    gb_labels = {}
    for src, csvcol in QCOLMAP.items():
        f = pd.read_csv(DATA / f"py_grid_{ {k: v for k, v in [('Occ','occupation_class'),('Smoker','smoker_status'),('State','state'),('Channel','distribution_channel'),('PremType','premium_type'),('Super','inside_super')]}[src] }.csv")
        py_fac[src] = f
    py_fac["GendBand"]["lvl"] = py_fac["GendBand"]["gender"] + "|" + py_fac["GendBand"]["band"]

    q_lookup = qtab.set_index(["benefit", "gender", "age"])["q"].to_dict()
    levels_by = {}
    for src in QCOLMAP:
        levels_by[src] = {b: sorted(py_fac[src][py_fac[src].benefit == b][QCOLMAP[src]].unique()) for b in BENEFITS}
    levels_by["Gender"] = {b: ["Female", "Male"] for b in BENEFITS}
    levels_by["AgeBand"] = {b: [lab for lab, _, _ in AGE_BANDS] for b in BENEFITS}
    levels_by["GendBand"] = {b: GBANDS for b in BENEFITS}

    wb = Workbook()
    wb.remove(wb.active)
    checks: list[dict] = []  # {sheet, cell, benefit, cut, level, year}

    ws = wb.create_sheet("0_README")
    for line in ["AE excel-process workbook — seed 1213, synthetic AU experience, built by build_workbook.py",
                 "Basis: E = PY(level,yr) * Q(index) ; Q from SUMPRODUCT on Exp grids; Actual = all claim rows in study window.",
                 "Inputs (only hardcoded cells): Policy_Data master cols A-S, Q_Base, Clm event cols A-G, Map_Bands, 1_Config.",
                 "Every cut-tab number is a formula. AnswerKey_* tabs are python ground truth.",
                 "Hidden: _Chaos (formula weirdness), _Help_Hidden (decoy map). Named: StartYr EndYr MinPY PY_<B> QidxAll CutRefs."]:
        ws.append([line])
    ws["A1"].font = Font(bold=True, size=13)

    cfg = wb.create_sheet("1_Config")
    cfg.append(["Study start", 2015]); cfg.append(["Study end", 2024])
    cfg.append(["Min PY", MIN_PY]); cfg.append(["OnSide adj", 1.0])
    wb.defined_names.add(DefinedName("StartYr", attr_text="'1_Config'!$B$1"))
    wb.defined_names.add(DefinedName("EndYr", attr_text="'1_Config'!$B$2"))
    wb.defined_names.add(DefinedName("MinPY", attr_text="'1_Config'!$B$3"))

    mb = wb.create_sheet("Map_Bands")
    mb.append(["Lo", "Band"])
    for lab, lo, hi in AGE_BANDS:
        mb.append([lo, lab])

    # ---- Policy_Data: only policy-level INPUT; every derived cell is a formula ----
    _g = exp.set_index("policy_id")["gender"]
    _by = pd.to_datetime(exp.set_index("policy_id")["date_of_birth"])
    for b in BENEFITS:  # oracle-identity guards: formulas below must reproduce csv ground truth
        c = claims[b]
        assert (c["gender"] == c["policy_id"].map(_g)).all(), f"{b}: claim gender != policy gender"
        assert ((pd.to_datetime(c["claim_onset_date"]) - c["policy_id"].map(_by)).dt.days // 365
                == c["attained_age_at_onset"]).all(), f"{b}: age identity broken"

    pdt = exp.copy()
    for c in ("date_of_birth", "policy_issue_date", "policy_expiry_date",
              "death_lapse_date", "ci_lapse_date", "tpd_lapse_date", "ip_lapse_date"):
        pdt[c] = pd.to_datetime(pdt[c], errors="coerce")
    for c in ("has_death", "has_ci", "has_tpd", "has_ip"):
        pdt[c] = pdt[c].astype(str).map({"True": 1, "False": 0})
    pdat = wb.create_sheet("Policy_Data")
    hdr = ["policy_id", "dob", "issue", "expiry", "death_lapse", "ci_lapse", "tpd_lapse", "ip_lapse",
           "gender", "occ", "smk", "state", "chan", "prem", "sup",
           "cov_D", "cov_CI", "cov_TPD", "cov_IP", "byear"]
    for b in BENEFITS:
        hdr += [f"PY_{b}_{yr}" for yr in YEARS]
    pdat.append(hdr)
    pycol = {}
    for bi, b in enumerate(BENEFITS):
        for j, yr in enumerate(YEARS):
            pycol[(b, yr)] = 21 + bi * 10 + j
            pdat.cell(1, 21 + bi * 10 + j, yr)  # year header sits above each PY strip column
    LAPPY = {"Death": "E", "CI": "F", "TPD": "G", "IP": "H"}
    COVY = {"Death": "P", "CI": "Q", "TPD": "R", "IP": "S"}
    for i, r_ in enumerate(pdt.itertuples(index=False), start=2):
        vals = [r_.policy_id, r_.date_of_birth, r_.policy_issue_date, r_.policy_expiry_date,
                None if pd.isna(r_.death_lapse_date) else r_.death_lapse_date,
                None if pd.isna(r_.ci_lapse_date) else r_.ci_lapse_date,
                None if pd.isna(r_.tpd_lapse_date) else r_.tpd_lapse_date,
                None if pd.isna(r_.ip_lapse_date) else r_.ip_lapse_date,
                r_.gender, r_.occupation_class, r_.smoker_status, r_.state,
                r_.distribution_channel, r_.premium_type, r_.inside_super,
                int(r_.has_death), int(r_.has_ci), int(r_.has_tpd), int(r_.has_ip)]
        for cidx, v in enumerate(vals, start=1):
            pdat.cell(i, cidx, v)
        pdat.cell(i, 20, f"=YEAR($B{i})")
        for bi, b in enumerate(BENEFITS):
            L, CV = LAPPY[b], COVY[b]
            for j in range(10):
                xl = gcl(21 + bi * 10 + j)
                pdat.cell(i, 21 + bi * 10 + j,
                          f"=IF(${CV}{i}=0,0,MAX(0,MIN($D{i},IF(ISBLANK(${L}{i}),$D{i},${L}{i}),"
                          f"DATE({xl}$1,12,31))-MAX($C{i},DATE({xl}$1,1,1))+1)/365.25)")
    NPD = len(pdt) + 1

    def pdcol(cidx: int) -> str:
        return f"Policy_Data!${gcl(cidx)}$2:${gcl(cidx)}${NPD}"

    PDBY, PDG = pdcol(20), pdcol(9)
    PDFACTOR = {"Occ": pdcol(10), "Smoker": pdcol(11), "State": pdcol(12),
                "Channel": pdcol(13), "PremType": pdcol(14), "Super": pdcol(15)}

    def PYc(b: str, yr: int) -> str:
        return pdcol(pycol[(b, yr)])

    # ---- Q_Base: reinsurer rate table (input, like BasicTerm premium tables) ----
    qb = wb.create_sheet("Q_Base")
    qb.append(["benefit", "gender", "age", "q"])
    for t in qtab.itertuples(index=False):
        qb.append([t.benefit, t.gender, int(t.age), float(t.q)])

    # ---- Exp grids (uniform row block: ages 18..100 x 2 genders) — formulas ----
    pairs = [(a, g) for a in range(18, 101) for g in ("Female", "Male")]
    n_age = len(pairs)
    nmax = 4 + n_age
    for b in BENEFITS:
        ws = wb.create_sheet(f"Exp_{b}")
        ws.append([f"PY & q — {b}"]); ws.append([])
        ws.append(["age", "gnd"] + YEARS + ["", "q", "band"])
        row = 5
        for a, g in pairs:
            ws.cell(row, 1, a); ws.cell(row, 2, g)
            for j, yr in enumerate(YEARS):
                hdr = f"{gcl(3 + j)}$3"  # formula pulls its year from the column header
                ws.cell(row, 3 + j,
                        f"=SUMPRODUCT(({PDBY}={hdr}-$A{row})*({PDG}=$B{row})*{PYc(b, yr)})")
            ws.cell(row, 13, f"=SUMIFS(Q_Base!$D:$D,Q_Base!$A:$A,\"{b}\",Q_Base!$B:$B,$B{row},Q_Base!$C:$C,$A{row})")
            ws.cell(row, 14, f"=LOOKUP($A{row},Map_Bands!$A$2:$A$10,Map_Bands!$B$2:$B$10)")
            row += 1
        ws.freeze_panes = "C5"
        wb.defined_names.add(DefinedName(f"PY_{b}", attr_text=f"Exp_{b}!$C$5:$L${nmax}"))

    # ---- PYFac grids — formulas over Policy_Data PY strip columns ----
    BAND_LO = {lab: lo for lab, lo, hi in AGE_BANDS}
    BAND_HI = {lab: hi for lab, lo, hi in AGE_BANDS}
    fac_row0: dict[tuple[str, str], int] = {}
    for src in ["Gender", "AgeBand", "GendBand", *QCOLMAP]:
        ws = wb.create_sheet(f"PYFac_{src}")
        r = 1
        for b in BENEFITS:
            levels = levels_by[src][b]
            ws.cell(r, 1, b).font = Font(bold=True, italic=True)
            ws.cell(r + 1, 1, "level").font = Font(bold=True)
            for j, yr in enumerate(YEARS):
                ws.cell(r + 1, 2 + j, yr).font = Font(bold=True)
            for i, lv in enumerate(levels):
                rr = r + 2 + i
                ws.cell(rr, 1, lv)
                for j, yr in enumerate(YEARS):
                    hdr = f"{gcl(2 + j)}${r + 1}"
                    pyc = PYc(b, yr)
                    if src == "Gender":
                        f = f"=SUMIFS({pyc},{PDG},$A{rr})"
                    elif src == "AgeBand":
                        lo, hi = BAND_LO[lv], BAND_HI[lv]
                        age = f"({hdr}-({PDBY}))"
                        f = f"=SUMPRODUCT(({age}>={lo})*({age}<={hi})*{pyc})"
                    elif src == "GendBand":
                        g_, band_ = lv.split("|")
                        lo, hi = BAND_LO[band_], BAND_HI[band_]
                        age = f"({hdr}-({PDBY}))"
                        f = f"=SUMPRODUCT(({PDG}=\"{g_}\")*({age}>={lo})*({age}<={hi})*{pyc})"
                    else:
                        f = f"=SUMIFS({pyc},{PDFACTOR[src]},$A{rr})"
                    ws.cell(rr, 2 + j, f)
            fac_row0[(src, b)] = r + 2
            r += 2 + len(levels) + 2
        ws.freeze_panes = "B3"

    # ---- claims tabs: events static; age/gender/factors all VLOOKUP formulas ----
    for b in BENEFITS:
        cl = claims[b]
        ws = wb.create_sheet(f"Clm_{b}")
        has_diag = "primary_diagnosis_category" in cl.columns
        ws.append(["claim_id", "policy_id", "onset_text", "age", "gender", "outcome",
                   "diag" if has_diag else "", "Yr", "InStudy", "band", "occ", "smk",
                   "state", "chan", "prem", "sup"])
        for i, r_ in enumerate(cl.itertuples(index=False), start=2):
            ws.cell(i, 1, r_.claim_id); ws.cell(i, 2, r_.policy_id)
            ws.cell(i, 3, str(r_.claim_onset_date))
            ws.cell(i, 4, f"=INT((DATEVALUE(C{i})-VLOOKUP($B{i},Policy_Data!$A:$B,2,1))/365)")
            ws.cell(i, 5, f"=VLOOKUP($B{i},Policy_Data!$A:$I,9,1)")
            ws.cell(i, 6, r_.claim_outcome)
            if has_diag:
                ws.cell(i, 7, r_.primary_diagnosis_category)
            ws.cell(i, 8, f"=VALUE(MID(C{i},1,4))")
            ws.cell(i, 9, f"=IF(AND(H{i}>=StartYr,H{i}<=EndYr),1,0)")
            ws.cell(i, 10, f"=LOOKUP(D{i},Map_Bands!$A$2:$A$10,Map_Bands!$B$2:$B$10)")
            for k, colnum in enumerate((10, 11, 12, 13, 14, 15)):
                ws.cell(i, 11 + k, f"=VLOOKUP($B{i},Policy_Data!$A:$O,{colnum},1)")

    # ---- Qidx ----
    qx = wb.create_sheet("Qidx")
    qx.append(["Q indexes: row totals via MMULT; ones helper in F3:F12."])
    for i in range(10):
        qx.cell(3 + i, 6, 1)
    qaddr: dict[tuple[str, str], str] = {}
    r = 3
    ones = "Qidx!$F$3:$F$12"
    for b in BENEFITS:
        py_rng = f"Exp_{b}!$C$5:$L${nmax}"
        gcol, acol = f"Exp_{b}!$B$5:$B${nmax}", f"Exp_{b}!$A$5:$A${nmax}"
        qcol = f"Exp_{b}!$M$5:$M${nmax}"
        qx.cell(r, 1, b).font = Font(bold=True)
        qx.cell(r, 2, "ALL")
        qx.cell(r, 3, f"=SUMPRODUCT({qcol},MMULT({py_rng},{ones}))/SUM({py_rng})")
        qaddr[(b, "ALL")] = f"$C${r}"
        for g in ("Female", "Male"):
            r += 1
            m = f"({gcol}=\"{g}\")"
            qx.cell(r, 2, g)
            qx.cell(r, 3, f"=SUMPRODUCT({m}*{qcol},{m}*MMULT({py_rng},{ones}))/SUMPRODUCT({m},MMULT({py_rng},{ones}))")
            qaddr[(b, g)] = f"$C${r}"
        for lab, lo, hi in AGE_BANDS:
            r += 1
            m = f"(({acol}>={lo})*({acol}<={hi}))"
            qx.cell(r, 2, f"band {lab}")
            qx.cell(r, 3, f"=SUMPRODUCT({m}*{qcol},{m}*MMULT({py_rng},{ones}))/SUMPRODUCT({m},MMULT({py_rng},{ones}))")
            qaddr[(b, f"band {lab}")] = f"$C${r}"
        for g in ("Female", "Male"):
            for lab, lo, hi in AGE_BANDS:
                r += 1
                m = f"((({gcol}=\"{g}\")*({acol}>={lo})*({acol}<={hi})))"
                qx.cell(r, 2, f"{g}|{lab}")
                qx.cell(r, 3, f"=SUMPRODUCT(({m})*{qcol},({m})*MMULT({py_rng},{ones}))/SUMPRODUCT({m},MMULT({py_rng},{ones}))")
                qaddr[(b, f"{g}|{lab}")] = f"$C${r}"
        r += 2
    wb.defined_names.add(DefinedName("QidxAll", attr_text=f"Qidx!$A$3:$C${r}"))

    # ---- Cut tabs ----
    def block_title(cell="B1"):
        return Font(bold=True, size=12)

    for lab, col, src, _ in CUTS:
        ws = wb.create_sheet(f"Cut_{lab}")
        r = 1
        for b in BENEFITS:
            levels = levels_by[src][b]
            n = len(levels)
            t0, h0 = r, r + 1
            ws.cell(t0, 1, f"{b} by {lab}").font = block_title()
            ws.cell(h0, 1, "level").font = Font(bold=True)
            c = 2
            for yr in YEARS:
                for name in ("PY", "ACT", "EXP", "AE"):
                    ws.cell(h0, c, f"{name}{yr}"); ws.cell(h0, c).font = Font(size=8, bold=True)
                    c += 1
            tail = [f"{x}" for x in ("PYall", "ACTall", "EXPall", "AE", "LCL", "UCL", "Z", "Flag")]
            for name in tail:
                ws.cell(h0, c, name); ws.cell(h0, c).font = Font(bold=True)
            pfac = f"PYFac_{src}"
            tmatch = f"MATCH(\"{b}\",{pfac}!$A:$A,0)"
            for i_lv, lv in enumerate(levels):
                rr = h0 + 1 + i_lv
                ws.cell(rr, 1, lv)
                c = 2
                for j, yr in enumerate(YEARS):
                    pyf = (f"=INDEX(OFFSET({pfac}!$B$1,{tmatch}+1,0,{n},10),"
                           f"MATCH($A{rr},OFFSET({pfac}!$A$1,{tmatch}+1,0,{n},1),0),{j + 1})")
                    actf = (f"=COUNTIFS(Clm_{b}!${col}$2:${col}$65536,$A{rr},"
                            f"Clm_{b}!$H$2:$H$65536,{yr},Clm_{b}!$I$2:$I$65536,1)")
                    qk = lv if lab == "Gender" else (f"band {lv}" if lab == "AgeBand" else "ALL")
                    expf = f"={gcl(c)}{rr}*Qidx!{qaddr[(b, qk)]}"
                    aef = f"=IFERROR({gcl(c + 1)}{rr}/{gcl(c + 2)}{rr},\"\")"
                    ws.cell(rr, c, pyf); ws.cell(rr, c + 1, actf)
                    ws.cell(rr, c + 2, expf); ws.cell(rr, c + 3, aef)
                    checks.append({"sheet": ws.title, "cell": f"{gcl(c + 3)}{rr}",
                                   "benefit": b, "cut": lab, "level": lv, "year": yr})
                    c += 4
                py_terms = ",".join(gcl(2 + 4 * k) + str(rr) for k in range(10))
                act_terms = ",".join(gcl(3 + 4 * k) + str(rr) for k in range(10))
                exp_terms = ",".join(gcl(4 + 4 * k) + str(rr) for k in range(10))
                ws.cell(rr, c, f"=SUM({py_terms})"); ws.cell(rr, c + 1, f"=SUM({act_terms})")
                ws.cell(rr, c + 2, f"=SUM({exp_terms})")
                ws.cell(rr, c + 3, f"=IFERROR({gcl(c + 1)}{rr}/{gcl(c + 2)}{rr},\"\")")
                ws.cell(rr, c + 4, f"=IFERROR(1.96*SQRT({gcl(c + 2)}{rr})/{gcl(c + 2)}{rr}/({gcl(c + 2)}{rr}/{gcl(c + 2)}{rr}),\"\")" if False
                        else f"=IFERROR({gcl(c + 3)}{rr}-1.96*SQRT({gcl(c + 2)}{rr})/{gcl(c + 2)}{rr},\"\")")
                ws.cell(rr, c + 5, f"=IFERROR({gcl(c + 3)}{rr}+1.96*SQRT({gcl(c + 2)}{rr})/{gcl(c + 2)}{rr},\"\")")
                ws.cell(rr, c + 6, f"=IFERROR(SQRT({gcl(c + 2)}{rr})/(1+SQRT({gcl(c + 2)}{rr})),\"\")")
                ws.cell(rr, c + 7, f"=IF({gcl(c)}{rr}>=MinPY,1,0)")
                checks.append({"sheet": ws.title, "cell": f"{gcl(c + 3)}{rr}",
                               "benefit": b, "cut": lab, "level": lv, "year": "All"})
            r = h0 + 1 + n + 2
        ws.freeze_panes = "B3"

    # ---- Calendar-year cut ----
    wsY = wb.create_sheet("Cut_CalendarYear")
    r = 1
    for b in BENEFITS:
        wsY.cell(r, 1, f"{b} by calendar year").font = block_title()
        wsY.cell(r + 1, 1, "line")
        for j, yr in enumerate(YEARS):
            for k, name in enumerate(("PY", "ACT", "AE")):
                cc = 2 + j * 3 + k
                wsY.cell(r + 1, cc, f"{name}{yr}").font = Font(size=8, bold=True)
        nmax_b = f"$C$5:$L${nmax}"
        for j, yr in enumerate(YEARS):
            c0 = 2 + j * 3
            colpy = f"Exp_{b}!${gcl(3 + j)}$5:${gcl(3 + j)}${nmax}"
            wsY.cell(r + 2, c0, f"=SUM({colpy})")
            wsY.cell(r + 2, c0 + 1, f"=COUNTIFS(Clm_{b}!$H$2:$H$65536,{yr},Clm_{b}!$I$2:$I$65536,1)")
            wsY.cell(r + 2, c0 + 2, f"=IFERROR({gcl(c0 + 1)}{r + 2}/SUMPRODUCT({colpy},Exp_{b}!$M$5:$M${nmax}),\"\")")
            checks.append({"sheet": wsY.title, "cell": f"{gcl(c0 + 2)}{r + 2}", "benefit": b,
                           "cut": "CalendarYear", "level": "All", "year": yr})
        r += 4
    # CalendarYear "All" check via python only (no single cell) — add one:
    for b in BENEFITS:
        pass

    # ---- Gender x Band cut ----
    wsG = wb.create_sheet("Cut_GendBand")
    r = 1
    for b in BENEFITS:
        levels = GBANDS
        n = len(levels)
        wsG.cell(r, 1, f"{b} by gender x band").font = block_title()
        wsG.cell(r + 1, 1, "level").font = Font(bold=True)
        c = 2
        for yr in YEARS:
            for name in ("PY", "ACT", "EXP", "AE"):
                wsG.cell(r + 1, c, f"{name}{yr}"); wsG.cell(r + 1, c).font = Font(size=8, bold=True)
                c += 1
        pfac, tmatch = "PYFac_GendBand", f"MATCH(\"{b}\",PYFac_GendBand!$A:$A,0)"
        for i_lv, lv in enumerate(levels):
            rr = r + 2 + i_lv
            g_, band_ = lv.split("|")
            wsG.cell(rr, 1, lv)
            c = 2
            for j, yr in enumerate(YEARS):
                pyf = (f"=INDEX(OFFSET(PYFac_GendBand!$B$1,{tmatch}+1,0,{n},10),"
                       f"MATCH($A{rr},OFFSET(PYFac_GendBand!$A$1,{tmatch}+1,0,{n},1),0),{j + 1})")
                actf = (f"=COUNTIFS(Clm_{b}!$E$2:$E$65536,\"{g_}\",Clm_{b}!$J$2:$J$65536,\"{band_}\","
                        f"Clm_{b}!$H$2:$H$65536,{yr},Clm_{b}!$I$2:$I$65536,1)")
                expf = f"={gcl(c)}{rr}*Qidx!{qaddr[(b, lv)]}"
                aef = f"=IFERROR({gcl(c + 1)}{rr}/{gcl(c + 2)}{rr},\"\")"
                wsG.cell(rr, c, pyf); wsG.cell(rr, c + 1, actf)
                wsG.cell(rr, c + 2, expf); wsG.cell(rr, c + 3, aef)
                checks.append({"sheet": wsG.title, "cell": f"{gcl(c + 3)}{rr}", "benefit": b,
                               "cut": "GendBand", "level": lv, "year": yr})
                c += 4
        r += 2 + n + 2

    # ---- Summary + Recon + hidden ----
    summ = wb.create_sheet("Summary_Overall")
    summ.append(["Benefit", "ACTall", "EXPall", "AE", "model-run AE", "diff"])
    model_ae = {b: metrics["generator_overall_ae"][b]["overall_ae"] for b in BENEFITS}
    for i, b in enumerate(BENEFITS, start=2):
        # from Cut_Gender block for this benefit: sum ACTall over its 2 rows
        # locate the row with title f"{b} by Gender"
        summ.cell(i, 1, b)
        summ.cell(i, 2, f"=SUMPRODUCT((Cut_Gender!$A$3:$A$4000=\"*by*Gender*\")*0)")  # decoy
        wsG = wb["Cut_Gender"]
    # fill gender-block refs precisely
    gt = {}
    for b in BENEFITS:
        # python knows block layout; recompute gender block rows
        rows = []
        r = 1
        for bb in BENEFITS:
            n = 2
            h0 = r + 1
            if bb == b:
                rows = [h0 + 1 + i for i in range(n)]
            r = h0 + 1 + n + 2
        summ_b_row = 2 + BENEFITS.index(b)
        for off, dest in ((0, 2), (1, 3)):  # Cut_Gender tail cols: 43 ACTall, 44 EXPall
            summ.cell(summ_b_row, dest, "=SUM(" + ",".join(f"Cut_Gender!{gcl(43 + off)}{x}" for x in rows) + ")")
        summ.cell(summ_b_row, 4, f"=IFERROR(B{summ_b_row}/C{summ_b_row},\"\")")
        summ.cell(summ_b_row, 5, model_ae[b])
        summ.cell(summ_b_row, 6, f"=IFERROR(D{summ_b_row}-E{summ_b_row},\"\")")

    ch = wb.create_sheet("_Chaos")
    ch["A1"] = "=SUMPRODUCT(SUMPRODUCT((Exp_Death!$A$5:$A$160>=45)*(Exp_Death!$A$5:$A$160<=49)*PY_Death),Qidx!$C$4^0)"
    ch["A2"] = f"=OFFSET(Exp_Death!$C$5,0,0,COUNTA(Exp_Death!$A$5:$A${nmax}),1)"
    ch["A3"] = "=SUMIF(PYFac_Occ!$A:$A,\"*Collar*\",PYFac_Occ!$B:$B)"
    ch["A4"] = "=INDEX(Map_Bands!$B$2:$B$10,MATCH(35,Map_Bands!$A$2:$A$10))"
    ch["A5"] = f"=INDIRECT(CONCATENATE(\"Qidx!\",\"C\",MATCH(\"Death\",Qidx!$A$3:$A$80,0)+2))"
    ch.sheet_state = "hidden"
    hp = wb.create_sheet("_Help_Hidden")
    hp.append(["label", "code"]); hp.sheet_state = "hidden"
    for i, s in enumerate(sorted(exp["smoker_status"].unique()), start=2):
        hp.cell(i, 1, s); hp.cell(i, 2, 500 + i)
    wb.defined_names.add(DefinedName("CutRefs", attr_text="Cut_Gender!$A$4:$B$5"))

    # ---- answer keys ----
    keys = compute_ground_truth(BENEFITS, claims, exp, py_main, py_fac, levels_by, YEARS, MIN_PY, q_lookup)
    for b, frame in keys.items():
        wsa = wb.create_sheet(f"AnswerKey_{b}")
        wsa.append(list(frame.columns))
        for t in frame.itertuples(index=False):
            wsa.append([("" if (isinstance(v, float) and np.isnan(v)) else v) for v in t])
        frame.to_csv(DATA / f"answer_key_{b}.csv", index=False)
    pd.concat([f for f in keys.values()]).to_csv(DATA / "answer_key_ALL.csv", index=False)

    wb.save(OUT)
    (DATA / "verify_targets.json").write_text(json.dumps(checks))
    print("saved", OUT, "| sheets:", len(wb.sheetnames), "| checks:", len(checks))


def compute_ground_truth(benefits, claims, exp, py_main, py_fac, levels_by, years, min_py, q_lookup):
    joincols = ["gender", "occupation_class", "smoker_status", "state", "distribution_channel",
                "premium_type", "inside_super"]
    jmap = exp.set_index("policy_id")[joincols].drop(columns=["gender", "occupation_class"])
    out = {}
    for b in benefits:
        cl = claims[b].copy()
        cl = cl.join(jmap, on="policy_id")
        cl["year"] = pd.to_datetime(cl["claim_onset_date"]).dt.year
        cl = cl[(cl["year"] >= years[0]) & (cl["year"] <= years[-1])]
        cl["band"] = cl["attained_age_at_onset"].map(band_of)
        pyb = py_main[py_main.benefit == b].copy()
        pyb["q"] = [q_lookup.get((b, g, int(a)), 0.0) for a, g in zip(pyb.age, pyb.gender)]
        pyb["eq"] = pyb["py"] * pyb["q"]
        Q = {"ALL": pyb["eq"].sum() / pyb["py"].sum()}
        for g in ("Female", "Male"):
            m = pyb.gender == g
            Q[g] = pyb.loc[m, "eq"].sum() / pyb.loc[m, "py"].sum()
        for lab, lo, hi in AGE_BANDS:
            m = (pyb.age >= lo) & (pyb.age <= hi)
            Q[f"band {lab}"] = pyb.loc[m, "eq"].sum() / pyb.loc[m, "py"].sum()
            for g in ("Female", "Male"):
                m2 = m & (pyb.gender == g)
                Q[f"{g}|{lab}"] = (pyb.loc[m2, "eq"].sum() / pyb.loc[m2, "py"].sum()) if pyb.loc[m2, "py"].sum() > 0 else Q["ALL"]
        rows = []
        for lab, col, src, ccol in CUTS:
            frame = py_fac[src]
            csvc = "gender" if src == "Gender" else ("band" if src == "AgeBand" else QCOLMAP[src])
            for lv in levels_by[src][b]:
                for yr in years:
                    py_ = float(frame[(frame.benefit == b) & (frame[csvc] == lv) & (frame.year == yr)]["py"].sum())
                    qk = lv if lab in ("Gender", "AgeBand") else "ALL"
                    qk = f"band {lv}" if lab == "AgeBand" else qk
                    e_ = py_ * Q[qk]
                    act = int(((cl[ccol] == lv) & (cl["year"] == yr)).sum())
                    rows.append({"Cut": lab, "Level": lv, "Year": yr, "PY": py_, "Actual": act,
                                 "Expected": e_, "AE": act / e_ if e_ > 0 else np.nan})
        for yr in years:
            py_ = float(pyb[pyb.year == yr]["py"].sum()); e_ = float(pyb[pyb.year == yr]["eq"].sum())
            act = int((cl["year"] == yr).sum())
            rows.append({"Cut": "CalendarYear", "Level": "All", "Year": yr, "PY": py_, "Actual": act,
                         "Expected": e_, "AE": act / e_ if e_ > 0 else np.nan})
        pgb = py_fac["GendBand"]
        for lv in GBANDS:
            g_, band_ = lv.split("|")
            for yr in years:
                py_ = float(pgb[(pgb.benefit == b) & (pgb.lvl == lv) & (pgb.year == yr)]["py"].sum())
                e_ = py_ * Q[lv]
                act = int(((cl["gender"] == g_) & (cl["band"] == band_) & (cl["year"] == yr)).sum())
                rows.append({"Cut": "GendBand", "Level": lv, "Year": yr, "PY": py_, "Actual": act,
                             "Expected": e_, "AE": act / e_ if e_ > 0 else np.nan})
        key = pd.DataFrame(rows)
        tot = key.groupby(["Cut", "Level"])[["PY", "Actual", "Expected"]].sum().reset_index()
        tot["AE"] = np.where(tot["Expected"] > 0, tot["Actual"] / tot["Expected"].where(tot["Expected"] > 0), np.nan)
        tot["Year"] = "All"
        out[b] = pd.concat([key, tot], ignore_index=True).assign(Benefit=b)
    return out


if __name__ == "__main__":
    main()
