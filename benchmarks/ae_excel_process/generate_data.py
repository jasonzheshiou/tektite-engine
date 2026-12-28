#!/usr/bin/env python
"""Generate a fresh synthetic life book with the generator repo, then derive every
static input + ground-truth answer the excel-process workbook needs.

Basis (documented so the workbook is internally self-consistent):
  * Person-years: central exposure per policy-year strip, age = last birthday at 31 Dec.
  * q-table: implied q = generator Expected / person-years aggregated over years,
    smoothed +/-2 ages, rounded to 6 significant figures -> a "reinsurer table".
  * Workbook Expected: PY x q (x1.00 on-side adjustment kept as formula structure).
  * AnswerKey recomputes exactly what the workbook formulas will compute.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from experience.assumptions.model import Assumptions, N_POLICIES_DEFAULT, DEFAULT_TARGETS
from experience.application.orchestrator import run_pipeline
from experience.analysis.ae import _compute_one
from experience.domain.enums import BenefitType

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
DATA.mkdir(exist_ok=True)

SEED = 1213
N_POLICIES = 30_000
MIN_PY_CUT = 1_000.0

BENEFIT_ATTR = {
    BenefitType.DEATH: ("death_claims", "death_lapse_date", "has_death", "Death"),
    BenefitType.CI: ("ci_claims", "ci_lapse_date", "has_ci", "CI"),
    BenefitType.TPD: ("tpd_claims", "tpd_lapse_date", "has_tpd", "TPD"),
    BenefitType.IP: ("ip_claims", "ip_lapse_date", "has_ip", "IP"),
}

AGE_BANDS = [(18, 29), (30, 39), (40, 44), (45, 49), (50, 54), (55, 59), (60, 64), (65, 69), (70, 99)]
BAND_LABELS = [f"{lo}-{hi if hi < 99 else 'up'}" for lo, hi in AGE_BANDS]

FACTORS = [
    ("Gender", "gender"),
    ("Occupation Class", "occupation_class"),
    ("Smoker Status", "smoker_status"),
    ("State", "state"),
    ("Distribution Channel", "distribution_channel"),
    ("Premium Type", "premium_type"),
    ("Inside Super", "inside_super"),
]


def age_band(a: int) -> str:
    for (lo, hi), lab in zip(AGE_BANDS, BAND_LABELS):
        if lo <= a <= hi:
            return lab
    return "other"


def strip_rows(exp: pd.DataFrame, lapse_col: str, cover_col: str) -> pd.DataFrame:
    """Policy-year strips with central exposure; age = last birthday at 31 Dec."""
    cov = exp[exp[cover_col]].copy()
    start = pd.to_datetime(cov["policy_issue_date"])
    lapse = pd.to_datetime(cov[lapse_col], errors="coerce")
    expiry = pd.to_datetime(cov["policy_expiry_date"])
    dob = pd.to_datetime(cov["date_of_birth"])
    end = pd.concat([lapse, expiry], axis=1).min(axis=1)
    rows = []
    for yr in range(2015, 2025):
        ys, ye = pd.Timestamp(yr, 1, 1), pd.Timestamp(yr, 12, 31)
        s = np.maximum(start, ys)
        e = np.minimum(end, ye)
        days = (e - s).dt.days + 1
        keep = days > 0
        if not keep.any():
            continue
        r = pd.DataFrame({
            "policy_id": cov.loc[keep, "policy_id"].values,
            "year": yr,
            "py": (days[keep].values / 365.25),
            "age": (yr - dob[keep].dt.year).values.astype(int),
            "gender": cov.loc[keep, "gender"].values,
        })
        for lab, col in FACTORS:
            if col != "gender":
                r[col] = cov.loc[keep, col].values
        rows.append(r)
    return pd.concat(rows, ignore_index=True)


def main() -> None:
    ratio = N_POLICIES / N_POLICIES_DEFAULT
    targets = {b: max(30, int(round(v * ratio))) for b, v in DEFAULT_TARGETS.items()}
    assumptions = Assumptions(seed=SEED, n_policies=N_POLICIES, targets=targets)
    res = run_pipeline(assumptions)

    exp = res.store.exposure.copy()
    exp["inside_super"] = exp["inside_super"].map({True: "Yes", False: "No"})
    exp.to_csv(DATA / "exposure.csv", index=False)

    claims_raw = {b.value: getattr(res.store, BENEFIT_ATTR[b][0]).copy() for b in BenefitType}
    for name, cl in claims_raw.items():
        cl.to_csv(DATA / f"claims_{name.lower()}.csv", index=False)

    gen_expected = {b.value: _compute_one(b, res.store, assumptions, None) for b in BenefitType}

    factor_cols = [c for _, c in FACTORS if c not in ("gender", "occupation_class")]
    factor_join = exp.set_index("policy_id")[factor_cols]

    py_frames, claims_wide = {}, {}
    for b in BenefitType:
        attr, lapse_col, cover_col, name = BENEFIT_ATTR[b]
        py = strip_rows(exp, lapse_col, cover_col)
        py["band"] = py["age"].map(age_band)
        py_frames[name] = py

        cl = claims_raw[name].copy()
        cl = cl.join(factor_join, on="policy_id")
        if "primary_diagnosis_category" in cl.columns:
            cl = cl.rename(columns={"primary_diagnosis_category": "Diagnosis"})
        cl["band"] = cl["attained_age_at_onset"].map(age_band)
        cl["onset_year"] = pd.to_datetime(cl["claim_onset_date"]).dt.year
        cl["year"] = cl["onset_year"]
        claims_wide[name] = cl

    # implied smoothed reinsurer-style q table per (benefit, gender, age)
    q_rows = []
    for b in BenefitType:
        gen = gen_expected[b.value]
        py_age = py_frames[b.value].groupby(["age", "gender"])["py"].sum()
        e_age = gen.groupby(["Age", "Gender"])["Expected"].sum()
        ages = sorted({a for a, _ in e_age.index})
        for g in ["Male", "Female"]:
            ser = pd.Series({a: e_age.get((a, g), np.nan) / py_age.get((a, g), np.nan)
                             for a in ages}).astype(float)
            ser = ser.interpolate(limit_direction="both").rolling(5, center=True, min_periods=1).mean()
            for a in ages:
                q = float(f"{max(float(ser[a]), 0.0):.6g}") if pd.notna(ser[a]) else 0.0
                q_rows.append({"benefit": b.value, "gender": g, "age": int(a), "q": q})
    qtab = pd.DataFrame(q_rows)
    qtab.to_csv(DATA / "q_table.csv", index=False)

    py_main = pd.concat(
        {name: g.groupby(["age", "gender", "year"])["py"].sum().rename("py")
         for name, g in py_frames.items()}, names=["benefit"]
    ).reset_index()
    py_main.to_csv(DATA / "py_grid_age_gender_year.csv", index=False)

    for _, col in FACTORS:
        if col == "gender":
            continue
        pd.concat({name: g.groupby([col, "year"])["py"].sum().rename("py")
                   for name, g in py_frames.items()}, names=["benefit"]
                  ).reset_index().to_csv(DATA / f"py_grid_{col}.csv", index=False)

    def ae_block(actual: np.ndarray, expected: np.ndarray) -> dict:
        e = np.where(expected > 0, expected, np.nan)
        ae = np.where(e > 0, actual / e, np.nan)
        ci = 1.96 * np.sqrt(e) / e
        z = np.sqrt(e) / (1 + np.sqrt(e))
        return {"AERatio": ae, "LowerCI": ae - ci, "UpperCI": ae + ci, "CredibilityZ": z}

    for b in BenefitType:
        name = b.value
        py, cl = py_frames[name].copy(), claims_wide[name].copy()
        qm = qtab[qtab.benefit == name].set_index(["gender", "age"])["q"]
        py["e"] = py["py"] * [qm.get((g, a), 0.0) for g, a in zip(py["gender"], py["age"])]

        def cut(dims: list[str]) -> pd.DataFrame:
            if dims:
                act = cl.groupby(dims).size().rename("ClaimCount")
                joined = py.groupby(dims)[["py", "e"]].sum().join(act, how="left").fillna({"ClaimCount": 0})
            else:
                joined = pd.DataFrame({"ClaimCount": [len(cl)], "py": [py["py"].sum()], "e": [py["e"].sum()]})
            blk = ae_block(joined["ClaimCount"].to_numpy(float), joined["e"].to_numpy(float))
            out = joined[["py"]].assign(**{k: np.asarray(v) for k, v in blk.items()}).reset_index()
            out.insert(0, "Benefit", name)
            out["MeetsMinCohort"] = np.where(joined["py"].to_numpy() >= MIN_PY_CUT, 1, 0)
            return out

        parts = [cut([]).assign(Cut="Overall", Level="All")]
        parts.append(cut(["year"]).rename(columns={"year": "Level"}).assign(Cut="Calendar Year"))
        for lab, col in FACTORS:
            if col == "gender":
                continue
            parts.append(cut([col]).rename(columns={col: "Level"}).assign(Cut=lab))
        parts.append(cut(["band"]).rename(columns={"band": "Level"}).assign(Cut="Age Band"))
        py_gb = py.assign(gb=py["gender"] + "|" + py["band"])
        cl_gb = cl.assign(gb=cl["gender"] + "|" + cl["band"])
        joined = py_gb.groupby("gb")[["py", "e"]].sum().join(
            cl_gb.groupby("gb").size().rename("ClaimCount"), how="left").fillna({"ClaimCount": 0})
        blk = ae_block(joined["ClaimCount"].to_numpy(float), joined["e"].to_numpy(float))
        p = joined[["py"]].assign(**{k: np.asarray(v) for k, v in blk.items()}).reset_index()
        p = p.rename(columns={"gb": "Level"}).assign(Benefit=name, Cut="Gender x Age Band")
        p["MeetsMinCohort"] = np.where(joined["py"].to_numpy() >= MIN_PY_CUT, 1, 0)
        parts.append(p)
        # NOTE: no Diagnosis cut — diagnosis-level expected rates are internal to the
        # generator's Layer B; exposure carries no diagnosis, so an honest PY x q basis
        # cannot produce Expected by Diagnosis. Dashboard only does it for IP recovery.
        pd.concat(parts, ignore_index=True).to_csv(DATA / f"answer_key_{name}.csv", index=False)

    metrics = {
        "seed": SEED, "n_policies": N_POLICIES, "generated_on": str(date.today()),
        "targets": {b.value: t for b, t in targets.items()},
        "generator_overall_ae": res.summary["benefits"],
        "min_py_cut": MIN_PY_CUT,
        "bands": BAND_LABELS,
        "claims_rows": {k: int(len(v)) for k, v in claims_raw.items()},
        "total_py": {k: round(float(v["py"].sum()), 1) for k, v in py_frames.items()},
    }
    (DATA / "metrics.json").write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))
    print("data/ written:", sorted(p.name for p in DATA.glob("*.csv")))


if __name__ == "__main__":
    main()
