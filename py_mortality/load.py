"""Data extraction from the MSC source workbooks into tidy Python structures.

Sources
-------
* ``Analysis_Weekly_byCause_Dec25 v3.xlsm`` – the actual-versus-expected
  working file.  Weekly actual counts by cause (with the IBNR allowance
  applied inside the sheet), the 2025 fitted baseline (``Predict``/
  ``Analysis`` sheets), the summary table, weekly deaths by age/sex
  (``Age-Sex``), the weekly COVID graph series and the IBNR factors.
* ``SDR_data_prep_2026_LM2.xlsx`` – weekly & annual standardised death rates
  by cause 2015-2025 (post-IBNR), the per-cause trend/seasonality blocks and
  the 2026 baseline build.
* ``Baseline_2026_LM.xlsx`` – the 2026 annual SDR / seasonality / weekly
  baseline build plus weekly percentiles used for the "likely range".
"""
from __future__ import annotations

import datetime as dt
import functools
import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import wbio
from .config import (ANALYSIS_WB, BASELINE_WB, CAUSE_KEYS, REPORT_YEAR,
                     SDRPREP_WB)

YEAR_MIN, YEAR_MAX = 2015, 2025


# --------------------------------------------------------------------------
# Weekly SDRs by cause (sdrprep 'Weekly SDRs', "SDRs after IBNR")
# --------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def weekly_sdr() -> pd.DataFrame:
    """Tidy frame: year, week, cause, SDR (2015-2025, post-IBNR)."""
    ws = wbio.sheet(SDRPREP_WB, "Weekly SDRs")
    hdr_row = wbio.find_row(ws, "Year", col=1)
    headers = wbio.row_values(ws, hdr_row, 1, 20)
    cause_cols = {}
    # The data is the first contiguous run of headings ('SDRs after IBNR', columns C..P).  A blank
    # heading ends it: 'Weekly SDRs' then repeats the same headings further right for a seasonality
    # calculator that fills 53 of 574 weeks and sums to 52 — reading it as data is what put flu and
    # pneumonia in 2021-22 alone.  A repeated heading inside the data block is fatal rather than silent.
    cause_cols = {}
    for i, h in enumerate(headers):
        if not h:
            if cause_cols:
                break
            continue
        if h in CAUSE_KEYS:
            if h in cause_cols:
                raise ValueError(
                    f"'Weekly SDRs' repeats the heading {h!r} at columns {cause_cols[h]} and {i + 1} "
                    "inside the data block — which column is the weekly SDR?")
            cause_cols[h] = i + 1  # 1-based col index
    rows = []
    r = hdr_row + 1
    while True:
        y = wbio.cell(ws, r, 1)
        w = wbio.cell(ws, r, 2)
        if not isinstance(y, (int, float)) or y is None:
            break
        rec = {"year": int(y), "week": int(w)}
        for cause, col in cause_cols.items():
            v = wbio.cell(ws, r, col)
            rec[cause] = float(v) if isinstance(v, (int, float)) else np.nan
        rows.append(rec)
        r += 1
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------
# Annual SDRs by cause (sdrprep 'Annual SDRs', "SDRs after IBNR")
# --------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def annual_sdr() -> pd.DataFrame:
    """index=year, columns=cause keys (plus 'doc referred', 'weeks')."""
    ws = wbio.sheet(SDRPREP_WB, "Annual SDRs")
    hdr_row = wbio.find_row(ws, "Year", col=1)
    headers = wbio.row_values(ws, hdr_row, 1, 18)
    rows, r = [], hdr_row + 1
    while True:
        y = wbio.cell(ws, r, 1)
        if not isinstance(y, (int, float)):
            break
        vals = wbio.row_values(ws, r, 1, len(headers))
        rows.append(vals)
        r += 1
    df = pd.DataFrame(rows, columns=["year"] + [h for h in headers[1:]])
    df = df.dropna(subset=["All Deaths"]).set_index("year")
    df.index = df.index.astype(int)
    return df


# --------------------------------------------------------------------------
# Weekly actual death counts by cause (Analysis 'Actual' sheet, post-IBNR)
# --------------------------------------------------------------------------
ACTUAL_LABELS = ["All Deaths", "All Doc-Certified", "Cancer", "Heart",
                 "Other Heart", "Vascular", "Diabetes", "Lower Resp",
                 "Flu Only", "PNE Only", "Other Resp", "Dementia", "Other",
                 "COVID", "All Resp", "Exclude Resp", "Coroner"]


@functools.lru_cache(maxsize=1)
def weekly_actual_counts() -> pd.DataFrame:
    """Tidy frame: cause, year, week, count (published ABS weekly counts).

    In the 'Actual' sheet each cause block has the label in col C followed by
    one row per year 2015..2025 (col C), weeks as columns D.. onwards.
    Only the current report year (2025) carries live counts; older years are
    final numbers already restated in place.
    """
    ws = wbio.sheet(ANALYSIS_WB, "Actual")
    first_week_col = 4
    n_weeks = 53
    rows = []
    r = 1
    maxr = ws.max_row
    seen_blocks = set()
    while r <= maxr:
        label = wbio.cell(ws, r, 3)
        if label in ACTUAL_LABELS:
            rr = r + 1
            while rr <= min(r + 14, maxr):
                y = wbio.cell(ws, rr, 3)
                if isinstance(y, (int, float)) and 2014 < y < 2030:
                    y = int(y)
                    for wk in range(1, n_weeks + 1):
                        v = wbio.cell(ws, rr, first_week_col + wk - 1)
                        if isinstance(v, (int, float)):
                            rows.append({"cause": label, "year": y,
                                         "week": wk, "count": float(v)})
                rr += 1
        r += 1
    df = pd.DataFrame(rows)
    # the sheet holds duplicate blocks (raw + transposed); keep unique cells
    df = df.drop_duplicates(subset=["cause", "year", "week"], keep="first")
    return df.reset_index(drop=True)


@functools.lru_cache(maxsize=1)
def monthly_actuals() -> pd.DataFrame:
    """Monthly actual deaths by cause for the report year, as recorded on
    'Actual mthly': published ABS monthly counts and the same counts after
    the IBNR allowance.  Frame: cause, month, published, incl_ibnr."""
    ws = wbio.sheet(ANALYSIS_WB, "Actual mthly")
    r_pub = wbio.find_row(ws, "Actual deaths in Month - 2024", col=2) + 3
    r_ibnr = wbio.find_row(ws, "Actual deaths in Month including IBNR", col=2) + 3

    def block(r0):
        out = {}
        r = r0
        while True:
            lbl = wbio.cell(ws, r, 1)
            if lbl is None:
                break
            if isinstance(lbl, str) and lbl.startswith("Check"):
                break
            out[lbl] = [wbio.cell(ws, r, 1 + m) for m in range(1, 13)]
            r += 1
        return out

    pub, ibnr = block(r_pub), block(r_ibnr)
    rows = []
    for cause in pub:
        for m in range(12):
            rows.append({"cause": cause, "month": m + 1,
                         "published": pub[cause][m],
                         "incl_ibnr": ibnr.get(cause, [None] * 12)[m]})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------
# 2025 weekly actual / predicted / likely-range (Analysis sheet)
# --------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def weekly_predict_2025() -> pd.DataFrame:
    """DataFrame indexed by ISO week (1..53) for report year 2025 with the
    actual deaths (incl. IBNR), predicted deaths and the 5th/95th
    percentile bounds from the 'Analysis' sheet.

    Note: after the roll-forward the row captions in the workbook still read
    '2023'/'2024' but carry the 2025 report-year numbers (the sheet dates
    confirm the block: weeks ending 2025-01-05 .. 2025-12-28).
    """
    ws = wbio.sheet(ANALYSIS_WB, "Analysis")
    week_row = wbio.find_row(ws, "week number", col=2)
    date_row = week_row + 2
    c0 = 4  # column of week 1 ('D')
    weeks, dates = [], []
    c = c0
    while True:
        wk = wbio.cell(ws, week_row, c)
        if not isinstance(wk, (int, float)):
            break
        weeks.append(int(wk))
        dates.append(wbio.cell(ws, date_row, c))
        c += 1
    n = len(weeks)

    def grab(label):
        r = wbio.find_row(ws, label, col=2)
        return [wbio.cell(ws, r, c0 + i) for i in range(n)]

    df = pd.DataFrame({"week": weeks, "week_ending": dates})
    df["actual"] = grab("Actual Deaths - 2024")
    df["predicted"] = grab("Predicted Deaths")
    df["pred_low"] = grab("5th Percentile")
    df["pred_high"] = grab("95th Percentile")
    df["pred_excl_covid"] = grab("Predicted Deaths excluding COVID-19")
    df["actual_excl_covid"] = grab("Actual Deaths - 2024 ex covid")
    df = df.set_index("week")
    return df


# --------------------------------------------------------------------------
# Predicted weekly SDRs 2025 (Predict sheet)
# --------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def predicted_sdr_2025() -> pd.DataFrame:
    ws = wbio.sheet(ANALYSIS_WB, "Predict")
    wk_row = wbio.find_row(ws, "Week", col=3)
    c0 = 4
    n = 0
    while isinstance(wbio.cell(ws, wk_row, c0 + n), (int, float)):
        n += 1

    def block(first_label, mapping):
        # cause labels run down column C; the weekly values start in column D.
        # Start the search below the 'Week' header: 'All Deaths' also appears in
        # the sheet's title block, an unrelated cell two rows under the header.
        r0 = wbio.find_row(ws, first_label, col=3, start=wk_row)
        out = {}
        for lbl, key in mapping.items():
            rr = wbio.find_row(ws, lbl, col=3, start=r0)
            out[key] = [wbio.cell(ws, rr, c0 + i) for i in range(n)]
        return out

    mapping = {"All Deaths": "All Deaths", "Cancer": "Cancer",
               "Heart": "Heart", "Other Heart": "Other Heart",
               "Vascular": "Vascular", "Diabetes": "Diabetes",
               "Lower Resp": "Lower Resp", "Flu Only": "Flu Only",
               "PNE Only": "PNE Only", "Other Resp": "Other Resp",
               "Dementia": "Dementia", "Other": "Other",
               "COVID": "COVID", "Coroner": "CoronerRef"}
    return block("All Deaths", mapping), n


# --------------------------------------------------------------------------
# Weekly COVID deaths actual + predicted trend lines (Figure 7)
# --------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def covid_weekly() -> pd.DataFrame:
    ws = wbio.sheet(ANALYSIS_WB, "COVID graph - 2025 public data")
    date_row = wbio.find_row(ws, "week ended", col=2)
    c = 4
    cols = []
    while True:
        d = wbio.cell(ws, date_row, c)
        if not isinstance(d, (dt.date, dt.datetime)):
            break
        cols.append((c, d))
        c += 1

    def grab(label):
        r = wbio.find_row(ws, label, col=2)
        return [wbio.cell(ws, r, col) for col, _ in cols]

    df = pd.DataFrame({"week_ending": [d for _, d in cols]})
    df["from_covid"] = grab("Deaths from COVID-19")
    df["pred_2024"] = grab("Predicted Deaths from COVID-19 2024")
    df["pred_2025"] = grab("Predicted Deaths from COVID-19 2025")
    df["p5"] = grab("5th Percentile")
    df["p95"] = grab("95th Percentile")
    return df


# --------------------------------------------------------------------------
# Age x sex weekly counts 2025 (Age-Sex sheet) + monthly with IBNR
# --------------------------------------------------------------------------
AGE_BLOCKS = {
    "All": ["0-44", "45-64", "65-74", "75-84", "85 and over"],
}


@functools.lru_cache(maxsize=1)
def agesex_weekly() -> pd.DataFrame:
    """Tidy: sex, age_group, week, week_ending, count (2025, published
    counts).  Layout: col B = Gender, col C = Age_Group, col D.. = weeks."""
    ws = wbio.sheet(ANALYSIS_WB, "Age-Sex")
    hdr = wbio.find_row(ws, "Gender", col=2)
    c0 = 4
    cols = []
    c = c0
    while isinstance(wbio.cell(ws, hdr, c), (dt.date, dt.datetime)):
        cols.append(c)
        c += 1
    out = []
    for r in range(hdr + 1, hdr + 19):
        sex = wbio.cell(ws, r, 2)
        age = wbio.cell(ws, r, 3)
        if sex not in ("Male", "Female") or not isinstance(age, str):
            continue
        if age == "All ages":
            continue
        for i, col in enumerate(cols):
            v = wbio.cell(ws, r, col)
            if isinstance(v, (int, float)):
                out.append({"sex": sex, "age_group": age, "week": i + 1,
                            "week_ending": wbio.cell(ws, hdr, col),
                            "count": float(v)})
    return pd.DataFrame(out)


@functools.lru_cache(maxsize=1)
def agesex_monthly() -> pd.DataFrame:
    """Monthly 2025 deaths by sex/age as recorded on the Age-Sex sheet:
    'deaths_published' = sum of raw calendar-month counts (col Y total),
    'deaths_incl_ibnr' = the 'Deaths' total col I that includes the
    month-conversion and IBNR allowance."""
    ws = wbio.sheet(ANALYSIS_WB, "Age-Sex")
    hdr = wbio.find_row(ws, "Gender", col=7)
    out = []
    r = hdr + 1
    while True:
        sex = wbio.cell(ws, r, 7)
        if sex is None:
            break
        age = wbio.cell(ws, r, 8)
        if sex == "Total" and age == "All ages":
            break
        total = wbio.cell(ws, r, 9)       # converted incl IBNR
        published = wbio.cell(ws, r, 24)  # raw 2025 total
        out.append({"sex": sex, "age_group": age, "deaths_published": published,
                    "deaths_incl_ibnr": total})
        r += 1
    return pd.DataFrame(out)


# --------------------------------------------------------------------------
# Summary table (ground truth for verification + the report tables)
# --------------------------------------------------------------------------
# Row map of the 'cause excess' tables on the summary table sheet.
#   calendar-month rows (per month in col groups D..): rows below; annual
#   totals in cols BB..BE (raw + rounded copies).
SUM_ROWS_RAW = {"COVID": 42, "Flu": 45, "PNE": 46, "LowerResp": 47,
                "OtherResp": 48, "RespSub": 49, "Cancer": 51, "Heart": 52,
                "OtherHeart": 53, "Vascular": 54, "Diabetes": 55,
                "Dementia": 56, "OtherDoc": 57, "AllOther": 58,
                "Coroner": 60, "AllCauses": 62}
SUM_ROWS_ROUNDED = {"Flu": 79, "PNE": 80, "LowerResp": 81, "OtherResp": 82,
                    "RespSub": 83, "Cancer": 86, "Heart": 87,
                    "OtherHeart": 88, "Vascular": 89, "Diabetes": 90,
                    "Dementia": 91, "OtherDoc": 92, "AllOther": 93,
                    "Coroner": 95, "AllCauses": 97, "COVID": 76}
_MONTHLY_ROWS = {"COVID_doctor": 40, "COVID_coroner": 41, "COVID": 42,
                 "Flu": 45, "PNE": 46, "LowerResp": 47, "OtherResp": 48,
                 "RespSub": 49, "Cancer": 51, "Heart": 52, "OtherHeart": 53,
                 "Vascular": 54, "Diabetes": 55, "Dementia": 56,
                 "OtherDoc": 57, "AllOther": 58, "Coroner": 60,
                 "AllCauses": 62}


def _col(letters):
    n = 0
    for ch in letters:
        n = n * 26 + (ord(ch) - 64)
    return n


@functools.lru_cache(maxsize=1)
def summary_annual() -> dict:
    """Annual cause-excess table: raw values (BB..BE rows 40-62) and the
    rounded copy actually printed in the deck (rows 74-97)."""
    ws = wbio.sheet(ANALYSIS_WB, "summary table")
    bb = _col("BB")
    out = {"raw": {}, "rounded": {}, "extra": {}}
    for name, r in SUM_ROWS_RAW.items():
        out["raw"][name] = {"actual": wbio.cell(ws, r, bb),
                            "predicted": wbio.cell(ws, r, bb + 1),
                            "excess": wbio.cell(ws, r, bb + 2),
                            "pct": wbio.cell(ws, r, bb + 3)}
    for name, r in SUM_ROWS_ROUNDED.items():
        out["rounded"][name] = {"actual": wbio.cell(ws, r, bb),
                                "predicted": wbio.cell(ws, r, bb + 1),
                                "excess": wbio.cell(ws, r, bb + 2),
                                "pct": wbio.cell(ws, r, bb + 3)}
    out["extra"] = {
        "excess_ex_from_covid_pct": wbio.cell(ws, 63, bb + 2),
        "excess_ex_from_with_pct": wbio.cell(ws, 64, bb + 2),
        "prop_excess_from_covid": wbio.cell(ws, 104, bb + 2),
        "excess_not_covid": wbio.cell(ws, 105, bb + 2),
        "excess_not_covid_pct": wbio.cell(ws, 106, bb + 2),
        "excess_with_covid_contrib": wbio.cell(ws, 107, bb + 2),
        "excess_no_covid": wbio.cell(ws, 108, bb + 2),
        "share_excess_with_covid": wbio.cell(ws, 109, bb + 2),
        "share_excess_non_covid": wbio.cell(ws, 110, bb + 2),
        "actual_2024": wbio.cell(ws, 114, bb),
        "predicted_increase": wbio.cell(ws, 115, bb),
        "actual_increase": wbio.cell(ws, 116, bb),
    }
    return out


@functools.lru_cache(maxsize=1)
def summary_monthly() -> pd.DataFrame:
    """Calendar-month cause table from the 'converted in calendar months'
    block: cause, month, actual, predicted, excess."""
    ws = wbio.sheet(ANALYSIS_WB, "summary table")
    rows = []
    for name, r in _MONTHLY_ROWS.items():
        for m in range(1, 13):
            ca = 4 * m  # actual col for month m (D=4 for Jan, blocks of 4)
            act = wbio.cell(ws, r, ca)
            pred = wbio.cell(ws, r, ca + 1)
            exc = wbio.cell(ws, r, ca + 2)
            if act is None and pred is None:
                continue
            rows.append({"cause": name, "month": m, "actual": act,
                         "predicted": pred, "excess": exc})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------
# 2026 baseline inputs & outputs (Baseline_2026_LM.xlsx)
# --------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def baseline26_annual() -> dict:
    """a/b regression rows + calculated annual/ISO annual for 2026."""
    ws = wbio.sheet(BASELINE_WB, "2026 Annual SDR")
    causes = ["Flu Only", "PNE Only", "Lower Resp", "Other Resp", "Cancer",
              "Heart", "Other Heart", "Vascular", "Diabetes", "Dementia",
              "Other", "COVID", "CoronerRef"]
    ra = wbio.find_row(ws, "a", col=1)
    rb = ra + 1
    a = {c: wbio.cell(ws, ra, 3 + i) for i, c in enumerate(causes)}
    b = {c: wbio.cell(ws, rb, 3 + i) for i, c in enumerate(causes)}
    r26 = wbio.find_row(ws, 2026, col=1)
    ann26 = {c: wbio.cell(ws, r26, 3 + i) for i, c in enumerate(causes)}
    riso = wbio.find_row(ws, "2026 ISO year", col=1)
    iso26 = {c: wbio.cell(ws, riso, 3 + i) for i, c in enumerate(causes)}
    return {"a": a, "b": b, "ann26": ann26, "iso26": iso26,
            "total_ann26": wbio.cell(ws, r26, 16),
            "total_iso26": wbio.cell(ws, riso, 16)}


@functools.lru_cache(maxsize=1)
def seasonality() -> pd.DataFrame:
    """52 weeks x cause seasonality indices (index sums to 52 per cause)."""
    ws = wbio.sheet(BASELINE_WB, "Seasonality")
    hdr = wbio.find_row(ws, "Week", col=1)
    headers = wbio.row_values(ws, hdr, 1, 16)
    rows = []
    r = hdr + 1
    while isinstance(wbio.cell(ws, r, 1), (int, float)):
        vals = wbio.row_values(ws, r, 1, len(headers))
        rows.append(vals)
        r += 1
    df = pd.DataFrame(rows, columns=headers)
    df = df.set_index("Week")
    return df


@functools.lru_cache(maxsize=1)
def baseline26_weekly() -> pd.DataFrame:
    """The workbook's final 2026 weekly baseline (for verification)."""
    ws = wbio.sheet(BASELINE_WB, "2026 Baseline")
    hdr = wbio.find_row(ws, "Week", col=1)
    headers = wbio.row_values(ws, hdr, 1, 18)
    rows = []
    r = hdr + 1
    while isinstance(wbio.cell(ws, r, 1), (int, float)):
        rows.append(wbio.row_values(ws, r, 1, len(headers)))
        r += 1
    df = pd.DataFrame(rows, columns=headers).set_index("Week")
    return df


# --------------------------------------------------------------------------
# cause-wise trend blocks in sdrprep (used by the 2026 baseline)
# --------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def trend_sdrs() -> pd.DataFrame:
    """'Trend SDRS' fitted values from the Baseline workbook Annual SDR tab
    (fit on 2015-2025 excluding 2020-2022), plus actual annual SDRs."""
    ws = wbio.sheet(BASELINE_WB, "Annual SDR")
    r0 = wbio.find_row(ws, "Trend SDRS", col=1)
    hdr = r0 + 2
    headers = wbio.row_values(ws, hdr, 1, 16)
    rows = []
    r = hdr + 1
    while isinstance(wbio.cell(ws, r, 1), (int, float)):
        rows.append(wbio.row_values(ws, r, 1, len(headers)))
        r += 1
    df = pd.DataFrame(rows, columns=headers).set_index("Year")
    df.index = df.index.astype(int)
    return df


# --------------------------------------------------------------------------
# 2023 weekly percentiles table (basis for the weekly 'likely range')
# --------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def weekly_percentiles(block: str = "2.5th percentile") -> pd.DataFrame:
    """The weekly likely-range blocks of the 2023 baseline build.

    The tab lays several blocks side by side: a title row ('Predicted Deaths',
    '2.5th percentile', '97.5th percentile', ...) and under each a 'Week' +
    cause header row. Values are returned exactly as the workbook caches them —
    on the supplied file the weekly percentile blocks hold #REF!, which is a
    property of the workbook, not of this reproduction.
    """
    ws = wbio.sheet(BASELINE_WB, "2023 Percentiles")
    title_row = wbio.find_row(ws, "Predicted Deaths", col=1)
    c_block = wbio.find_cols(ws, block, title_row, c1=1, contains=True)[0]
    hdr = wbio.find_row(ws, "Week", col=1, start=title_row)
    week_cols = wbio.find_cols(ws, "Week", hdr, c1=1)
    c0 = min([c for c in week_cols if c >= c_block] or week_cols)
    stop = min([c for c in week_cols if c > c0] or [c0 + 18])
    labels = [wbio.clean(wbio.cell(ws, hdr, c))
              for c in range(c0 + 1, stop)][:18]
    labels = [l for l in labels if l]
    rows, n = [], 1
    while n <= 60:
        wk = wbio.cell(ws, hdr + n, c0)
        if not isinstance(wk, (int, float)):
            break
        rows.append([int(wk)] + [wbio.cell(ws, hdr + n, c0 + 1 + i)
                                 for i in range(len(labels))])
        n += 1
    return pd.DataFrame(rows, columns=["week"] + labels)


# --------------------------------------------------------------------------
# Vintage full-year SDR series from the analysis workbook 'SDR graph' tab
# (values as reported at the time each year closed; the workbook's 2015-19
# trend column is an OLS fit of THIS series, useful to validate the fit).
# --------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def sdr_graph_annual() -> pd.DataFrame:
    ws = wbio.sheet(ANALYSIS_WB, "SDR graph")
    hdr = wbio.find_row(ws, "For the full year", col=1) + 2
    rows = []
    r = hdr + 1
    while isinstance(wbio.cell(ws, r, 1), (int, float)):
        rows.append({"year": int(wbio.cell(ws, r, 1)),
                     "sdr_all": wbio.cell(ws, r, 3),
                     "sdr_ex_covid": wbio.cell(ws, r, 5),
                     "trend_2015_19": wbio.cell(ws, r, 6)})
        r += 1
    return pd.DataFrame(rows).set_index("year")


# --------------------------------------------------------------------------
# IBNR factors (_factors)
# --------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def week_ending_dates(year: int = 2025) -> list:
    """Week-ending dates per ISO week, straight off the 'ISO Weeks' tab.

    The tab carries no year label: row 1 is 'Week num', row 2 is 'Week ending'
    with the dates running from column B.
    """
    ws = wbio.sheet(ANALYSIS_WB, "ISO Weeks")
    r = wbio.find_row(ws, "Week ending", col=1)
    vals = []
    for c in range(2, 2 + 53):
        v = wbio.cell(ws, r, c)
        if isinstance(v, (dt.date, dt.datetime)):
            if year is None or v.year == year:
                vals.append(v.date() if isinstance(v, dt.datetime) else v)
    return vals


@functools.lru_cache(maxsize=1)
def ibnr_factors() -> pd.DataFrame:
    """Development factors by dev week (column B), doctor-certified in C and
    coroner-referred in D. The factor grid starts at dev week 8 — earlier weeks
    are not yet incomplete, so they carry no factor."""
    ws = wbio.sheet(ANALYSIS_WB, "_factors")
    hdr = wbio.find_row(ws, "Dev WK", col=1)
    rows, r = [], hdr + 1
    while isinstance(wbio.cell(ws, r, 1), (int, float)):
        dev = int(wbio.cell(ws, r, 1))
        dcv = wbio.cell(ws, r, 2)
        cor = wbio.cell(ws, r, 3)
        rows.append({"dev_week": dev,
                     "doccert": float(dcv) if isinstance(dcv, (int, float)) else None,
                     "coroner": float(cor) if isinstance(cor, (int, float)) else None})
        r += 1
    return pd.DataFrame(rows).set_index("dev_week")


@functools.lru_cache(maxsize=1)
def covid_ibnr_triangle() -> dict:
    """Chain-ladder triangle for deaths *due to* COVID (monthly)."""
    ws = wbio.sheet(ANALYSIS_WB, "covid ibnr")
    hdr = wbio.find_row(ws, "Development month", col=2)
    rows = []
    r = hdr + 2
    while isinstance(wbio.cell(ws, r, 2), (dt.date, dt.datetime)):
        vals = [wbio.cell(ws, r, c) for c in range(2, 15)]
        rows.append(vals)
        r += 1
    return {"rows": rows}
