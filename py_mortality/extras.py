"""Additional analyses responding to the MSC's wish-list in Context.txt.

Automation
    * main.py runs the whole update in one command (latest view of deaths)
    * outlier scan + generated summary          -> outlier_scan()
    * ABS auto-fetch                            -> fetch_abs.py (API key)
Calculation
    * separate doctor-certified / coroner IBNR  -> ibnr_split()
    * recalc historical SDRs on 2026 population -> historical_sdr_2026_mix()
Analytics
    * correlations between causes               -> cause_correlations()
    * co-mortality (from vs with COVID-19)      -> covid_comortality()
    * 10-year trend/deterioration by disease    -> ten_year_changes()
    * mortality improvements                    -> improvement_rates()
    * mortality displacement check              -> displacement_check()
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from . import analysis, load, wbio


# ---------------------------------------------------------------------------
# correlations between causes (weekly SDRs, all years) - Context analytics #1
# and the quantification of the deck p19 "strong correlations" claim
# ---------------------------------------------------------------------------
def cause_correlations() -> pd.DataFrame:
    sdr = analysis.weekly_sdr_causes().sort_values(["year", "week"])
    cols = ["Flu Only", "PNE Only", "Lower Resp", "Other Resp", "Cancer",
            "Heart", "Other Heart", "Vascular", "Diabetes", "Dementia",
            "COVID"]
    corr = sdr[cols].corr()
    return corr


def top_correlations(corr: pd.DataFrame, n: int = 8):
    pairs = []
    cols = list(corr.columns)
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            pairs.append((a, b, corr.loc[a, b]))
    pairs.sort(key=lambda t: -abs(t[2]))
    return pairs[:n]


# ---------------------------------------------------------------------------
# 10-year changes / deterioration in selected diseases - Context #4
# ---------------------------------------------------------------------------
_CAUSES = ["Flu Only", "PNE Only", "Lower Resp", "Other Resp", "Cancer",
           "Heart", "Other Heart", "Vascular", "Diabetes", "Dementia",
           "Other", "COVID", "CoronerRef"]


def ten_year_changes() -> pd.DataFrame:
    ann = analysis.annual_sdr_frame().astype(float)
    rows = []
    for c in _CAUSES:
        v15, v25 = ann[c].loc[2015], ann[c].loc[2025]
        # OLS slope over the full decade (per year, in % of the 2015 value)
        years = np.arange(2015, 2026)
        _, b = analysis.ols(years, ann[c].values.astype(float))
        rows.append({"cause": c, "sdr_2015": v15, "sdr_2025": v25,
                     "change_pct": ((v25 / v15 - 1) * 100
                                    if v15 else np.nan),
                     "trend_pct_per_yr": (b / v15 * 100 if v15 else np.nan)})
    df = pd.DataFrame(rows).set_index("cause")
    return df.sort_values("change_pct")


# mortality improvement rates (annualised % p.a. over the decade)
def improvement_rates() -> pd.DataFrame:
    ann = analysis.annual_sdr_frame().astype(float)
    rows = []
    for c in _CAUSES:
        v15, v25 = float(ann[c].loc[2015]), float(ann[c].loc[2025])
        if v15 <= 0 or v25 <= 0:
            rate = np.nan
        else:
            rate = (v25 / v15) ** (1 / 10) - 1
        rows.append({"cause": c, "improvement_pa_pct": (-rate * 100
                                                       if rate == rate
                                                       else np.nan)})
    return pd.DataFrame(rows).set_index("cause")


# ---------------------------------------------------------------------------
# mortality displacement / excess persistence check
# ---------------------------------------------------------------------------
def displacement_check() -> dict:
    wp = analysis.weekly_2025()
    h1 = wp.iloc[:26]
    h2 = wp.iloc[26:]
    out = {
        "total_excess": float(wp["excess"].sum()),
        "pi_half_width": float((wp["pred_high"] - wp["pred_low"]).sum() / 2),
        "h1_excess": float(h1["excess"].sum()),
        "h2_excess": float(h2["excess"].sum()),
        "weeks_above_pi": int((wp["actual"] > wp["pred_high"]).sum()),
        "weeks_below_pi": int((wp["actual"] < wp["pred_low"]).sum()),
        "cum_max": float(wp["cum_excess"].max()),
        "cum_min": float(wp["cum_excess"].min()),
        "cum_end": float(wp["cum_excess"].dropna().iloc[-1]),
    }
    out["significant"] = abs(out["total_excess"]) > out["pi_half_width"]
    return out


def annual_significance() -> dict:
    """Is the year's excess distinguishable from zero — tested honestly.

    `displacement_check` above measures the annual excess against the *sum* of the
    weekly interval half-widths. That band is far too generous: the spread of a sum
    of independent weeks grows like √n, not n. This asks the same question the
    right way — each weekly ±95% half-width implies a weekly standard error
    (half-width ÷ 1.96), the annual variance is the sum of those squares, and the
    year's excess is read against the square root of that.
    """
    wp = analysis.weekly_2025()
    ok = wp["excess"].notna() & wp["pred_high"].notna() & wp["pred_low"].notna()
    w = wp[ok]
    half = (w["pred_high"] - w["pred_low"]) / 2.0
    var = float((half / 1.96).pow(2).sum())
    se = float(np.sqrt(var)) if var > 0 else float("nan")
    excess = float(w["excess"].sum())
    z = float(excess / se) if se == se and se > 0 else float("nan")
    p = float(2.0 * (1.0 - _ncdf(abs(z)))) if z == z else float("nan")
    return {"weeks": int(len(w)), "excess": excess, "annual_se": se, "z": z, "p": p,
            "significant": bool(p == p and p < 0.05)}


def _ncdf(x: float) -> float:
    """Standard normal distribution function."""
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


# ---------------------------------------------------------------------------
# outlier scan (Context automation #3 - feeds the generated mini-report)
# ---------------------------------------------------------------------------
def outlier_scan() -> pd.DataFrame:
    wp = analysis.weekly_2025()
    wp = wp.assign(
        pct_dev=lambda d: (d.actual - d.predicted) / d.predicted * 100,
        outside_pi=lambda d: (d.actual > d.pred_high) | (d.actual < d.pred_low),
    )
    return wp.sort_values("pct_dev",
                          key=lambda s: s.abs(), ascending=False).head(10)


# ---------------------------------------------------------------------------
# IBNR factors: separate doctor-certified and coroner series (Context calc #1)
# ---------------------------------------------------------------------------
def ibnr_split() -> pd.DataFrame:
    ws = wbio.sheet(wbio.ANALYSIS, "_factors")
    rows = []
    r = 6
    while True:
        wk = wbio.cell(ws, r, 1)
        if wk is None:
            break
        rows.append({"dev_week": wk,
                     "doc_certified": wbio.cell(ws, r, 2),
                     "coroner": wbio.cell(ws, r, 3)})
        r += 1
    df = pd.DataFrame(rows).dropna(subset=["doc_certified"])
    return df.set_index("dev_week")


# ---------------------------------------------------------------------------
# co-mortality: deaths with vs from COVID-19 (workbook detail: 2022-2023)
# ---------------------------------------------------------------------------
def covid_comortality() -> pd.DataFrame:
    ws = wbio.sheet(wbio.ANALYSIS, "with covid deaths")
    month_cols = {}
    for c in range(2, 150):
        v = wbio.cell(ws, 4, c)
        if hasattr(v, "year"):
            month_cols.setdefault(v.year, []).append(c)
    rows = []
    for year, cols in sorted(month_cols.items()):
        def row_sum(label_row):
            tot = 0.0
            for c in cols:
                v = wbio.cell(ws, label_row, c)
                if isinstance(v, (int, float)):
                    tot += v
            return tot
        rows.append({
            "year": year,
            "from_covid_all": row_sum(8),
            "with_covid_cancer": row_sum(108),
            "with_covid_dementia": row_sum(113),
            "with_covid_resp_other": row_sum(105),
            "all_with_covid": row_sum(123),
        })
    return pd.DataFrame(rows).set_index("year")


# ---------------------------------------------------------------------------
# historical SDRs on a 2026 population mix (Context calc #2)
# ---------------------------------------------------------------------------
def historical_sdr_2026_mix() -> str:
    """Re-standardising 2015-2025 SDRs onto the 2026 population mix needs
    age/sex-specific deaths for every year (the workbooks here store cause x
    week counts only) plus 2026 age/sex ERP (public ABS).  Recipe when those
    inputs are supplied: SDR_2026mix(y) = 1000 * sum_a d_a(y)/P_a(2026) /
    (sum_a P_a(2026)/P_2001std_a)... i.e. direct standardisation using the
    2026 mix as the standard population.  Not computable from Source/ alone.
    """
    return ("Needs ABS age/sex deaths 2015-25 and 2026 ERP (external). "
            "Direct standardisation onto the 2026 mix; see README.")
