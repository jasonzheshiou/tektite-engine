"""Charts that exist in the workbook but never made the deck (the 'general'
graphs), rebuilt from the clean data rather than the partially-broken cached
chart grids ('total excess' carries #REF!/#DIV/0! in the last edition —
likely why they were dropped).

Each builder returns a matplotlib Figure; the Streamlit app renders them and
`insights.py` turns the same maths into new findings.
"""
from __future__ import annotations

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import analysis, load, wbio
from .config import C_BLUE, C_ORANGE
from .figures import _clean


CAUSES_H = ["Flu", "PNE", "LowerResp", "OtherResp", "COVID", "Heart",
            "OtherHeart", "Vascular", "Cancer", "Dementia", "Diabetes",
            "OtherDoc", "Coroner"]
LBL_H = {"Flu": "Flu", "PNE": "Pneumonia", "LowerResp": "Lower resp.",
         "OtherResp": "Other resp.", "COVID": "COVID-19",
         "Heart": "Isch. heart", "OtherHeart": "Other cardiac",
         "Vascular": "Cerebrovasc.", "Cancer": "Cancer",
         "Dementia": "Dementia", "Diabetes": "Diabetes",
         "OtherDoc": "Other unspec.", "Coroner": "Coroner"}


# 1 ------------------------------------------------------------------ H1/H2
def h1h2_by_cause(halves=None):
    """Excess deaths in H1 vs H2 2025 by cause — the 'tale of two halves'
    quantified per cause (generalisation of workbook chart25 'Half')."""
    sm = load.summary_monthly()
    if halves is None:
        halves = ((1, 6), (7, 12))
    rows = []
    for c in CAUSES_H:
        d = sm[sm.cause == c]
        rows.append({"cause": c,
                     "h1": d[(d.month >= halves[0][0]) &
                             (d.month <= halves[0][1])]["excess"].sum(),
                     "h2": d[(d.month >= halves[1][0]) &
                             (d.month <= halves[1][1])]["excess"].sum()})
    df = pd.DataFrame(rows).dropna(subset=["h1", "h2"])
    df = df.loc[(df.h1.abs() + df.h2.abs()).sort_values().index]

    fig, ax = plt.subplots(figsize=(9, 5.5))
    y = np.arange(len(df))
    ax.barh(y + 0.2, df.h1, height=0.38, color="#9CC3E5", label="H1 excess")
    ax.barh(y - 0.2, df.h2, height=0.38, color=C_ORANGE, label="H2 excess")
    ax.set_yticks(y, [LBL_H[c] for c in df.cause])
    ax.axvline(0, color="#555", lw=.8)
    ax.legend(frameon=False, loc="lower right")
    _clean(ax)
    ax.set_title("Excess deaths by cause — first vs second half of 2025",
                 loc="left", fontsize=11)
    return fig, df


# 2 ------------------------------------------------- cumulative SDR vs 2019
def cum_sdr_vs2019():
    """Workbook chart23 ('cumulative standardised mortality relative to
    2019'): cumulative all-cause SDR by week of year vs the same weeks in
    2019, one line per year."""
    df = load.weekly_sdr()
    piv = df.pivot_table(index="week", columns="year", values="All Deaths")
    cum = piv.cumsum()
    rel = (cum / cum[2019].values[:, None] - 1) * 100
    fig, ax = plt.subplots(figsize=(9, 5.5))
    for y in rel.columns:
        if y == 2019:
            continue
        ax.plot(rel.index, rel[y], lw=1.6 if y == 2025 else 1.0,
                color=C_BLUE if y == 2025 else "#B7C7DE",
                zorder=5 if y == 2025 else 2)
    ax.axhline(0, color="#555", lw=.8)
    labs = {int(c): f"{int(c)} cumulative vs same weeks of 2019"
            for c in rel.columns}
    ax.legend(handles=[plt.Line2D([], [], color="#555", lw=0)],
              labels=list(labs.values()), frameon=False, fontsize=0)
    ax2 = ax.twinx()
    for y in [2017, 2019, 2022, 2025]:
        ax.annotate(str(y), (52.5, rel.loc[52, y]), va="center", fontsize=9)
    _clean(ax)
    ax.set_xlim(0, 53.5)
    ax.set_xlabel("week of year")
    ax.set_ylabel("cumulative SDR vs 2019, %")
    ax.set_title("Cumulative mortality vs the same weeks of 2019, "
                 "each year 2015–2025", loc="left", fontsize=11)
    ax2.get_yaxis().set_visible(False)
    return fig, rel


# 3 ------------------------------------------------------------ coroner %
def coroner_share():
    """Coroner-referred share of all deaths by year (workbook 'coroner ref
    %' family, computed clean from weekly counts)."""
    wc = load.weekly_actual_counts()
    tot = wc[wc.cause == "All Deaths"].groupby("year")["count"].sum()
    cor = wc[wc.cause == "Coroner"].groupby("year")["count"].sum()
    share = (cor / tot * 100).dropna()
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(share.index, share.values, marker="o", color=C_BLUE)
    for x, v in share.items():
        ax.annotate(f"{v:.1f}", (x, v), xytext=(0, 7),
                    textcoords="offset points", ha="center", fontsize=8)
    _clean(ax)
    ax.set_ylabel("% of all deaths")
    ax.set_title("Coroner-referred share of total deaths, 2015–2025",
                 loc="left", fontsize=11)
    return fig, share


# 4 ---------------------------------------------------------- cause heatmap
def cause_year_heatmap():
    """Cause x year SDR relative to the 2015-19 mean — a compact 'what got
    worse / better' map (generalises several 'Excess by cause graphs').
    Colour scale is clipped to +/-25% so small causes stay readable; every
    cell shows its true value as text (huge outliers print as >999+)."""
    import pandas as _pd
    ann = analysis.annual_sdr_frame().astype(float)
    keep = ["Flu Only", "PNE Only", "Lower Resp", "Other Resp", "COVID",
            "Heart", "Other Heart", "Vascular", "Cancer", "Diabetes",
            "Dementia", "Other", "CoronerRef"]
    lbl = {"Flu Only": "Flu", "PNE Only": "Pneumonia",
           "Lower Resp": "Lower resp.", "Other Resp": "Other resp.",
           "Other Heart": "Other cardiac", "Heart": "Isch. heart",
           "Vascular": "Cerebrovasc.", "COVID": "COVID-19",
           "CoronerRef": "Coroner-ref."}
    base = ann.loc[2015:2019, keep].mean()
    rel = (ann[keep].T.div(base, axis=0) - 1) * 100
        # zero pre-pandemic base -> +inf: keep as extreme cells
    disp = rel.replace([np.inf, -np.inf], [1e6, -1e6])
    CLIP = 25.0
    fig, ax = plt.subplots(figsize=(10.5, 5.6))
    cmap = matplotlib.colormaps["RdBu_r"].copy()
    cmap.set_bad("#ECECEC")
    im = ax.imshow(np.ma.masked_invalid(disp.values), cmap=cmap,
                   vmin=-CLIP, vmax=CLIP, aspect="auto")
    ax.set_xticks(range(len(disp.columns)), disp.columns, fontsize=9)
    ax.set_yticks(range(len(disp.index)),
                  [lbl.get(c, c.replace(" Only", "")) for c in disp.index],
                  fontsize=9)
    ax.set_xticks(np.arange(-.5, len(disp.columns), 1), minor=True)
    ax.set_yticks(np.arange(-.5, len(disp.index), 1), minor=True)
    ax.grid(which="minor", color="white", lw=.9)
    ax.tick_params(which="minor", bottom=False, left=False)
    for i in range(disp.shape[0]):
        for j in range(disp.shape[1]):
            v = disp.iloc[i, j]
            if _pd.isna(v):
                txt, fg = "–", "#999999"
            else:
                av = float(v)
                txt = f"{av:+,.0f}" if abs(av) < 1000 else \
                      ("+999+" if av > 0 else "-999")
                fg = "white" if abs(av) > CLIP * .8 else "#222222"
            ax.text(j, i, txt, ha="center", va="center", fontsize=7.4,
                    color=fg)
    cb = fig.colorbar(im, ax=ax, shrink=.85, pad=.01)
    cb.set_label("% vs 2015–19 avg  (colour clipped ±25%; "
                 "cells = true %)", fontsize=8)
    ax.set_title("Cause-specific SDR vs its 2015–19 average",
                 loc="left", fontsize=11)
    fig.tight_layout()
    return fig, rel


# 5 ------------------------------------------------------------ flu seasons
def flu_seasons():
    """Weekly flu SDR season curves 2015–2025 (deck showed totals only)."""
    wc = load.weekly_actual_counts()
    ann = analysis.annual_sdr_frame().astype(float)
    tot = wc[wc.cause == "All Deaths"].groupby("year")["count"].sum()
    pop_eff = (tot / ann["All Deaths"] * 1000).dropna()
    flu_c = wc[wc.cause == "Flu Only"]
    flu = flu_c.pivot_table(index="week", columns="year", values="count")
    flu = flu / pop_eff[flu.columns] * 1000
    flu = flu.dropna(axis=1, how="all")
    fig, ax = plt.subplots(figsize=(9, 5))
    for y in flu.columns:
        ax.plot(flu.index, flu[y], lw=2.0 if y == 2025 else 0.9,
                color=C_ORANGE if y == 2025 else "#C8B9A9",
                zorder=5 if y == 2025 else 2)
    _clean(ax)
    ax.set_xlim(1, 52)
    ax.set_ylabel("weekly flu SDR, per 1,000")
    ax.set_xlabel("week of year")
    ax.set_title("Influenza season curves — 2025 (bold) vs 2015–24",
                 loc="left", fontsize=11)
    return fig, flu


# 6 ------------------------------------------------------------- May deaths
def may_deaths():
    """Table 4.1 chart: deaths in the month of May each year."""
    ws = wbio.sheet(wbio.ANALYSIS, "Table 4.1")
    years, vals = [], []
    r = 10
    while True:
        y = wbio.cell(ws, r, 1)
        v = wbio.cell(ws, r, 2)
        if not isinstance(y, (int, np.integer)):
            break
        if isinstance(v, (int, float)):
            years.append(int(y))
            vals.append(float(v))
        r += 1
    fig, ax = plt.subplots(figsize=(9, 4.5))
    cols = [C_BLUE if y != years[-1] else C_ORANGE for y in years]
    ax.bar(years, vals, color=cols)
    for x, v in zip(years, vals):
        ax.annotate(f"{v:,.0f}", (x, v), ha="center", va="bottom",
                    fontsize=8)
    _clean(ax)
    ax.set_ylabel("deaths in May")
    ax.set_title("Deaths in May each year (Table 4.1 series ends 2023)",
                 loc="left", fontsize=11)
    ax.set_ylim(0, max(vals) * 1.15)
    return fig, pd.Series(vals, years)


# 7 ------------------------------------------------- age profile from / with
def _age_blocks():
    """Parse the 'COVID additional info' from / with age-proportion blocks
    (charts 16/17) into tidy (year, block, ageband) proportions."""
    ws = wbio.sheet(wbio.ANALYSIS, "COVID additional info")
    bands = ["00-44", "45-64", "65-74", "75-84", "85+"]
    out = {"from": {}, "with": {}}
    for block, hdr_row, first_row in (("from", 11, 12), ("with", 49, 50)):
        c = 3
        while True:
            wk = wbio.cell(ws, hdr_row, c)
            if wk is None:
                break
            wk = str(wk)
            if "W" not in wk:
                c += 1
                continue
            year = 2000 + int(wk[:2])
            vals = [wbio.cell(ws, first_row + i, c) for i in range(5)]
            if all(isinstance(v, (int, float)) for v in vals):
                out[block].setdefault(year, []).append(vals)
            c += 1
    return {k: pd.DataFrame({y: np.mean(v, axis=0) for y, v in d.items()},
                            index=bands).dropna(axis=1, how="all")
            for k, d in out.items()}


def age_from_with():
    """Stacked age proportions: deaths due to vs with COVID-19 (charts
    16/17 — deck used neither)."""
    blocks = _age_blocks()
    axes = None
    if blocks:
        fig, axes = plt.subplots(1, max(len(blocks), 1), figsize=(9.5, 4.5))
        axes = [axes] if len(blocks) <= 1 else list(axes)
    else:
        fig = plt.figure()
    cols = ["#F4C6D9", "#E88CAE", "#CE3E6F", "#A31C50", "#6B1038"]
    data = {}
    for ax, (name, df) in zip(axes, blocks.items()):
        data[name] = df
        bottom = np.zeros(len(df.columns))
        xs = np.arange(len(df.columns))
        for (band, col) in zip(df.index, cols):
            ax.bar(xs, df.loc[band], bottom=bottom, width=.55, color=col,
                   label=band)
            bottom += df.loc[band].values
        ax.set_xticks(xs)
        ax.set_xticklabels(df.columns)
        ax.set_xlim(-.6, len(df.columns) - .4)
        ax.set_title(f"deaths {'due to' if name=='from' else 'with'} "
                     "COVID-19 — age mix")
        ax.set_ylim(0, 1)
        ax.legend(title="age", frameon=False, fontsize=8, ncol=1)
        _clean(ax)
    return fig, data


# 8 ------------------------------------------- improvement counterfactual
def improvement_counterfactual():
    """Approximate 'improvement dividend': deaths in 2025 vs a world where
    each cause's SDR stayed at its 2015 level (deaths-equivalent using the
    standard-population effective pop implied by deaths/SDR)."""
    ann = analysis.annual_sdr_frame().astype(float)
    wc = load.weekly_actual_counts()
    d25 = wc[wc.cause == "All Deaths"].groupby("year")["count"].sum().loc[2025]
    sdr25 = ann["All Deaths"].loc[2025]
    pop_eff = d25 / sdr25 * 1000
    keep = ["Heart", "Other Heart", "Vascular", "Cancer", "Lower Resp",
            "PNE Only", "Diabetes", "Dementia", "Other", "COVID"]
    rows = []
    for c in keep:
        d15 = ann[c].loc[2015] / 1000 * pop_eff
        d25c = ann[c].loc[2025] / 1000 * pop_eff
        rows.append({"cause": c, "deaths_avoided_vs_2015": d15 - d25c})
    df = pd.DataFrame(rows).set_index("cause").sort_values(
        "deaths_avoided_vs_2015")
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(df.index, df.deaths_avoided_vs_2015,
            color=["#C00000" if v < 0 else "#1E7145"
                   for v in df.deaths_avoided_vs_2015])
    ax.axvline(0, color="#555", lw=.8)
    for i, v in enumerate(df.deaths_avoided_vs_2015):
        ax.annotate(f"{v:+,.0f}", (v, i), va="center",
                    ha="left" if v >= 0 else "right", fontsize=8,
                    xytext=(4 if v >= 0 else -4, 0),
                    textcoords="offset points")
    _clean(ax)
    ax.set_xlabel("deaths avoided (red = added) vs frozen 2015 SDRs")
    ax.set_title("The decade of mortality improvement, in deaths — "
                 "approximate", loc="left", fontsize=11)
    return fig, df
