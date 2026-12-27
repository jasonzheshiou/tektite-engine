"""screen_disp — per-line over-dispersion φ, ported line-for-line from the dashboard.

φ is how much wider a line's years scatter than counting error once its own shape is
allowed for. Shape candidates (constant / Theil–Sen trend / one step / two steps) are
selected by residual MAD; steps must clear deviance floors to be believed; the small-sample
shortfall of selecting on ten points is corrected by Monte Carlo on Poisson-only series
(default_rng(20260921 + years), 240 draws at 1,000 claims a year). Constants quoted from
`pipeline/insights/stats/_dispersion.py`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Sequence

import numpy as np
import scipy.stats as sps

from py_ae.screen_core import theilsen_slope

MIN_YEARS = 6                    # _dispersion.py:66
PHI_FLOOR, PHI_CAP = 1.0, 40.0   # :68-69
_MAD_TO_SD = 1.4826              # :71
PHI_INTERVAL = 0.90              # :74
_CONTINUITY = 0.5                # :76
STEP_DEVIANCE_FLOOR = 45.0       # :84
SECOND_STEP_FLOOR = 60.0         # :85
BIAS_DRAWS = 240                 # :89
BIAS_SEED = 20260921             # :90
BIAS_VOLUME = 1000.0             # :93


@dataclass(frozen=True)
class LineDispersion:
    line: str
    phi: float
    years: int = 0
    claims: float = 0.0
    residual_scale: float = 0.0
    poisson_scale: float = 0.0
    shape_model: str = ""
    detrend_slope_per_year: float = 0.0
    phi_raw: float = 1.0
    phi_lower: float = 1.0
    phi_upper: float = 1.0
    credible: bool = False
    note: str = ""

    @property
    def uses_poisson_only(self) -> bool:
        return self.phi <= 1.0 + 1e-12

    def to_dict(self) -> dict:
        return {"line": self.line, "phi": round(self.phi, 3), "phi_raw": round(self.phi_raw, 3),
                "phi_interval": [round(self.phi_lower, 3), round(self.phi_upper, 3)],
                "years": self.years, "claims": round(self.claims, 1),
                "residual_scale": round(self.residual_scale, 5),
                "poisson_scale": round(self.poisson_scale, 5),
                "shape_model": self.shape_model,
                "detrend_slope_per_year": round(self.detrend_slope_per_year, 6),
                "credible": self.credible, "note": self.note}


def _mad(values) -> float:
    array = np.asarray(values, dtype=float)
    if array.size == 0:
        return 0.0
    return float(_MAD_TO_SD * np.median(np.abs(array - np.median(array))))


def _poisson_deviance_arr(observed, expected) -> float:
    """Continuity-guarded total deviance — the dispersion variant (_dispersion.py:163-168)."""
    obs = np.maximum(np.asarray(observed, dtype=float), 0.0) + _CONTINUITY
    exp = np.maximum(np.asarray(expected, dtype=float), _CONTINUITY)
    return float(2.0 * np.sum(obs * np.log(obs / exp) - obs + exp))


def _step_candidates(logged) -> list:
    n = len(logged)
    return [(cut, np.concatenate([np.full(cut, np.median(logged[:cut])),
                                  np.full(n - cut, np.median(logged[cut:]))]))
            for cut in range(2, n - 1)]


def _fitted_deviance(observed, expected, levels) -> float:
    shifted = np.asarray(levels, dtype=float) - float(np.median(levels))
    fitted = np.asarray(expected, dtype=float) * np.exp(shifted)
    scale = float(np.sum(observed)) / max(float(np.sum(fitted)), 1e-9)
    return _poisson_deviance_arr(np.asarray(observed, dtype=float), fitted * scale)


def _best_segmentation(logged, observed, expected, breaks: int):
    n = len(logged)
    null_dev = _poisson_deviance_arr(observed, expected)
    box = {"levels": None, "gain": 0.0}

    def consider(levels):
        gain = null_dev - _fitted_deviance(observed, expected, levels)
        if gain > box["gain"]:
            box["levels"], box["gain"] = levels, gain

    if breaks == 1:
        for _, levels in _step_candidates(logged):
            consider(levels)
    else:
        for cut in range(2, n - 3):
            for second in range(cut + 2, n - 1):
                consider(np.concatenate([
                    np.full(cut, np.median(logged[:cut])),
                    np.full(second - cut, np.median(logged[cut:second])),
                    np.full(n - second, np.median(logged[second:]))]))
    return box["levels"], box["gain"]


def _best_shape(t, logged, observed, expected):
    n = len(logged)
    candidates = [("constant", np.full(n, float(np.median(logged))), 0.0)]
    fit = theilsen_slope(list(t), list(logged))
    if fit is not None:
        candidates.append(("trend", fit["intercept"] + fit["slope_per_year"] * t,
                           float(fit["slope_per_year"])))
    levels, gain = _best_segmentation(logged, observed, expected, breaks=1)
    if levels is not None and gain > STEP_DEVIANCE_FLOOR:
        candidates.append(("step", levels, 0.0))
    levels, gain = _best_segmentation(logged, observed, expected, breaks=2)
    if levels is not None and gain > SECOND_STEP_FLOOR:
        candidates.append(("two steps", levels, 0.0))
    name, levels, slope = min(candidates, key=lambda c: _mad(logged - c[1]))
    return name, levels, _mad(logged - levels), slope


def _raw_phi(t, logged, observed, expected):
    name, levels, scale, slope = _best_shape(t, logged, observed, expected)
    poisson_scale = math.sqrt(float(np.mean(1.0 / np.maximum(observed, _CONTINUITY))))
    if poisson_scale <= 0 or scale <= 0:
        return 0.0, name, 0.0, slope
    return (scale / poisson_scale) ** 2, name, scale, slope


@lru_cache(maxsize=16)
def _bias_factor(years: int) -> float:
    if years < MIN_YEARS:
        return 1.0
    rng = np.random.default_rng(BIAS_SEED + years)
    t = np.arange(years, dtype=float)
    expected = [BIAS_VOLUME] * years
    values = []
    for _ in range(BIAS_DRAWS):
        observed = rng.poisson(BIAS_VOLUME, years).astype(float)
        logged = np.log((observed + _CONTINUITY) / BIAS_VOLUME)
        phi, _, _, _ = _raw_phi(t, logged, observed, np.asarray(expected))
        if math.isfinite(phi) and phi > 0:
            values.append(phi)
    if len(values) < BIAS_DRAWS // 2:
        return 1.0
    return float(1.0 / max(np.median(values), 1e-6))


def _phi_interval(phi_raw: float, dof: int) -> tuple:
    if dof <= 0 or phi_raw <= 0:
        return 1.0, 1.0
    tail = (1.0 - PHI_INTERVAL) / 2.0
    high = float(sps.chi2.ppf(1.0 - tail, dof))
    low = float(sps.chi2.ppf(tail, dof))
    if high <= 0 or low <= 0:
        return 1.0, 1.0
    return max(PHI_FLOOR, phi_raw * dof / high), phi_raw * dof / low


def estimate(line: str, years: Sequence[float], observed: Sequence[float],
             expected: Sequence[float]) -> LineDispersion:
    """Port of _dispersion.estimate: drop unpriced years, fit best shape, correct bias,
    clip to [1, 40]; below 6 priced years the line stays plain Poisson."""
    years_arr = np.asarray(years, dtype=float)
    obs = np.asarray(observed, dtype=float)
    exp = np.asarray(expected, dtype=float)
    keep = np.isfinite(years_arr) & np.isfinite(obs) & np.isfinite(exp) & (exp > 0) & (obs >= 0)
    years_arr, obs, exp = years_arr[keep], obs[keep], exp[keep]
    n = int(len(years_arr))
    total_claims = float(obs.sum())
    poisson_scale = (math.sqrt(float(np.mean(1.0 / np.maximum(obs, _CONTINUITY)))) if n else 0.0)

    if n < MIN_YEARS:
        return LineDispersion(line=line, phi=PHI_FLOOR, years=n, claims=total_claims,
                              poisson_scale=poisson_scale, credible=False,
                              note=f"only {n} priced years, {MIN_YEARS} needed")
    if poisson_scale <= 0:
        return LineDispersion(line=line, phi=PHI_FLOOR, years=n, claims=total_claims,
                              credible=False, note="no claims to measure scatter from")

    logged = np.log((obs + _CONTINUITY) / exp)
    phi_raw, model, scale, slope = _raw_phi(years_arr, logged, obs, exp)
    corrected = phi_raw * _bias_factor(n)
    lower, upper = _phi_interval(corrected, max(1, n - 2))
    upper = max(upper, lower, corrected)
    return LineDispersion(
        line=line, phi=float(min(max(corrected, PHI_FLOOR), PHI_CAP)), years=n,
        claims=total_claims, residual_scale=scale, poisson_scale=poisson_scale,
        shape_model=model, detrend_slope_per_year=slope, phi_raw=float(phi_raw),
        phi_lower=float(max(PHI_FLOOR, lower)), phi_upper=float(min(PHI_CAP, max(upper, PHI_FLOOR))),
        credible=True)
