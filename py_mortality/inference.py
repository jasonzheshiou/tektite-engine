"""The study interrogated: the battery of statistical tests, computed by the engine.

Until this module existed, every p-value in the Inference frame was computed in
JavaScript — against `docs/engine_standard.md`, which says the engine is the only
calculator and the browser may only re-cut what the engine exported. The browser
version also carried three errors that a shared library would not have made: a
Welch interval using a flat ±2 instead of the t-quantile for the actual degrees of
freedom, a seasonality test that pooled ~10 years of deaths into one binomial n
(pseudo-replication: any seasonality returns p ≈ 0), and a max-|z| outlier read off
a Normal when the maximum of ~120 draws sits near 2.9 under the null.

Each finding is returned as data the browser draws and never re-tests:

    {"id", "cause", "words", "stat", "p", "ci", "assume", "job", "plot"}

`plot` says what to draw: {"k": "line"|"bars"|"dots", ...}. Numbers arrive already
formatted for display in `stat` and `words`; `p` is the number behind them.
"""
from __future__ import annotations

import math
from itertools import combinations

import numpy as np
import pandas as pd
from scipy import stats

from . import analysis, load

SEED = 20251208           # fixed: the exported battery must be reproducible
MC_DRAWS = 5_000          # pools drawn for the max-|z| test; p moves in steps of 1/MC_DRAWS
MC_BORDERLINE = 5          # draws at least this extreme that still make a verdict shaky
WINTER = (22, 37)         # winter weeks, the engine's definition, not fitted
ERAS = ((2015, 2019), (2022, 2025))
F3_CAUSES = ["Flu Only", "PNE Only", "Lower Resp", "COVID"]
F4_SKIP = {"AllCauses", "RespSub"}


def _ordinal(n: int) -> str:
    if 10 <= n % 100 <= 13:
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _fmt(v: float) -> str:
    return f"{round(v):,.0f}"


def _annual(weekly: pd.DataFrame) -> dict[str, dict[int, float]]:
    """cause -> year -> deaths. A (cause, year) summing to nothing is no data."""
    g = weekly.groupby(["cause", "year"])["count"].sum()
    out: dict[str, dict[int, float]] = {}
    for (cause, year), v in g.items():
        if v and v > 0:
            out.setdefault(cause, {})[int(year)] = float(v)
    return out


# --------------------------------------------------------------------------- #
# F1 — decade trend: OLS on annual counts
# --------------------------------------------------------------------------- #
def _f1(ann: dict) -> list[dict]:
    tests = []
    for cause, ys in ann.items():
        if cause == "All Deaths" or len(years := sorted(ys)) < 5:
            continue
        v = [ys[y] for y in years]
        n = len(years)
        sl, ic, r, p, se = stats.linregress(years, v)
        mult = stats.t.ppf(0.975, n - 2)
        mean_v = float(np.mean(v))
        tests.append({
            "id": f"F1-{cause}", "cause": cause,
            "stat": f"{sl / mean_v * 100:+.2f}%/yr",
            # the slope as numbers as well as prose: a page that ranks causes must read
            # the engine's fit, not re-fit one and quietly drop the causes it dislikes
            "slope_pct": float(sl / mean_v * 100), "slope_abs": float(sl), "years_n": int(n),
            "p": float(p),
            "ci": [sl - mult * se, sl + mult * se],
            "words": (f"{cause}: annual deaths drift {'up' if sl >= 0 else 'down'} "
                      f"{abs(sl):.0f}/yr ({sl / mean_v * 100:+.2f}%/yr)"),
            "assume": (f"OLS on {n} reported years (a year this weekly count table did not publish "
                       "is absent, not zero); counts, not rates; the slope's 95% "
                       f"interval uses the t-quantile for {n - 2} degrees of freedom "
                       f"(years minus two), not {n}."),
            "job": "job:fp-weekly_actuals",
            "plot": {"k": "line", "vals": [round(x, 1) for x in v], "years": years,
                     "fit": [ic + sl * years[0], ic + sl * years[-1]],
                     "good": sl >= 0, "mean": round(mean_v)},
        })
    return sorted(tests, key=lambda t: t["p"])


# --------------------------------------------------------------------------- #
# F2 — era shift: Welch t-test, the interval using its own degrees of freedom
# --------------------------------------------------------------------------- #
def _welch(a: list[float], b: list[float]) -> dict:
    ma, mb = float(np.mean(a)), float(np.mean(b))
    va, vb = float(np.var(a, ddof=1)) / len(a), float(np.var(b, ddof=1)) / len(b)
    se = math.sqrt(va + vb)
    df = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1))
    t = (mb - ma) / se
    return {"d": mb - ma, "se": se, "df": df, "t": t, "p": float(2 * stats.t.sf(abs(t), df)),
            "mult": float(stats.t.ppf(0.975, df)), "ma": ma, "mb": mb}


def _f2(ann: dict) -> list[dict]:
    (a0, a1), (b0, b1) = ERAS
    tests = []
    for cause, ys in ann.items():
        if cause == "All Deaths":
            continue
        A = [v for y, v in sorted(ys.items()) if a0 <= y <= a1]
        B = [v for y, v in sorted(ys.items()) if b0 <= y <= b1]
        if len(A) < 3 or len(B) < 3:
            continue
        w = _welch(A, B)
        yrs = sorted(ys)
        tests.append({
            "id": f"F2-{cause}", "cause": cause,
            "stat": f"{w['d']:+,.0f}/yr", "p": w["p"],
            "ci": [w["d"] - w["mult"] * w["se"], w["d"] + w["mult"] * w["se"]],
            "words": (f"{cause}: {b0}-{b1} mean {_fmt(w['mb'])} vs {a0}-{a1} "
                      f"{_fmt(w['ma'])} deaths — shift {w['d']:+,.0f} "
                      f"±{w['mult'] * w['se']:,.0f}"),
            "assume": (f"Welch t-test on yearly totals ({len(A)} vs {len(B)} years), "
                       f"{w['df']:.1f} degrees of freedom, so the interval is "
                       f"±{w['mult']:.2f} standard errors, not ±2; the 2024 gap year "
                       "is excluded; years treated as independent."),
            "job": "job:fp-weekly_actuals",
            "plot": {"k": "bars", "vals": [round(w["ma"]), round(w["mb"])],
                     "labels": [f"{a0}-{a1}", f"{b0}-{b1}"]},
        })
    return sorted(tests, key=lambda t: t["p"])


# --------------------------------------------------------------------------- #
# F3 — winter share: tested once per year, then combined
# --------------------------------------------------------------------------- #
def _f3(weekly: pd.DataFrame) -> list[dict]:
    p0 = (WINTER[1] - WINTER[0] + 1) / 52.0
    tests = []
    for cause in F3_CAUSES:
        sub = weekly[weekly["cause"] == cause]
        if sub.empty:
            continue
        zs, shares, vals, years = [], [], [], []
        for year, grp in sub.groupby("year"):
            n = float(grp["count"].sum())
            if n <= 0:
                continue                       # an unpublished year is not a year of zeros
            w = float(grp.loc[grp["week"].between(*WINTER), "count"].sum())
            shares.append(w / n)
            vals.append(round(w / n * 100, 1))
            years.append(int(year))
        if len(shares) < 3:
            continue
        k = len(shares)
        sh = np.array(shares)
        tstat = float((sh.mean() - p0) / (sh.std(ddof=1) / math.sqrt(k)))
        p = float(2 * stats.t.sf(abs(tstat), k - 1))
        mult = float(stats.t.ppf(0.975, k - 1))
        tot = float(sub["count"].sum())
        share = float(sub.loc[sub["week"].between(*WINTER), "count"].sum()) / tot
        tests.append({
            "id": f"F3-{cause}", "cause": cause,
            "stat": f"{sh.mean() * 100:.0f}% winter", "p": p,
            "ci": [sh.mean() - mult * sh.std(ddof=1) / math.sqrt(k),
                   sh.mean() + mult * sh.std(ddof=1) / math.sqrt(k)],
            "words": (f"{cause}: {sh.mean() * 100:.0f}% of its deaths land in winter weeks "
                      f"{WINTER[0]}-{WINTER[1]} across the {k} published years vs "
                      f"{p0 * 100:.0f}% expected by chance"
                      + (" (counting every death at once would read "
                         f"{share * 100:.0f}%, but that is one pooled number, not {k} years)"
                         if abs(share - sh.mean()) > 0.02 else "")),
            "assume": (f"{k} years, each year counted once: the yearly winter shares "
                       f"are tested against {p0 * 100:.0f}% with a one-sample t-test "
                       f"({k - 1} degrees of freedom). Pooling every death into one n "
                       f"of {tot:,.0f} instead — the obvious shortcut — makes any "
                       "seasonality look mathematically certain. Season window is "
                       "calendar-defined, not fitted."),
            "job": "job:fp-weekly_sdr_causes",
            "plot": {"k": "line", "vals": vals, "years": years, "chance": round(p0 * 100, 1),
                     "good": True},
        })
    return sorted(tests, key=lambda t: t["p"])


# --------------------------------------------------------------------------- #
# F4 — outlier cause-months, judged against the maximum a pool this size produces
# --------------------------------------------------------------------------- #
def _f4(monthly: pd.DataFrame) -> list[dict]:
    m = monthly[~monthly["cause"].isin(F4_SKIP) & monthly["excess"].notna()]
    if len(m) < 20:
        return []
    x = m["excess"].to_numpy(dtype=float)
    z = (x - x.mean()) / x.std(ddof=1)
    order = np.argsort(-np.abs(z))[:8]
    top = [{"c": m["cause"].iloc[i], "m": int(m["month"].iloc[i]),
            "x": float(m["excess"].iloc[i]), "z": float(z[i])} for i in order]
    obs = float(np.max(np.abs(z)))
    rng = np.random.default_rng(SEED)
    maxes = np.max(np.abs(rng.standard_normal((MC_DRAWS, len(x)))), axis=1)
    k = int(np.sum(maxes >= obs))          # draws at least this extreme
    p = float(k / len(maxes))
    # p here is a count, not a smooth probability: it can only move in steps of
    # 1/MC_DRAWS, so a finding one or two draws from the line is approximate and the
    # test must say so itself rather than let the page decorate it later.
    step = 1.0 / len(maxes)
    mc_se = float(np.sqrt(p * (1.0 - p) / len(maxes)))
    mc = (f"p is counted from {len(maxes):,} simulated pools, so it moves in whole steps "
          f"of {step:.4f} (Monte-Carlo error ±{mc_se:.4f})")
    if k == 0:
        mc += (f'; no pool reached this extreme, so read p as "below {step:.4f}" rather '
               "than as a precise tiny number")
    elif k <= MC_BORDERLINE:
        mc += (f"; only {k} of {len(maxes):,} pools were at least this extreme, so another "
               "draw of the same size could move this finding across the keep-or-drop line "
               "— treat it as approximate, not settled")
    mc += "."
    lab = f"{top[0]['c']} · {2025}-{top[0]['m']:02d}"
    return [{
        "id": "F4-top", "cause": f"{len(top)} most extreme cause-months", "label": lab,
        "stat": f"max |z|={obs:.1f}", "p": p,
        "words": (f"2025's most abnormal month: {top[0]['c']} in {top[0]['m']}"
                  f" ({top[0]['x']:+,.0f} excess, z={top[0]['z']:.1f}) — a pool of "
                  f"{len(x)} cause-months throws a max |z| of "
                  f"{maxes.mean():.1f} by chance alone"),
        "assume": (f"z against the mean and sd of all {len(x)} 2025 cause-months, then "
                   f"compared with the largest |z| produced by {len(maxes):,} pools of the same "
                   "size drawn from the same spread, each month treated as unrelated to the "
                   "others - they share one winter and one all-cause total, so read this p "
                   "as a floor, not a settled figure. Reading the winner off a Normal "
                   "would call almost any year abnormal. " + mc),
        "mc_draws": len(maxes), "mc_k": k,
        "job": "job:fp-summary_monthly",
        "plot": {"k": "bars", "vals": [round(d["x"]) for d in top],
                 "labels": [f"{d['c']} {d['m']:02d}" for d in top]},
        "z": top,
    }]


# --------------------------------------------------------------------------- #
# F5 — co-movement between causes across years
# --------------------------------------------------------------------------- #
def _f5(sdr: pd.DataFrame, vocab=None) -> list[dict]:
    cols = [c for c in sdr.columns if isinstance(c, str) and c not in ("All Deaths", "weeks")
            and (vocab is None or c in vocab)]
    pts_by = {c: sdr[c].to_dict() for c in cols}
    years = sorted(y for y in sdr.index)
    tests = []
    for a, b in combinations(cols, 2):
        pair = [(y, pts_by[a][y], pts_by[b][y]) for y in years
                if pts_by[a].get(y) is not None and pts_by[b].get(y) is not None
                and not pd.isna(pts_by[a].get(y)) and not pd.isna(pts_by[b].get(y))]
        if len(pair) < 8:
            continue
        yr = [p[0] for p in pair]
        la = stats.linregress(yr, [p[1] for p in pair])
        lb = stats.linregress(yr, [p[2] for p in pair])
        ra, ia = float(la.slope), float(la.intercept)
        rb, ib = float(lb.slope), float(lb.intercept)
        # Two causes that both fall every year correlate at r≈0.99 from the shared
        # trend alone. What is interesting is whether they move together month to
        # year once that common drift is taken out, so the test runs on the residuals.
        xs = [p[1] - (ia + ra * p[0]) for p in pair]
        ys = [p[2] - (ib + rb * p[0]) for p in pair]
        r = float(stats.pearsonr(xs, ys).statistic)
        t = r * math.sqrt((len(pair) - 2) / max(1e-12, 1 - r * r))
        p = float(2 * stats.t.sf(abs(t), len(pair) - 2))
        tests.append({
            "id": f"F5-{a}-{b}", "cause": f"{a} × {b}", "stat": f"r={r:.2f}", "p": p,
            "words": (f"{a} and {b} still move together once each one's own year-on-year "
                      f"drift is taken out: r={r:.2f} over {len(pair)} years"),
            "assume": (f"Pearson on the residuals left after each series' own linear "
                       f"drift is removed ({len(pair)} yearly points) — two causes that "
                       "both decline every year look locked together until that shared "
                       "trend is taken out. Still association, never cause."),
            "job": "job:fp-annual_sdr",
            "plot": {"k": "dots", "pts": [[round(x, 2), round(y, 2)] for x, y in zip(xs, ys)]},
        })
    return sorted(tests, key=lambda t: t["p"])


# --------------------------------------------------------------------------- #
# F6 — where 2025 sits in the run of years
# --------------------------------------------------------------------------- #
def _f6(ann: dict) -> list[dict]:
    tests = []
    for cause, ys in ann.items():
        if cause == "All Deaths" or len(ys) < 5:
            continue
        years = sorted(ys)
        last = ys[years[-1]]
        rank = 1 + sum(1 for v in ys.values() if v > last)   # 1 = the highest year
        n = len(years)
        p = float(min(1.0, 2 * min(rank / n, (n - rank + 1) / n)))
        tests.append({
            "id": f"F6-{cause}", "cause": cause,
            "stat": f"{(n - rank + 1) / n * 100:.0f}th pct", "p": p, "rank": rank,
            "words": f"{cause}: {years[-1]} is the {_ordinal(rank)} highest of {n} years",
            "assume": (f"empirical rank over {n} years — no distribution assumed; with "
                       "this few years the p-value is coarse by construction."),
            "job": "job:fp-weekly_actuals",
            "plot": {"k": "line", "vals": [round(ys[y], 1) for y in years], "years": years,
                     "hot": n - 1},
        })
    return sorted(tests, key=lambda t: t["p"])


# --------------------------------------------------------------------------- #
def battery(weekly: pd.DataFrame | None = None, monthly: pd.DataFrame | None = None,
            sdr: pd.DataFrame | None = None) -> dict:
    """Run the whole battery. `weekly` needs year/week/cause/count, `monthly`
    cause/month/excess, `sdr` is the annual SDR frame (index = year)."""
    weekly = load.weekly_actual_counts() if weekly is None else weekly
    monthly = load.summary_monthly() if monthly is None else monthly
    sdr = analysis.annual_sdr_frame() if sdr is None else sdr
    ann = _annual(weekly)
    fams = [
        {"key": "F1", "title": "F1 · decade trend (OLS + t-test)",
         "note": "slow drift of each cause across the reported years", "tests": _f1(ann)},
        {"key": "F2", "title": "F2 · era shift (Welch t-test)",
         "note": f"{ERAS[1][0]}-{ERAS[1][1]} vs {ERAS[0][0]}-{ERAS[0][1]}", "tests": _f2(ann)},
        {"key": "F3", "title": "F3 · seasonality (yearly winter shares)",
         "note": "how tightly each cause lives in winter weeks", "tests": _f3(weekly)},
        {"key": "F4", "title": "F4 · outlier months (max |z|)",
         "note": "which 2025 cause-months are far from the 2025 pack", "tests": _f4(monthly)},
        {"key": "F5", "title": "F5 · co-movement (Pearson r)",
         "note": "which causes rise and fall in the same years",
         "tests": _f5(sdr, vocab=set(weekly["cause"]))},
        {"key": "F6", "title": "F6 · extreme year (empirical rank)",
         "note": f"where {max(max(v) for v in ann.values()) and max(max(y) for y in ann.values())} sits",
         "tests": _f6(ann)},
    ]
    n = sum(len(f["tests"]) for f in fams)
    alpha = 0.05 / n if n else 0.05
    for fam in fams:
        for t in fam["tests"]:
            # The page prints this word and never decides it. A p counted from a simulation is
            # approximate by the engine's own account when only a handful of draws reached it,
            # so it must not be stamped as a settled pass.
            if t["p"] >= alpha:
                t["verdict"] = "exploratory"
            elif "mc_k" in t and t["mc_k"] <= MC_BORDERLINE:
                t["verdict"] = "borderline"
            else:
                t["verdict"] = "survives"
    last_year = max((max(y) for y in ann.values()), default=0)
    fams[5]["note"] = f"where {last_year} sits in the run of years"
    return {"families": fams, "n_tests": n, "alpha": alpha,
            "note": ("every test the battery runs, before the page shows the strongest "
                     f"of each family — {n} tests, so a Bonferroni line is p < "
                     f"{0.05 / n:.4f}" if n else "")}


if __name__ == "__main__":  # smoke run: python -m py_mortality.inference
    b = battery()
    for f in b["families"]:
        print(f"\n{f['title']}  ({len(f['tests'])} tests)")
        for t in f["tests"][:3]:
            print(f"  {t['words']}  · p={t['p']:.4g}")
    print(f"\n{b['n_tests']} tests in all · Bonferroni α = {b['alpha']:.5f}")
