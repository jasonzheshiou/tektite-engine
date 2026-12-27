"""Export every reproduced table to output/tables/*.csv."""
from __future__ import annotations

import pandas as pd

from . import analysis, extras, load
from .config import TABDIR

DECK_ORDER = ["RespSub", "Flu", "COVID", "RespIncl", "Heart", "Vascular",
              "Cancer", "OtherDoc", "NonRespDoc", "Coroner", "Total"]


def deck_excess_table() -> pd.DataFrame:
    """Rebuild of the deck p10 table, in deck row order."""
    t = analysis.cause_excess_table().set_index("key")
    raw = load.summary_annual()["raw"]
    resp_incl = raw["RespSub"]["excess"] + raw["COVID"]["excess"]
    nonresp = (raw["AllCauses"]["excess"] - resp_incl - raw["Coroner"]["excess"])
    rows = []

    def add(key, label, raw_exc=None, pct=True):
        if key in ("RespIncl", "NonRespDoc"):
            act = pred = pd.NA
            exc = (resp_incl if key == "RespIncl" else nonresp)
            exc_r = analysis._round(exc, 100.0)
            p = pd.NA
        else:
            r = t.loc[key]
            act, pred, exc = r["actual"], r["predicted"], r["excess"]
            exc_r = exc
            p = r["pct"]
        rows.append({
            "cause": label,
            "actual": act, "predicted": pred,
            "excess": exc_r,
            "pct_excess": None if not pct else p,
        })

    add("RespSub", "All non-COVID-19 respiratory causes", pct=False)
    add("Flu", "of which: Influenza")
    add("COVID", "COVID-19")
    add("RespIncl", "Subtotal - all respiratory (incl. COVID-19)",
        pct=False)
    add("Heart", "Ischaemic heart disease")
    add("Vascular", "Cerebrovascular disease")
    add("Cancer", "Cancer")
    add("OtherDoc", "Other unspecified")
    add("NonRespDoc", "Subtotal - non-respiratory (doctor-certified)",
        pct=False)
    add("Coroner", "Coroner-referred (ex-COVID-19, estimated)")
    add("AllCauses", "TOTAL - all causes")
    return pd.DataFrame(rows)


def write_all():
    TABDIR.mkdir(parents=True, exist_ok=True)
    out = {}
    out["excess_by_cause_2025"] = deck_excess_table()
    out["headline_2025"] = pd.Series(analysis.headline()).to_frame("value")
    out["leading_causes_2025"] = analysis.leading_causes()
    out["weekly_2025"] = analysis.weekly_2025()
    out["annual_sdr"] = analysis.annual_sdr_frame().astype(float)
    out["fig14_contributions"] = analysis.fig14_contributions()
    out["agesex_totals"] = analysis.agesex_table()
    out["monthly_all_causes"] = analysis.monthly_all_causes()
    out["ten_year_changes"] = extras.ten_year_changes()
    out["improvement_rates"] = extras.improvement_rates()
    out["cause_correlations"] = extras.cause_correlations()
    out["ibnr_factors_split"] = extras.ibnr_split()
    out["covid_comortality"] = extras.covid_comortality()
    out["outlier_scan"] = extras.outlier_scan()
    for name, df in out.items():
        df.to_csv(TABDIR / f"{name}.csv")
    return list(out)
