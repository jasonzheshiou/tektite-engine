"""frames2 — the two frame families the full statistical screen needs beyond the published eight.

IP Termination (the dashboard calls it the recovery line): every IP claim occupies monthly
cells; the assumed recovery curve for its diagnosis prices each cell; claims that ended by
Recovery/Return to Work count one event in their final month. Exposure is disabled-claim
years = cells ÷ 12 — a different unit from policy-years, and the two are never compared.

assumption_coverage: how much of each benefit's exposure the shipped assumption tables
actually priced — ages outside the table (clamped for Death, defaulted for the others) and
occupations with no multiplier. The coverage detector grades these shares.

Rules copied from the dashboard's own transforms, month-for-cell exact: a month is exposed
when its start (onset + k×30 days) falls on/after study_start and strictly before study_end,
and the claim is still open (duration > k).
"""
from __future__ import annotations

import json
import math
import numpy as np
import polars as pl

from py_ae import steps

RECOVERY = "IP Termination"
RECOVERED_LABEL = "Recovery/Return to Work"
MONTH_DAYS = 30
DIAGNOSIS = "PrimaryDiagnosisCategory"
POLICY_DIMS = ("Gender", "OccupationClass", "SmokerStatus", "State",
               "DistributionChannel", "PremiumType", "InsideSuper")
LABELS = {"Gender": "Gender", "OccupationClass": "Occupation Class", "SmokerStatus": "Smoker Status",
          "State": "State", "DistributionChannel": "Distribution Channel",
          "PremiumType": "Premium Type", "InsideSuper": "Inside Super", DIAGNOSIS: "Diagnosis"}
THRESHOLD = 1082.41          # full credibility: 5% error at 95%
CONF_Z = 1.959963984540054   # norm.ppf(0.975)
SCALE = 1000.0
MIN_COHORT = 30.0


def _byar(o: float, e: float, z: float = CONF_Z):
    """Byar's interval for a Poisson mean, as the dashboard's scorer applies it to O/E."""
    if e <= 0:
        return (math.nan, math.nan)
    lo = 0.0 if o == 0 else o * (1.0 - 1.0 / (9.0 * o) - z / (3.0 * math.sqrt(o))) ** 3 / e
    hi = (o + 1.0) * (1.0 - 1.0 / (9.0 * (o + 1.0)) + z / (3.0 * math.sqrt(o + 1.0))) ** 3 / e
    return (lo, hi)


def _scored(rows: list[dict], dims: tuple[str, ...]) -> pl.DataFrame:
    """Attach A/E, Byar interval and credibility to grouped rows — same columns both lines use."""
    out = []
    for r in rows:
        o, e, py = float(r["ClaimCount"]), float(r["ExpectedClaims"]), float(r["PersonYears"])
        ae = o / e if e > 0 else None
        lo, hi = _byar(o, e)
        z = min(o / THRESHOLD, 1.0)
        wa = (z * ae + (1.0 - z)) if (e > 0 and ae is not None) else None
        lvl = " | ".join(str(r.get(d, "")) for d in dims) if dims else "All durations"
        out.append({
                    "ClaimCount": int(o), "ExpectedClaims": e,
                    **({"Cells": int(r["Cells"])} if "Cells" in r else {}),
                    "PersonYears": py,
                    "AERatio": ae, "LowerCI": lo, "UpperCI": hi,
                    "Level": lvl if dims else "All durations",
                    "Dimension": " + ".join(LABELS.get(d, d) for d in dims) if dims else "All durations",
                    "CredibilityZ": z, "WeightedAE": wa, "MeetsMinCohort": py >= MIN_COHORT,
                    "ObservedRate": o / py * SCALE if py > 0 else None,
                    "AssumptionRate": e / py * SCALE if py > 0 else None,
                    "Benefit": RECOVERY})
    return pl.DataFrame(out)


def recovery_curves() -> dict[str, list[float]]:
    """The bundle's Layer-B assumed monthly recovery probabilities, per IP diagnosis.
    Routed through steps._block so a staged run reprices from the reader's own curve."""
    aa = steps._block(json.loads((steps.DATA / "metadata.json").read_text())["assumptions"]["actuarial_assumptions"])
    return {k: [float(x) for x in v] for k, v in aa["assumed_recovery_curves"]["IP"].items()}


def study_window() -> tuple[np.datetime64, np.datetime64]:
    a = json.loads((steps.DATA / "metadata.json").read_text())["assumptions"]
    return (np.datetime64(a["study_start"], "D"), np.datetime64(a["study_end"], "D"))


def recovery_months() -> pl.DataFrame:
    """Every exposed claim-month: year, event flag, expected probability, and the claim's dimensions."""
    claims = pl.read_csv(steps.DATA / "ip_claims.csv", try_parse_dates=True)
    snake_cols = [c for c in ("occupation_class", "smoker_status", "state", "distribution_channel",
                              "premium_type", "inside_super") if c in steps.policies().columns]
    pol = steps.policies().select(["policy_id", *snake_cols]).unique("policy_id")
    claims = claims.join(pol, on="policy_id", how="left")

    curves = recovery_curves()
    names = list(curves)
    width = max(len(v) for v in curves.values())
    matrix = np.full((len(names), width), np.nan)
    for i, n in enumerate(names):
        v = curves[n]
        matrix[i, : len(v)] = v

    codes = {n: i for i, n in enumerate(names)}
    diag = np.asarray([str(d) for d in claims["primary_diagnosis_category"].fill_null("Unknown").to_list()])
    code_idx = np.array([codes.get(d, -1) for d in diag], dtype=np.int64)
    durations = np.nan_to_num(claims["claim_duration_months"].to_numpy(), nan=0.0).astype(np.int64)
    onsets = np.asarray(claims["claim_onset_date"].to_list(), dtype="datetime64[D]")
    recovered = np.asarray([str(t) == RECOVERED_LABEL for t in claims["termination_reason"].fill_null("").to_list()])

    start64, end64 = study_window()
    usable = np.flatnonzero((code_idx >= 0) & (durations > 0) & (onsets < end64))
    months = np.arange(width, dtype=np.int64)
    starts = onsets[usable][:, None] + (months[None, :] * MONTH_DAYS).astype("timedelta64[D]")
    exposed = (starts >= start64) & (starts < end64) & (durations[usable][:, None] > months[None, :])
    r, c = np.nonzero(exposed)
    claim_of_row = usable[r]

    out = pl.DataFrame({
        "ExperienceYear": pd_year(starts[r, c]),
        "ClaimCount": (recovered[claim_of_row] & (durations[claim_of_row] - 1 == c)).astype(np.int64),
        "ExpectedClaims": matrix[code_idx[claim_of_row], np.minimum(c, width - 1)].astype(np.float64),
        DIAGNOSIS: diag[claim_of_row],
    })
    for snake, pascal in (("gender", "Gender"), ("occupation_class", "OccupationClass"),
                          ("smoker_status", "SmokerStatus"), ("state", "State"),
                          ("distribution_channel", "DistributionChannel"),
                          ("premium_type", "PremiumType"), ("inside_super", "InsideSuper")):
        if snake in claims.columns:
            vals = claims[snake].cast(pl.Utf8).fill_null("Unknown").to_numpy()
            out = out.with_columns(pl.Series(pascal, vals[claim_of_row]))
    return out


def pd_year(dates: np.ndarray) -> list[int]:
    return [int(str(d)[:4]) for d in dates]


def recovery_frames() -> dict[str, pl.DataFrame]:
    """The four scored recovery frames, mirroring the dashboard's grouping exactly."""
    months = recovery_months()
    dims = [d for d in (*POLICY_DIMS, DIAGNOSIS) if d in months.columns]

    by = months.group_by("ExperienceYear", maintain_order=True).agg(
        pl.col("ClaimCount").sum(), pl.col("ExpectedClaims").sum(), pl.len().alias("Cells"))
    by = by.sort("ExperienceYear")
    by_year = _scored(by.with_columns((pl.col("Cells") / 12.0).alias("PersonYears")).to_dicts(), ())
    by_year = by_year.with_columns(
        pl.Series("Level", [str(r["ExperienceYear"]) for r in by.to_dicts()]),
        pl.Series("Year", [int(r["ExperienceYear"]) for r in by.to_dicts()]),
        pl.lit("Experience year").alias("Dimension"))
    by_year = by_year.select(["Year"] + [c for c in by_year.columns if c != "Year"])

    factor_parts, fy_parts = [], []
    for d in dims:
        g = months.group_by(d, maintain_order=True).agg(pl.col("ClaimCount").sum(), pl.col("ExpectedClaims").sum(),
                                   pl.len().alias("Cells")).sort(d)
        rows = g.with_columns((pl.col("Cells") / 12.0).alias("PersonYears")).to_dicts()
        factor_parts.append(_scored(rows, (d,)))
        g2 = months.group_by(d, "ExperienceYear", maintain_order=True).agg(pl.col("ClaimCount").sum(),
                                                      pl.col("ExpectedClaims").sum(),
                                                      pl.len().alias("Cells")).sort([d, "ExperienceYear"])
        rows2 = g2.with_columns((pl.col("Cells") / 12.0).alias("PersonYears")).to_dicts()
        fy = _scored(rows2, (d,)).with_columns(
            pl.Series("Year", [int(r["ExperienceYear"]) for r in rows2]),
            pl.lit(LABELS.get(d, d)).alias("Dimension"))
        fy_parts.append(fy.select(["Year"] + [c for c in fy.columns if c != "Year"]))

    o_total = int(months["ClaimCount"].sum())
    e_total = float(months["ExpectedClaims"].sum())
    py_total = months.height / 12.0
    summary = _scored([{"ClaimCount": o_total, "ExpectedClaims": e_total, "PersonYears": py_total}], ())

    return {"recovery_summary": summary, "recovery_by_year": by_year,
            "recovery_by_factor": pl.concat(factor_parts),
            "recovery_by_factor_year": pl.concat(fy_parts)}


def coverage() -> pl.DataFrame:
    """Per-benefit priced-coverage shares straight from the χ² spine and the shipped tables."""
    sp = steps.spine()
    tables = steps.assumptions()["tables"]
    rows = []
    for b in ("Death", "CI", "TPD", "IP"):
        t = tables[b]
        lo, hi = min(t["ages"]), max(t["ages"])
        sub = sp.filter(pl.col("benefit") == b)
        py_total = float(sub["py"].sum())
        out_age = float(sub.filter((pl.col("age") < lo) | (pl.col("age") > hi))["py"].sum())
        un_occ = float(sub.filter(pl.col("occ") == "<Unmatched>")["py"].sum())
        clamped = int(t["default"] is None and out_age > 0)
        rows.append({"Benefit": b, "PersonYears": py_total, "Cells": sub.height,
                     "AgeOutsideTablePersonYears": out_age,
                     "OccupationUnmatchedPersonYears": un_occ,
                     "AgesClampedRatherThanDefaulted": clamped})
    return pl.DataFrame(rows)
