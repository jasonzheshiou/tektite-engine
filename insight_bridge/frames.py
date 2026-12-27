"""
frames.py — the mortality study's numbers, in the shape the reused layer already reads.

This is the whole translation. EID's kernel never looks at a spreadsheet: it asks
eight DataFrames through ``pipeline.helpers._measure`` accessors, and every detector,
fact sheet, recommendation, chat answer and report section is downstream of those
frames. So making the insurance layer work on mortality data is one job — produce the
same eight frames from the workbooks — and the arithmetic that scores them is imported
from EID rather than re-derived, so an interval here is a Byar interval there.

The mapping, in the dashboard's own column names:

    Measure / Benefit   a cause group (All causes, Cancer, Dementia, …)
    Level               a cause within that group, or a certification stream
    Dimension           which cut a row belongs to ("Cause", "Certification")
    ClaimCount          deaths observed
    ExpectedClaims      deaths expected on the 2015-19 trend benchmark
    PersonYears         standard-population equivalent implied by deaths / SDR
    AERatio             deaths / expected deaths — a mortality ratio, as usual
    CredibilityZ        limited-fluctuation credibility on the death count

Expected deaths, stated plainly because every statistic rests on it. For a cause *c* in
year *y* the study already holds the age-standardised rate ``sdr(c, y)`` and the
workbook's own 2015-19 OLS trend extended across the decade, ``trend(c, y)`` — the same
pair the deck's Fig 14 deviation is built from. The cause's implied population is
``deaths(c, y) / sdr(c, y) * 1000``, so the benchmark count is

    expected(c, y) = deaths(c, y) * trend(c, y) / sdr(c, y)

which keeps the crude count and the standardised rate consistent per cause and year
instead of mixing them. Groups and years are then simple sums of those cells; no ratio
is ever averaged over cells of different size, because the kernel's own
``oe_table_with_ci`` re-derives the ratio from the summed counts.

Cells with no positive rate cannot have a benchmark (COVID-19 has no pre-pandemic
expectation) and stay out of the tests, exactly as the scoring module already excludes
cells whose expectation is not positive. That is recorded in ``assumption_coverage``
rather than dropped silently.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from py_mortality import load
from py_mortality.config import CAUSE_DISPLAY, SOURCE

#: One selectable line of the study, as ``(code, member causes, display label)``. The
#: members partition ``All Deaths`` in the workbook's own cause vocabulary, so a group's
#: counts and its implied population stay additive.
LINES: Tuple[Tuple[str, Tuple[str, ...], str], ...] = (
    ("All causes", ("Flu Only", "PNE Only", "Lower Resp", "Other Resp", "Cancer",
                    "Heart", "Other Heart", "Vascular", "Diabetes", "Dementia",
                    "Other", "COVID", "Coroner"), "All causes"),
    ("Respiratory (excl. COVID-19)", ("Flu Only", "PNE Only", "Lower Resp",
                                      "Other Resp"), "Respiratory (excl. COVID-19)"),
    ("Cancer", ("Cancer",), "Cancer"),
    ("Cardio-cerebrovascular", ("Heart", "Other Heart", "Vascular"),
     "Cardio-cerebrovascular"),
    ("Dementia", ("Dementia",), "Dementia"),
    ("Diabetes", ("Diabetes",), "Diabetes"),
    ("Other causes", ("Other", "Coroner"), "Other causes"),
)

LINE_CODES: Tuple[str, ...] = tuple(code for code, _, _ in LINES)
_MEMBERS: Dict[str, Tuple[str, ...]] = {code: members for code, members, _ in LINES}

#: The workbook's counts vocabulary is one letter off the SDR sheets for two causes.
_COUNT_TO_SDR: Dict[str, str] = {"Coroner": "CoronerRef"}

#: The report's own display names, with the two spellings the counts sheet uses.
_CAUSE_NAMES: Dict[str, str] = dict(CAUSE_DISPLAY, **{
    "Coroner": "Coroner-referred deaths",
    "Other": "Other diseases",
})

#: Certification streams, the one cut that is not a cause.
_DOCTOR_CERTIFIED = "Doctor-certified"
_CORONER_REFERRED = "Coroner-referred"

#: Rate basis: SDRs are per 1,000 of the standard population.
SCALE_FACTOR = 1000.0
#: A cell this small is not reported as evidence — a cause-year population floor.
MIN_COHORT_POPULATION = 1_000.0
CONFIDENCE_LEVEL = 0.95

#: What the layer is a study *of*, in one line, for the sidebar and every report header.
BENCHMARK_NOTE = (
    "Expected deaths are the workbook's own 2015-19 OLS trend of each cause's "
    "age-standardised rate, extended across 2015-2025 — the same benchmark the deck's "
    "Fig 14 deviations are measured against."
)


def _cause_label(cause: str) -> str:
    return str(_CAUSE_NAMES.get(cause) or CAUSE_DISPLAY.get(cause) or cause)


def _population_by_year(counts: pd.DataFrame, sdr: pd.DataFrame) -> Dict[int, float]:
    """
    The workbook's implied population denominator, for each year it publishes.

    ``deaths = SDR x population / 1000`` is the identity the rate sheets are built on,
    so the denominator falls out of the two published numbers; no external population
    estimate is introduced, which keeps every A/E in this study on the deck's own basis.
    """
    all_deaths = (counts[counts["cause"] == "All Deaths"].groupby("year")["count"].sum())
    out: Dict[int, float] = {}
    for year in (int(y) for y in sdr.index):
        deaths = float(all_deaths.get(year, 0.0) or 0.0)
        rate = float(sdr.at[year, "All Deaths"]) if "All Deaths" in sdr.columns else 0.0
        if deaths > 0 and np.isfinite(rate) and rate > 0:
            out[year] = deaths / rate * SCALE_FACTOR
    known = sorted(out)
    if not known:
        return out
    for year in (int(y) for y in sdr.index):
        if year in out:
            continue
        below = [y for y in known if y < year]
        above = [y for y in known if y > year]
        if below and above:  # geometric: the denominator is a level, not a change
            out[year] = float(np.sqrt(out[max(below)] * out[min(above)]))
        elif below:
            out[year] = out[max(below)]
        else:
            out[year] = out[min(above)]
    return out


def _cells() -> pd.DataFrame:
    """
    One row per cause and year: deaths, SDR, trend SDR, population, expected deaths.

    The 2024 column of the weekly grid carries coroner referrals and nothing else, so a
    cause's counts there are rebuilt from its published SDR and flagged ``reconstructed``.
    Leaving the year as zeros would hand the trend and changepoint detectors a hole and
    let them read it as stability.
    """
    counts = load.weekly_actual_counts()
    deaths = (counts[counts.cause.isin(_all_member_causes())]
              .groupby(["cause", "year"])["count"].sum())
    sdr = load.annual_sdr().astype(float)
    trend = load.trend_sdrs().astype(float)
    population = _population_by_year(counts, sdr)
    rows: List[Dict[str, Any]] = []
    for cause in _all_member_causes():
        column = _COUNT_TO_SDR.get(cause, cause)
        if column not in sdr.columns:
            continue
        for year in (int(y) for y in sdr.index):
            try:
                rate = float(sdr.at[year, column])
                expected_rate = float(trend.at[year, column])
            except (KeyError, ValueError):
                continue
            if not np.isfinite(rate):
                continue
            observed = float(deaths.get((cause, year), 0.0) or 0.0)
            rebuilt = observed <= 0 < rate
            if rebuilt:
                observed = rate * population.get(year, 0.0) / SCALE_FACTOR
            cell_population = observed / rate * SCALE_FACTOR if rate > 0 else 0.0
            rows.append({
                "cause": cause, "year": int(year), "observed": observed, "sdr": rate,
                "trend_sdr": expected_rate if np.isfinite(expected_rate) else 0.0,
                "population": cell_population,
                "expected": (cell_population * expected_rate / SCALE_FACTOR
                             if np.isfinite(expected_rate) else 0.0),
                "benchmarked": np.isfinite(expected_rate) and expected_rate > 0,
                "reconstructed": rebuilt,
            })
    return pd.DataFrame(rows).sort_values(["cause", "year"]).reset_index(drop=True)


def _all_member_causes() -> Tuple[str, ...]:
    seen: List[str] = []
    for members in _MEMBERS.values():
        for cause in members:
            if cause not in seen:
                seen.append(cause)
    return tuple(seen)


def _scored(priced: pd.DataFrame, cfg_view: Dict[str, Any], *, dimension: str,
            level_col: str = "cause") -> pd.DataFrame:
    """
    Add the kernel's scoring columns to one aggregation.

    Deliberately the same recipe as ``transform_00_ae._scored``: Byar interval from the
    summed counts, credibility from the death count, the credibility-weighted ratio,
    rates on the configured basis. Imported, not copied — the functions are EID's.
    """
    from pipeline.helpers._scoring import (
        credibility_weighted_ae, credibility_z, oe_table_with_ci)

    out = priced.copy().reset_index(drop=True)
    confidence = float(cfg_view.get("confidence_level", CONFIDENCE_LEVEL))
    threshold = float(cfg_view.get("full_credibility_threshold", 1082.41))
    scale = float(cfg_view.get("scale_factor", SCALE_FACTOR))
    min_cohort = float(cfg_view.get("min_cohort_size", MIN_COHORT_POPULATION))

    ci = oe_table_with_ci(out["ClaimCount"], out["ExpectedClaims"], confidence)
    out = pd.concat([out, ci], axis=1)
    out["Level"] = out[level_col].astype(str) if level_col in out.columns else "all"
    out["Dimension"] = dimension
    out["CredibilityZ"] = credibility_z(out["ClaimCount"], threshold)
    out["WeightedAE"] = credibility_weighted_ae(
        out["ClaimCount"], out["ExpectedClaims"], out["CredibilityZ"])
    out["MeetsMinCohort"] = out["PersonYears"] >= min_cohort
    exposure = out["PersonYears"].replace(0, np.nan)
    out["ObservedRate"] = out["ClaimCount"] / exposure * scale
    out["AssumptionRate"] = out["ExpectedClaims"] / exposure * scale
    return out


def _aggregate(cells: pd.DataFrame, by: List[str]) -> pd.DataFrame:
    """Sum deaths, expected deaths and implied population onto one grain."""
    grouped = cells.groupby(by, as_index=False).agg(
        ClaimCount=("observed", "sum"),
        ExpectedClaims=("expected", "sum"),
        PersonYears=("population", "sum"),
    )
    return grouped


def build(cfg_overrides: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    The whole insight layer's input: eight frames plus identity and configuration.

    Parameters
    ----------
    cfg_overrides : dict, optional
        Analysis settings to carry into the store (confidence level, credibility
        threshold, cohort floor). Absent keys take the constants above.

    Returns
    -------
    dict
        Keys exactly as ``transform_00_ae`` publishes them, so the reused accessors
        find them.
    """
    cells = _cells()
    cfg: Dict[str, Any] = {
        "confidence_level": CONFIDENCE_LEVEL,
        "full_credibility_threshold": 1082.41,
        "scale_factor": SCALE_FACTOR,
        "min_cohort_size": MIN_COHORT_POPULATION,
        "numerator_basis": "incurred",
    }
    cfg.update(cfg_overrides or {})

    labelled = cells.assign(cause_label=cells["cause"].map(_cause_label))
    years = sorted(int(y) for y in labelled["year"].unique())
    window = (str(years[0]), str(years[-1])) if years else ("", "")

    by_year_parts: List[pd.DataFrame] = []
    summary_parts: List[pd.DataFrame] = []
    factor_parts: List[pd.DataFrame] = []
    factor_year_parts: List[pd.DataFrame] = []
    spine_parts: List[pd.DataFrame] = []
    chi_rows: List[Dict[str, Any]] = []
    coverage_rows: List[Dict[str, Any]] = []

    for code, members, _label in LINES:
        block = labelled[labelled["cause"].isin(members)].copy()
        if block.empty:
            continue
        block["line"] = code

        year = _scored(_aggregate(block, ["line", "year"]), cfg,
                       dimension="Year", level_col="year")
        year["Benefit"] = year["line"]
        year["Year"] = year["year"].astype(int)
        by_year_parts.append(year[["Benefit", "Year", "Level", "Dimension", "ClaimCount",
                                   "ExpectedClaims", "AERatio", "LowerCI", "UpperCI",
                                   "PersonYears", "CredibilityZ", "WeightedAE",
                                   "MeetsMinCohort", "ObservedRate", "AssumptionRate"]])

        pooled = _scored(_aggregate(block, ["line"]), cfg, dimension="Year",
                         level_col="line")
        pooled["Benefit"] = pooled["line"]
        summary_parts.append(pooled[["Benefit", "ClaimCount", "ExpectedClaims",
                                     "PersonYears", "AERatio", "LowerCI", "UpperCI",
                                     "CredibilityZ", "WeightedAE", "MeetsMinCohort",
                                     "ObservedRate", "AssumptionRate"]])

        cause_pooled = _scored(_aggregate(block, ["line", "cause_label"]), cfg,
                               dimension="Cause", level_col="cause_label")
        cause_pooled["Benefit"] = code
        factor_parts.append(cause_pooled[["Benefit", "Dimension", "Level", "ClaimCount",
                                          "ExpectedClaims", "AERatio", "LowerCI",
                                          "UpperCI", "PersonYears", "CredibilityZ",
                                          "WeightedAE", "MeetsMinCohort", "ObservedRate",
                                          "AssumptionRate"]])

        cause_year = _scored(_aggregate(block, ["line", "cause_label", "year"]), cfg,
                             dimension="Cause", level_col="cause_label")
        cause_year["Benefit"] = code
        cause_year["Year"] = cause_year["year"].astype(int)
        factor_year_parts.append(cause_year[["Benefit", "Dimension", "Level", "Year",
                                             "ClaimCount", "ExpectedClaims", "AERatio",
                                             "LowerCI", "UpperCI", "PersonYears",
                                             "CredibilityZ", "WeightedAE",
                                             "MeetsMinCohort", "ObservedRate",
                                             "AssumptionRate"]])

        if code == "All causes":
            certification = block.assign(
                stream=np.where(block["cause"] == "Coroner", _CORONER_REFERRED,
                                 _DOCTOR_CERTIFIED))
            cert_year = _aggregate(certification, ["line", "stream", "year"])
            cert = _aggregate(certification, ["line", "stream"])
            cert = _scored(cert, cfg, dimension="Certification", level_col="stream")
            cert["Benefit"] = code
            factor_parts.append(cert[["Benefit", "Dimension", "Level", "ClaimCount",
                                      "ExpectedClaims", "AERatio", "LowerCI", "UpperCI",
                                      "PersonYears", "CredibilityZ", "WeightedAE",
                                      "MeetsMinCohort", "ObservedRate", "AssumptionRate"]])
            cert_year = _scored(cert_year, cfg, dimension="Certification", level_col="stream")
            cert_year["Benefit"] = code
            cert_year["Year"] = cert_year["year"].astype(int)
            factor_year_parts.append(
                cert_year[["Benefit", "Dimension", "Level", "Year", "ClaimCount",
                           "ExpectedClaims", "AERatio", "LowerCI", "UpperCI",
                           "PersonYears", "CredibilityZ", "WeightedAE", "MeetsMinCohort",
                           "ObservedRate", "AssumptionRate"]])

        # Finest priced grain: one cell per cause and year, which is what the
        # goodness-of-fit test and the per-line shape contest are measured on.
        spine = block.rename(columns={"observed": "Actual", "expected": "ExpectedClaims",
                                      "population": "PersonYears"}).copy()
        spine["Benefit"] = code
        spine["Age"] = "—"
        spine["Gender"] = "—"
        spine["OccupationClass"] = spine["cause_label"]
        spine["Year"] = spine["year"].astype(int)
        with np.errstate(divide="ignore", invalid="ignore"):
            spine["AE"] = np.where(spine["ExpectedClaims"] > 0,
                                   spine["Actual"] / spine["ExpectedClaims"], np.nan)
        spine_parts.append(spine[["Benefit", "Actual", "ExpectedClaims", "AE",
                                  "PersonYears", "Age", "Gender", "OccupationClass",
                                  "Year"]])

        usable = spine[(spine["ExpectedClaims"] > 0) & np.isfinite(spine["Actual"])]
        chi = _chi_squared(usable["Actual"], usable["ExpectedClaims"])
        chi["Benefit"] = code
        chi["NumeratorBasis"] = str(cfg["numerator_basis"])
        chi_rows.append(chi)

        unbenchmarked = spine[~(spine["ExpectedClaims"] > 0)]
        coverage_rows.append({
            "Benefit": code,
            "PersonYears": float(spine["PersonYears"].sum()),
            "Cells": int(len(spine)),
            "AgeOutsideTablePersonYears": float(unbenchmarked["PersonYears"].sum()),
            "OccupationUnmatchedPersonYears": 0.0,
            "AgesClampedRatherThanDefaulted": False,
            "UnbenchmarkedCells": int(len(unbenchmarked)),
            "UnbenchmarkedDeaths": float(unbenchmarked["Actual"].sum()),
        })

    def _frame(parts: List[pd.DataFrame], sort_by: Tuple[str, ...]) -> pd.DataFrame:
        if not parts:
            return pd.DataFrame()
        out = pd.concat(parts, ignore_index=True)
        keys = [c for c in sort_by if c in out.columns]
        return out.sort_values(keys, ignore_index=True) if keys else out

    credibility = _frame(factor_year_parts, ("Benefit", "Dimension", "Level", "Year"))[
        ["Benefit", "Dimension", "Level", "PersonYears", "ClaimCount", "ExpectedClaims",
         "AERatio", "CredibilityZ", "WeightedAE", "MeetsMinCohort"]] if factor_year_parts \
        else pd.DataFrame()

    summary = _frame(summary_parts, ("Benefit",))
    summary["UnmatchedClaims"] = 0
    summary["NumeratorBasis"] = str(cfg["numerator_basis"])
    summary["ConfidenceLevel"] = float(cfg["confidence_level"])
    summary["ClaimTarget"] = np.nan
    summary["TargetOverAssumption"] = np.nan
    summary["ExperienceVsTarget"] = np.nan
    summary["CalibratedToTarget"] = False

    store: Dict[str, Any] = {
        "ae_summary": summary,
        "ae_by_year": _frame(by_year_parts, ("Benefit", "Year")),
        "ae_by_factor": _frame(factor_parts, ("Benefit", "Dimension", "Level")),
        "ae_by_factor_year": _frame(factor_year_parts,
                                    ("Benefit", "Dimension", "Level", "Year")),
        "ae_spine": _frame(spine_parts, ("Benefit", "OccupationClass", "Year")),
        "credibility_scores": credibility,
        "chi_squared_test": pd.DataFrame(chi_rows),
        "assumption_coverage": pd.DataFrame(coverage_rows),
    }

    fingerprint = data_fingerprint()
    store.update({
        "bundle_meta": {
            "fingerprint": fingerprint,
            "ready": True,
            "study_start": window[0],
            "study_end": window[1],
            "bundle_dir": str(SOURCE),
            "benefits": list(LINE_CODES),
            "source": "Institute Mortality Study — Source/ workbooks",
        },
        "bundle_dir": str(SOURCE),
        "benefits_available": LINE_CODES,
        "recovery_available": False,
        "study_start": window[0],
        "study_end": window[1],
        **cfg,
        "mortality_window": window,
        "mortality_benchmark": BENCHMARK_NOTE,
    })
    _stamp_provenance(store, fingerprint)
    return store


def _chi_squared(observed: pd.Series, expected: pd.Series) -> Dict[str, Any]:
    """Poisson goodness of fit on the priced cells, via the kernel's own function."""
    from pipeline.helpers._scoring import chi_squared_from_counts

    return chi_squared_from_counts(observed, expected)


def data_fingerprint() -> str:
    """
    Content hash of the data of record, so curation and history are keyed to bytes.

    Prefers the reused layer's own bundle signature (the same walk the derived store
    keys on, memoised per process). Falls back to hashing the workbooks here if the
    layer cannot be imported, because a run with no identity cannot be compared with
    an earlier one.
    """
    try:
        from pipeline.insights import _derived

        _fast, content = _derived.bundle_signature(str(SOURCE))
        if content:
            return str(content)
    except Exception:  # noqa: BLE001 - the fallback is the whole point
        pass
    digest = hashlib.sha256()
    for path in sorted(SOURCE.glob("*")):
        if not path.is_file():
            continue
        digest.update(path.name.encode("utf-8"))
        digest.update(bytes(str(path.stat().st_size).encode()))
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                digest.update(chunk)
    return digest.hexdigest()[:16]


def _stamp_provenance(store: Dict[str, Any], fingerprint: str) -> None:
    """
    Tell the audit trail who produced which frame.

    The reused layer's Audit Trail page answers "where did this figure come from" from
    a census the pipeline writes as it works. This bridge is that pipeline for mortality,
    so it reports itself the same way instead of leaving the trail empty.
    """
    try:
        from pipeline.helpers import _audit_census

        _audit_census.stamp(store, fingerprint=fingerprint, sig="")
        for key in ("ae_summary", "ae_by_year", "ae_by_factor", "ae_by_factor_year",
                    "ae_spine", "credibility_scores", "chi_squared_test",
                    "assumption_coverage"):
            _audit_census.note_produced(store, key, producer="insight_bridge.frames",
                                         frame=store.get(key))
        _audit_census.note_step(store, "insight_bridge.frames", kind="transform",
                                produced=[k for k in store if not k.startswith("_")])
    except Exception as exc:  # noqa: BLE001 - provenance must never break a build
        store["provenance_error"] = str(exc)


def describe() -> str:
    """One JSON block for the diagnostics expander: what the frames actually hold."""
    from py_mortality import verify  # noqa: F401 - imported to confirm the workbooks open

    store = build()
    summary = {
        "lines": list(LINE_CODES),
        "years": sorted(int(y) for y in store["ae_by_year"]["Year"].unique())
                 if not store["ae_by_year"].empty else [],
        "cells": int(len(store["ae_spine"])),
        "deaths": float(store["ae_by_year"]["ClaimCount"].sum())
                  if not store["ae_by_year"].empty else 0.0,
        "expected": float(store["ae_by_year"]["ExpectedClaims"].sum())
                    if not store["ae_by_year"].empty else 0.0,
        "fingerprint": str((store.get("bundle_meta") or {}).get("fingerprint")),
    }
    return json.dumps(summary, indent=2, default=str)
