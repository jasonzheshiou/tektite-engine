#!/usr/bin/env python
"""ae_inference.py — the statistical screen, in the dashboard's own methodology.

Three published statistics, exactly as the dashboard computes them:

* **χ² goodness of fit** per benefit on the finest cell spine
  (age × gender × occupation × year): χ² = Σ(O−E)²/E, df = cells−1, upper-tail p —
  "did this benefit's book land on its assumption curves across all its cells?"
* **level deviance test** per benefit: dev = 2[O·ln(O/E) − O + E] against χ²₁,
  cross-checked by the **Byar** Poisson interval on the ratio — "A/E, its counting
  interval, and whether the interval agrees with the test."
* **credibility**: Z = min(claims / 1082.41, 1) (full credibility = (1.96/0.05)²
  claims), Weighted A/E = Z·A/E + (1−Z) — an incredible cell stays near parity
  instead of chasing noise.

α = 1 − confidence = 0.05. There is no Bonferroni here: the dashboard never
corrects this battery as a family; its only multiplicity law is a per-line Šidák
stream budget inside its detector screen. Python computes every statistic once;
the browser filters and draws — no second calculator.
"""
from __future__ import annotations

import math

import numpy as np
import polars as pl
from scipy import stats as _st

ALPHA = 0.05
FULL_CREDIBILITY = 1082.41
Z95 = float(_st.norm.ppf(1.0 - ALPHA / 2.0))

DIRWORD = lambda ae: "ran above" if ae > 1.05 else ("ran below" if ae < 0.95 else "landed on")  # noqa: E731


def byar_ci(observed: float, expected: float) -> tuple[float, float]:
    """Byar's Poisson interval on A/E: lower = O·(1 − 1/(9O) − z/(3√O))³/E (0 at O=0),
    upper = (O+1)·(1 − 1/(9(O+1)) + z/(3√(O+1)))³/E — the (O+1) form gives the
    informative upper end for a zero-claim cell."""
    o, e = float(observed), float(expected)
    if e <= 0:
        return float("nan"), float("nan")
    lower = (o * (1.0 - 1.0 / (9.0 * o) - Z95 / (3.0 * math.sqrt(o))) ** 3 / e
             if o > 0 else 0.0)
    upper = (o + 1.0) * (1.0 - 1.0 / (9.0 * (o + 1.0)) + Z95 / (3.0 * math.sqrt(o + 1.0))) ** 3 / e
    return lower, upper


def poisson_deviance(observed: float, expected: float) -> float:
    """EID's deviance: 2[O·ln(O/E) − O + E]; 2E at O=0, 0 at E≤0."""
    o, e = float(observed), float(expected)
    if e <= 0:
        return 0.0
    return 2.0 * e if o == 0 else 2.0 * (o * math.log(o / e) - o + e)


def chi_squared(observed, expected) -> dict:
    """χ² goodness of fit on cell counts (EID _scoring.chi_squared_from_counts):
    cells with no positive expectation are excluded; upper-tail p, never 1 − cdf."""
    o = pl.Series(observed).cast(pl.Float64).to_numpy()
    e = pl.Series(expected).cast(pl.Float64).to_numpy()
    usable = np.isfinite(o) & np.isfinite(e) & (e > 0)
    n_used = int(usable.sum())
    if n_used < 2:
        return {"ChiSquared": float("nan"), "PValue": float("nan"),
                "DegreesOfFreedom": max(n_used - 1, 0), "CellsUsed": n_used,
                "CellsExcluded": int(len(o) - n_used)}
    ou, eu = o[usable], e[usable]
    chi2 = float(((ou - eu) ** 2 / eu).sum())
    dof = n_used - 1
    return {"ChiSquared": round(chi2, 2), "PValue": float(_st.chi2.sf(chi2, dof)),
            "DegreesOfFreedom": dof, "CellsUsed": n_used,
            "CellsExcluded": int(len(o) - n_used)}


def byar_exact(o, e):
    """The dashboard's exact Byar interval on A/E (stats-engine byarInterval at 95%):
    chi2.ppf(α/2, 2O)/(2E) and chi2.ppf(1−α/2, 2(O+1))/(2E) — the same formula its
    yearly chart bands draw, so this study's band matches its reference to the digit."""
    if not (isinstance(e, (int, float)) and e > 0):
        return None, None
    o = float(o)
    lo = float(_st.chi2.ppf(ALPHA / 2.0, 2.0 * o) / (2.0 * e)) if o > 0 else 0.0
    hi = float(_st.chi2.ppf(1.0 - ALPHA / 2.0, 2.0 * (o + 1.0)) / (2.0 * e))
    return round(lo, 4), round(hi, 4)


def line_rows(res, b):
    """A/E year by year with the counting interval of each year — the rows every
    insight chart on the page draws (the engine computes, the page only paints)."""
    q = (res.filter((pl.col("benefit") == b) & (pl.col("cut") == "CalendarYear"))
         .group_by("year", maintain_order=True).agg(pl.col("actual").sum().alias("a"),
                               pl.col("expected").sum().alias("e"))
         .sort("year"))
    out = []
    for r in q.to_dicts():
        a, e = float(r["a"] or 0.0), float(r["e"] or 0.0)
        if e <= 0:
            continue
        lo, hi = byar_exact(a, e)
        out.append({"y": str(r["year"]), "ae": round(a / e, 4), "lo": lo, "hi": hi,
                    "c": round(a, 1), "e": round(e, 1)})
    return out or None


def yearly_ae(res, b, cut, lv):
    """the test's own evidence: that cell's A/E year by year (the claim-year shape),
    as the plot object the browser draws — engine computes, page only paints."""
    q = res.filter((pl.col("benefit") == b) & (pl.col("cut") == cut))
    if lv is not None:
        q = q.filter(pl.col("level").cast(pl.Utf8) == str(lv))
    if lv is None:
        q = q.group_by("year", maintain_order=True).agg(pl.col("actual").sum().alias("a"),
                                   pl.col("expected").sum().alias("e"))
        vals = [(r["a"] / r["e"]) if r["e"] else None for r in q.sort("year").to_dicts()]
    else:
        vals = [(r["actual"] / r["expected"]) if r["expected"] else None
                for r in q.sort("year").to_dicts()]
    vals = [None if v is None else round(v, 4) for v in vals]
    years = [str(y) for y in sorted(q["year"].unique().to_list())]
    scored = [(abs((v or 1.0) - 1.0), i) for i, v in enumerate(vals)]
    hot = max(scored)[1] if scored else None
    return {"k": "line", "vals": vals, "years": years, "hot": hot,
            "good": bool(vals and vals[-1] is not None and vals[-1] < 1.0)}


def build(res, pooled, benefits, years):
    """The exported screen block: one family of honest questions per benefit —
    χ² fit over the cell spine, level deviance with its Byar interval — plus the
    credibility rule the level and factor tables answer through. The browser
    filters by a reader's α and draws what it is handed."""
    from py_ae import steps
    tests = []
    sp = steps.spine()
    for b in benefits:
        g = sp.filter((pl.col("benefit") == b) & (pl.col("expected") > 0))
        chi = chi_squared(g["actual"], g["expected"])
        act = float(g["actual"].sum())
        exp = float(g["expected"].sum())
        py = float(g["py"].sum())
        ae = act / exp if exp > 0 else float("nan")
        lo, hi = byar_ci(act, exp)
        dev = poisson_deviance(act, exp)
        p_dev = float(_st.chi2.sf(dev, 1))
        spark = yearly_ae(res, b, "CalendarYear", None)
        agrees = (lo <= 1.0 <= hi) == (p_dev >= ALPHA)
        # The insight title the cards print: benefit + section + direction + period,
        # the dashboard's house style ("IP overall spike up 2020 to 2022") — words are
        # the engine's, the page only places them (owner 2026-12-27).
        yrs = f" {years[0]} to {years[-1]}" if years else ""
        fit_word = {"ran above": "runs above expectation", "ran below": "runs below expectation",
                    "landed on": "lands on expectation"}[DIRWORD(ae)]
        lvl_word = "level above assumption" if ae > 1.05 else (
            "level below assumption" if ae < 0.95 else "level on assumption")
        ae_plot = line_rows(res, b)

        tests.append({
            "id": f"{b}-chi", "cut": "Overall", "b": b, "lv": f"{chi['CellsUsed']:,} cells",
            "label": f"{b}, whole book vs its assumption curves",
            "words": (f"{b} claims across {chi['CellsUsed']:,} experience cells "
                      f"{DIRWORD(ae)} expectation — χ² {chi['ChiSquared']:,.2f} on "
                      f"{chi['DegreesOfFreedom']:,} df."),
            "stat": f"χ² {chi['ChiSquared']:,.2f} / {chi['DegreesOfFreedom']:,} df",
            "p": round(chi["PValue"], 8), "ae": round(ae, 5),
            "title": f"{b} whole book {fit_word}{yrs}",
            "plot": ({"k": "series", "rows": ae_plot, "ref": 1.0} if ae_plot else None),
            "act": int(act), "py": round(py, 3), "spark": spark,
            "cells": chi["CellsUsed"], "dof": chi["DegreesOfFreedom"],
            "assume": "every age × gender × occupation × year cell priced by the assumption curves",
            "verdict": "survives" if chi["PValue"] < ALPHA else "consistent",
            # one layer deeper, in the row's own already-printed numbers: on parity χ² runs
            # about equal to its df, so the ratio is how far cell-by-cell the book's
            # deviations add up past counting noise (owner 2026-12-19)
            "insight": (f"cell by cell the deviations add up to {chi['ChiSquared'] - chi['DegreesOfFreedom']:+,.0f} "
                        f"deviance units past what {chi['DegreesOfFreedom']:,} cells of counting noise run "
                        f"({chi['ChiSquared'] / chi['DegreesOfFreedom']:.3f}× df; on parity it is 1.000)."
                        if chi["DegreesOfFreedom"] > 0 else None),
        })
        tests.append({
            "id": f"{b}-level", "cut": "Overall", "b": b, "lv": "level",
            "label": f"{b}, level only (A/E against parity)",
            "words": (f"{b}'s whole-book A/E is {ae:.4f} [{lo:.4f}, {hi:.4f}] Byar — "
                      f"interval and test {'agree' if agrees else 'disagree'}."),
            "stat": f"deviance {dev:.2f}", "p": round(p_dev, 8), "ae": round(ae, 5),
            "title": f"{b} overall {lvl_word}{yrs}",
            "plot": ({"k": "series", "rows": ae_plot, "ref": 1.0} if ae_plot else None),
            "act": int(act), "py": round(py, 3), "spark": spark,
            "lower_ci": round(lo, 6), "upper_ci": round(hi, 6),
            "assume": "counting noise only (φ = 1): pure Poisson about the expected total",
            "verdict": "survives" if p_dev < ALPHA else "consistent",
            # the level gap in claims, not ratios — the layer under the A/E figure
            "insight": (f"the whole-book gap is about {act - exp:+,.0f} claims against {exp:,.0f} expected "
                        f"({(ae - 1) * 100:+.1f}% off parity) over {py:,.0f} person-years."
                        if exp > 0 else None),
        })

    fam = {"key": "Overall", "title": "The screen: fit and level per benefit",
           "note": ("χ² across every cell of the spine plus the level deviance with its Byar "
                    "interval; α = 0.05, no family correction — the dashboard corrects per-line "
                    "streams, not this battery"),
           "tests": tests}
    n = len(tests)
    return {
        "families": [fam],
        "n_tests": n,
        "alpha": ALPHA,
        "credibility": {
            "full_claims": FULL_CREDIBILITY,
            "rule": "Z = min(claims / 1,082.41, 1); Weighted A/E = Z·A/E + (1 − Z)",
            "note": "a cell needs 1,082.41 claims for full credibility — 5% error at 95% confidence",
        },
        "note": (f"the dashboard's own screen statistics, recomputed from raw inputs: χ² fit on "
                 f"the cell spine, level deviance with Byar intervals, credibility blend; all "
                 f"{n} questions held to α = {ALPHA:g}."),
        "years": [str(y) for y in years],
    }


def pl_cut(cut):
    return pl.col("cut") == cut


def compute():
    """compat entry used by exports: build the screen from the study's own tables."""
    from py_ae import steps
    return build(steps.results(), steps.pooled(), steps.BENEFITS, steps.YEARS)
