"""screen — the full statistical screen rebuilt through the engine: same data, same nulls.

Every finding here reproduces the dashboard's screen on this book: the same dispersion φ,
the same Monte-Carlo nulls, the same graded p's and severity ladders, ported formula-for-formula
(spec: file:line in the parity working notes). Ground truth is the dashboard's own engine run
on this bundle's bytes: benchmarks/eid_screen/live_250k.json.

This module reads frames only through py_ae (steps / frames2) — nothing from the dashboard's
package is imported; the parity is numerical, by construction independent implementations.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Callable, Optional

import numpy as np
import polars as pl

from py_ae import steps, frames2
from py_ae.screen_core import (ALPHA, MATERIAL_ALPHA, one_sample_test, two_rate_test,
                               mann_kendall, theilsen_slope, best_single_changepoint,
                               gini, top_share, dispersion_widened_interval,
                               interval_agrees_with_test, ci_excludes_parity, poisson_deviance)
from py_ae.screen_disp import estimate as estimate_dispersion, LineDispersion
from py_ae.screen_calib import Calibrator

LINES = ("Death", "CI", "TPD", "IP", "IP Termination")
RECOVERY = "IP Termination"
MIN_COHORT = 30.0
FULL_CRED = 1082.41

#: dimension label mapping engine cut keys -> dashboard labels
DIM_LABELS = {"Gender": "Gender", "OccClass": "Occupation Class", "Smoker": "Smoker Status",
              "State": "State", "Channel": "Distribution Channel", "PremType": "Premium Type",
              "InsideSuper": "Inside Super"}


@dataclass
class Finding:
    id: str
    detector: str
    kind: str
    subject: str
    measure: str
    headline: str = ""
    verdict: str = ""
    severity: str = "info"          # info | watch | material
    found: bool = True
    tests_run: int = 1
    cross_check: Optional[bool] = None
    statistics: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"id": self.id, "detector": self.detector, "kind": self.kind,
                "subject": self.subject, "measure": self.measure, "severity": self.severity,
                "found": self.found, "tests_run": self.tests_run,
                "cross_check": self.cross_check, "statistics": self.statistics}


def _r(v, n, none=None):
    return none if v is None else round(float(v), n)


def _byar(o: float, e: float):
    """Counting (Byar) interval on claims — same formula as the scorer."""
    z = 1.959963984540054
    if e <= 0:
        return (math.nan, math.nan)
    lo = 0.0 if o == 0 else o * (1.0 - 1.0 / (9.0 * o) - z / (3.0 * math.sqrt(o))) ** 3 / e
    hi = (o + 1.0) * (1.0 - 1.0 / (9.0 * (o + 1.0)) + z / (3.0 * math.sqrt(o + 1.0))) ** 3 / e
    return (lo, hi)


class Screen:
    """The engine-side StatContext: five lines, their paths, dispersion and calibration."""

    def __init__(self):
        self.alpha = ALPHA
        self.strong = MATERIAL_ALPHA
        self.calibration = Calibrator()
        self._disp: dict[str, LineDispersion] = {}
        self._paths: dict[str, dict] = {}

    # ── frames ──────────────────────────────────────────────────────────────
    def by_year(self, line: str) -> dict:
        if line not in self._paths:
            if line == RECOVERY:
                rf = frames2.recovery_frames()["recovery_by_year"].sort("Year")
                d = {"year": rf["Year"].to_list(),
                     "claims": [float(v) for v in rf["ClaimCount"]],
                     "expected": [float(v) for v in rf["ExpectedClaims"]],
                     "py": [float(v) for v in rf["PersonYears"]]}
            else:
                by = steps.by_year().filter(pl.col("benefit") == line).sort("year")
                d = {"year": by["year"].to_list(), "claims": [float(v) for v in by["actual"]],
                     "expected": [float(v) for v in by["expected"]],
                     "py": [float(v) for v in by["py"]]}
            d["cohort"] = [py >= MIN_COHORT for py in d["py"]]
            self._paths[line] = d
        return self._paths[line]

    def summary(self, line: str) -> dict:
        d = self.by_year(line)
        c, e, py = sum(d["claims"]), sum(d["expected"]), sum(d["py"])
        lo, hi = _byar(c, e)
        return {"claims": c, "expected": e, "py": py, "ae": (c / e) if e > 0 else None,
                "lower": lo, "upper": hi, "z": min(c / FULL_CRED, 1.0)}

    def dispersion(self, line: str) -> LineDispersion:
        if line not in self._disp:
            d = self.by_year(line)
            self._disp[line] = estimate_dispersion(line, d["year"], d["claims"], d["expected"])
        return self._disp[line]

    def phi(self, line: str) -> float:
        return self.dispersion(line).phi

    def floors(self, line: str, test: str, years, claims, expected):
        return self.calibration.floors(line, test, years, claims, expected,
                                       alpha=self.alpha, phi=self.phi(line))

    # ── shared helpers ──────────────────────────────────────────────────────
    def _leave_one_out(self, line: str, stat_of: Callable[[list, list, list], float],
                       graded_p: Callable[[float], Optional[float]]):
        """Delete-one-year sensitivity: which year the verdict cannot survive. (_stats.py:96-147)"""
        d = self.by_year(line)
        y, o, e = d["year"], d["claims"], d["expected"]
        base_stat = stat_of(y, o, e)
        base_p = graded_p(base_stat)
        if base_p is None:
            base_p = None
        sensitive, worst_year, worst_delta = [], None, 0.0
        worst_p = base_p
        for i in range(len(y)):
            yy = y[:i] + y[i + 1:]
            oo = o[:i] + o[i + 1:]
            ee = e[:i] + e[i + 1:]
            p = graded_p(stat_of(yy, oo, ee))
            if p is None or base_p is None:
                continue
            if (p < self.alpha) != (base_p < self.alpha):
                sensitive.append(int(y[i]))
            delta = abs(p - base_p)
            if delta > worst_delta:
                worst_delta, worst_year, worst_p = delta, int(y[i]), p
        return sensitive, worst_year, (round(worst_p, 6) if worst_p is not None else None)

    # ── d00: level ──────────────────────────────────────────────────────────
    def d00_level(self) -> list[Finding]:
        out = []
        for line in LINES:
            s = self.summary(line)
            d = self.by_year(line)
            phi = self.phi(line)
            c, e, rho = s["claims"], s["expected"], s["ae"]
            chi2, p_raw = one_sample_test(c, e, phi)
            floors = self.floors(line, "level", d["year"], d["claims"], d["expected"])
            p_cal = floors.p_value(chi2)
            graded_by = "null-calibrated" if p_cal is not None else f"χ², not calibrated ({floors.note})"
            if p_cal is None:
                p_cal = p_raw
            lo, hi = s["lower"], s["upper"]
            wid = dispersion_widened_interval(rho, lo, hi, phi)
            lo_q, hi_q = wid if wid else (lo, hi)
            agrees = interval_agrees_with_test(lo_q, hi_q, p_raw, self.alpha)
            direction = "adverse" if rho > 1 else "favourable" if rho < 1 else "at assumption"
            if agrees is None:
                sev, verdict = "info", "not measurable at this confidence"
            elif agrees is False:
                sev, verdict = "watch", f"the interval and the test disagree — no verdict at {1 - self.alpha:.0%}"
            elif p_cal <= self.strong:
                sev, verdict = "material", f"materially {direction}"
            elif p_cal < self.alpha:
                sev, verdict = "watch", f"{direction} at the {1 - self.alpha:.0%} level"
            else:
                sev, verdict = "info", "consistent with assumption"
            if p_raw < self.alpha <= p_cal:
                verdict += (f" — the counting-error test called that a signal (p={p_raw:.4g}), "
                            f"but a line like this with nothing in it reaches this far more "
                            f"often than 1 time in {1 / self.alpha:g}")
            sens, worst_year, worst_p = self._leave_one_out(
                line,
                lambda y, o, e: one_sample_test(sum(o), sum(e), phi)[0],
                lambda s_: (self.floors(line, "level", d["year"], d["claims"], d["expected"])
                            .p_value(s_)))
            f = Finding(id=f"level|{line}", detector="level", kind="test",
                        subject=line, measure=line, severity=sev, found=True, tests_run=1,
                        cross_check=agrees,
                        headline=(f"{line} ran at {rho:.3f}× expected over the window, which is "
                                  f"{verdict}; the book is {c - e:+,.0f} claims off its assumption on "
                                  f"{c:,.0f} actual against {e:,.0f} expected (calibrated p={p_cal:.4g}, "
                                  f"counting-error p={p_raw:.4g})."),
                        verdict=verdict)
            f.statistics.update({
                "ae": _r(rho, 4), "lower_ci": _r(lo_q, 4), "upper_ci": _r(hi_q, 4),
                "dispersion_phi": _r(phi, 3), "claims": _r(c, 0), "expected_claims": _r(e, 1),
                "excess_claims": _r(c - e, 1), "person_years": _r(s["py"], 1),
                "credibility_z": _r(s["z"], 4), "deviance": _r(chi2, 2),
                "p_value": _r(p_raw, 6), "p_null_calibrated": _r(p_cal, 6),
                "graded_by": graded_by, **floors.published(), "alpha": _r(self.alpha, 6),
                "counting_error_interval": [_r(lo, 4), _r(hi, 4)],
                "interval_excludes_parity": ci_excludes_parity(lo_q, hi_q),
                "interval_and_test_agree": agrees,
                "sensitive_years": sens, "worst_year": worst_year, "worst_year_p": worst_p})
            out.append(f)
        return out

    # ── d10: trend ──────────────────────────────────────────────────────────
    def d10_trend(self) -> list[Finding]:
        out = []
        MATERIAL_DRIFT, WATCH_DRIFT = 0.30, 0.12
        for line in sorted(LINES):
            d = self._cohort(line)
            y, ratios, claims, expected = d["ratios_y"], d["ratios"], d["claims"], d["expected"]
            slope = theilsen_slope(y, ratios)
            mk = mann_kendall(ratios)
            if slope is None or mk is None:
                continue
            drift = slope["total_change"]
            p_raw = mk["p_value"]
            floors = self.floors(line, "trend", y, claims, expected)
            p_cal = floors.p_value(abs(mk["z"]))
            graded_by = "null-calibrated" if p_cal is not None else f"normal approximation, not calibrated ({floors.note})"
            if p_cal is None:
                p_cal = p_raw
            significant = p_cal < self.alpha
            if slope["slope_per_year"] == 0.0 or mk["s"] == 0:
                agrees = None
            else:
                agrees = (slope["slope_per_year"] > 0) == (mk["s"] > 0)
            if agrees is False:
                sev = "info"
            elif significant and p_cal <= self.strong and abs(drift) >= MATERIAL_DRIFT:
                sev = "material"
            elif significant and abs(drift) >= WATCH_DRIFT:
                sev = "watch"
            else:
                sev = "info"
            phi_never_used = None  # trend is never φ-divided; φ enters the null only
            f = Finding(id=f"trend|{line}", detector="trend", kind="test", subject=line,
                        measure=line, severity=sev, found=bool(significant), tests_run=1,
                        cross_check=agrees,
                        verdict=("deteriorating" if drift > 0 else "improving") if significant else "steady")
            f.statistics.update({
                "slope_per_year": _r(slope["slope_per_year"], 5), "intercept": _r(slope["intercept"], 4),
                "total_change": _r(drift, 4), "slope_lower": _r(slope["low_slope"], 5),
                "slope_upper": _r(slope["high_slope"], 5), "mann_kendall_tau": _r(mk["tau"], 4),
                "mann_kendall_s": int(mk["s"]), "mann_kendall_z": _r(mk["z"], 4),
                "mann_kendall_n": int(mk["n"]), "mann_kendall_p": _r(p_raw, 6),
                "p_null_calibrated": _r(p_cal, 6), "graded_by": graded_by,
                **floors.published(), "alpha": _r(self.alpha, 6),
                "first_year_ae": _r(ratios[0], 4), "last_year_ae": _r(ratios[-1], 4),
                "first_year": int(y[0]), "last_year": int(y[-1]),
                "years_observed": slope["years"], "years_in_window": len(d["all_y"]),
                "years_dropped_by_min_cohort": d["dropped"],
                "min_cohort_fallback_used": d["fallback"],
                "claims_window": _r(sum(claims), 1), "expected_window": _r(sum(expected), 1),
                "excess_claims": _r(sum(claims) - sum(expected), 1), "significant": bool(significant)})
            out.append(f)
        return out

    # ── d20: changepoint ────────────────────────────────────────────────────
    def d20_changepoint(self) -> list[Finding]:
        out = []
        for line in sorted(LINES):
            d = self._cohort(line)
            y, o, e = d["year"], d["claims"], d["expected"]
            phi = self.phi(line)
            best = best_single_changepoint(y, o, e, min_years=2, phi=phi)
            if best is None or best.get("break_year") is None:
                continue
            floors = self.floors(line, "changepoint", y, o, e)
            graded = best["improvement"] / max(1.0, phi)
            p_cal = floors.p_value()
            graded_by = "null-calibrated" if p_cal is not None else f"χ²₁, not calibrated ({floors.note})"
            if p_cal is None:
                p_cal = best["p_value"]
            significant = p_cal < self.alpha
            # local mirror of the split search — the second opinion (cross-check)
            mirror = best_single_changepoint(y, o, e, min_years=2, phi=1.0)
            agrees = (mirror is not None and mirror.get("break_year") == best["break_year"]
                      and abs(mirror["improvement"] - best["improvement"]) < 1e-9)
            if not agrees:
                sev = "info"
            elif p_cal <= self.strong:
                sev = "material"
            elif significant:
                sev = "watch"
            else:
                sev = "info"
            prof = self._split_profile(y, o, e, phi)
            rivals = sorted(prof, key=lambda s: -s[1])
            second = rivals[1] if len(rivals) > 1 else (None, 0.0, None)
            within_half = sum(1 for s in rivals[1:] if s[1] >= 0.5 * best["improvement"])
            f = Finding(id=f"changepoint|{line}", detector="changepoint", kind="test",
                        subject=line, measure=line, severity=sev, found=bool(significant),
                        tests_run=1, cross_check=agrees,
                        verdict="shifted" if significant else "stable")
            f.statistics.update({
                "break_year": int(best["break_year"]), "last_year_before": int(best["last_year_before"]),
                "ae_before": _r(best["ae_before"], 4), "ae_after": _r(best["ae_after"], 4),
                "ratio_shift": _r(best["ratio_shift"], 4), "overall_ae": _r(best["overall_ae"], 4),
                "claims_before": _r(best["claims_before"], 1), "expected_before": _r(best["expected_before"], 1),
                "claims_after": _r(best["claims_after"], 1), "expected_after": _r(best["expected_after"], 1),
                "excess_claims_before": _r(best["claims_before"] - best["expected_before"], 1),
                "excess_claims_after": _r(best["claims_after"] - best["expected_after"], 1),
                "deviance_improvement": _r(best["improvement"], 2), "deviance_graded": _r(graded, 2),
                "dispersion_phi": _r(phi, 3), "p_value": _r(best["p_value"], 6),
                "p_null_calibrated": _r(p_cal, 6), "graded_by": graded_by, **floors.published(),
                "alpha": _r(self.alpha, 6), "significant": bool(significant),
                "n_candidate_splits": len(prof), "improvement_of_best": _r(best["improvement"], 2),
                "second_best_year": int(second[2]) if second[2] is not None else None,
                "second_best_improvement": _r(second[1], 2),
                "splits_within_half_of_best": within_half, "rival_splits": len(prof) - 1,
                "years_in_window": len(d["all_y"]), "years_dropped_by_min_cohort": d["dropped"],
                "min_cohort_fallback_used": d["fallback"]})
            out.append(f)
        return out

    def _split_profile(self, y, o, e, phi):
        """Every split scored the same way as the search — the second opinion of d20."""
        yrs, oo, ee = np.asarray(y, float), np.asarray(o, float), np.asarray(e, float)
        keep = ee > 0
        yrs, oo, ee = yrs[keep], oo[keep], ee[keep]
        n = len(yrs)
        overall = oo.sum() / ee.sum()
        null_dev = float(sum(poisson_deviance(oo[i], ee[i] * overall) for i in range(n)))
        out = []
        for s in range(2, n - 1):
            ea, eb = ee[:s].sum(), ee[s:].sum()
            if ea <= 0 or eb <= 0:
                continue
            a, b = oo[:s].sum() / ea, oo[s:].sum() / eb
            alt = (sum(poisson_deviance(oo[i], ee[i] * a) for i in range(s))
                   + sum(poisson_deviance(oo[i], ee[i] * b) for i in range(s, n)))
            out.append((s, max(0.0, null_dev - alt), int(yrs[s])))
        return out

    # ── cohort filter (d10/d20/d15 rule) ────────────────────────────────────
    def _cohort(self, line: str) -> dict:
        d = self.by_year(line)
        keep = [i for i, ok in enumerate(d["cohort"]) if ok]
        fallback = len(keep) < 4
        use = keep if not fallback else list(range(len(d["year"])))
        y = [d["year"][i] for i in use]
        o = [d["claims"][i] for i in use]
        e = [d["expected"][i] for i in use]
        py = [d["py"][i] for i in keep]
        ratios = [(oi / ei) if ei > 0 else float("nan") for oi, ei in zip(o, e)]
        return {"year": y, "claims": o, "expected": e, "py": py, "ratios": ratios, "ratios_y": y,
                "all_y": d["year"], "dropped": len(d["year"]) - len(keep) if not fallback else 0,
                "fallback": fallback}


def run(ctx: "Screen", detectors: Optional[list] = None) -> list:
    """Run the whole screen in the dashboard's order (d00..dA0) and return the findings.

    Order is the file glob: level, trend, shape, changepoint, factor_outlier, evidence,
    hypothesis, period_shift, concentration, recovery, coverage. The ownership and
    materiality layers run after, then the report is assembled.
    """
    from py_ae import screen_rest
    order = [("level", lambda c: c.d00_level()), ("trend", lambda c: c.d10_trend()),
             ("shape", screen_rest.d15_shape), ("changepoint", lambda c: c.d20_changepoint()),
             ("factor_outlier", screen_rest.d30_factor_outlier),
             ("evidence", screen_rest.d40_evidence),
             ("hypothesis", screen_rest.d50_hypothesis),
             ("period_shift", screen_rest.d60_period_shift),
             ("concentration", screen_rest.d70_concentration),
             ("recovery", screen_rest.d80_recovery),
             ("coverage", screen_rest.da0_coverage)]
    wanted = {d for d in (detectors or [n for n, _ in order])}
    findings: list = []
    for name, fn in order:
        if name in wanted:
            findings.extend(fn(ctx))
    if not detectors:
        from py_ae.screen_layers import apply_gates, apply_ownership
        apply_ownership(findings)
        line_expected = {ln: ctx.summary(ln)["expected"] for ln in
                         [f for f in ("Death", "CI", "TPD", "IP", RECOVERY)]}
        line_claims = {ln: ctx.summary(ln)["claims"] for ln in line_expected}
        apply_gates(findings, alpha=ctx.alpha, line_expected=line_expected,
                    line_claims=line_claims)
    return findings


def _yearly_map(yearly_rows):
    """steps.by_year() rows → {benefit.lower(): [row dicts sorted by year]} so
    "IP termination" finds "IP Termination"."""
    m: dict[str, list[dict]] = {}
    for r in yearly_rows or []:
        b = str(r.get("benefit") or "")
        if not b:
            continue
        m.setdefault(b.lower(), []).append(r)
    for k in m:
        m[k].sort(key=lambda r: r.get("year"))
    return m


def _plot_for(f, lmap):
    """The finding's own evidence as a chart spec — the plot the reference dashboard
    draws for the same detector: the line's A/E path with each year's counting band,
    parity, and the fitted segments/markers the detector found. Series where a yearly
    line exists; bars where the claim is about pieces; a dot on the counting interval
    where only the window total was tested. No data the finding was built on → no plot,
    never a painted filler."""
    from py_ae.inference import byar_exact
    st = f.get("statistics") or {}
    det = f.get("detector")
    subj = str(f.get("subject") or "")
    num = lambda k: (st[k] if isinstance(st.get(k), (int, float)) and not isinstance(st.get(k), bool) else None)  # noqa: E731

    def seg(y, a, b, lab):
        if y is None:
            return None
        return {"y": round(float(y), 4), "from": str(a), "to": str(b), "label": lab}

    def ser_rows(key):
        return lmap.get(str(key or "").lower()) or []

    def series_of(rows):
        out = []
        for r in rows:
            ae = r.get("ae")
            if ae is None:
                continue
            c, e = float(r.get("actual") or 0.0), float(r.get("expected") or 0.0)
            lo, hi = byar_exact(c, e) if e > 0 else (None, None)
            out.append({"y": str(r.get("year")), "ae": round(float(ae), 4), "lo": lo, "hi": hi,
                        "c": round(c, 1), "e": round(e, 1)})
        return out

    rows = ser_rows(f.get("measure")) or ser_rows(subj)
    if rows:
        series = series_of(rows)
        first, last = (series[0]["y"], series[-1]["y"]) if series else (None, None)
        segs, marks, fit = [], [], None
        wf, wl = num("window_first_year"), num("window_last_year")
        if det == "shape" and wf and wl:
            name, lab = st.get("shape"), st.get("shape_label")
            bl, fl = num("baseline_level"), num("fitted_level")
            if name == "shock":
                segs += [s for s in (seg(bl, first, int(wf) - 1, "before"),
                                     seg(fl, int(wf), int(wl), lab),
                                     seg(bl, int(wl) + 1, last, "after")) if s]
                marks.append({"x": str(int(wf)), "label": "shock starts"})
            elif name == "step":
                segs += [s for s in (seg(bl, first, int(wf) - 1, "before"),
                                     seg(fl, int(wf), last, "after")) if s]
                marks.append({"x": str(int(wf)), "label": f"step at {int(wf)}"})
        elif det == "changepoint" and num("break_year"):
            bp, lpb = int(st["break_year"]), int(st.get("last_year_before") or st["break_year"])
            segs += [s for s in (seg(num("ae_before"), first, lpb, "before"),
                                 seg(num("ae_after"), bp, last, "after")) if s]
            marks.append({"x": str(bp), "label": f"step at {bp}"})
        elif det == "trend":
            fy, ly = num("first_year"), num("last_year")
            fa, la = num("first_year_ae"), num("last_year_ae")
            if fy and ly and fa is not None and la is not None:
                fit = [{"x": str(int(fy)), "y": round(fa, 4)}, {"x": str(int(ly)), "y": round(la, 4)}]
        elif det == "period_shift":
            ey, ly = st.get("early_years") or [], st.get("late_years") or []
            if ey and ly:
                segs += [s for s in (seg(num("early_ae"), str(ey[0]), str(ey[-1]), "early rate"),
                                     seg(num("late_ae"), str(ly[0]), str(ly[-1]), "late rate")) if s]
                marks.append({"x": str(ly[0]), "label": "later years start"})
        elif det == "factor_outlier" and num("ae") is not None:
            try:
                yr = int(str(st.get("level")))
                marks.append({"x": str(yr), "label": str(st.get("dimension") or "")[:28]})
            except (TypeError, ValueError):
                pass
        if series:
            plot = {"k": "series", "rows": series, "ref": 1.0}
            if segs:
                plot["segments"] = segs
            if marks:
                plot["markers"] = marks
            if fit:
                plot["fit"] = fit
            return plot
    if det == "coverage" and num("person_years_on_table") is not None:
        return {"k": "bars", "labels": ["exposure on the priced tables", "exposure off the tables"],
                "vals": [num("person_years_on_table"), num("person_years_off_table") or 0.0]}
    if det == "concentration":
        tops = st.get("top_levels") or []
        if tops:
            return {"k": "bars", "labels": [str(t.get("level")) for t in tops],
                    "vals": [float(t.get("excess") or 0.0) for t in tops]}
    if det == "evidence" and num("expected_claims_below_z") is not None:
        return {"k": "bars", "labels": ["expected inside thin cohorts", "expected across the cut"],
                "vals": [num("expected_claims_below_z"), num("expected_claims_in_cut") or 0.0]}
    ae = num("ae")
    claims_n, exp_n = num("claims"), num("expected_claims")
    if ae is None and num("terminations_window") is not None and num("expected_window"):
        claims_n, exp_n = num("terminations_window"), num("expected_window")
        ae = float(claims_n) / float(exp_n)
    if ae is not None:
        lo, hi = num("lower_ci"), num("upper_ci")
        if lo is None and claims_n is not None and exp_n:
            lo, hi = byar_exact(claims_n, exp_n)
        dots = [{"label": subj or "this finding", "value": round(ae, 4), "lo": lo, "hi": hi}]
        if num("book_ae") is not None:
            dots.append({"label": "its own line", "value": round(st["book_ae"], 4), "lo": None, "hi": None})
        return {"k": "dots", "ref": 1.0, "rows": dots}
    return None


def _title_for(f):
    """The card's insight line in one consistent shape — benefit, section, direction,
    period — built only from the finding's own exported fields, in the reference app's
    house words ("IP overall spike up 2020 to 2022"). Words live here, never in a
    component (D-004; owner 2026-12-27)."""
    st = f.get("statistics") or {}
    det = f.get("detector")
    subj = str(f.get("subject") or f.get("measure") or "this finding")
    line = str(f.get("measure") or "")
    scope = f"{subj} overall" if subj == line and line else subj
    num = lambda k: (st[k] if isinstance(st.get(k), (int, float)) and not isinstance(st.get(k), bool) else None)  # noqa: E731
    word = "up" if num("direction") == "up" else ("down" if num("direction") == "down" else "")

    def above(v, base=1.0):
        if v is None or base is None:
            return "off"
        return "above" if v > base else ("below" if v < base else "on")

    if det == "level":
        ae = num("ae")
        w = "on" if (ae is None or abs(ae - 1.0) <= 0.02) else above(ae)
        return f"{scope} level {w} assumption"
    if det == "trend":
        fa, la = num("first_year_ae"), num("last_year_ae")
        d = "up" if (fa is not None and la is not None and la > fa) else (
            "down" if (fa is not None and la is not None and la < fa) else "")
        fy, ly = num("first_year"), num("last_year")
        span = f" {int(fy)} to {int(ly)}" if fy and ly else ""
        return f"{scope} drift {d}{span}"
    if det == "changepoint":
        bp, before, after = num("break_year"), num("ae_before"), num("ae_after")
        d = "up" if (before is not None and after is not None and after > before) else "down"
        return f"{scope} step {d} from {int(bp)}" if bp else f"{scope} step change"
    if det == "shape":
        name, wf, wl = st.get("shape"), num("window_first_year"), num("window_last_year")
        span = f" {int(wf)} to {int(wl)}" if wf and wl else ""
        if name == "shock":
            return f"{scope} spike {word or 'up'}{span}"
        if name == "step":
            return f"{scope} step {word or 'up'} at {int(wf)}" if wf else f"{scope} step {word or 'up'}"
        if name == "drift":
            return f"{scope} drift {word or 'up'}{span}"
        if name == "volatility":
            return f"{scope} swings more than its counts explain"
        return f"{scope} no shape beyond its own noise"
    if det == "period_shift":
        e_, l_ = num("early_ae"), num("late_ae")
        w = "above" if (e_ is not None and l_ is not None and l_ > e_) else "below"
        return f"{scope} later years run {w} the early rate"
    if det == "evidence":
        thin = num("share_below_z")
        if thin is not None:
            return f"{subj} — {thin * 100:.0f}% of expectation sits in cohorts below half credibility"
        tight = st.get("interval_too_tight")
        if isinstance(tight, bool):
            return f"{subj} counting interval {'narrower' if tight else 'as wide as'} its claims support"
        return f"{subj}: interval weighed against the line"
    if det == "hypothesis":
        return f"{subj}: within-year mix judged against the line"
    if det == "concentration":
        top = st.get("largest_level")
        return f"{subj} excess concentrates on {top}" if top else f"{subj}: where the excess sits"
    if det == "coverage":
        share = num("share_off_table")
        return (f"{subj} — {share * 100:.1f}% of exposure off the priced tables"
                if share is not None else f"{subj}: exposure against the priced tables")
    if det == "recovery":
        ex = num("excess_claims")
        w = "above" if (ex is not None and ex > 0) else ("below" if ex is not None else "on")
        return f"{subj} terminations run {w} the assumed recovery"
    if det == "factor_outlier":
        ae, book = num("ae"), num("book_ae")
        return f"{subj} sits {above(ae, book if book is not None else 1.0)} its line"
    return f"{subj}: {det}"


def inference_family(findings: list[dict], yearly: list[dict] | None = None) -> dict:
    """The screen's findings as one battery family for the Inference frame.

    Each finding is exported with the verdict the engine already reached — the frame
    prints these words, it never re-judges them (the law behind D-298): material
    findings survive, watch findings are borderline, withheld findings are exploratory.
    `yearly` (the exported by-year rows) lets each finding ship the chart it was
    actually judged on, so every insight on the page draws real data.
    """
    def _p(st):
        for key in ("p_null_calibrated", "calibrated_p", "p_value", "mann_kendall_p", "p_vs_parity"):
            v = st.get(key)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                return float(v)
        return None
    ASSUME = {
        "level": "counting noise about parity, Byar interval",
        "trend": "LOYO-sensitivity on the line's yearly A/E",
        "changepoint": "LOYO-sensitivity on the line's yearly A/E",
        "period_shift": "year-level shift across the line",
        "shape": "qBIC model contest on the line's A/E path",
        "factor_outlier": "pocket: flagged factor-years against their own line",
        "evidence": "factor evidence weighed against the line",
        "hypothesis": "conditional per-year chi-square against the rest of the line",
        "concentration": "claims concentration across factors",
        "recovery": "assumed recovery curves against observed terminations",
        "coverage": "assumption coverage of the exposure",
    }
    WORD = {"material": "survives", "watch": "borderline", "info": "exploratory"}

    # The five-line cards' glyphs. A decoration the reader scans by, and like every other
    # word on the page it ships from the engine, not from a component (owner 2026-12-19).
    ICON = {"Death": "⚰️", "CI": "❤️", "TPD": "🧠", "IP": "💼", "IP Termination": "↩️"}

    def _insight(det, st):
        """One layer under the finding, built only from fields this finding already prints.
        A detector with nothing honest to add publishes no insight — absence, never filler
        (owner 2026-12-19)."""
        def n(k):
            v = st.get(k)
            return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
        d = str(det)
        if d == "level" and n("excess_claims") is not None and n("expected_claims"):
            phi = f" at φ = {st['dispersion_phi']:.2f}" if n("dispersion_phi") is not None else ""
            return (f"the line's whole level is {st['excess_claims']:+,.0f} claims against the "
                    f"{st['expected_claims']:,.0f} the curves priced{phi}.")
        if d == "trend" and n("first_year_ae") is not None and n("last_year_ae") is not None:
            tail = (f"; {st['excess_claims']:+,.0f} claims over the window's expectation"
                    if n("excess_claims") is not None else "")
            return (f"the path keeps moving: A/E {st['first_year_ae']:.3f} in {st.get('first_year')}"
                    f" against {st['last_year_ae']:.3f} in {st.get('last_year')}{tail}.")
        if d == "changepoint" and n("ae_before") is not None and n("ae_after") is not None:
            return (f"the line broke at {st.get('break_year')}: A/E {st['ae_before']:.3f} before "
                    f"vs {st['ae_after']:.3f} after.")
        if d == "period_shift" and n("excess_claims_vs_early") is not None and n("late_ae") is not None:
            return (f"the later years alone carry {st['excess_claims_vs_early']:+,.0f} claims against "
                    f"the early rate — A/E {st['late_ae']:.3f} vs early {st.get('early_ae')}.")
        if d == "factor_outlier" and n("ae") is not None and n("book_ae") is not None:
            return (f"this factor-year lands at A/E {st['ae']:.3f} where its own line's book runs "
                    f"{st['book_ae']:.3f} — the excess is local to this factor, not the line.")
        if d == "hypothesis" and n("chi_squared") is not None and n("degrees_of_freedom"):
            return (f"inside the line the yearly mix is χ² {st['chi_squared']:,.1f} on "
                    f"{st['degrees_of_freedom']:,} df once thin cells drop out.")
        if d == "concentration" and n("top3_share") is not None and st.get("largest_level"):
            tops = st.get("top_levels") or []
            named = ", ".join(str(t.get("level")) for t in tops if isinstance(t, dict))
            if named:
                return (f"its excess rides on a few levels — {st['top3_share'] * 100:.0f}% of it sits on "
                        f"{named} alone, led by {st['largest_level']}.")
            return (f"its excess rides on a few levels — {st['top3_share'] * 100:.0f}% of it sits on "
                    f"{st['largest_level']} alone.")
        if d == "recovery" and n("excess_claims") is not None and n("expected_terminations"):
            return (f"terminations came in {st['excess_claims']:+,.0f} against the "
                    f"{st['expected_terminations']:,.0f} the assumed recovery curves expected.")
        if d == "coverage" and n("share_off_table") is not None and n("person_years"):
            return (f"{st['share_off_table'] * 100:.1f}% of the exposure ({st['person_years_off_table']:,.0f} "
                    f"of {st['person_years']:,.0f} person-years) sits outside what the tables price.")
        return None

    lmap = _yearly_map(yearly)
    tests = []
    for f in findings:
        st = f.get("statistics") or {}
        p = _p(st)
        bits = []
        for k, lab in (("ae", "A/E {}"), ("deviation_pct", "{}% off"), ("shift_pct", "{}% shift"),
                       ("pct_of_line", "{}% of line"), ("ratio", "ratio {}")):
            if isinstance(st.get(k), (int, float)):
                bits.append(lab.format(round(st[k], 4)))
        tests.append({
            "id": f["id"], "cut": str(f.get("subject") or ""), "b": f.get("measure"),
            "lv": f.get("detector"),
            "label": f"{f.get('subject')} — {f.get('detector')}",
            "words": (f"{f.get('subject')}: " + (", ".join(bits) if bits else str(st.get("graded_by") or st.get("claim") or "see statistics"))),
            "stat": f.get("detector"), "p": p,
            "ae": (round(st["ae"], 5) if isinstance(st.get("ae"), (int, float)) else None),
            "assume": ASSUME.get(f.get("detector"), "the detector's own null, calibrated per line"),
            "verdict": WORD.get(f.get("severity"), "exploratory"),
            "insight": _insight(f.get("detector"), st),
            "title": _title_for(f),
            "plot": _plot_for(f, lmap),
            **({"icon": ICON[f["measure"]]}
               if f.get("detector") == "level" and f.get("measure") in ICON else {}),
            **({"mc_draws": int(st["null_draws"])} if isinstance(st.get("null_draws"), int) else {}),
        })
    return {"key": "screen", "title": "The statistical screen: this book, end to end",
            "note": ("the full screen — every detector, then the ownership fold and the materiality "
                     "gates; the engine has already weighed each finding and this page prints its "
                     "verdict: survives = claimed, borderline = watch, exploratory = withheld or info"),
            "tests": tests}
