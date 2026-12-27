"""Derived statistics that reproduce every table and number in the deck.

Everything here is computed from the raw/intermediate inputs returned by
``py_mortality.load`` (published ABS weekly & monthly counts, the frozen
2025 fitted baselines recorded in the workbooks, weekly SDRs, age/sex
counts).  Where the workbook stores a cached result we reproduce it and
compare (see ``py_mortality.verify``).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import load
from .config import REPORT_YEAR, ROOT

# ---------------------------------------------------------------------------
# rounding conventions used by the deck
# ---------------------------------------------------------------------------
def _round(x, base):
    return float(np.round(x / base) * base)


def round100(x):
    """Round to the nearest hundred, like the deck's all-causes row."""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return np.nan
    return _round(x, 100.0)


def deck_round(key, raw):
    """Rounding used by the deck's annual cause table: individual causes to
    the nearest ten, all-causes to the nearest hundred, COVID unrounded."""
    if raw is None or (isinstance(raw, float) and np.isnan(raw)):
        return np.nan
    if key == "COVID":
        return float(raw)
    return _round(raw, 100.0 if key == "AllCauses" else 10.0)


def ols(xs, ys):
    """Return (intercept, slope) of an OLS line."""
    b, a = np.polyfit(np.asarray(xs, float), np.asarray(ys, float), 1)
    return float(a), float(b)


# ---------------------------------------------------------------------------
# headline numbers (deck cover / page 8 text)
# ---------------------------------------------------------------------------
def headline() -> dict:
    sa = load.summary_annual()
    raw = sa["raw"]["AllCauses"]
    wp = load.weekly_predict_2025()
    ma = load.monthly_actuals()
    pub_total = ma[ma.cause == "All Deaths"].published.sum()
    ibnr_total = ma[ma.cause == "All Deaths"].incl_ibnr.sum()
    sm = load.summary_monthly()
    pred_total = sm[sm.cause == "AllCauses"].predicted.sum()
    return {
        "actual_raw": raw["actual"],
        "predicted_raw": raw["predicted"],
        "excess_raw": raw["excess"],
        "pct": raw["pct"],
        "actual_published": pub_total,          # 187,703  (pre-IBNR)
        "actual_incl_ibnr": ibnr_total,         # 188,310.5
        "pred_monthly_sum": pred_total,         # ties to 187,431.1
        "weekly_actual_sum": float(wp["actual"].sum()),
        "weekly_predicted_sum": float(wp["predicted"].sum()),
        "extra": sa["extra"],
    }


# ---------------------------------------------------------------------------
# cause-level excess table (deck p10)
# ---------------------------------------------------------------------------
_TABLE_ORDER = [
    ("COVID", "From COVID-19"),
    ("Flu", "Influenza"),
    ("PNE", "Pneumonia"),
    ("LowerResp", "Lower respiratory"),
    ("OtherResp", "Other respiratory"),
    ("RespSub", "All doctor-certified respiratory (excl. COVID-19)"),
    ("Cancer", "Cancer"),
    ("Heart", "Ischaemic heart disease"),
    ("OtherHeart", "Other cardiac conditions"),
    ("Vascular", "Cerebrovascular disease"),
    ("Diabetes", "Diabetes"),
    ("Dementia", "Dementia"),
    ("OtherDoc", "Other specified & unspecified diseases"),
    ("Coroner", "Coroner-referred (excl. from COVID-19)"),
    ("AllCauses", "All causes"),
]


def cause_excess_table() -> pd.DataFrame:
    """Reproduce the deck's annual cause-excess table (rounded to nearest
    100).  Raw values come from the cause-level actual vs predicted
    monthly sums; rounding applied here, cached copy kept for checking."""
    sa = load.summary_annual()
    rows = []
    for key, label in _TABLE_ORDER:
        raw = sa["raw"][key]
        act = deck_round(key, raw["actual"])
        pred = deck_round(key, raw["predicted"])
        exc = raw["excess"] if key == "COVID" else act - pred
        rows.append({
            "cause": label, "key": key,
            "actual": act, "predicted": pred, "excess": exc,
            "pct": raw["pct"],
            "actual_raw": raw["actual"], "predicted_raw": raw["predicted"],
            "excess_raw": raw["excess"],
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# monthly actual vs predicted (deck p6/p7 tables)
# ---------------------------------------------------------------------------
def monthly_all_causes() -> pd.DataFrame:
    sm = load.summary_monthly()
    df = sm[sm.cause == "AllCauses"].copy()
    df["pct"] = df["excess"] / df["predicted"]
    return df.reset_index(drop=True)


# ---------------------------------------------------------------------------
# weekly 2025: actual vs expected + likely range (Fig 6 data)
# ---------------------------------------------------------------------------
def weekly_2025() -> pd.DataFrame:
    wp = load.weekly_predict_2025().copy()
    wp["excess"] = wp["actual"] - wp["predicted"]
    wp["ma9"] = wp["actual"].rolling(9, center=True, min_periods=1).mean()
    wp["below_low"] = wp["actual"] < wp["pred_low"]
    wp["above_high"] = wp["actual"] > wp["pred_high"]
    wp["cum_excess"] = wp["excess"].cumsum()
    wp["pct"] = wp["excess"] / wp["predicted"]
    return wp


# ---------------------------------------------------------------------------
# leading causes of death (deck Fig 9)
# ---------------------------------------------------------------------------
def leading_causes() -> pd.DataFrame:
    """Percent shares of 2025 deaths by underlying cause (post-IBNR
    counts), matching the deck's Fig 9 bars."""
    ma = load.monthly_actuals()
    def tot(cause):
        m = ma[ma.cause == cause]
        return float(m.incl_ibnr.sum())
    total = tot("All Deaths")
    resp = [tot("Flu Only"), tot("PNE Only"), tot("Lower Resp"),
            tot("Other Resp")]
    rows = [
        ("Dementia", tot("Dementia")),
        ("Ischaemic heart disease", tot("Heart")),
        ("Cerebrovascular disease", tot("Vascular")),
        ("Lower respiratory disease", tot("Lower Resp")),
        ("Diabetes", tot("Diabetes")),
        ("Other cardiac conditions", tot("Other Heart")),
        ("Pneumonia", tot("PNE Only")),
        ("Influenza", tot("Flu Only")),
        ("Other respiratory disease", tot("Other Resp")),
        ("COVID-19 (underlying cause)", tot("COVID")),
    ]
    out = pd.DataFrame(rows, columns=["cause", "deaths"])
    out["pct"] = out["deaths"] / total * 100
    return out


# ---------------------------------------------------------------------------
# annual SDRs, 2015-19 trend & deviations (Figs 10-14)
# ---------------------------------------------------------------------------
def annual_sdr_frame() -> pd.DataFrame:
    return load.annual_sdr()


def weekly_sdr_causes() -> pd.DataFrame:
    """Weekly SDR (per 1,000) per cause, by year and week.

    The sdrprep "Weekly SDRs" sheet carries two conventions in one sheet, and
    the only way to tell them apart is to add each column up per year:

      * a column whose cells sum to that year's annual SDR already holds the
        weekly SDRs themselves — true of All Deaths, Lower Resp, Other Resp and
        COVID in every year of the release (2019 Lower Resp sums to 24.21, its
        annual SDR; 2023 COVID sums to 12.07, its annual SDR);
      * any other column holds a seasonality weight summing to 52 weeks, and the
        weekly SDR is annual SDR x weight / 52 — the formula the 2026 baseline
        sheet uses.  Flu Only and PNE Only are weights, filled for 53 weeks of
        2021-22 only.

    Applying one rule to everything compressed every year by annual / 52 and put
    the printed page out of reach: Fig 12's widest including-excluding gap
    measures 0.81 per 1,000 on the printed page, 0.47 under the single rule and
    0.84 when each column is read as what it is.  A week the sheet leaves blank
    stays blank — published as missing, never as zero.
    """
    w = load.weekly_sdr()
    ann = annual_sdr_frame().astype(float)
    out = w[["year", "week"]].copy()
    years = w["year"].values
    out["All Deaths"] = w["All Deaths"].values
    sums = w.groupby("year").sum(min_count=1)
    for c in w.columns:
        if c in ("year", "week", "All Deaths"):
            continue
        vals = w[c].values.copy()
        for y in np.unique(years):
            s = sums.loc[y, c] if y in sums.index else np.nan
            a = float(ann.loc[y, c])
            if a > 0 and pd.notna(s) and abs(float(s) - a) < 1e-6:
                continue                        # already a weekly SDR, nothing to apply
            vals[years == y] = vals[years == y] * a / 52.0
        out[c] = vals
    return out


def trend_2015_19(series: pd.Series) -> pd.Series:
    """OLS 2015-19 straight-line trend extended across 2015-2025."""
    years = series.index
    fit_years = [y for y in range(2015, 2020)]
    a, b = ols(fit_years, [series[y] for y in fit_years])
    return pd.Series({y: a + b * y for y in years})


FIG14_GROUPS = [
    ("COVID-19", ["COVID"]),
    ("Respiratory (excl. COVID-19)", ["Flu Only", "PNE Only", "Lower Resp",
                                      "Other Resp"]),
    ("Dementia", ["Dementia"]),
    ("Diabetes", ["Diabetes"]),
    ("Cardio-cerebrovascular", ["Heart", "Other Heart", "Vascular"]),
    ("Cancer", ["Cancer"]),
    ("Other", ["Other"]),
]


def fig14_contributions() -> pd.DataFrame:
    """Each cause's contribution (in % of the fitted 2015-19 trend) to the
    deviation of the DOCTOR-CERTIFIED all-cause SDR from its 2015-19 trend,
    by year — per the deck's Fig 14 caption, "doctor-certified deaths only"
    (coroner-referred deaths excluded from both the series and its trend).

    contribution_c(y) = [sdr_c(y) - trend_c(y)] / trend_dc(y), summed over
    causes to give the all-cause deviation, with trend_c the OLS 2015-19 fit
    of each cause's annual SDR.
    """
    ann = annual_sdr_frame()
    dc = ann["All Deaths"].astype(float) - ann["CoronerRef"].astype(float)
    all_trend = trend_2015_19(dc)
    out = pd.DataFrame(index=ann.index)
    for label, members in FIG14_GROUPS:
        contrib = pd.Series(0.0, index=ann.index)
        for c in members:
            s = ann[c].astype(float)
            t = trend_2015_19(s)
            contrib = contrib + (s - t) / all_trend * 100
        out[label] = contrib
    out["All causes"] = out.sum(axis=1)
    return out


# ---------------------------------------------------------------------------
# age x sex reproduction (deck p12-15)
# ---------------------------------------------------------------------------
def agesex_table() -> pd.DataFrame:
    """Totals by sex and age group (incl. IBNR) with % shares - the tables on
    p14/15."""
    df = load.agesex_monthly()
    df = df[df.age_group != "All ages"].copy()
    order = ["0-44", "45-64", "65-74", "75-84", "85 and over"]
    df["age_group"] = pd.Categorical(df["age_group"], order, ordered=True)
    grand = df[df.sex.isin(["Male", "Female"])].deaths_incl_ibnr.sum()
    df["pct"] = df["deaths_incl_ibnr"] / grand * 100
    return df.sort_values(["sex", "age_group"])


# ---------------------------------------------------------------------------
# respiratory weekly stack (deck p19)
# ---------------------------------------------------------------------------
def resp_weekly_2025() -> pd.DataFrame:
    sdr = load.weekly_sdr()
    s = sdr[sdr.year == REPORT_YEAR].sort_values("week")
    cols = ["Other Resp", "Lower Resp", "PNE Only", "Flu Only", "COVID"]
    out = s[["week"] + cols].set_index("week")
    out["All resp (excl COVID)"] = out[["Other Resp", "Lower Resp",
                                        "PNE Only", "Flu Only"]].sum(axis=1)
    out["All resp (incl COVID)"] = out["All resp (excl COVID)"] + out["COVID"]
    return out


# ---------------------------------------------------------------------------
# expected deaths by age band and gender (deck p12/p13)
# ---------------------------------------------------------------------------
# This is a DEFINITION plus arithmetic, not an assumed value.  The engine's own
# expected deaths for the year are split across age band and gender by that
# band's share of the PREVIOUS year's published deaths.  Nothing is added to the
# counts the way the IBNR allowance adds a count: both inputs are published, so
# the bands sum back to the all-cause expected and excess to the last death.
# Because the split is a choice about how to look, not a number someone typed,
# the basis is printed wherever these figures appear.
AGESEX_EXPECT_BASIS = (
    "expected for an age band and gender = the engine's expected deaths for "
    "{year} shared out by that band's share of {prior}'s deaths, from the "
    "monthly ABS release. No assumed value enters: both inputs are published "
    "counts, so the bands sum back to the all-cause expected and excess.")


def band_shares(prior=None):
    """Each age band x gender's share of ``prior`` year's deaths, read from the
    monthly ABS release with the most months for that year.

    Returns (shares, months_used) with keys (sex, age_group) in the same words
    ``load.agesex_monthly`` uses.  Returns (None, 0) when no release covers that
    year - a caller must then say the figure is unavailable, never guess it.
    """
    from . import from_abs
    prior = REPORT_YEAR - 1 if prior is None else prior
    best, best_months = None, 0
    for p in sorted((ROOT / "data/abs").glob("*/Provisional Mortality "
                                             "Statistics, Monthly Dashboard*.xlsx")):
        try:
            cubes, _ = from_abs.dash_cube(p, "Table 2.1")
        except Exception:
            continue
        cells = cubes.get(str(prior)) or {}
        months = {k[2] for k in cells}
        if len(months) > best_months:
            best, best_months = cells, len(months)
    if not best:
        return None, 0
    tot = {}
    for (sex, band, _mo), v in best.items():
        if sex not in ("Males", "Females") or band == "All ages":
            continue
        tot[(sex[:-1], band)] = tot.get((sex[:-1], band), 0.0) + float(v)
    grand = sum(tot.values())
    if not grand:
        return None, 0
    return {k: v / grand for k, v in tot.items()}, best_months


def agesex_expected():
    """Tidy: sex, age_group, deaths (as the year's totals are reported, IBNR
    included), expected, excess, share_prior.

    ``expected`` follows AGESEX_EXPECT_BASIS - see ``band_shares``.  Returns
    None when the prior year's counts are not on file.
    """
    shares, months = band_shares()
    if shares is None:
        return None
    tot_pred = float(monthly_all_causes()["predicted"].sum())
    am = load.agesex_monthly()
    am = am[am["age_group"] != "All ages"]
    rows = []
    for _, r in am.iterrows():
        sh = float(shares.get((r["sex"], r["age_group"]), 0.0))
        act = float(r["deaths_incl_ibnr"])
        exp = tot_pred * sh
        rows.append({"sex": r["sex"], "age_group": r["age_group"],
                     "deaths": act, "expected": exp, "excess": act - exp,
                     "share_prior": sh})
    out = pd.DataFrame(rows)
    out.attrs["priorYear"] = REPORT_YEAR - 1
    out.attrs["releaseYear"] = REPORT_YEAR
    out.attrs["monthsUsed"] = months
    out.attrs["basis"] = AGESEX_EXPECT_BASIS.format(year=REPORT_YEAR,
                                                    prior=REPORT_YEAR - 1)
    return out
