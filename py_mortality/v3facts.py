"""v3facts — every Overview / Findings detector, computed in python.

Until round 323 the page derived these itself: means, spreads, Welch ratios, band
counts, moving-window tests, half-year flips, cause-share shifts. That made the
browser a second calculator, which the study's own rule forbids (D-079): a figure
printed from the page's arithmetic cannot be traced to the run that published it.

This module produces the same dictionary the page used to build, field for field,
from the same facts the page was handed — so switching the page over changes no
printed number. ``scripts/v3_parity.py`` proves that: it runs the old javascript
over the shipped bundle, runs this over the same facts, and fails the build if any
field differs.

Two quirks are carried over on purpose, because silently changing a published
statistic is worse than keeping one the owner can see:

* ``sd`` is the **population** spread (divide by n), and a zero or missing spread
  becomes ``1`` rather than an error — so a flat series yields a finite ``t`` of
  ``|difference| / 1``. The javascript did the same.
* the smoothed-line test is labelled "9-wk MA" but its window is the **trailing
  five weeks** (``i-4 .. i``). The label is the deck's; the maths is flagged here
  and in the parity report so it can be ruled on rather than quietly rewritten.
"""
from __future__ import annotations

import math
from typing import Any

# causes the Overview excludes from per-cause scans (they are sums, not causes)
AGGREGATES = ("AllCauses", "RespSub")
BASELINE_YEARS = (2015, 2016, 2017, 2018, 2019)


def mean(a: list) -> float:
    """The javascript mean: sum over length, NaN on an empty list."""
    if not a:
        return float("nan")
    return math.fsum(a) / len(a)


def sd(a: list) -> float:
    """Population spread, with the page's `|| 1` guard kept exactly."""
    if not a:
        return 1.0
    m = mean(a)
    v = math.sqrt(mean([(x - m) ** 2 for x in a]))
    return v if v else 1.0


def welch(a: list, b: list) -> float:
    """|mean(a) - mean(b)| over the page's own pooled spread (population sd)."""
    if not a or not b:
        return 1.0
    d = math.sqrt(sd(a) ** 2 / len(a) + sd(b) ** 2 / len(b))
    return abs(mean(a) - mean(b)) / (d if d else 1.0)


def _num(v):
    return v is not None and not (isinstance(v, float) and math.isnan(v))


def _no_nan(v):
    """NaN never leaves this module: the bundle is written with allow_nan=False, and
    the javascript turned each of them into null the moment it serialised them."""
    if isinstance(v, float) and math.isnan(v):
        return None
    if isinstance(v, dict):
        return {k: _no_nan(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_no_nan(x) for x in v]
    return v


def detect(facts: dict, band_rows: list[dict]) -> dict:
    """Every derived value the Overview and the story's Findings frame print.

    ``facts`` is the exported fact set (weekly, monthly, agesex, annualSdr) and
    ``band_rows`` the same weekly rows the Overview's band chart draws — the page
    read both of these already; what it no longer does is combine them.
    """
    wf = facts.get("weekly") or {}
    mf = facts.get("monthly") or {}
    ax = facts.get("agesex") or {}
    sdr_f = facts.get("annualSdr") or {}

    wk = [r for r in band_rows if _num(r.get("actual"))]

    # monthly excess per cause (actual - predicted), excluding blank cells
    byC: dict[str, list[float]] = {}
    for row in mf.get("rows") or []:
        c, _month, a, p = row[0], row[1], row[2], row[3]
        if not _num(a) or not _num(p):
            continue
        byC.setdefault(c, []).append(a - p)

    ct: dict[str, float] = {}
    for c, vals in byC.items():
        if c in AGGREGATES or len(vals) < 6:
            continue
        ct[c] = mean(vals) / sd(vals) * math.sqrt(len(vals))

    movers = [{"c": c, "t": t, "x": mean(byC[c]) * len(byC[c])} for c, t in ct.items()]
    movers.sort(key=lambda m: -abs(m["t"]))

    # weekly cube: peak week, year totals, cause shares, weekly series per year
    causes = wf.get("causes") or []
    ai = causes.index("All Deaths") if "All Deaths" in causes else -1
    pk: dict[int, float] = {}
    wkY: dict[int, list] = {}
    share: dict[int, dict[str, float]] = {}
    totY: dict[int, float] = {}
    for y, w, c, v in (wf.get("rows") or []):
        if not _num(v):
            continue
        if c == ai:
            pk[y] = max(pk.get(y, 0), v)
            totY[y] = (totY.get(y) or 0) + v
            series = wkY.setdefault(y, [])
            idx = w - 1
            if len(series) <= idx:
                series.extend([None] * (idx + 1 - len(series)))
            series[idx] = v
        share.setdefault(y, {}).setdefault(causes[c], 0)
        share[y][causes[c]] += v
    yrs = sorted(pk)

    # the printed report's basis: doctor-certified deaths against their own 2015-19 line
    sdr = sdr_f.get("doctorCertified") or []
    fit = sdr_f.get("trendDc1519") if len(sdr_f.get("trendDc1519") or []) == len(sdr) else None
    eng_gaps = sdr_f.get("gapDcPct") if len(sdr_f.get("gapDcPct") or []) == len(sdr) else None
    y5 = sdr[:5]
    if eng_gaps:
        sdr_gap_pct = eng_gaps[-1]
    elif fit:
        sdr_gap_pct = (sdr[10] / fit[10] - 1) * 100
    else:
        sdr_gap_pct = None
    if fit:
        rel = [(y5[i] / fit[i] - 1) * 100 for i in range(len(y5))]
        sdr_t = abs(sdr_gap_pct) / (sd(rel) or 1)
    else:
        sdr_t = None

    # age x sex totals over every week the drop covers
    ages = ax.get("ages") or []
    sexes = ax.get("sexes") or []
    age_tot = [0.0] * len(ages)
    by_sex = [[0.0] * len(sexes) for _ in ages]
    tot = 0.0
    for s, a, _w, v in (ax.get("rows") or []):
        if not _num(v):
            continue
        age_tot[a] += v
        by_sex[a][s] += v
        tot += v
    bi = sexes.index("Female") if "Female" in sexes else 0
    share85 = age_tot[4] / tot * 100 if tot and len(age_tot) > 4 else float("nan")
    fem85 = (by_sex[4][bi] / age_tot[4] * 100) if age_tot[4] else float("nan")
    share75p = (age_tot[3] + age_tot[4]) / tot * 100 if tot else float("nan")
    u65 = (age_tot[0] + age_tot[1]) / tot * 100 if tot else float("nan")

    # card-1 measurements over the published weekly band
    n_above = sum(1 for r in wk if r.get("above_high"))
    n_below = sum(1 for r in wk if r.get("below_low"))
    n_out = n_above + n_below
    band_t = abs(n_out - 52 * 0.05) / math.sqrt(52 * 0.05)
    worst_idx = 0
    for i, r in enumerate(wk):
        if abs(r["excess"] or 0) > abs(wk[worst_idx]["excess"] or 0):
            worst_idx = i
    worst = wk[worst_idx] if wk else None
    cum = [r.get("cum_excess") for r in wk]
    we = [r.get("excess") for r in wk]
    worst_t = abs(worst["excess"]) / (sd(we) or 1) if worst else 0

    smooth_out = 0
    ma: list[dict] = []
    for i in range(len(wk)):
        win = wk[max(0, i - 4):i + 1]
        v, lo, hi = (mean([x["actual"] for x in win]),
                     mean([x["pred_low"] for x in win]),
                     mean([x["pred_high"] for x in win]))
        if v < lo or v > hi:
            smooth_out += 1
        ma.append({"v": v, "lo": lo, "hi": hi})

    # The smoothed-line test is a count against an expectation. The page has always typed
    # that expectation as 2.6 out of thin air and done the division itself; both now live
    # here so the constant is at least visible beside the figure it scores. It is NOT
    # derived: an independent-draw simulation from this run's own bands gives ~0.06 weeks,
    # which is wrong because weekly residues are serially correlated, so no basis is
    # claimed and the owner is asked to rule (BREAKTEST round 324).
    smooth_exp = 2.6
    smooth_t = abs(smooth_out - smooth_exp) / math.sqrt(smooth_exp)

    h1s, h2s = we[:26], we[26:]
    halves_t = welch(h1s, h2s)
    H1, H2 = mean(h1s) * 26, mean(h2s) * 26

    half_tot: dict[str, dict[str, float]] = {}
    for row in mf.get("rows") or []:
        c, month, a, p = row[0], row[1], row[2], row[3]
        if not _num(a) or not _num(p):
            continue
        slot = half_tot.setdefault(c, {"h1": 0.0, "h2": 0.0})
        slot["h1" if int(str(month)[5:7]) <= 6 else "h2"] += a - p

    flip = None
    for c, slot in half_tot.items():
        if c in AGGREGATES:
            continue
        h1, h2 = slot["h1"], slot["h2"]
        if h1 * h2 < 0 and min(abs(h1), abs(h2)) > 100:
            arr = byC.get(c) or []
            t = welch(arr[:6], arr[6:])
            if flip is None or abs(h2 - h1) > abs(flip["h2"] - flip["h1"]):
                flip = {"c": c, "h1": h1, "h2": h2, "t": t}

    flips = [{"c": c, "h1": s["h1"], "h2": s["h2"], "d": s["h2"] - s["h1"]}
             for c, s in half_tot.items() if c not in AGGREGATES]
    flips.sort(key=lambda f: -abs(f["d"]))
    flips = flips[:6]

    gaps = eng_gaps if eng_gaps else (
        [(sdr[i] / fit[i] - 1) * 100 if fit else None for i in range(len(sdr))])
    dip_idx = 0
    for i, g in enumerate(gaps):
        if _num(g) and _num(gaps[dip_idx]) and g < gaps[dip_idx]:
            dip_idx = i
    gap_slope = (gaps[10] - gaps[7]
                 if len(gaps) > 10 and _num(gaps[10]) and _num(gaps[7]) else None)
    n_above_fit = sum(1 for g in gaps[5:] if _num(g) and g > 0)

    cor_y = {y: (share[y].get("CoronerRef", 0) / totY[y] * 100)
             for y in yrs if totY.get(y)}
    cor_hist = [cor_y[y] for y in yrs if y != 2025 and y in cor_y]
    cor_t = (abs(cor_y[2025] - mean(cor_hist)) / (sd(cor_hist) or 1)
             if 2025 in cor_y and cor_hist else None)
    # The row prints "history mean" and its chart draws that mean as a rule: both are this
    # figure, so the page cannot be left averaging it (it did until round 324). Note it spans
    # every exported year, while cor_t is measured against the years before 2025 only.
    cor_y_mean = mean(list(cor_y.values())) if cor_y else None

    all_shift = []
    for c in [x for x in causes if x != "All Deaths"]:
        bs = [(share.get(y, {}).get(c, 0) / totY.get(y, 1)) * 100 for y in BASELINE_YEARS]
        now = (share.get(2025, {}).get(c, 0) / totY.get(2025, 1)) * 100
        if mean(bs) < 1:
            continue
        all_shift.append({"c": c, "b": mean(bs), "n": now, "d": now - mean(bs)})
    shift_sc = sd([x["d"] for x in all_shift]) or 1
    ordered = sorted(all_shift, key=lambda x: -abs(x["d"]))
    top_shift = ordered[0] if ordered else {"c": "Heart", "b": 0, "n": 0, "d": 0}
    mix_t = abs(top_shift.get("d", 0)) / shift_sc
    mix_top = sorted(all_shift, key=lambda x: -x["b"])[:6]

    foot = [(r["actual"] - r["actual_excl_covid"]) if _num(r.get("actual_excl_covid")) else None
            for r in wk]
    foot_vals = [f for f in foot if f is not None]
    foot_peak = max(foot_vals) if foot_vals else 0
    foot_now = next((f for f in reversed(foot_vals)), 0)

    return _no_nan({"wk": wk, "byC": byC, "ct": ct, "movers": movers, "pk": pk, "wkY": wkY,
            "share": share, "totY": totY, "yrs": yrs, "sdr": sdr, "fit": fit,
            "sdrGapPct": sdr_gap_pct, "sdrT": sdr_t, "ax": ax,
            "ageTot": age_tot, "bySex": by_sex, "tot": tot, "bi": bi,
            "share85": share85, "fem85": fem85, "share75p": share75p, "u65": u65,
            "nAbove": n_above, "nBelow": n_below, "nOut": n_out, "bandT": band_t,
            "worst": worst, "worstIdx": worst_idx, "cum": cum, "we": we, "worstT": worst_t,
            "ma": ma, "smoothOut": smooth_out, "smoothT": smooth_t,
            "smoothExp": smooth_exp, "halvesT": halves_t, "H1": H1, "H2": H2,
            "halfTot": half_tot, "flip": flip, "flips": flips, "gaps": gaps,
            "dipIdx": dip_idx, "gapSlope": gap_slope, "nAboveFit": n_above_fit,
            "corY": cor_y, "corT": cor_t, "corYMean": cor_y_mean, "allShift": all_shift, "topShift": top_shift,
            "mixT": mix_t, "mixTop": mix_top, "foot": foot, "footPeak": foot_peak,
            "footNow": foot_now})
