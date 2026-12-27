"""screen_calib — Monte-Carlo nulls: what a shapeless line reaches by luck.

Every graded p in the screen is a permutation p against a null simulated from the line's
own expected claims: same years, same volume, level held at parity (level test) or free at
its own A/E (everything else), widened by the line's dispersion σ as year-to-year lognoise,
2,000 paths from `default_rng(20261028 + 7919·n + int(level·1000) % 1000)` — normals first,
then Poisson, in that order (the stream identity is what makes the floors reproducible).
Floors are order statistics; p = (#{null ≥ stat} + 1) / 2001.
Ported from `pipeline/insights/stats/_calibration.py`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Dict, Optional

import numpy as np

from py_ae.screen_core import (ALPHA, MATERIAL_ALPHA, mann_kendall, one_sample_test,
                               best_single_changepoint)

NULL_DRAWS = 2000        # _calibration.py:60
NULL_SEED = 20261028     # :63
MIN_YEARS = 6            # :66


def dispersion_variance(phi: float, observed) -> float:
    """σ² per year of log A/E beyond counting error: (φ−1)·mean(1/max(O,0.5)). (:165-178)"""
    obs = np.asarray(observed, dtype=float)
    excess = max(float(phi) - 1.0, 0.0)
    if excess <= 0 or obs.size == 0:
        return 0.0
    return float(excess * np.mean(1.0 / np.maximum(obs, 0.5)))


def null_paths(expected, level: float, sigma: float, n_years: int,
               draws: int = NULL_DRAWS) -> np.ndarray:
    """Simulate shapeless A/E paths for the line's own expected claims. (:181-199)"""
    exp = np.asarray(expected, dtype=float)
    rng = np.random.default_rng(NULL_SEED + 7919 * n_years + int(level * 1000) % 1000)
    base = np.maximum(exp * level, 1e-9)
    if sigma > 0:
        effects = np.exp(rng.normal(0.0, sigma, (draws, n_years)))
        return rng.poisson(base[None, :] * effects).astype(float)
    return rng.poisson(base[None, :] * np.ones((draws, 1))).astype(float)


@dataclass
class Floors:
    """One test on one line: the real statistic, what shapeless decades reach, and the p."""
    line: str
    test: str
    statistic: str
    observed: float
    watch_floor: float
    material_floor: float
    null_maximum: float
    draws: int
    years: int
    phi: float
    sigma_year: float
    calibrated: bool
    note: str
    _nulls: Optional[np.ndarray] = field(default=None, repr=False)

    def p_value(self, value: float = None) -> Optional[float]:
        if not self.calibrated or self._nulls is None:
            return None
        v = self.observed if value is None else float(value)
        return float((np.sum(self._nulls >= v) + 1) / (self.draws + 1))

    def short(self) -> str:
        if not self.calibrated:
            return f"no null could be simulated here ({self.note})"
        return (f"a shapeless decade reaches {self.watch_floor:.1f} five times in a hundred "
                f"and {self.material_floor:.1f} once in a thousand")

    def published(self) -> dict:
        if not self.calibrated:
            return {"null_watch_floor": None, "null_material_floor": None,
                    "null_maximum": None, "null_draws": 0}
        return {"null_watch_floor": round(self.watch_floor, 3),
                "null_material_floor": round(self.material_floor, 3),
                "null_maximum": round(self.null_maximum, 3), "null_draws": int(self.draws)}

    def to_dict(self) -> dict:
        return {"line": self.line, "test": self.test, "statistic": self.statistic,
                "watch_floor": round(self.watch_floor, 3),
                "material_floor": round(self.material_floor, 3),
                "null_maximum": round(self.null_maximum, 3),
                "observed": round(self.observed, 3), "draws": int(self.draws),
                "years": self.years, "phi": round(self.phi, 3),
                "sigma_year": round(self.sigma_year, 4),
                "calibrated": self.calibrated, "note": self.note}


# statistic callables: f(observed_vector, expected_vector, phi) → scalar
def _stat_level(o, e, phi):
    return one_sample_test(float(np.sum(o)), float(np.sum(e)), phi)[0]


def _stat_trend(o, e, phi):
    ratios = np.asarray(o, float) / np.maximum(np.asarray(e, float), 1e-9)
    mk = mann_kendall(ratios)
    return abs(mk["z"]) if mk else 0.0


def _stat_changepoint(o, e, phi):
    n = len(o)
    res = best_single_changepoint(np.arange(n, dtype=float), o, e, min_years=2, phi=phi)
    return (res["improvement"] / max(1.0, phi)) if res else 0.0


#: extra statistics registered later by the period-shift and cell-shape ports
TEST_STATS: Dict[str, tuple] = {
    "level": ("A/E deviance at parity", _stat_level, True),
    "trend": ("|Mann–Kendall z| on A/E", _stat_trend, False),
    "changepoint": ("best single-break deviance", _stat_changepoint, False),
}


def register_test(name: str, label: str, stat: Callable, parity_pinned: bool) -> None:
    """period_shift / cell_shape / factor_vs_line statistics plug in here as they are ported."""
    TEST_STATS[name] = (label, stat, parity_pinned)


def for_test(test: str, line: str, years, observed, expected, alpha: float = ALPHA,
             phi: float = 1.0) -> Floors:
    """Port of _calibration.for_test: simulate, take floors, keep the nulls for p's.
    Levels free under the null except the level test itself, which is pinned at parity."""
    label, stat, pinned = TEST_STATS[test]
    yrs = np.asarray(years, dtype=float)
    o = np.asarray(observed, dtype=float)
    e = np.asarray(expected, dtype=float)
    # Same law, one layer up: the year vectors themselves arrive as float sums whose last
    # ulp moves with upstream row order, and the null is built path-by-path FROM e — a
    # wiggling e re-rolls every path regardless of seed (found 2026-12-28: level|TPD p
    # 0.646177 → 0.642679 between back-to-back exports). 6 dp is finer than anything the
    # screen reads and coarser than any ulp wobble: the null becomes a function of the
    # study alone, so two exports of identical bytes print identical p's.
    o = np.round(o, 6)
    e = np.round(e, 6)
    keep = np.isfinite(o) & np.isfinite(e) & (e > 0)
    yrs, o, e = yrs[keep], o[keep], e[keep]
    n = int(len(yrs))
    phi = round(float(phi), 6)
    level = 1.0 if pinned else max(float(o.sum() / e.sum()), 1e-9) if e.sum() > 0 else 1e-9
    sigma_sq = dispersion_variance(phi, o)
    sigma = math.sqrt(sigma_sq) if sigma_sq > 0 else 0.0
    # The null stream must be a function of the STUDY, not of a machine pass over it.
    # level and σ arrive from float sums whose last ulp moves when upstream row order
    # moves; int(level·1000) then truncates to a DIFFERENT seed and the 2,000-path null
    # re-rolls — printed p's wobble by a count and the same bytes prove a different
    # number on the next export (found 2026-12-28: 11 factor_outlier p's between two
    # back-to-back exports). Canonicalising to 6 dp is far finer than anything the
    # screen reads and far coarser than any ulp wobble, so the stream is repeatable.
    level = round(level, 6)
    sigma = round(sigma, 6)
    observed_stat = float(stat(o, e, phi))
    if n < MIN_YEARS:
        return Floors(line=line, test=test, statistic=label, observed=observed_stat,
                      watch_floor=float("nan"), material_floor=float("nan"),
                      null_maximum=float("nan"), draws=0, years=n, phi=float(phi),
                      sigma_year=sigma, calibrated=False,
                      note=f"{n} usable years, {MIN_YEARS} needed")
    paths = null_paths(e, level, sigma, n)
    nulls = np.asarray([float(stat(paths[i], e, phi)) for i in range(paths.shape[0])])
    s = np.sort(nulls)
    watch = float(s[-math.ceil(alpha * NULL_DRAWS)])
    material = float(s[-math.ceil(MATERIAL_ALPHA * NULL_DRAWS)])
    material = max(material, watch)
    base_note = ("level held at parity under the null" if pinned
                 else "level free under the null")
    return Floors(line=line, test=test, statistic=label, observed=observed_stat,
                  watch_floor=watch, material_floor=material, null_maximum=float(s[-1]),
                  draws=NULL_DRAWS, years=n, phi=float(phi), sigma_year=sigma,
                  calibrated=True,
                  note=f"{base_note}, σ={sigma:.3f}/yr from φ={phi:.2f}", _nulls=nulls)


class Calibrator:
    """ctx.calibration: memoised floors keyed '{line}|{test}'."""

    def __init__(self):
        self._cache: Dict[str, Floors] = {}

    def floors(self, line: str, test: str, years, observed, expected,
               alpha: float = ALPHA, phi: float = 1.0) -> Floors:
        key = f"{line}|{test}"
        if key not in self._cache:
            self._cache[key] = for_test(test, line, years, observed, expected,
                                        alpha=alpha, phi=phi)
        return self._cache[key]

    def published_all(self) -> dict:
        return {k: f.to_dict() for k, f in sorted(self._cache.items())}


def _period_shift_stat(counts, expected, phi):
    """two-rate deviance between the halves at the fixed midpoint, /φ (_calibration TESTS)."""
    mid = len(counts) // 2
    from py_ae.screen_core import two_rate_test
    res = two_rate_test(float(sum(counts[:mid])), float(sum(expected[:mid])),
                        float(sum(counts[mid:])), float(sum(expected[mid:])), phi)
    return res[1] if res else 0.0


register_test("period_shift", "deviance/φ between the halves at the fixed midpoint",
              _period_shift_stat, False)
