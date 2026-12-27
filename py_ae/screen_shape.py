"""screen_shape — the shape contest: flat, drift, step, shock, and what noise can fake.

A line's year path is fitted five ways at counting error and again with free year-to-year
variance, scored by qBIC; every shape must beat the best shapeless explanation of the same
line, and the beat is graded against what the same search achieves on 200 simulated
shapeless decades (default_rng(20261020 + years)). Ported from `pipeline/insights/stats/_shapes.py`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Optional, Sequence

import numpy as np

from py_ae.screen_core import theilsen_slope

MIN_YEARS = 6            # _shapes.py:57
MIN_BLOCK = 2            # :59
MIN_TAIL = 1             # :60
LOCATION_COST = 1.0      # :61
NULL_DRAWS = 200         # :64
NULL_SEED = 20261020     # :65
_MIN_SIGMA_SQ = 1e-6     # :67


@dataclass(frozen=True)
class ShapeFit:
    shape: str
    volatile: bool
    label: str = ""
    direction: str = ""
    magnitude: float = 0.0
    n_params: float = 0.0
    loglik: float = 0.0
    qbic: float = 0.0
    margin: float = 0.0
    calibrated_p: float = 1.0
    sigma_year: float = 0.0
    level: float = 1.0
    baseline_level: float = 1.0
    location: Optional[tuple] = None
    fit: tuple = ()
    first_year: Optional[int] = None
    last_year: Optional[int] = None
    excess_claims: float = 0.0

    @property
    def is_shape(self) -> bool:
        return self.shape != "flat"

    @property
    def describes_volatility(self) -> bool:
        return self.volatile and not self.is_shape


@dataclass
class ShapeContest:
    line: str
    years: int
    fits: tuple
    best: ShapeFit
    baseline_qbic: float
    null_margin: float = 0.0
    null_margins: np.ndarray = None
    interpretable: bool = True
    note: str = ""

    def ranked(self) -> tuple:
        return tuple(sorted(self.fits, key=lambda f: f.qbic))

    def runner_up(self) -> Optional[ShapeFit]:
        ordered = [f for f in self.ranked() if f is not self.best]
        return ordered[0] if ordered else None

    @property
    def null_95(self) -> float:
        if self.null_margins is None or len(self.null_margins) == 0:
            return 0.0
        return float(np.quantile(self.null_margins, 0.95))


def _logratio(observed, expected) -> np.ndarray:
    return np.log((np.asarray(observed, float) + 0.5) / np.asarray(expected, float))


def _counting_variance(observed) -> np.ndarray:
    return 1.0 / np.maximum(np.asarray(observed, float), 0.5)


def _wls_levels(t, r, weights) -> np.ndarray:
    wsum = float(weights.sum())
    if wsum <= 0:
        return np.full(len(r), float(np.mean(r)) if wsum <= 0 else float(np.average(r, weights=weights)))
    mean_t = float(np.average(t, weights=weights))
    mean_r = float(np.average(r, weights=weights))
    denominator = float(np.average((t - mean_t) ** 2, weights=weights))
    if denominator <= 0:
        return np.full(len(r), mean_r)
    slope = float(np.average((t - mean_t) * (r - mean_r), weights=weights) / denominator)
    return mean_r + slope * (t - mean_t)


def _segment_levels(mask, r, weights) -> np.ndarray:
    out = np.zeros(len(r))
    for value in (True, False):
        take = mask == value
        if not np.any(take):
            continue
        out[take] = float(np.average(r[take], weights=weights[take]))
    return out


def _sigma_sq(residuals, counting_var) -> float:
    return max(0.0, float(np.mean(np.asarray(residuals, float) ** 2)) - float(np.mean(counting_var)))


def _loglik(r, fit, variance) -> float:
    contributions = (np.asarray(r) - np.asarray(fit)) ** 2 / np.asarray(variance) + np.log(2.0 * np.pi * np.asarray(variance))
    return float(-0.5 * np.sum(contributions))


def _flat_fit(t, r, weights, shape, location):
    if shape == "flat":
        return np.full(len(r), float(np.average(r, weights=weights)))
    if shape == "drift":
        return _wls_levels(t, r, weights)
    if shape == "step":
        cut = int(location[0])
        return _segment_levels(np.arange(len(r)) >= cut, r, weights)
    if shape == "shock":
        start, end = int(location[0]), int(location[1])
        inside = (np.arange(len(r)) >= start) & (np.arange(len(r)) <= end)
        return _segment_levels(inside, r, weights)
    raise ValueError(f"unknown shape {shape!r}")


def _fit_one(shape, t, r, observed, *, volatile, location=None):
    """Port of _shapes._fit_one: (fit, σ², loglik, params)."""
    counting = _counting_variance(observed)
    sigma_sq = 0.0
    fit = _flat_fit(t, r, 1.0 / counting, shape, location)
    if volatile:
        for _ in range(2):
            fit = _flat_fit(t, r, 1.0 / (counting + sigma_sq), shape, location)
            sigma_sq = _sigma_sq(r - fit, counting)
    variance = counting + sigma_sq
    params = {"flat": 1.0, "drift": 2.0, "step": 2.0, "shock": 2.0}[shape]
    if shape in ("step", "shock"):
        params += LOCATION_COST * len(location or ())
    if volatile:
        params += 1.0
    return fit, sigma_sq, _loglik(r, fit, variance), params


def _best_location(shape, t, r, weights):
    n = len(r)
    best, best_fit = None, float(np.sum((r - np.average(r, weights=weights)) ** 2 * weights))
    if shape == "step":
        for cut in range(MIN_TAIL, n - MIN_TAIL + 1):
            fit = _segment_levels(np.arange(n) >= cut, r, weights)
            score = float(np.sum((r - fit) ** 2 * weights))
            if score < best_fit - 1e-12:
                best_fit, best = score, (cut,)
    else:
        for start in range(0, n - MIN_BLOCK - MIN_TAIL + 1):
            for end in range(start + MIN_BLOCK - 1, n - MIN_TAIL):
                inside = (np.arange(n) >= start) & (np.arange(n) <= end)
                fit = _segment_levels(inside, r, weights)
                score = float(np.sum((r - fit) ** 2 * weights))
                if score < best_fit - 1e-12:
                    best_fit, best = score, (start, end)
    return best


def _baseline_log(shape, fit, location) -> float:
    """The quiet level a size figure is measured against (_shapes._window)."""
    if shape == "flat":
        return 0.0
    if shape == "drift":
        return float(fit[0])
    if shape == "step":
        return float(np.median(fit[:int(location[0])]))
    inside = (np.arange(len(fit)) >= int(location[0])) & (np.arange(len(fit)) <= int(location[1]))
    return float(np.median(fit[~inside]))


def contest(line: str, years: Sequence[float], observed: Sequence[float],
            expected: Sequence[float], dispersion_phi: float = 1.0) -> ShapeContest:
    """Full contest port (_shapes.contest): candidates, qBIC, margin, permutation null."""
    t_all = np.asarray(years, dtype=float)
    obs = np.asarray(observed, dtype=float)
    exp = np.asarray(expected, dtype=float)
    keep = (np.isfinite(t_all) & np.isfinite(obs) & np.isfinite(exp) & (exp > 0) & (obs > 0))
    t_all, obs, exp = t_all[keep], obs[keep], exp[keep]
    n = int(len(t_all))
    if n < MIN_YEARS:
        return ShapeContest(line=line, years=n, fits=(), best=ShapeFit(shape="flat", volatile=False,
                              label="not enough years", n_params=0.0), baseline_qbic=0.0,
                              interpretable=False, note=f"{n} usable years, {MIN_YEARS} needed")
    r = _logratio(obs, exp)
    t = np.arange(n, dtype=float)
    weights = 1.0 / _counting_variance(obs)

    def evaluate(shape, volatile, location):
        fit, sigma_sq, ll, params = _fit_one(shape, t, r, obs, volatile=volatile, location=location)
        q = -2.0 * ll + params * math.log(n)
        lab = _label(shape, fit, sigma_sq, location, t_all)
        if shape == "step":
            first_y, last_y = int(t_all[int(location[0])]), int(t_all[-1])
        elif shape == "shock":
            first_y, last_y = int(t_all[int(location[0])]), int(t_all[int(location[1])])
        else:
            first_y, last_y = int(t_all[0]), int(t_all[-1])
        return ShapeFit(shape=shape, volatile=volatile, label=lab,
                        direction=_direction(shape, fit, location),
                        magnitude=_magnitude(shape, fit, sigma_sq, location),
                        n_params=params, loglik=ll, qbic=q, sigma_year=math.sqrt(max(sigma_sq, 0.0)),
                        location=location, fit=tuple(float(v) for v in fit),
                        first_year=first_y, last_year=last_y,
                        level=math.exp(float(np.median(fit))),
                        baseline_level=math.exp(_baseline_log(shape, fit, location)))

    fits = [evaluate("flat", False, None)]
    for shape in ("drift", "step", "shock"):
        location = None if shape == "drift" else _best_location(shape, t, r, weights)
        for volatile in (False, True):
            fits.append(evaluate(shape, volatile, location))
    fits.append(evaluate("flat", True, None))

    baseline = min(f.qbic for f in fits if f.shape == "flat")
    fits = tuple(replace(f, margin=baseline - f.qbic) for f in fits)

    noise_sigma_sq = max(float(dispersion_phi) - 1.0, 0.0) * float(np.mean(1.0 / np.maximum(obs, 0.5)))
    nulls = _null_margins(t, r, obs, exp, noise_sigma_sq)
    fits = tuple(replace(f, calibrated_p=(float((np.sum(nulls >= f.margin) + 1) / (len(nulls) + 1)))
                         if len(nulls) else 1.0) for f in fits)
    best = sorted(fits, key=lambda f: f.qbic)[0]
    return ShapeContest(line=line, years=n, fits=fits, best=best, baseline_qbic=baseline,
                        null_margin=float(np.max(nulls)) if len(nulls) else 0.0,
                        null_margins=nulls)


def _label(shape, fit, sigma_sq, location, labels):
    noise = f" +σ={math.sqrt(max(sigma_sq, 0.0)):.3f}/yr" if sigma_sq > _MIN_SIGMA_SQ else ""
    if shape == "flat":
        return f"flat at {math.exp(float(np.median(fit))):.3f}× assumption{noise}"
    if shape == "drift":
        slope = math.exp(float(fit[-1] - fit[0])) if len(fit) > 1 else 1.0
        first, last = int(labels[0]), int(labels[-1])
        return f"drift {(slope - 1.0) * 100.0:+.0f}% over {first}–{last}{noise}"
    if shape == "step":
        cut = int(location[0])
        before = math.exp(float(np.median(fit[:cut])))
        after = math.exp(float(np.median(fit[cut:])))
        return f"step at {int(labels[cut])}: {before:.3f}× → {after:.3f}×{noise}"
    start, end = int(location[0]), int(location[1])
    inside = fit[start:end + 1]
    outside = np.concatenate([fit[:start], fit[end + 1:]])
    ratio = math.exp(float(np.median(inside) - np.median(outside)))
    return f"shock {int(labels[start])}–{int(labels[end])} ×{ratio:.2f}"


def _direction(shape, fit, location):
    if shape == "flat":
        lvl = float(np.median(fit))
        return "up" if lvl > 0 else "down" if lvl < 0 else ""
    if shape == "drift":
        sl = float(fit[-1] - fit[0]) if len(fit) > 1 else 0.0
        return "up" if sl > 0 else "down" if sl < 0 else ""
    if shape == "step":
        cut = int(location[0])
        delta = float(np.median(fit[cut:]) - np.median(fit[:cut]))
    else:
        inside = fit[int(location[0]):int(location[1]) + 1]
        outside = np.concatenate([fit[:int(location[0])], fit[int(location[1]) + 1:]])
        delta = float(np.median(inside) - np.median(outside))
    return "up" if delta > 0 else "down" if delta < 0 else ""


def _magnitude(shape, fit, sigma_sq, location):
    if shape == "flat":
        return math.exp(float(np.median(fit)))
    if shape == "drift":
        return math.exp(float(fit[-1] - fit[0])) - 1.0 if len(fit) > 1 else 0.0
    if shape == "step":
        cut = int(location[0])
        return math.exp(float(np.median(fit[cut:]) - np.median(fit[:cut])))
    if shape == "shock":
        inside = fit[int(location[0]):int(location[1]) + 1]
        outside = np.concatenate([fit[:int(location[0])], fit[int(location[1]) + 1:]])
        return math.exp(float(np.median(inside) - np.median(outside)))
    return math.exp(sigma_sq) - 1.0


def _search_margin(t, r, observed, n) -> float:
    scores = []
    weights = 1.0 / _counting_variance(observed)
    for shape in ("flat", "drift", "step", "shock"):
        location = None
        if shape in ("step", "shock"):
            location = _best_location(shape, t, r, weights)
        for volatile in ((False, True) if shape != "flat" else (False, True)):
            fit, sigma_sq, ll, params = _fit_one(shape, t, r, observed, volatile=volatile, location=location)
            scores.append((-2.0 * ll + params * math.log(n), shape, volatile))
    flat_qbics = [q for q, sh, _ in scores if sh == "flat"]
    best_q = min(q for q, *_ in scores)
    return max(0.0, min(flat_qbics) - best_q)


def _null_margins(t, r, observed, expected, noise_sigma_sq: float) -> np.ndarray:
    n = len(r)
    rng = np.random.default_rng(NULL_SEED + n)
    level = float(np.median(r))
    quiet_expected = np.maximum(np.asarray(expected, float) * math.exp(level), 1e-9)
    margins = []
    for _ in range(NULL_DRAWS):
        year_effect = (np.exp(rng.normal(0.0, math.sqrt(noise_sigma_sq), size=n))
                       if noise_sigma_sq > 0 else 1.0)
        draws = rng.poisson(np.maximum(quiet_expected * year_effect, 1e-9)).astype(float)
        draws = np.maximum(draws, 0.5)
        margins.append(_search_margin(t, _logratio(draws, expected), draws, n))
    return np.asarray(margins)
