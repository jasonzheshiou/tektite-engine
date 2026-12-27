"""screen_core — the shared statistical primitives of the full screen, ported formula-for-formula.

Every function here mirrors the dashboard's `pipeline/insights/stats/_stats.py` exactly —
deviance family, rank tests, Gini, dispersion-widened intervals — because the screen's whole
claim is that the same numbers come out of an independent engine. Constants are quoted with
their source so a reviewer can check one file, not nine.
"""
from __future__ import annotations

import math
import numpy as np
from scipy import stats as sps

ALPHA = 1.0 - 0.95                   # NOT the literal 0.05: the confidence subtraction floats above it —
MATERIAL_ALPHA_DIVISOR = 10.0      # _stats.py:52 — MATERIAL = p below α/10
MATERIAL_ALPHA = ALPHA / MATERIAL_ALPHA_DIVISOR


def poisson_deviance(o: float, e: float) -> float:
    """2[O ln(O/E) − O + E]; 0 if E≤0 or O<0; 2E if O=0. (_stats.py:150-163)"""
    o, e = float(o), float(e)
    if e <= 0 or o < 0:
        return 0.0
    if o == 0:
        return 2.0 * e
    return 2.0 * (o * math.log(o / e) - o + e)


def one_sample_test(observed: float, expected: float, phi: float = 1.0) -> tuple[float, float]:
    """(χ² = deviance/max(1,φ), p = chi2.sf(χ²,1)). (_stats.py:189-201)"""
    dev = poisson_deviance(observed, expected)
    chi2 = dev / max(1.0, phi)
    return chi2, float(sps.chi2.sf(chi2, 1)) if chi2 > 0 else 1.0


def two_rate_test(oa: float, ea: float, ob: float, eb: float, phi: float = 1.0):
    """Two Poisson rates vs their pooled rate. (…:203-228) Returns (ratio, chi2, p, adequate)."""
    oa, ea, ob, eb = map(float, (oa, ea, ob, eb))
    if ea <= 0 or eb <= 0 or (oa + ob) <= 0:
        return None
    pooled = (oa + ob) / (ea + eb)
    fa, fb = pooled * ea, pooled * eb
    chi2 = (poisson_deviance(oa, fa) + poisson_deviance(ob, fb)) / max(1.0, phi)
    p = float(sps.chi2.sf(chi2, 1)) if chi2 > 0 else 1.0
    return (oa / ea) / (ob / eb), chi2, p


def best_single_changepoint(years, obs, exp, min_years: int = 2, phi: float = 1.0):
    """Best two-level split by per-year deviance gain around each side's own level,
    judged vs χ²₁/φ. (_stats.py:246-315) — null is per-year deviance around the pooled
    level, never segment totals; ties keep the earliest split."""
    yrs, o, e = np.asarray(years, float), np.asarray(obs, float), np.asarray(exp, float)
    keep = e > 0
    yrs, o, e = yrs[keep], o[keep], e[keep]
    n = len(yrs)
    if n < 2 * min_years:
        return None
    overall = o.sum() / e.sum() if e.sum() > 0 else 0.0
    null_dev = float(sum(poisson_deviance(o[i], e[i] * overall) for i in range(n)))
    best_gain, best_cut = 0.0, None
    for split in range(min_years, n - min_years + 1):
        ea, eb = e[:split].sum(), e[split:].sum()
        if ea <= 0 or eb <= 0:
            continue
        a, b = o[:split].sum() / ea, o[split:].sum() / eb
        alt = (float(sum(poisson_deviance(o[i], e[i] * a) for i in range(split)))
               + float(sum(poisson_deviance(o[i], e[i] * b) for i in range(split, n))))
        improvement = max(0.0, null_dev - alt)
        if improvement > best_gain:
            best_gain, best_cut = improvement, split
    chi2 = best_gain / max(1.0, phi)
    p = float(min(1.0, max(0.0, sps.chi2.sf(chi2, 1)))) if chi2 > 0 else 1.0
    out = {"improvement": float(best_gain), "deviance_improvement": float(best_gain),
           "p_value": p, "chi_squared": chi2,
           "deviance_single_level": float(null_dev),
           "overall_ae": float(overall)}
    if best_cut is not None:
        ea, eb = e[:best_cut].sum(), e[best_cut:].sum()
        ae_a, ae_b = o[:best_cut].sum() / ea, o[best_cut:].sum() / eb
        out.update({
            "break_year": int(yrs[best_cut]), "last_year_before": int(yrs[best_cut - 1]),
            "claims_before": float(o[:best_cut].sum()), "claims_after": float(o[best_cut:].sum()),
            "expected_before": float(ea), "expected_after": float(eb),
            "ae_before": float(ae_a), "ae_after": float(ae_b),
            "ratio_shift": (ae_b / ae_a) if ae_a else None,
        })
    return out


def theilsen_slope(xs, ys):
    """Theil–Sen slope and its distribution-free interval. (_stats.py:318-343)
    Keys mirror the dashboard's dict: slope_per_year, intercept, total_change, years,
    low_slope, high_slope. Returns None below 3 finite points."""
    x = np.asarray(xs, float)
    y = np.asarray(ys, float)
    keep = np.isfinite(x) & np.isfinite(y)
    x, y = x[keep], y[keep]
    if len(x) < 3:
        return None
    res = sps.theilslopes(y, x)
    span = float(x.max() - x.min())
    return {"slope_per_year": float(res.slope), "intercept": float(res.intercept),
            "total_change": float(res.slope) * span, "years": int(len(x)),
            "low_slope": float(res.low_slope), "high_slope": float(res.high_slope)}


def mann_kendall(values):
    """Mann–Kendall with tie-corrected variance, continuity-corrected z. (…:346-372)"""
    x = np.asarray([v for v in values if np.isfinite(v)], float)
    n = len(x)
    if n < 4:
        return None
    s = 0
    for i in range(n - 1):
        s += int(np.sum(np.sign(x[i + 1:] - x[i])))
    _, counts = np.unique(x, return_counts=True)
    tie_adj = float(np.sum(counts ** 3 - counts))
    var_s = (n * (n - 1) * (2 * n + 5) - tie_adj / 2.0) / 18.0
    if var_s <= 0:
        return None
    z = (s - 1) / math.sqrt(var_s) if s > 0 else ((s + 1) / math.sqrt(var_s) if s < 0 else 0.0)
    p = 2.0 * float(sps.norm.sf(abs(z)))
    return {"s": int(s), "z": float(z), "p_value": p,
            "tau": s / (n * (n - 1) / 2.0), "n": n}


def gini(values):
    """Gini coefficient of non-negative values. (…:375-388)"""
    x = np.sort(np.asarray([float(v) for v in values if np.isfinite(v) and v >= 0]))
    n = len(x)
    if n < 2 or x.sum() <= 0:
        return None
    idx = np.arange(1, n + 1)
    return float((2.0 * np.sum(idx * x)) / (n * np.sum(x)) - (n + 1.0) / n)


def top_share(values, count: int):
    share = None
    values = sorted((float(v) for v in values if np.isfinite(v) and v > 0.0), reverse=True)
    total = sum(values)
    if total > 0.0 and values:
        share = sum(values[:max(1, int(count))]) / total
    return share


def dispersion_widened_interval(ratio, lower, upper, phi):
    """Log-scale stretch of a Byar interval by √φ about ln(ratio). (…:400-429)"""
    try:
        ratio, lower, upper = float(ratio), float(lower), float(upper)
    except (TypeError, ValueError):
        return None
    if not (np.isfinite(ratio) and np.isfinite(lower) and np.isfinite(upper)):
        return None
    if ratio <= 0 or lower <= 0 or upper <= lower:
        return None
    if phi <= 1.0:
        return lower, upper
    stretch = math.sqrt(phi)
    centre = math.log(ratio)
    return (math.exp(centre + stretch * (math.log(lower) - centre)),
            math.exp(centre + stretch * (math.log(upper) - centre)))


def interval_agrees_with_test(lower, upper, p_value, alpha=ALPHA):
    """Whether the interval and the test tell the same story. (…:75-93)"""
    try:
        lower, upper, p_value = float(lower), float(upper), float(p_value)
    except (TypeError, ValueError):
        return None
    if not (np.isfinite(lower) and np.isfinite(upper) and np.isfinite(p_value)):
        return None
    excludes = not (lower <= 1.0 <= upper)
    rejects = p_value < alpha
    return bool(excludes == rejects)


def permutation_p(values, observed: float):
    """(#{null ≥ observed} + 1) / (draws + 1). (_calibration.py/_shapes.py convention)"""
    arr = np.asarray(values, float)
    if arr.size == 0:
        return None
    return float((np.sum(arr >= observed) + 1) / (arr.size + 1))


def ci_excludes_parity(lower, upper, parity: float = 1.0):
    """Whether the interval leaves 1.0 outside. (_stats.py:432-443)"""
    try:
        lower, upper = float(lower), float(upper)
    except (TypeError, ValueError):
        return None
    if not (np.isfinite(lower) and np.isfinite(upper)):
        return None
    return bool(upper < parity or lower > parity)
