#!/usr/bin/env python
"""Build AE_process.xlsx — the CLEAN counterpart of AE_excel_process.xlsx.

Same A/E methodology, deliberately readable:
  0_README        flow + methodology notes
  1_Assumptions   StartYr/EndYr + band cuts, named ranges
  2_Policy_Data   INPUTS: master rows + transparent PY-strip columns (year headers)
  3_Claims        INPUTS: stacked claim rows; Age/Gender/Year/Band/InWindow/factors = formulas
  4_Expected_Rates INPUTS: benefit x gender x age q table
  5_Exposure      PY grid age x gender x year per benefit + Total PY x q + Q_all
  6_Py_By_Factor  tidy long table: Benefit | Cut | Level | Year | PY (formula)
  7_AE_Results    one section per cut: PY / Actual(COUNTIFS) / Expected(PYxQ_all) / A/E
  8_Summary       workbook overall A/E vs model run

Methodology (identical to AE_excel_process):
  Actual = claim rows with onset year in window (all outcomes).
  Expected(level) = PY(level) x Q_all(benefit), Q_all = SUM(PY*q)/SUM(PY) book-weighted.
  A/E = Actual / Expected. Attained age = INT((onset-dob)/365) (generator convention).
VLOOKUPs use range_lookup=1 (binary) and are safe because policy_id is sorted zero-padded.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter as gcl
from openpyxl.workbook.defined_name import DefinedName

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
SRC = HERE.parent / "ae_excel_process" / "data"
OUT = HERE / "AE_process.xlsx"

YEARS = list(range(2015, 2025))
BENEFITS = ["Death", "CI", "TPD", "IP"]
AGES = list(range(18, 101))
BANDS = [("18-29", 18, 29), ("30-39", 30, 39), ("40-44", 40, 44), ("45-49", 45, 49),
         ("50-54", 50, 54), ("55-59", 55, 59), ("60-64", 60, 64), ("65-69", 65, 69), ("70-up", 70, 150)]
# cut -> (policy_data col idx for PY side, claims col letter for ACT side, claims df col)
CUTS = [
    ("Gender", 9, "G", "gender"),
    ("OccClass", 10, "K", "occupation_class"),
    ("Smoker", 11, "L", "smoker_status"),
    ("State", 12, "M", "state"),
    ("Channel", 13, "N", "distribution_channel"),
    ("PremType", 14, "O", "premium_type"),
    ("InsideSuper", 15, "P", "inside_super"),
    ("AgeBand", None, "I", "band"),
]
INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")
BOLD = Font(bold=True)


def pdcol(i: int) -> str:
    return gcl(i)


def strip_col(b_i: int, y_i: int) -> str:
    return gcl(21 + 10 * b_i + y_i)


def band_of(age: int) -> str:
    for lab, lo, hi in BANDS:
        if lo <= age <= hi:
            return lab
    return "?"


def load():
    exp = pd.read_csv(SRC / "exposure.csv")
    for c in ["date_of_birth", "policy_issue_date", "policy_expiry_date",
              "death_lapse_date", "ci_lapse_date", "tpd_lapse_date", "ip_lapse_date"]:
        exp[c] = pd.to_datetime(exp[c], errors="coerce")
    exp["inside_super"] = exp["inside_super"].astype(str).map(
        lambda s: {"True": "Yes", "False": "No"}.get(s, s))
    frames = []
    for b in BENEFITS:
        c = pd.read_csv(SRC / f"claims_{b.lower()}.csv")
        c = c.rename(columns={"claim_onset_date": "Onset", "claim_outcome": "Outcome"})
        if "specific_diagnosis" not in c:
            c["specific_diagnosis"] = ""
        c = c[["policy_id", "attained_age_at_onset", "Onset", "Outcome", "specific_diagnosis"]]
        frames.append(c.assign(Benefit=b))
    claims = pd.concat(frames, ignore_index=True)
    claims["Onset"] = pd.to_datetime(claims["Onset"])
    claims["Outcome"] = claims["Outcome"].fillna("")
    claims["specific_diagnosis"] = claims["specific_diagnosis"].fillna("")
    qtab = pd.read_csv(SRC / "q_table.csv")
    pymain = pd.read_csv(SRC / "py_grid_age_gender_year.csv")
    metrics = json.loads((SRC / "metrics.json").read_text())
    return exp, claims, qtab, pymain, metrics


def main() -> None:
    DATA.mkdir(exist_ok=True)
    exp, claims, qtab, pymain, metrics = load()
    NR = len(exp)                    # 30000
    LAST = NR + 1                    # last data row in 2_Policy_Data
    PD = "'2_Policy_Data'!"
    LR = f"$2:${LAST}"

    wb = Workbook()
    wb.remove(wb.active)

    # ---------- 0_README ----------
    ws = wb.create_sheet("0_README")
    for line in [
        "AE_process — Actual / Over / Expected experience study, clean and formula-driven.",
        "Flow: 1_Assumptions -> 2_Policy_Data + 3_Claims + 4_Expected_Rates (inputs) ->",
        "      5_Exposure (PY grids + book-weighted rate Q_all) ->",
        "      6_Py_By_Factor (PY by cut level and year) -> 7_AE_Results (A/E by cut) -> 8_Summary.",
        "Methodology: Actual = claims with onset year 2015-2024 (all outcomes).",
        "Expected = PY(level) x Q_all(benefit); Q_all = SUM(PY x q) / SUM(PY) over the whole book.",
        "Attained age convention = INT((onset_date - date_of_birth)/365), matching the data generator.",
        "VLOOKUPs use range_lookup=TRUE (binary search); safe because policy_id is sorted zero-padded text.",
        "Yellow cells = inputs. Everything else is a formula. AnswerKey tab = independent python calculation.",
    ]:
        ws.append([line])
    ws["A1"].font = Font(bold=True, size=13)
    ws.column_dimensions["A"].width = 110

    # ---------- 1_Assumptions ----------
    asm = wb.create_sheet("1_Assumptions")
    asm["A1"] = "StartYr"; asm["B1"] = YEARS[0]
    asm["A2"] = "EndYr"; asm["B2"] = YEARS[-1]
    for r in (1, 2):
        asm.cell(r, 2).fill = INPUT_FILL
        wb.defined_names.add(DefinedName(asm.cell(r, 1).value, attr_text=f"'1_Assumptions'!$B${r}"))
    asm["D3"] = "Age band boundaries (ascending) and labels:"
    asm["D4"] = "From age"; asm["E4"] = "Band"
    for i, (lab, lo, hi) in enumerate(BANDS, start=5):
        asm.cell(i, 4, lo).fill = INPUT_FILL
        asm.cell(i, 5, lab).fill = INPUT_FILL
    wb.defined_names.add(DefinedName("BandCuts", attr_text=f"'1_Assumptions'!$D$5:$D${4+len(BANDS)}"))
    wb.defined_names.add(DefinedName("BandLabels", attr_text=f"'1_Assumptions'!$E$5:$E${4+len(BANDS)}"))
    asm.column_dimensions["D"].width = 34

    # ---------- 2_Policy_Data ----------
    pol = wb.create_sheet("2_Policy_Data")
    hdr = ["policy_id", "dob", "issue_date", "expiry_date", "death_lapse", "ci_lapse",
           "tpd_lapse", "ip_lapse", "gender", "occupation", "smoker", "state", "channel",
           "premium_type", "inside_super", "cov_Death", "cov_CI", "cov_TPD", "cov_IP", "byear"]
    pol.append([None] * 20)  # row1 filled below (strip headers need ints in row 1)
    for j, h in enumerate(hdr, start=1):
        pol.cell(1, j, h)
    for b_i, b in enumerate(BENEFITS):
        for y_i, y in enumerate(YEARS):
            pol.cell(1, 21 + b_i * 10 + y_i, y)   # year int header above strip column
            pol.cell(2, 21 + b_i * 10 + y_i, None)
    pol.append([None] * 20)  # placeholder row 2 for lapse-note? -> no, write rows from row 2 directly
    pol.delete_rows(2)
    lapse_cols = {"Death": 5, "CI": 6, "TPD": 7, "IP": 8}
    for i, r_ in enumerate(exp.itertuples(index=False), start=2):
        vals = [r_.policy_id, r_.date_of_birth, r_.policy_issue_date, r_.policy_expiry_date,
                None if pd.isna(r_.death_lapse_date) else pd.to_datetime(r_.death_lapse_date),
                None if pd.isna(r_.ci_lapse_date) else pd.to_datetime(r_.ci_lapse_date),
                None if pd.isna(r_.tpd_lapse_date) else pd.to_datetime(r_.tpd_lapse_date),
                None if pd.isna(r_.ip_lapse_date) else pd.to_datetime(r_.ip_lapse_date),
                r_.gender, r_.occupation_class, r_.smoker_status, r_.state,
                r_.distribution_channel, r_.premium_type, r_.inside_super,
                int(r_.has_death), int(r_.has_ci), int(r_.has_tpd), int(r_.has_ip)]
        for cidx, v in enumerate(vals, start=1):
            c = pol.cell(i, cidx, v)
            c.fill = INPUT_FILL
            if 2 <= cidx <= 8:
                c.number_format = "yyyy-mm-dd"
        pol.cell(i, 20, f"=YEAR($B{i})")
        for b_i, b in enumerate(BENEFITS):
            for y_i in range(len(YEARS)):
                col = 21 + b_i * 10 + y_i
                L = gcl(col); lc = gcl(lapse_cols[b]); cov = pdcol(16 + b_i)
                pol.cell(i, col,
                         f"=IF(${cov}{i}=0,0,MAX(0,MIN(${gcl(4)}{i},IF(ISBLANK(${lc}{i}),${gcl(4)}{i},"
                         f"${lc}{i}),DATE({L}$1,12,31))-MAX(${gcl(3)}{i},DATE({L}$1,1,1))+1)/365.25)")
    pol.freeze_panes = "B2"

    # ---------- 3_Claims ----------
    clm = wb.create_sheet("3_Claims")
    chdr = ["Benefit", "policy_id", "onset_date", "Outcome", "Diagnosis", "attained_age",
            "gender", "onset_year", "AgeBand", "InStudy", "occupation", "smoker", "state",
            "channel", "premium_type", "inside_super"]
    clm.append(chdr)
    for j, h in enumerate(chdr, start=1):
        clm.cell(1, j).font = BOLD
    claims = claims.sort_values(["Benefit", "policy_id"], kind="stable").reset_index(drop=True)
    for i, r_ in enumerate(claims.itertuples(index=False), start=2):
        clm.cell(i, 1, r_.Benefit).fill = INPUT_FILL
        clm.cell(i, 2, r_.policy_id).fill = INPUT_FILL
        c = clm.cell(i, 3, r_.Onset); c.fill = INPUT_FILL; c.number_format = "yyyy-mm-dd"
        clm.cell(i, 4, r_.Outcome).fill = INPUT_FILL
        clm.cell(i, 5, r_.specific_diagnosis).fill = INPUT_FILL
        clm.cell(i, 6, f"=INT(($C{i}-VLOOKUP($B{i},{PD}$A:$B,2,1))/365)")
        clm.cell(i, 7, f"=VLOOKUP($B{i},{PD}$A:$I,9,1)")
        clm.cell(i, 8, f"=YEAR($C{i})")
        clm.cell(i, 9, f"=LOOKUP($F{i},BandCuts,BandLabels)")
        clm.cell(i, 10, f"=IF(AND($H{i}>=StartYr,$H{i}<=EndYr),1,0)")
        for j, pc in enumerate((10, 11, 12, 13, 14, 15)):
            clm.cell(i, 11 + j, f"=VLOOKUP($B{i},{PD}$A:$O,{pc},1)")
    clm.freeze_panes = "A2"

    # ---------- 4_Expected_Rates ----------
    rates = wb.create_sheet("4_Expected_Rates")
    rates.append(["benefit", "gender", "age", "q"])
    for c in rates[1]:
        c.font = BOLD
    for r_ in qtab.itertuples(index=False):
        rates.append([r_.benefit, r_.gender, int(r_.age), r_.q])
        rates.cell(rates.max_row, 4).fill = INPUT_FILL
        rates.cell(rates.max_row, 4).number_format = "0.000000"
    RATES = "'4_Expected_Rates'!"

    # ---------- 5_Exposure ----------
    expo = wb.create_sheet("5_Exposure")
    expo["A1"] = "Exposure grids: PY by attained age x gender x year, per benefit"
    expo["A1"].font = Font(bold=True, size=12)
    qrefs: dict[str, str] = {}
    for b_i, b in enumerate(BENEFITS):
        bs = 3 + b_i * 172
        expo.cell(bs, 1, f"{b} — person-years").font = BOLD
        expo.cell(bs + 1, 1, "Age"); expo.cell(bs + 1, 2, "Gender")
        for y_i, y in enumerate(YEARS):
            expo.cell(bs + 1, 3 + y_i, y)
        expo.cell(bs + 1, 13, "q(age,gnd)")
        for c in expo[bs + 1]:
            if c.value is not None:
                c.font = BOLD
        d0, d1 = bs + 2, bs + 167
        row = d0
        for age in AGES:
            for g in ("Female", "Male"):
                expo.cell(row, 1, age); expo.cell(row, 2, g)
                for y_i in range(len(YEARS)):
                    L = gcl(3 + y_i)
                    s = strip_col(b_i, y_i)
                    expo.cell(row, 3 + y_i,
                              f"=SUMPRODUCT(({PD}$T$2:$T${LAST}={L}${bs+1}-$A{row})*"
                              f"({PD}$I$2:$I${LAST}=$B{row})*{PD}${s}$2:${s}${LAST})")
                    expo.cell(row, 3 + y_i).number_format = "#,##0.00"
                expo.cell(row, 13,
                          f"=SUMIFS({RATES}$D:$D,{RATES}$A:$A,\"{b}\",{RATES}$B:$B,$B{row},"
                          f"{RATES}$C:$C,$A{row})")
                expo.cell(row, 13).number_format = "0.000000"
                row += 1
        tot, tot2 = d1 + 1, d1 + 2
        expo.cell(tot, 1, "Total PY").font = BOLD
        expo.cell(tot2, 1, "Total PY x q").font = BOLD
        for y_i in range(len(YEARS)):
            L = gcl(3 + y_i)
            expo.cell(tot, 3 + y_i, f"=SUM({L}{d0}:{L}{d1})").number_format = "#,##0.00"
            expo.cell(tot2, 3 + y_i,
                      f"=SUMPRODUCT({L}{d0}:{L}{d1},$M${d0}:$M${d1})").number_format = "#,##0.00"
        qrow = tot2 + 1
        expo.cell(qrow, 1, f"{b} Q_all (book-weighted)").font = BOLD
        expo.cell(qrow, 3, f"=SUM(C{tot2}:L{tot2})/SUM(C{tot}:L{tot})").number_format = "0.000000"
        qrefs[b] = f"'5_Exposure'!$C${qrow}"
    expo.freeze_panes = "C4"

    # ---------- 6_Py_By_Factor (tidy long table) ----------
    pbf = wb.create_sheet("6_Py_By_Factor")
    pbf.append(["Benefit", "Cut", "Level", "Year", "PY", "", "band_lo", "band_hi"])
    for c in pbf[1]:
        c.font = BOLD
    levels_by: dict[str, dict[str, list[str]]] = {}
    for cut, _, _, ccol in CUTS:
        if cut == "AgeBand":
            levels_by[cut] = {b: [lab for lab, _, _ in BANDS] for b in BENEFITS}
        elif cut == "Gender":
            levels_by[cut] = {b: ["Female", "Male"] for b in BENEFITS}
        else:
            f = pd.read_csv(SRC / f"py_grid_{ {'OccClass':'occupation_class','Smoker':'smoker_status','State':'state','Channel':'distribution_channel','PremType':'premium_type','InsideSuper':'inside_super'}[cut] }.csv")
            levels_by[cut] = {b: sorted(f[f.benefit == b][ccol].astype(str).unique()) for b in BENEFITS}
    r = 2
    for b_i, b in enumerate(BENEFITS):
        for cut, pdcol_i, _, _ in CUTS:
            for lv in levels_by[cut][b]:
                for y_i, y in enumerate(YEARS):
                    s = strip_col(b_i, y_i)
                    if cut == "AgeBand":
                        lo, hi = next((lo, hi) for lab, lo, hi in BANDS if lab == lv)
                        pbf.cell(r, 7, lo); pbf.cell(r, 8, hi)
                        f_ = (f"=SUMPRODUCT((($D{r}-{PD}$T$2:$T${LAST})>=$G{r})*"
                              f"(($D{r}-{PD}$T$2:$T${LAST})<=$H{r})*{PD}${s}$2:${s}${LAST})")
                    else:
                        pcol = pdcol(pdcol_i)
                        f_ = (f"=SUMPRODUCT(({PD}${pcol}$2:${pcol}${LAST}=$C{r})*"
                              f"{PD}${s}$2:${s}${LAST})")
                    pbf.cell(r, 1, b); pbf.cell(r, 2, cut); pbf.cell(r, 3, lv); pbf.cell(r, 4, y)
                    pbf.cell(r, 5, f_).number_format = "#,##0.00"
                    r += 1
    PBF = "'6_Py_By_Factor'!"
    pbf.column_dimensions["G"].hidden = True
    pbf.column_dimensions["H"].hidden = True

    # ---------- 7_AE_Results ----------
    ae = wb.create_sheet("7_AE_Results")
    ae["A1"] = "A/E by cut (all study years pooled)"
    ae["A1"].font = Font(bold=True, size=12)
    subhead = []
    for b in BENEFITS:
        subhead += [f"{b} PY", f"{b} Actual", f"{b} Expected", f"{b} A/E"]
    rows_meta: list[tuple] = []   # (row, cut, level)
    r = 3
    for cut, _, clmcol, _ in CUTS:
        ae.cell(r, 1, f"Cut: {cut}").font = BOLD
        ae.cell(r + 1, 1, "Level").font = BOLD
        for j, s in enumerate(subhead, start=2):
            ae.cell(r + 1, 1 + j, s).font = BOLD
        r += 2
        all_levels = sorted({lv for b in BENEFITS for lv in levels_by[cut][b]},
                            key=lambda x: ([lab for lab, _, _ in BANDS].index(x)
                                           if cut == "AgeBand" else 0, x))
        for lv in all_levels:
            ae.cell(r, 1, lv)
            for b_i, b in enumerate(BENEFITS):
                c0 = 2 + b_i * 4
                cell_py = f"{gcl(c0)}{r}"
                ae.cell(r, c0,
                        f"=SUMIFS({PBF}$E:$E,{PBF}$A:$A,\"{b}\",{PBF}$B:$B,\"{cut}\",{PBF}$C:$C,$A{r})"
                        ).number_format = "#,##0.00"
                ae.cell(r, c0 + 1,
                        f"=COUNTIFS('3_Claims'!$A$2:$A${len(claims)+1},\"{b}\",'3_Claims'!${clmcol}$2:${clmcol}$"
                        f"{len(claims)+1},$A{r},'3_Claims'!$J$2:$J${len(claims)+1},1)")
                ae.cell(r, c0 + 2, f"={cell_py}*{qrefs[b]}").number_format = "#,##0.00"
                ae.cell(r, c0 + 3,
                        f"=IFERROR({gcl(c0+1)}{r}/{gcl(c0+2)}{r},\"\")").number_format = "0.0000"
            rows_meta.append((r, cut, lv))
            r += 1
        r += 1
    ae.freeze_panes = "B2"

    # ---------- 8_Summary ----------
    su = wb.create_sheet("8_Summary")
    su["A1"] = "Overall A/E — workbook vs generator model run"
    su["A1"].font = Font(bold=True, size=12)
    su.append(["Benefit", "PY", "Actual", "Expected", "Workbook A/E", "Model A/E", "Diff (pt)"])
    for c in su[2]:
        c.font = BOLD
    for i, b in enumerate(BENEFITS, start=3):
        su.cell(i, 1, b)
        su.cell(i, 2, f"=SUMIFS({PBF}$E:$E,{PBF}$A:$A,\"{b}\",{PBF}$B:$B,\"Gender\")").number_format = "#,##0.0"
        su.cell(i, 3, f"=COUNTIFS('3_Claims'!$A$2:$A${len(claims)+1},\"{b}\",'3_Claims'!$J$2:$J${len(claims)+1},1)")
        su.cell(i, 4, f"=B{i}*{qrefs[b]}").number_format = "#,##0.00"
        su.cell(i, 5, f"=C{i}/D{i}").number_format = "0.0000"
        m = metrics["generator_overall_ae"][b]["overall_ae"]
        su.cell(i, 6, m).fill = INPUT_FILL
        su.cell(i, 6).number_format = "0.0000"
        su.cell(i, 7, f"=(E{i}-F{i})*100").number_format = "0.00"
    su["A8"] = ("Workbook A/E re-anchors expected on its own Q_all; small diffs to the model run "
                "are by design (smoothed q table, 31-Dec age basis).")
    su.column_dimensions["A"].width = 30

    # ---------- oracle + AnswerKey ----------
    key = oracle(exp, claims, qtab, pymain, levels_by)
    ak = wb.create_sheet("AnswerKey")
    ak.append(list(key.columns))
    for c in ak[1]:
        c.font = BOLD
    for t in key.itertuples(index=False):
        ak.append(list(t))
    key.to_csv(DATA / "ae_process_answer_key.csv", index=False)
    json.dump({"cut_rows": [[r_, c_, lv] for r_, c_, lv in rows_meta],
               "qrefs_row": {b: int(qrefs[b].split("$")[-1]) for b in BENEFITS},
               "claims_rows": len(claims), "pol_rows": LAST,
               "expo_blocks": {b: 3 + i * 172 for i, b in enumerate(BENEFITS)}},
              (DATA / "ae_process_meta.json").open("w"))
    wb.save(OUT)
    print("saved", OUT, "| answer key rows:", len(key))


def oracle(exp, claims, qtab, pymain, levels_by):
    """Independent python mirror: PY by cut/year, Q_all, Actual, Expected, A/E."""
    # guards: workbook formulas assume these identities
    gmap = exp.set_index("policy_id")
    cl = claims.merge(exp[["policy_id", "gender", "occupation_class", "smoker_status",
                           "state", "distribution_channel", "premium_type", "inside_super"]],
                      on="policy_id")
    days = (cl["Onset"] - cl["policy_id"].map(gmap["date_of_birth"])).dt.days
    assert (days // 365 == cl["attained_age_at_onset"]).all()
    cl["band"] = cl["attained_age_at_onset"].map(band_of)
    cl["InWindow"] = (cl["Onset"].dt.year >= YEARS[0]) & (cl["Onset"].dt.year <= YEARS[-1])

    py = pymain.copy()
    py["band"] = py["age"].map(band_of)
    qmap = {(r_.benefit, r_.gender, int(r_.age)): r_.q for r_ in qtab.itertuples(index=False)}
    py["q"] = [qmap[(b, g, a)] for b, g, a in zip(py.benefit, py.gender, py.age)]
    fac_path = {"OccClass": "occupation_class", "Smoker": "smoker_status", "State": "state",
                "Channel": "distribution_channel", "PremType": "premium_type",
                "InsideSuper": "inside_super"}
    rows = []
    q_all = {}
    for b in BENEFITS:
        sub = py[py.benefit == b]
        q_all[b] = float((sub.py * sub.q).sum() / sub.py.sum())
        clb = cl[(cl.Benefit == b) & cl.InWindow]
        for cut, _, _, ccol in CUTS:
            for lv in levels_by[cut][b]:
                if cut == "Gender":
                    p = sub[sub.gender == lv]["py"].sum()
                elif cut == "AgeBand":
                    p = sub[sub.band == lv]["py"].sum()
                else:
                    f = pd.read_csv(SRC / f"py_grid_{fac_path[cut]}.csv")
                    f = f[(f.benefit == b) & (f[ccol].astype(str) == lv)]
                    p = f["py"].sum()
                actual = int((clb[ccol].astype(str) == lv).sum())
                expected = float(p) * q_all[b]
                rows.append({"Benefit": b, "Cut": cut, "Level": lv,
                             "PY": float(p), "Actual": actual, "Expected": expected,
                             "AE": actual / expected if expected > 0 else np.nan})
        rows.append({"Benefit": b, "Cut": "_Qall", "Level": "_all",
                     "PY": float(sub["py"].sum()), "Actual": 0,
                     "Expected": 0.0, "AE": q_all[b]})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    main()
