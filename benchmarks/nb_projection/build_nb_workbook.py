#!/usr/bin/env python
"""Build NB_projection.xlsx — a CLEAN, formula-driven new-business projection.

Design goals: readable by a human in one sitting.
  1_Assumptions   every input has a named range; formulas read like English
  2_Mortality     qx by age, Male/Female (from the synthetic study q-table)
  3_Lapse_Rates   annual lapse by policy year (first-year high, carried forward)
  4_Premium_Scale stepped (attained-age repricing) annual premium by age band
  5_Projection    ONE grid, one row per policy year: roll-forward -> cash flows -> PV
  6_Summary       EPV lines, PV of profit, margin, breakeven year
  7_Sensitivity   PV of profit at disc rate +/-1pt (recompute is one SUMPRODUCT)

Only hardcoded cells: assumption values, the three tables, README text, AnswerKey.
Mechanics covered: lapse, CPI indexation of SA + premium (capped), premium step-up
on age increase, PARTIAL lapse (SA reduced, separate track), claims, acquisition /
maintenance(inflating) / per-claim expenses, initial & renewal commissions.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as gcl
from openpyxl.workbook.defined_name import DefinedName

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
OUT = HERE / "NB_projection.xlsx"

A = Font(bold=True)
INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")   # yellow = input
CALC_FILL = PatternFill("solid", fgColor="DDEBF7")    # blue = calc
TOP = Border(top=Side(style="thin"))

TERM = 25
ENTRY_AGE = 35

ASSUMPTIONS = [  # (name, label, value, fmt)
    ("Entry_Age", "Entry age", ENTRY_AGE, "0"),
    ("Term_Yrs", "Term (years)", TERM, "0"),
    ("Pol_Count_0", "Policies issued (new business)", 10_000, "#,##0"),
    ("SA0", "Sum assured per policy ($)", 500_000, "#,##0"),
    ("Sex", "Sex ('Male'/'Female')", "Male", "@"),
    ("CPI", "Indexation: annual CPI", 0.025, "0.0%"),
    ("Index_Cap", "Indexation: annual cap", 0.10, "0.0%"),
    ("Disc_Rate", "Discount rate (nominal)", 0.06, "0.0%"),
    ("Infl_Rate", "Expense inflation", 0.025, "0.0%"),
    ("Comm_Init", "Commission — initial (% of first-yr prem)", 0.40, "0.0%"),
    ("Comm_Renew", "Commission — renewal (% of prem)", 0.05, "0.0%"),
    ("Exp_Acq", "Expense — acquisition ($ per new policy)", 150.0, "#,##0"),
    ("Exp_Maint", "Expense — maintenance ($ per policy p.a.)", 60.0, "#,##0"),
    ("Exp_Claim", "Expense — per claim ($)", 250.0, "#,##0"),
    ("Part_Start_Yr", "Partial lapse: first policy year", 6, "0"),
    ("Part_Rate", "Partial lapse: rate (of full policies)", 0.02, "0.0%"),
    ("Red_Factor", "Partial lapse: remaining SA fraction", 0.50, "0%"),
]


def build_tables():
    q = pd.read_csv(HERE.parent / "ae_excel_process" / "data" / "q_table.csv")
    d = q[q.benefit == "Death"]
    mort = d.pivot(index="age", columns="gender", values="q").fillna(0.0)
    ages = list(range(18, 101))
    mort_tab = [(a, float(mort.loc[a, "Male"]) if a in mort.index else 0.0,
                 float(mort.loc[a, "Female"]) if a in mort.index else 0.0) for a in ages]
    lapse_tab = [(y, 0.12 if y == 1 else 0.07 if y == 2 else 0.05 if y == 3 else 0.04 if y == 4 else 0.035)
                 for y in range(1, TERM + 1)]
    bands = [(18, 39), (40, 49), (50, 59), (60, 69), (70, 99)]
    prem_tab = []
    for lo, hi in bands:
        qm = float(np.mean([r[1] for r in mort_tab if lo <= r[0] <= hi]))
        prem_tab.append((lo, round(qm * 500_000 * 1.40, 0)))  # cost-of-benefit + 40% loading, SA 500k basis
    return mort_tab, lapse_tab, prem_tab


def main() -> None:
    DATA.mkdir(exist_ok=True)
    mort_tab, lapse_tab, prem_tab = build_tables()
    wb = Workbook()
    wb.remove(wb.active)

    # ---- 0_README ----
    ws = wb.create_sheet("0_README")
    for line in [
        "NB_PROJECTION — new business term-life projection, single model point, formula-driven.",
        "Flow: 1_Assumptions + tables (yellow = inputs) -> 5_Projection (one row per policy year) -> 6_Summary / 7_Sensitivity.",
        "Projection columns: roll-forward (two tracks: FULL and PARTIAL-lapse) -> cash flows -> PV.",
        "Premium steps up at each age band (4_Premium_Scale) and with indexation (capped CPI).",
        "Partial lapse: full policies move to a PART track paying/premium-ing at Red_Factor of SA.",
        "Every non-yellow cell is a formula. AnswerKey tab mirrors all of it in values.",
    ]:
        ws.append([line])
    ws["A1"].font = Font(bold=True, size=13)
    ws.column_dimensions["A"].width = 110

    # ---- 1_Assumptions ----
    asm = wb.create_sheet("1_Assumptions")
    asm.append(["No.", "Input", "Value", "Format"])
    for c in asm[1]:
        c.font = A
    for i, (name, label, val, fmt) in enumerate(ASSUMPTIONS, start=2):
        asm.cell(i, 1, i - 1)
        asm.cell(i, 2, label)
        cell = asm.cell(i, 3, val)
        cell.fill = INPUT_FILL
        cell.number_format = fmt
        wb.defined_names.add(DefinedName(name, attr_text=f"'1_Assumptions'!$C${i}"))
    asm.column_dimensions["B"].width = 40
    asm.column_dimensions["C"].width = 14

    # ---- 2_Mortality ----
    mo = wb.create_sheet("2_Mortality")
    mo.append(["Mortality table (synthetic study, Death benefit)"])
    mo.append(["Age", "q Male", "q Female"])
    mo["A2"].font = mo["B2"].font = mo["C2"].font = A
    for a, qm, qf in mort_tab:
        mo.append([a, qm, qf])
    for row in mo.iter_rows(min_row=3, min_col=2, max_col=3):
        for c in row:
            c.number_format = "0.00000"
    mo.column_dimensions["A"].width = 8

    # ---- 3_Lapse_Rates ----
    la = wb.create_sheet("3_Lapse_Rates")
    la.append(["Annual lapse rate by policy year"])
    la.append(["Policy year", "Lapse rate"])
    la["A2"].font = la["B2"].font = A
    for y, r in lapse_tab:
        la.append([y, r])
    for row in la.iter_rows(min_row=3, min_col=2, max_col=2):
        for c in row:
            c.number_format = "0.0%"
            c.fill = INPUT_FILL

    # ---- 4_Premium_Scale ----
    pr = wb.create_sheet("4_Premium_Scale")
    pr.append(["Stepped premium: annual premium per policy (on 500k SA), from age band onwards"])
    pr.append(["From age", "Annual premium $", "Note"])
    for c in pr[2]:
        c.font = A
    for lo, p in prem_tab:
        pr.append([lo, p, f"from age {lo}; loaded cost-of-benefit"])
    for row in pr.iter_rows(min_row=3, min_col=2, max_col=2):
        for c in row:
            c.number_format = "#,##0"
            c.fill = INPUT_FILL
    pr.column_dimensions["A"].width = 10
    pr.column_dimensions["B"].width = 16
    pr.column_dimensions["C"].width = 34

    # ---- 5_Projection ----
    pj = wb.create_sheet("5_Projection")
    headers = ["Policy year t", "Attained age", "Index factor", "SA per policy",
               "Premium p.a. per policy", "Lapse rate", "q_x", "Partial-lapse rate",
               "Policies in force — FULL", "Policies in force — PARTIAL",
               "Claims (equiv policies)", "Full out-force", "Partial out-force",
               "SA-weighted policies", "Premiums $", "Claim cost $", "Commissions $",
               "Expenses $", "Pre-tax profit $", "Discount factor", "PV profit $", "Cumulative PV $"]
    assert len(headers) == 22  # A..V
    pj.append([None] * 22)  # row1 blank title spacer
    pj.append(headers)      # row 2? -> use row 2 header, data from row 3? keep header row 2, title row1
    pj.cell(1, 1, "New business projection — one row per policy year").font = Font(bold=True, size=12)
    first, last = 3, 2 + TERM
    for j, h in enumerate(headers, start=1):
        c = pj.cell(2, j, h)
        c.font = Font(bold=True, size=9)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        c.border = TOP
    for t in range(1, TERM + 1):
        r = 2 + t
        prev = r - 1
        m = (
            f"MIN(CPI,Index_Cap)"
        )
        pj.cell(r, 1, t)
        pj.cell(r, 2, "=Entry_Age+A{r}-1".format(r=r))
        pj.cell(r, 3, "=1" if t == 1 else "=C{p}*(1+MIN(CPI,Index_Cap))".format(p=prev))
        pj.cell(r, 4, "=SA0*C{r}".format(r=r))
        pj.cell(r, 5, "=VLOOKUP(B{r},'4_Premium_Scale'!$A$3:$B$7,2,TRUE)*(SA0/500000)*C{r}".format(r=r))
        pj.cell(r, 6, "=VLOOKUP(A{r},'3_Lapse_Rates'!$A$3:$B$27,2,FALSE)".format(r=r))
        pj.cell(r, 7, "=VLOOKUP(B{r},'2_Mortality'!$A$3:$C$85,IF(Sex=\"Male\",2,3),TRUE)".format(r=r))
        pj.cell(r, 8, "=IF(A{r}<Part_Start_Yr,0,Part_Rate)".format(r=r))
        pj.cell(r, 9, "=Pol_Count_0" if t == 1 else "=L{p}".format(p=prev))
        pj.cell(r, 10, "=0" if t == 1 else "=M{p}".format(p=prev))
        pj.cell(r, 11, "=G{r}*(I{r}+J{r}*Red_Factor)".format(r=r))
        pj.cell(r, 12, "=I{r}*(1-G{r}-F{r}-H{r})".format(r=r))
        pj.cell(r, 13, "=J{r}*(1-G{r}-F{r})+I{r}*H{r}".format(r=r))
        pj.cell(r, 14, "=I{r}+J{r}*Red_Factor".format(r=r))
        pj.cell(r, 15, "=E{r}*N{r}".format(r=r))
        pj.cell(r, 16, "=K{r}*D{r}".format(r=r))
        pj.cell(r, 17, "=IF(A{r}=1,Comm_Init*E{r}*I{r},Comm_Renew*O{r})".format(r=r))
        pj.cell(r, 18, "=IF(A{r}=1,Exp_Acq*Pol_Count_0,Exp_Maint*(I{r}+J{r})*(1+Infl_Rate)^(A{r}-1))"
                       "+Exp_Claim*K{r}".format(r=r))
        pj.cell(r, 19, "=O{r}-P{r}-Q{r}-R{r}".format(r=r))
        pj.cell(r, 20, "=1/(1+Disc_Rate)^A{r}".format(r=r))
        pj.cell(r, 21, "=S{r}*T{r}".format(r=r))
        pj.cell(r, 22, "=U{}".format(r) if t == 1 else "=V{p}+U{r}".format(p=prev, r=r))
        for col in range(3, 23):
            pj.cell(r, col).fill = CALC_FILL
        for col in (4, 5, 15, 16, 17, 18, 19, 21, 22):
            pj.cell(r, col).number_format = "#,##0"
        for col in (6, 7, 8):
            pj.cell(r, col).number_format = "0.000%"
        pj.cell(r, 3).number_format = "0.000"
    pj.freeze_panes = "C3"
    for j, w in enumerate([6, 6, 7, 10, 10, 7, 8, 8, 10, 10, 9, 9, 9, 9, 11, 11, 10, 10, 11, 8, 11, 12], start=1):
        pj.column_dimensions[gcl(j)].width = w

    # ---- 6_Summary ----
    su = wb.create_sheet("6_Summary")
    su.append(["New business value summary"])
    su["A1"].font = Font(bold=True, size=12)
    rows = [
        ("PV of premiums", f"=SUMPRODUCT('5_Projection'!$O${first}:$O${last},'5_Projection'!$T${first}:$T${last})", "#,##0"),
        ("PV of claims", f"=SUMPRODUCT('5_Projection'!$P${first}:$P${last},'5_Projection'!$T${first}:$T${last})", "#,##0"),
        ("PV of commissions", f"=SUMPRODUCT('5_Projection'!$Q${first}:$Q${last},'5_Projection'!$T${first}:$T${last})", "#,##0"),
        ("PV of expenses", f"=SUMPRODUCT('5_Projection'!$R${first}:$R${last},'5_Projection'!$T${first}:$T${last})", "#,##0"),
        ("PV of pre-tax profit (VNB, pre-tax)", f"=SUM('5_Projection'!$U${first}:$U${last})", "#,##0"),
        ("VNB margin (profit / premiums)", "=B6/B2", "0.0%"),
        ("Breakeven policy year", f"=COUNTIF('5_Projection'!$V${first}:$V${last},\"<0\")+1", "0"),
        ("Policies surviving to end of term", f"=SUM('5_Projection'!$L${last}:$M${last})", "#,##0"),
    ]
    for i, (lab, f, fmt) in enumerate(rows, start=2):
        su.cell(i, 1, lab)
        c = su.cell(i, 2, f)
        c.number_format = fmt
        c.fill = CALC_FILL
    su.column_dimensions["A"].width = 34

    # ---- 7_Sensitivity ----
    se = wb.create_sheet("7_Sensitivity")
    se.append(["PV of pre-tax profit at alternative discount rates"])
    for i, rr in enumerate([0.05, 0.06, 0.07], start=3):
        se.cell(i, 1, rr).number_format = "0.0%"
        se.cell(i, 1).fill = INPUT_FILL
        se.cell(i, 2, f"=SUMPRODUCT('5_Projection'!$S${first}:$S${last}/(1+A{i})^'5_Projection'!$A${first}:$A${last})")
        se.cell(i, 2).number_format = "#,##0"
        se.cell(i, 2).fill = CALC_FILL
    se["A2"] = "Discount rate"
    se["B2"] = "PV profit $"
    se["A2"].font = se["B2"].font = A
    se.column_dimensions["A"].width = 14

    # ---- AnswerKey (values mirror, python) ----
    key = oracle(mort_tab, lapse_tab, prem_tab)
    ak = wb.create_sheet("AnswerKey")
    ak.append(list(key.columns))
    for c in ak[1]:
        c.font = A
    for t in key.itertuples(index=False):
        ak.append(list(t))
    key.to_csv(DATA / "nb_answer_key.csv", index=False)
    json.dump({"term": TERM, "first_row": first, "last_row": last}, (DATA / "nb_meta.json").open("w"))
    wb.save(OUT)
    print("saved", OUT)
    print(key.tail(3).to_string())


def oracle(mort_tab, lapse_tab, prem_tab):
    """Pure-python mirror of every Projection formula."""
    vals = {n: v for n, _, v, _ in ASSUMPTIONS}
    mort = {a: (qm, qf) for a, qm, qf in mort_tab}
    lap = dict(lapse_tab)

    def band_prem(age):
        p = None
        for lo, pp in prem_tab:
            if age >= lo:
                p = pp
        return p

    rows = []
    idx = 1.0
    full_in, part_in = float(vals["Pol_Count_0"]), 0.0
    cum = 0.0
    for t in range(1, vals["Term_Yrs"] + 1):
        if t > 1:
            idx *= min(1 + vals["CPI"], 1 + vals["Index_Cap"])
        age = vals["Entry_Age"] + t - 1
        sa_pp = vals["SA0"] * idx
        prem_pp = band_prem(age) * (vals["SA0"] / 500000) * idx
        lapse = lap[t]
        qm, qf = mort[age]
        qx = qm if vals["Sex"] == "Male" else qf
        part = 0.0 if t < vals["Part_Start_Yr"] else vals["Part_Rate"]
        rf = vals["Red_Factor"]
        claims = qx * (full_in + part_in * rf)
        full_out = full_in * (1 - qx - lapse - part)
        part_out = part_in * (1 - qx - lapse) + full_in * part
        sa_pol = full_in + part_in * rf
        premiums = prem_pp * sa_pol
        claim_cost = claims * sa_pp
        commission = (vals["Comm_Init"] * prem_pp * full_in if t == 1
                      else vals["Comm_Renew"] * premiums)
        expenses = ((vals["Exp_Acq"] * vals["Pol_Count_0"] if t == 1
                     else vals["Exp_Maint"] * (full_in + part_in) * (1 + vals["Infl_Rate"]) ** (t - 1))
                    + vals["Exp_Claim"] * claims)
        pbt = premiums - claim_cost - commission - expenses
        df = 1 / (1 + vals["Disc_Rate"]) ** t
        pv = pbt * df
        cum += pv
        rows.append({"t": t, "age": age, "Index": idx, "SA_pp": sa_pp, "Prem_pp": prem_pp,
                     "Lapse": lapse, "qx": qx, "PartRate": part,
                     "Full_in": full_in, "Part_in": part_in, "Claims": claims,
                     "Full_out": full_out, "Part_out": part_out, "SA_pol": sa_pol,
                     "Premiums": premiums, "ClaimCost": claim_cost, "Commission": commission,
                     "Expenses": expenses, "PBT": pbt, "DF": df, "PV": pv, "CumPV": cum})
        full_in, part_in = full_out, part_out
    return pd.DataFrame(rows)


if __name__ == "__main__":
    main()
