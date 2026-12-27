"""screen_rest — the remaining detectors of the rebuilt screen (d15, d40, d50, d60, d70, d80, dA0).

Same discipline as screen.py: every formula ported from the dashboard's own code, every number
reproduced against the frozen live dump (benchmarks/eid_screen/live_per_detector.json).
"""
from __future__ import annotations

import math
from typing import Optional

import numpy as np
import polars as pl
from scipy import stats as sps

from py_ae import steps, frames2
from py_ae.screen import Finding, LINES, RECOVERY, FULL_CRED, DIM_LABELS, _byar, _r
from py_ae.screen_core import (one_sample_test, two_rate_test, mann_kendall, theilsen_slope,
                               dispersion_widened_interval, interval_agrees_with_test,
                               ci_excludes_parity, gini, top_share, permutation_p)
from py_ae import screen_shape


# ── d15: shape ──────────────────────────────────────────────────────────────
def d15_shape(ctx) -> list[Finding]:
    out = []
    for line in sorted(LINES):
        cont_cohort = _cohort6(ctx, line)
        y, o, e = cont_cohort["year"], cont_cohort["claims"], cont_cohort["expected"]
        disp = ctx.dispersion(line)
        contest = screen_shape.contest(line, y, o, e, disp.phi)
        if not contest.interpretable:
            continue
        best = contest.best
        p = best.calibrated_p
        phi_lower, phi_upper = disp.phi_lower, disp.phi_upper
        basis = "none"
        if best.is_shape and p <= ctx.strong:
            basis, sev = "shape", "material"
        elif best.is_shape and p < ctx.alpha:
            basis, sev = "shape", "watch"
        elif disp.credible and phi_lower is not None and phi_lower > 1.0:
            basis = "volatility"
            sev = "material" if phi_lower >= 2.0 else "watch"
        else:
            basis, sev = "none", "info"
        margins = {f.shape + ("_volatile" if f.volatile else ""): f.margin for f in contest.fits}
        f = Finding(id=f"shape|{line}", detector="shape", kind="test", subject=line,
                    measure=line, severity=sev, found=(basis == "shape"), tests_run=1,
                    cross_check=None, verdict=best.label)
        shape_name = ("none" if basis == "none" else "volatility" if basis == "volatility"
                      else best.shape)
        ranked = contest.ranked()
        runner = ranked[1] if len(ranked) > 1 else None
        f.statistics.update({
            "shape": shape_name, "shape_label": best.label,
            "direction": best.direction, "magnitude": _r(best.magnitude, 4),
            "magnitude_pct": (_r(best.magnitude * 100.0, 2) if (basis == "shape" and best.shape == "drift") else ""),
            "sigma_year": _r(best.sigma_year, 4),
            "runner_up": runner.label if runner else None,
            "runner_up_margin": _r(best.margin - runner.margin, 2) if runner else None,
            "window_first_year": int(best.first_year) if getattr(best, "first_year", None) else int(y[0]),
            "window_last_year": int(best.last_year) if getattr(best, "last_year", None) else int(y[-1]),
            "years_dropped_by_min_cohort": cont_cohort["dropped"],
            "fitted_level": _r(best.level, 4), "baseline_level": _r(best.baseline_level, 4),
            "margin_over_flat": _r(best.margin, 2),
            "margin_step": _r(margins.get("step", 0.0), 2),
            "margin_drift": _r(margins.get("drift", 0.0), 2),
            "margin_shock": _r(margins.get("shock", 0.0), 2),
            "margin_volatility": _r(margins.get("flat_volatile", margins.get("flat", 0.0)), 2),
            "calibrated_p": _r(p, 6), "null_margin_95": _r(contest.null_95, 2),
            "claim_basis": basis, "dispersion_phi": _r(disp.phi, 3),
            "dispersion_phi_lower": _r(phi_lower, 3) if phi_lower is not None else None,
            "dispersion_phi_upper": _r(phi_upper, 3) if phi_upper is not None else None,
            "dispersion_years": disp.years, "years_used": contest.years,
            "alpha": _r(ctx.alpha, 6)})
        out.append(f)
    return out


# ── d40: evidence ───────────────────────────────────────────────────────────
def d40_evidence(ctx) -> list[Finding]:
    out = []
    z = 1.959963984540054
    for line in LINES:
        s = ctx.summary(line)
        phi = ctx.phi(line)
        c, e, py = s["claims"], s["expected"], s["py"]
        _, p_raw = one_sample_test(c, e, phi)
        lo, hi = _byar(c, e)
        floor = 0.5 * z / math.sqrt(c) * math.sqrt(max(1.0, phi)) if c > 0 else None
        wid = dispersion_widened_interval(s["ae"], lo, hi, phi) or (lo, hi)
        half = (hi - lo) / 2.0 / s["ae"] if s["ae"] else None
        suspect = (half is not None and floor is not None and c > 0 and half < floor)
        ratio_full = c / FULL_CRED
        agrees = None if suspect else interval_agrees_with_test(wid[0], wid[1], p_raw, ctx.alpha)
        if suspect:
            sev, verdict = "material", "the interval is too tight to believe"
        elif ratio_full >= 1.0 and half is not None and half <= 0.05:
            sev, verdict = "info", "fully credible at trading precision"
        elif ratio_full >= 0.3:
            sev, verdict = "watch", "near full credibility"
        else:
            sev, verdict = "material", "not credible enough to trade on"
        f = Finding(id=f"evidence|{line}", detector="evidence", kind="caveat",
                    subject=f"{line} evidence", measure=line, severity=sev, found=True,
                    tests_run=0, cross_check=(None if suspect else agrees), verdict=verdict)
        f.statistics.update({
            "claims": _r(c, 0), "expected_claims": _r(e, 1), "ae": _r(s["ae"], 4),
            "person_years": _r(py, 1), "credibility_z": _r(s["z"], 4),
            "dispersion_phi": _r(phi, 3), "p_value": _r(p_raw, 6),
            "interval_and_test_agree": agrees,
            "full_credibility_claims": FULL_CRED,
            "claims_over_requirement": _r(ratio_full, 4),
            "relative_precision": _r(half, 4), "interval_half_width": _r(half, 4),
            "precision_floor": _r(floor, 4), "interval_too_tight": bool(suspect),
            "alpha": _r(ctx.alpha, 6)})
        out.append(f)
    # evidence|cut — how much of the expected book sits on thin level cells (_pockets rule)
    rows_all = _factor_rows_all()
    tot_exp = sum(r["expected"] for r in rows_all)
    thin = [r for r in rows_all if r["claims"] < 0.5 * FULL_CRED]
    thin_exp = sum(r["expected"] for r in thin)
    share = thin_exp / tot_exp if tot_exp else 0.0
    sev = "material" if share >= 0.5 else "watch" if share >= 0.2 else "info"
    thinnest = sorted(thin, key=lambda r: r["expected"])[:5]
    f = Finding(id="evidence|cut", detector="evidence", kind="caveat",
                subject="cohort thinness", measure="All", severity=sev, found=True,
                tests_run=0, verdict="thin cells dominate" if share >= 0.5 else "some thin cells")
    f.statistics.update({
        "cells": len(rows_all), "thin_cells": len(thin), "thin_z_threshold": 0.5,
        "expected_claims_below_z": _r(thin_exp, 1), "expected_claims_in_cut": _r(tot_exp, 1),
        "share_below_z": _r(share, 4), "suppressed_cells": 0,
        "thinnest_levels": [f"{r['measure']} \u00b7 {r['dimension']}={r['level']}" for r in thinnest]})
    out.append(f)
    return out


# ── d50: hypothesis (cell shape within year) ────────────────────────────────
def d50_hypothesis(ctx) -> list[Finding]:
    out = []
    spine = steps.spine()
    chi_frame = None
    for line in ("Death", "CI", "TPD", "IP"):
        cells = spine.filter(pl.col("benefit") == line)
        per_year = []
        for year, block in cells.group_by("year", maintain_order=True):
            e_tot = block["expected"].sum()
            if e_tot <= 0 or len(block) < 2:
                continue
            keep = block.filter(pl.col("expected") > 0)
            f_fac = keep["actual"].sum() / keep["expected"].sum()
            fit = keep["expected"].to_numpy() * f_fac
            obs = keep["actual"].to_numpy()
            stat = float(np.sum((obs - fit) ** 2 / fit))
            per_year.append((year, obs, keep["expected"].to_numpy(), stat, len(keep) - 1))
        chi2_w = float(sum(t[3] for t in per_year))
        df_w = int(sum(t[4] for t in per_year))
        cells_used = int(sum(t[2].size for t in per_year))
        thin = int(sum(np.sum(t[2] < 1.0) for t in per_year))
        cell_parts = [(t[1] - t[2] * (t[1].sum() / t[2].sum())) ** 2 / (t[2] * (t[1].sum() / t[2].sum()))
                      for t in per_year]
        all_cells = np.sort(np.concatenate(cell_parts))[::-1]
        top3 = float(all_cells[:3].sum() / chi2_w) if chi2_w > 0 else 0.0
        total_claims = float(sum(t[1].sum() for t in per_year))
        p_null = _cellshape_p(line, per_year, chi2_w)
        graded_by = "null-calibrated" if p_null is not None else "not calibrated"
        if p_null is None:
            sev = "info"
        elif p_null <= ctx.strong:
            sev = "material"
        elif p_null < ctx.alpha:
            sev = "watch"
        else:
            sev = "info"
        f = Finding(id=f"hypothesis|{line}", detector="hypothesis", kind="test",
                    subject=f"{line} goodness of fit", measure=line, severity=sev,
                    found=(sev != "info"), tests_run=1, cross_check=True,
                    verdict="assumption shape rejected" if sev != "info" else "shape survives")
        f.statistics.update({
            "chi2_within_year": _r(chi2_w, 2), "df_within_year": df_w,
            "p_null_calibrated": p_null, "graded_by": graded_by,
            "null_draws": 1000, "cells_used": cells_used, "cells_excluded": 0,
            "share_excluded": 0.0, "cells_thin_share": _r(thin / cells_used if cells_used else 0, 4),
            "top3_share_of_chi2": _r(top3, 4), "total_claims_in_test": _r(total_claims, 0),
            "numerator_basis": "incurred"})
        out.append(f)
    return out


def _cellshape_p(line: str, per_year, observed_stat: float) -> Optional[float]:
    """d50 null: Poisson draws of the expected cells, same within-year statistic.
    1000 draws, seed 20261028 fixed, no per-line offset (_cellshape.py)."""
    rng = np.random.default_rng(20261028)
    exp_arrays = [t[2] for t in per_year]
    n_exp = sum(len(a) for a in exp_arrays)
    values = []
    for _ in range(1000):
        flat = rng.poisson(np.concatenate(exp_arrays)).astype(float)
        pos = 0
        stat = 0.0
        for a in exp_arrays:
            draw = flat[pos:pos + len(a)]
            pos += len(a)
            tot = a.sum()
            if tot <= 0 or len(a) < 2:
                continue
            f = draw.sum() / tot
            fit = a * f
            stat += float(np.sum((draw - fit) ** 2 / fit))
        values.append(stat)
    values.sort()
    return permutation_p(values, observed_stat)


# ── d60: period shift ───────────────────────────────────────────────────────
def d60_period_shift(ctx) -> list[Finding]:
    out = []
    for line in sorted(LINES):
        d = ctx._cohort(line)
        y, o, e, py = d["year"], d["claims"], d["expected"], None
        n = len(y)
        mid = n // 2
        phi = ctx.phi(line)
        _, stat_raw, p_raw = two_rate_test(sum(o[:mid]), sum(e[:mid]), sum(o[mid:]), sum(e[mid:]), phi)
        graded = stat_raw
        floors = ctx.floors(line, "period_shift", y, o, e)
        p_cal = floors.p_value(graded)
        graded_by = "null-calibrated" if p_cal is not None else f"χ²₁, not calibrated ({floors.note})"
        if p_cal is None:
            p_cal = p_raw
        if p_cal <= ctx.strong:
            sev = "material"
        elif p_cal < ctx.alpha:
            sev = "watch"
        else:
            sev = "info"
        ec, ee = sum(o[:mid]), sum(e[:mid])
        lc, le = sum(o[mid:]), sum(e[mid:])
        ea, la = ec / ee, lc / le
        pyl_e = sum(d["py"][:mid])
        pyl_l = sum(d["py"][mid:])
        elo, ehi = _byar(ec, ee)
        llo, lhi = _byar(lc, le)
        w_e = dispersion_widened_interval(ea, elo, ehi, phi) or (elo, ehi)
        w_l = dispersion_widened_interval(la, llo, lhi, phi) or (llo, lhi)
        at_early_rate = le * ea
        f = Finding(id=f"period_shift|{line}", detector="period_shift", kind="test",
                    subject=line, measure=line, severity=sev, found=True, tests_run=1,
                    cross_check=None,
                    verdict="stepped" if sev != "info" else "no shift at the midpoint")
        f.statistics.update({
            "early_years": f"{y[0]}-{y[mid - 1]}", "late_years": f"{y[mid]}-{y[-1]}",
            "midpoint_year": int(y[mid - 1]),
            "early_claims": _r(ec, 0), "early_expected": _r(ee, 1), "early_ae": _r(ea, 4),
            "late_claims": _r(lc, 0), "late_expected": _r(le, 1), "late_ae": _r(la, 4),
            "early_lower_ci": _r(w_e[0], 4), "early_upper_ci": _r(w_e[1], 4),
            "late_lower_ci": _r(w_l[0], 4), "late_upper_ci": _r(w_l[1], 4),
            "early_person_years": _r(pyl_e, 1), "late_person_years": _r(pyl_l, 1),
            "ratio_late_over_early": _r(la / ea, 4) if ea else None,
            "expected_at_early_rate": _r(at_early_rate, 0),
            "excess_claims_vs_early": _r(lc - at_early_rate, 0),
            "chi_squared": _r(graded, 2), "dispersion_phi": _r(phi, 3),
            "p_value": _r(p_raw, 6), "p_null_calibrated": _r(p_cal, 6),
            "graded_by": graded_by, **floors.published(), "alpha": _r(ctx.alpha, 6),
            "years_used": n, "years_dropped_by_min_cohort": d["dropped"]})
        out.append(f)
    return out


# ── d70: concentration ──────────────────────────────────────────────────────
def d70_concentration(ctx) -> list[Finding]:
    out = []
    for line in sorted(LINES):
        rows = _factor_rows(line)
        excess = [(r["dimension"], r["level"], max(0.0, r["claims"] - r["expected"])) for r in rows]
        total_excess = sum(t[2] for t in excess)
        if total_excess <= 0:
            continue
        excess_sorted = sorted(excess, key=lambda t: -t[2])
        share = top_share([t[2] for t in excess_sorted], 3)
        vec = [t[2] for t in sorted(excess, key=lambda t: t[2])]
        g = gini(vec)
        adverse = sum(1 for r in rows if r["claims"] > r["expected"])
        fav = sum(min(0.0, r["claims"] - r["expected"]) for r in rows)
        if share >= 0.6 and len(rows) >= 4:
            sev = "material"
        elif share >= 0.4:
            sev = "watch"
        else:
            sev = "info"
        top = excess_sorted[:3]
        f = Finding(id=f"concentration|{line}", detector="concentration", kind="descriptive",
                    subject=f"{line} excess concentration", measure=line, severity=sev,
                    found=True, tests_run=0,
                    verdict="concentrated" if sev != "info" else "broadly spread")
        f.statistics.update({
            "total_excess_claims": _r(total_excess, 1), "top3_share": _r(share, 4),
            "gini_of_excess": _r(g, 4), "levels": len(rows), "adverse_levels": adverse,
            "favourable_deviation_claims": _r(fav, 1),
            "claims_total": _r(sum(r["claims"] for r in rows), 0),
            "expected_claims_total": _r(sum(r["expected"] for r in rows), 1),
            "largest_level": top[0][1], "largest_level_dimension": top[0][0],
            "largest_level_excess": _r(top[0][2], 1),
            "top_levels": [{"dimension": d_, "level": l_, "excess": _r(x, 1)} for d_, l_, x in top],
            "pooled_dimensions": True})
        out.append(f)
    return out


def _factor_rows(line: str) -> list[dict]:
    if line == RECOVERY:
        rf = frames2.recovery_frames()["recovery_by_factor"]
        return [{"dimension": r["Dimension"], "level": r["Level"],
                 "claims": float(r["ClaimCount"]), "expected": float(r["ExpectedClaims"]),
                 "py": float(r["PersonYears"])}
                for r in rf.iter_rows(named=True) if float(r["ExpectedClaims"]) > 0]
    p = (steps.results().filter(pl.col("benefit") == line)
         .filter(pl.col("cut").is_in(list(DIM_LABELS)))
         .group_by(["cut", "level"], maintain_order=True).agg(pl.col("py").sum(), pl.col("actual").sum(), pl.col("expected").sum()))
    return [{"dimension": DIM_LABELS[r["cut"]], "level": r["level"],
             "claims": float(r["actual"]), "expected": float(r["expected"]), "py": float(r["py"])}
            for r in p.iter_rows(named=True) if float(r["expected"]) > 0]


def _factor_rows_all() -> list[dict]:
    rows = []
    for line in LINES:
        for r in _factor_rows(line):
            rows.append({**r, "measure": line})
    return rows


# ── d80: recovery (termination experience) ─────────────────────────────────
def d80_recovery(ctx) -> list[Finding]:
    out = []
    rf = frames2.recovery_frames()
    summ = ctx.summary(RECOVERY)
    phi = ctx.phi(RECOVERY)
    disabled = sum(ctx.by_year(RECOVERY)["py"])
    c, e = summ["claims"], summ["expected"]
    _, p_raw = one_sample_test(c, e, phi)
    lo, hi = _byar(c, e)
    wid = dispersion_widened_interval(summ["ae"], lo, hi, phi) or (lo, hi)
    agrees = interval_agrees_with_test(wid[0], wid[1], p_raw, ctx.alpha)
    if agrees is None:
        sev = "info"
    elif agrees is False:
        sev = "watch"
    elif p_raw < ctx.strong:
        sev = "material"
    elif p_raw < ctx.alpha:
        sev = "watch"
    else:
        sev = "info"
    f = Finding(id="recovery|overall", detector="recovery", kind="test", subject="IP termination",
                measure="IP Termination", severity=sev, found=True, tests_run=1,
                cross_check=agrees, verdict="terminating faster than priced" if c < e else
                "terminating slower than priced")
    f.statistics.update({
        "terminations": _r(c, 0), "expected_terminations": _r(e, 1), "ae": _r(summ["ae"], 4),
        "lower_ci": _r(wid[0], 4), "upper_ci": _r(wid[1], 4),
        "deviance": _r(2.0 * (c * math.log(c / e) - (c - e)) / max(1.0, phi), 2),
        "p_value": _r(p_raw, 6), "dispersion_phi": _r(phi, 3),
        "credibility_z": _r(summ["z"], 4), "weighted_ae": _r(summ["ae"], 4),
        "excess_claims": _r(c - e, 1), "observed_rate": _r(c / disabled * 1000.0, 4),
        "assumption_rate": _r(e / disabled * 1000.0, 4),
        "exposure_unit": "disabled claim-years", "disabled_claim_years": _r(disabled, 2),
        "interval_and_test_agree": agrees,
        "interval_excludes_parity": ci_excludes_parity(wid[0], wid[1]),
        "duplicates": "level|IP Termination", "alpha": _r(ctx.alpha, 6)})
    out.append(f)

    d = ctx._cohort(RECOVERY)
    y, ratios = d["year"], d["ratios"]
    slope = theilsen_slope(y, ratios)
    mk = mann_kendall(ratios)
    sig = mk and mk["p_value"] < ctx.alpha
    drift = slope["total_change"] if slope else 0.0
    f = Finding(id="recovery|path", detector="recovery", kind="test", subject="IP termination path",
                measure="IP Termination", severity="material" if sig and abs(drift) >= 0.30 else
                "watch" if sig else "info", found=True, tests_run=1,
                verdict="drifting" if sig else "steady path")
    f.statistics.update({
        "slope_per_year": _r(slope["slope_per_year"], 5) if slope else None,
        "slope_lower": _r(slope["low_slope"], 5) if slope else None,
        "slope_upper": _r(slope["high_slope"], 5) if slope else None,
        "total_change": _r(drift, 4), "mann_kendall_tau": _r(mk["tau"], 4) if mk else None,
        "mann_kendall_p": _r(mk["p_value"], 6) if mk else None,
        "terminations_window": _r(sum(d["claims"]), 0), "expected_window": _r(sum(d["expected"]), 1),
        "years_observed": slope["years"] if slope else 0, "years_used": len(y),
        "years_dropped_by_min_cohort": d["dropped"], "significant": bool(sig),
        "disabled_claim_years": _r(sum(ctx.by_year(RECOVERY)["py"]), 2), "alpha": _r(ctx.alpha, 6)})
    out.append(f)

    diag = rf["recovery_by_factor"].filter(pl.col("Dimension") == "Diagnosis")
    cands = []
    for row in diag.iter_rows(named=True):
        cc, ee = float(row["ClaimCount"]), float(row["ExpectedClaims"])
        if ee <= 0:
            continue
        _, p_ = one_sample_test(cc, ee, phi)
        score = abs(cc / ee - 1.0) * max(min(cc / FULL_CRED, 1.0), 0.05)
        cands.append((score, row["Level"], cc, ee, p_))
    cands.sort(key=lambda t: -t[0])
    if cands:
        score, lvl, cc, ee, p_ = cands[0]
        sev = ("material" if p_ < ctx.strong else "watch" if p_ < ctx.alpha else "info")
        f = Finding(id="recovery|diagnosis", detector="recovery", kind="test",
                    subject=f"IP termination · Diagnosis = {lvl}", measure="IP Termination",
                    severity=sev, found=True, tests_run=len(cands), cross_check=None,
                    verdict=f"{lvl} furthest from priced")
        f.statistics.update({
            "diagnosis": lvl, "terminations": _r(cc, 0), "expected_terminations": _r(ee, 1),
            "ae": _r(cc / ee, 4), "deviance": _r(2.0 * (cc * math.log(cc / ee) - (cc - ee)) / max(1.0, phi), 2),
            "p_value": _r(p_, 6), "p_value_bonferroni": _r(min(1.0, p_ * len(cands)), 6),
            "credibility_z": _r(min(cc / FULL_CRED, 1.0), 4), "weighted_ae": _r(cc / ee, 4),
            "excess_claims": _r(cc - ee, 1), "levels_screened": len(cands),
            "diagnoses_observed": len(cands), "alpha": _r(ctx.alpha, 6)})
        out.append(f)
    return out


# ── dA0: coverage ───────────────────────────────────────────────────────────
def da0_coverage(ctx) -> list[Finding]:
    cov = frames2.coverage()
    out = []
    for line in ("Death", "CI", "TPD", "IP"):
        r = cov.filter(pl.col("Benefit") == line).iter_rows(named=True).__next__()
        py = float(r["PersonYears"])
        off_age = float(r["AgeOutsideTablePersonYears"])
        off_occ = float(r["OccupationUnmatchedPersonYears"])
        off = off_age + off_occ
        share = off / py if py else 0.0
        sev = "material" if share >= 0.15 else "watch" if share >= 0.05 else "info"
        f = Finding(id=f"coverage|{line}", detector="coverage", kind="caveat",
                    subject=f"{line} pricing coverage", measure=line, severity=sev,
                    found=True, tests_run=0, verdict="off-table exposure" if sev != "info" else "on table")
        f.statistics.update({
            "person_years": _r(py, 1), "person_years_off_table": _r(off, 1),
            "person_years_on_table": _r(py - off, 1),
            "person_years_outside_age_table": _r(off_age, 1),
            "person_years_occupation_unmatched": _r(off_occ, 1),
            "share_off_table": _r(share, 6), "ages_clamped": bool(r["AgesClampedRatherThanDefaulted"])})
        out.append(f)
    return out


# ── helpers ─────────────────────────────────────────────────────────────────
def _cohort6(ctx, line: str) -> dict:
    d = ctx.by_year(line)
    keep = [i for i, ok in enumerate(d["cohort"]) if ok]
    if len(keep) < 6:
        keep = list(range(len(d["year"])))
    return {"year": [d["year"][i] for i in keep], "claims": [d["claims"][i] for i in keep],
            "expected": [d["expected"][i] for i in keep], "py": [d["py"][i] for i in keep],
            "dropped": len(d["year"]) - len(keep)}


# ── d30: factor outlier — the level furthest from its own book ─────────────
def d30_factor_outlier(ctx) -> list[Finding]:
    from py_ae.screen_core import poisson_deviance
    out = []
    for line in LINES:
        rows = _factor_rows(line)
        d = ctx.by_year(line)
        line_path = {y: (c, e) for y, c, e in zip(d["year"], d["claims"], d["expected"])}
        s = ctx.summary(line)
        book_ae = s["ae"]
        phi = ctx.phi(line)
        fy = _factor_year(line)
        pop = []
        for r in rows:
            z = min(r["claims"] / FULL_CRED, 1.0)
            ae = r["claims"] / r["expected"]
            score = abs(ae - book_ae) * max(z, 0.05)
            pop.append((score, r["dimension"], r["level"], r, ae, z))
        pop.sort(key=lambda t: (-t[0], t[1], t[2]))
        for rank, (score, dim, lvl, r, ae, z) in enumerate(pop[:3], start=1):
            c, e = r["claims"], r["expected"]
            dev_p, p_par = one_sample_test(c, e, phi)
            lo_r, hi_r = _byar(c, e)
            lo, hi = dispersion_widened_interval(ae, lo_r, hi_r, phi) or (lo_r, hi_r)
            ratio_rest, chi_rest, p_rest = _versus_rest(c, e, s["claims"], s["expected"], phi)
            yearly = fy.get((dim, lvl), {})
            shared = [y for y, (cy, ey) in yearly.items()
                      if y in line_path and ey > 0 and line_path[y][1] > 0]
            e_hat = float(sum(yearly[y][1] * (line_path[y][0] / line_path[y][1]) for y in shared))
            c_tested = float(sum(yearly[y][0] for y in shared))
            e_all = float(sum(v[1] for v in yearly.values()))
            parity_total = float(sum(yearly[y][1] for y in shared))
            coverage = (parity_total / e_all) if e_all > 0 else 0.0
            f = Finding(id=f"factor_outlier|{line}|{dim}|{lvl}", detector="factor_outlier",
                        kind="test", subject=f"{line} \u00b7 {dim} = {lvl}", measure=line,
                        found=True, tests_run=len(pop), cross_check=None)
            pocket_ok = len(shared) >= 3 and e_hat > 0 and coverage >= 0.5
            if pocket_ok:
                yrs = [min(shared), max(shared)]  # years vector for the null (n matters)
                floors = _pocket_floors(
                    line, [yearly[y][0] for y in shared],
                    [yearly[y][1] * (line_path[y][0] / line_path[y][1]) for y in shared],
                    phi, ctx)
                dev_line = poisson_deviance(c_tested, e_hat) / max(1.0, phi)
                p_line = floors.p_value(dev_line) if floors.calibrated else None
                graded_by = ("null-calibrated, conditioned on its own line" if p_line is not None
                             else f"analytic, pocket refused ({floors.note})")
            else:
                floors, p_line, dev_line = None, None, None
                graded_by = "analytic, pocket refused (too little of the line overlaps)"
            agrees = interval_agrees_with_test(lo, hi, p_par, ctx.alpha)
            p_grade = p_line if p_line is not None else p_par
            if p_grade <= ctx.strong:
                sev = "material"
            elif p_grade < ctx.alpha:
                sev = "watch"
            else:
                sev = "info"
            if agrees is False and sev == "material":
                sev = "watch"
            f.severity, f.cross_check = sev, agrees
            f.verdict = "furthest from its book"
            f.statistics.update({
                "dimension": dim, "level": lvl, "ae": _r(ae, 4), "book_ae": _r(book_ae, 4),
                "deviation_from_book": _r(ae - book_ae, 4), "claims": _r(c, 0),
                "expected_claims": _r(e, 1), "person_years": _r(r["py"], 1),
                "credibility_z": _r(z, 4), "dispersion_phi": _r(phi, 3),
                "lower_ci": _r(lo, 4), "upper_ci": _r(hi, 4),
                "deviance_vs_parity": _r(dev_p, 2), "p_vs_parity": _r(p_par, 6),
                "ratio_vs_rest_of_book": _r(ratio_rest, 4) if ratio_rest is not None else None,
                "p_vs_rest_of_book": _r(p_rest, 6) if p_rest is not None else None,
                "versus_book_chi_squared": _r(chi_rest, 2),
                "book_claims": _r(s["claims"], 0), "book_expected": _r(s["expected"], 1),
                "levels_screened": len(pop), "rank_of_this_level": rank, "score": _r(score, 3),
                "pooled_dimensions": True, "interval_and_test_agree": agrees,
                "alpha": _r(ctx.alpha, 6),
                "expected_vs_line": _r(e_hat, 1), "ae_vs_line": _r(c_tested / e_hat, 4) if e_hat else None,
                "excess_vs_line": _r(c_tested - e_hat, 1), "claims_tested": _r(c_tested, 0),
                "coverage_vs_line": _r(coverage, 4), "years_tested": len(shared),
                "deviance_vs_line": _r(dev_line, 2) if dev_line is not None else None,
                "p_null_calibrated": p_line, "graded_by": graded_by,
                **(floors.published() if floors is not None else
                   {"null_watch_floor": None, "null_material_floor": None,
                    "null_maximum": None, "null_draws": 0})})
            out.append(f)
    return out


def _versus_rest(c, e, book_c, book_e, phi=1.0):
    from py_ae.screen_core import two_rate_test
    return two_rate_test(c, e, book_c - c, book_e - e, phi)


def _chi_rest(c, e, book_c, book_e):
    res = _versus_rest(c, e, book_c, book_e)
    return res[1] if res else None


def _pocket_floors(line, claims_shared, ehat_shared, phi, ctx):
    from py_ae import screen_calib

    def stat(counts, expected, phi_):
        from py_ae.screen_core import poisson_deviance
        return poisson_deviance(float(sum(counts)), float(sum(expected))) / max(1.0, phi_)

    if "factor_vs_line" not in screen_calib.TEST_STATS:
        screen_calib.register_test("factor_vs_line",
                                   "deviance/\u03c6 of the level against its own line",
                                   stat, True)
    yrs = list(range(len(claims_shared)))
    return screen_calib.for_test("factor_vs_line", line, yrs, claims_shared, ehat_shared,
                                 alpha=ctx.alpha, phi=phi)


def _factor_year(line: str) -> dict:
    """(dimension, level) -> {year: (claims, expected)} for pocket conditioning."""
    fy: dict = {}
    if line == RECOVERY:
        rfy = frames2.recovery_frames()["recovery_by_factor_year"]
        for r in rfy.iter_rows(named=True):
            fy.setdefault((r["Dimension"], r["Level"]), {})[int(r["Year"])] = (
                float(r["ClaimCount"]), float(r["ExpectedClaims"]))
        return fy
    res = (steps.results().filter(pl.col("benefit") == line)
           .filter(pl.col("cut").is_in(list(DIM_LABELS))))
    for r in res.iter_rows(named=True):
        fy.setdefault((DIM_LABELS[r["cut"]], r["level"]), {})[int(r["year"])] = (
            float(r["actual"]), float(r["expected"]))
    return fy
