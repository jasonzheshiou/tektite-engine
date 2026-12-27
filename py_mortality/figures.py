"""Reproduction of the deck's figures from the Python pipeline.

Every figure is rebuilt with matplotlib from the data extracted in
``py_mortality.load`` / computed in ``py_mortality.analysis``, following the
layout, palette and annotations of ``Insights_Mortality_2025.pdf``.
"""
from __future__ import annotations

import datetime as dt
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import analysis, load
from .config import (C_BAND, C_BLUE, C_GRID, C_LTBLUE, C_ORANGE, FIGDIR,
                     FIG13_GROUPS, FIG13_MEMBERS, MALE_BLUES, FEMALE_PINKS,
                     RESP_STACK)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "axes.edgecolor": "#BFBFBF",
    "axes.linewidth": 0.8,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "axes.grid": True,
    "grid.color": "#D9D9D9",
    "grid.linewidth": 0.7,
    "axes.axisbelow": True,
})

PAL13 = {"Other": "#0070C0", "Cancer": "#ED7D31",
         "Cardio/cerebro vascular": "#A6A6A6", "Dementia": "#FFC000",
         "Diabetes": "#5B9BD5", "Respiratory (ex. COVID-19)": "#70AD47",
         "COVID-19": "#A9D18E"}


def _clean(ax, ygrid_only=True):
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    if ygrid_only:
        ax.xaxis.grid(False)


def _save(fig, name):
    FIGDIR.mkdir(parents=True, exist_ok=True)
    path = FIGDIR / name
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path


# ---------------------------------------------------------------------------
# Figure 6 - weekly all-cause deaths 2025, actual vs predicted + range
# ---------------------------------------------------------------------------
def fig06():
    wp = analysis.weekly_2025()
    x = pd.to_datetime(wp["week_ending"])
    fig, ax = plt.subplots(figsize=(10, 5.4))
    ax.fill_between(x, wp["pred_low"], wp["pred_high"], color=C_BAND,
                    alpha=0.85, label="Likely Range", zorder=1)
    ax.plot(x, wp["predicted"], color=C_BLUE, lw=2, label="Predicted Deaths",
            zorder=3)
    ax.plot(x, wp["actual"], marker="s", ms=4.5, ls="", color=C_ORANGE,
            label="Actual Deaths", zorder=4)
    ax.set_ylim(3000, 4400)
    ax.set_xlim(x.iloc[0] - pd.Timedelta(days=9),
                x.iloc[-1] + pd.Timedelta(days=4))
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
    ax.yaxis.set_major_formatter(lambda v, p: f"{v:,.0f}")
    _clean(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.10), ncol=3,
              frameon=False)
    fig.text(0.0, -0.04,
             "Actual deaths include allowance for late reporting",
             fontsize=9, color="#404040")
    return _save(fig, "fig06_weekly_all_cause.png")


# ---------------------------------------------------------------------------
# Figure 7 - weekly deaths *from* COVID-19, 2024-2025 vs fitted trend lines
# ---------------------------------------------------------------------------
def fig07():
    cw = load.covid_weekly()
    cw = cw[cw.week_ending >= dt.date(2024, 1, 1)].copy()
    x = pd.to_datetime(cw["week_ending"])
    fig, ax = plt.subplots(figsize=(10, 5.4))
    ax.plot(x, cw["from_covid"], marker="s", ms=4, ls="", color=C_ORANGE,
            label="Deaths from COVID-19", zorder=4)
    ax.plot(x, cw["pred_2024"], color=C_BLUE, lw=2.2,
            label="Predicted Deaths from COVID-19 2024", zorder=3)
    ax.plot(x, cw["pred_2025"], color=C_LTBLUE, lw=2.2,
            label="Predicted Deaths from COVID-19 2025", zorder=3)
    for d in ("2024-06-30", "2024-12-29", "2025-06-29"):
        ax.axvline(pd.Timestamp(d), color="black", lw=1.6)
    ax.set_ylim(0, 200)
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=6))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
    _clean(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.10), ncol=3,
              frameon=False)
    fig.text(0.0, -0.16,
             "Actual deaths include allowance for late reporting\n"
             "Predicted deaths come from the fitted trend in each week's "
             "standardised death rate",
             fontsize=9, color="#404040")
    return _save(fig, "fig07_covid_weekly.png")


# ---------------------------------------------------------------------------
# Figure 9 - leading causes of death 2025 (counts + % labels, COVID red)
# ---------------------------------------------------------------------------
def fig09():
    lc = analysis.leading_causes()
    # deck-style ordering: known biggest first, COVID set apart at the end
    lc = lc.sort_values("deaths", ascending=False)
    cov = lc[lc.cause.str.startswith("COVID")]
    others = lc[~lc.cause.str.startswith("COVID")]
    fig, ax = plt.subplots(figsize=(10, 5.0))
    xs = np.arange(len(others))
    ax.bar(xs, others["deaths"], width=0.62, color="#5B9BD5")
    for x0, (_, row) in zip(xs, others.iterrows()):
        ax.text(x0, row["deaths"] + 300, f"{row['pct']:.1f}%",
                ha="center", fontsize=9.5)
    xc = len(others) + 1
    ax.axvline(xc - 0.5, color="#2E9089", lw=2, ls="--")
    ax.bar([xc], cov["deaths"], width=0.5, color="#FF0000")
    ax.text(xc, cov["deaths"].iloc[0] + 300, f"{cov['pct'].iloc[0]:.1f}%",
            ha="center", fontsize=9.5)
    # Cause names are long ("Lower respiratory disease"); wrapping only at
    # the first space still collided at this width, so each name is wrapped
    # to what its bar column actually fits.
    labels = [textwrap.fill(lbl, 15, break_long_words=False) for lbl in others["cause"]] + \
             ["COVID-19\n(underlying)"]
    ax.set_xticks(list(xs) + [xc])
    ax.set_xticklabels(labels, fontsize=8.6)
    ax.set_ylim(0, 20000)
    ax.yaxis.set_major_formatter(lambda v, p: f"{v:,.0f}")
    _clean(ax)
    fig.text(0.0, -0.10,
             "Counts of 2025 deaths (incl. IBNR allowance) by underlying "
             "cause.  Full cancer subtype detail requires the ABS "
             "final Causes of Death release, which is not yet available "
             "for 2025.", fontsize=8.5, color="#404040")
    return _save(fig, "fig09_leading_causes.png")


# --------------------------------------------------------------------------
# helpers for Figures 10-12 (weekly SDR across 2015-2025 + RHS annual)
# --------------------------------------------------------------------------
def _sdr_timeline(col: str, excl_covid: bool = False):
    sdr = analysis.weekly_sdr_causes()
    sdr = sdr.sort_values(["year", "week"]).reset_index(drop=True)
    if excl_covid:
        sdr["val"] = sdr["All Deaths"] - sdr["COVID"]
    else:
        sdr["val"] = sdr["All Deaths"]
    sdr["ma9"] = sdr["val"].rolling(9, center=True, min_periods=1).mean()
    sdr["x"] = np.arange(len(sdr))
    return sdr


def _year_starts(sdr):
    starts = sdr.groupby("year")["x"].min()
    ends = sdr.groupby("year")["x"].mean()
    return starts, ends


def _figs101112(excl_covid=False, both=False, name="fig10"):
    sdr = _sdr_timeline("All Deaths", excl_covid)
    ann = analysis.annual_sdr_frame()
    ann_series = (ann["All Deaths"].astype(float) - ann["COVID"].astype(float)
                  if excl_covid else ann["All Deaths"].astype(float))
    trend = analysis.trend_2015_19(ann_series)
    starts, ends = _year_starts(sdr)

    fig, ax = plt.subplots(figsize=(12.5, 6.6))
    ax2 = ax.twinx()
    for side in ("top",):
        ax.spines[side].set_visible(False)
    ax2.spines["top"].set_visible(False)
    ax2.spines["left"].set_visible(False)
    ax2.grid(False)

    ax.scatter(sdr["x"], sdr["val"], s=9, color="#F26522", zorder=2,
               label="Weekly SDR" + ("" if excl_covid else " All"))
    if not both:
        ax.plot(sdr["x"], sdr["ma9"], color="#16607E", lw=2.4, zorder=3,
                label="9 week centre average")
    else:
        sdr_in = _sdr_timeline("All Deaths", excl_covid=False)
        ax.plot(sdr_in["x"], sdr_in["ma9"], color="#C00000", lw=2.2,
                zorder=3, label="9 week centre average (incl. COVID-19)")
        ax.plot(sdr["x"], sdr["ma9"], color="black", lw=2.2, zorder=4,
                label="9 week centre average (excl. COVID-19)")

    ax2.scatter(ends.values, [ann_series[y] for y in ends.index], s=110,
                color="#2E7D32", zorder=5, label="Annual SDR (RHS)")
    x0 = starts.min()
    x1 = sdr["x"].max()
    xs = np.linspace(x0, x1, 200)
    # map x (timeline position) to calendar year fraction for the trend line
    y_at_x = (xs - x0) / (ends.values[-1] - ends.values[0]) * 10 + 2015
    fit_years = list(range(2015, 2020))
    a, b = analysis.ols(fit_years, [ann_series[y] for y in fit_years])
    trend_vals = a + b * y_at_x
    ax2.plot(xs, trend_vals, color="black", ls="--", lw=2.6, zorder=5,
             label="2015-2019 Annual SDR Trend")

    for x in starts.values[1:]:
        ax.axvline(x, color="#BFBFBF", lw=0.8)
    ax.set_xticks(ends.values)
    ax.set_xticklabels([str(y) for y in ends.index])
    ax.set_xlim(x0 - 3, x1 + 3)
    ax.set_ylim(8, 14)
    ax2.set_ylim(100, 600)
    ax2.set_ylabel("Annual SDR")
    ax.set_ylabel("Weekly standardised death rate")
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper center",
              bbox_to_anchor=(0.5, -0.08), ncol=4, frameon=False)
    return _save(fig, f"{name}.png")


def fig10():
    return _figs101112(excl_covid=False, name="fig10_weekly_sdr")


def fig11():
    return _figs101112(excl_covid=True, name="fig11_weekly_sdr_excl_covid")


def fig12():
    return _figs101112(excl_covid=True, both=True,
                       name="fig12_incl_vs_excl")


# ---------------------------------------------------------------------------
# Figure 13 - annual SDR stacked by cause group, 2015-2025
# ---------------------------------------------------------------------------
def fig13():
    ann = analysis.annual_sdr_frame()
    fig, ax = plt.subplots(figsize=(12.5, 6.2))
    bottom = np.zeros(len(ann))
    years = ann.index.values
    for label, _c in FIG13_GROUPS:
        members = FIG13_MEMBERS[label]
        vals = sum(ann[m].astype(float).values for m in members)
        ax.bar(years, vals, bottom=bottom, width=0.68, color=PAL13[label],
               label=label, edgecolor="white", lw=0.4)
        bottom += vals
    ax.set_ylim(0, 500)
    ax.set_xticks(years)
    ax.set_xticklabels([str(y) for y in years])
    _clean(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=7,
              frameon=False)
    return _save(fig, "fig13_annual_sdr_stacked.png")


# ---------------------------------------------------------------------------
# Figure 14 - cause contributions to deviation from the 2015-19 trend
# ---------------------------------------------------------------------------
PAL14 = {"Other": "#0070C0", "Cancer": "#ED7D31",
         "Cardio/cerebro vascular": "#A6A6A6", "Dementia": "#FFC000",
         "Diabetes": "#5B9BD5", "Respiratory (ex. COVID-19)": "#70AD47",
         "COVID-19": "#A9D18E"}


def fig14():
    """Stacked contributions of each cause-group to the all-cause SDR
    deviation from the 2015-19 fitted trend (deck p22).  The deck drew its
    bars from the data vintage of each edition; this reproduction uses the
    restated 2026-vintage SDRs, so segment sizes are close but not identical
    (see README).  Here the segments sum exactly to the printed % label."""
    f14 = analysis.fig14_contributions()
    own = f14.drop(columns=["All causes"]).copy()
    own = own.rename(columns={"Cardio-cerebrovascular":
                              "Cardio/cerebro vascular",
                              "Respiratory (excl. COVID-19)":
                              "Respiratory (ex. COVID-19)"})
    net = f14["All causes"]

    fig, ax = plt.subplots(figsize=(12.5, 6.6))
    years = own.index.values
    order = list(own.columns)[::-1]
    pos_base = np.zeros(len(years))
    neg_base = np.zeros(len(years))
    for label in order:
        vals = own[label].values
        pos = np.clip(vals, 0, None)
        neg = np.clip(vals, None, 0)
        ax.bar(years, pos, bottom=pos_base, width=0.62,
               color=PAL14.get(label, "#888"), label=label)
        ax.bar(years, neg, bottom=neg_base, width=0.62,
               color=PAL14.get(label, "#888"))
        pos_base += pos
        neg_base += neg
    for yr, v, pt, nt in zip(years, net.values, pos_base, neg_base):
        y = pt + 1.2 if v >= 0 else nt - 1.2
        va = "bottom" if v >= 0 else "top"
        ax.text(yr, y, f"{v:+.1f}%", ha="center", va=va, fontsize=10)
    ax.axhline(0, color="black", lw=0.8)
    lo = min(neg_base.min() - 6, -18)
    hi = pos_base.max() + 6
    ax.set_ylim(lo, hi)
    ax.set_xticks(years)
    ax.set_xticklabels([str(y) for y in years])
    ax.yaxis.set_major_formatter(lambda v, p: f"{v:+.0f}")
    _clean(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=7,
              frameon=False)
    fig.text(0.0, -0.05,
             "Contribution of each cause group to the all-cause standardised "
             "death rate deviation from the 2015-2019 trend "
             "(doctor-certified deaths only), % of the fitted 2015-19 trend.  "
             "Segments sum to the printed label.",
             fontsize=8.6, color="#404040")
    return _save(fig, "fig14_trend_contributions.png")


# ---------------------------------------------------------------------------
# Weekly deaths by sex and age group 2025 (deck pages 12/13)
# ---------------------------------------------------------------------------
def agesex_stack(sex: str):
    df = load.agesex_weekly()
    df = df[df.sex == sex]
    ages = ["0-44", "45-64", "65-74", "75-84", "85 and over"]
    pivot = df.pivot_table(index="week_ending", columns="age_group",
                           values="count", aggfunc="sum")
    pivot = pivot.reindex(columns=ages).sort_index()
    colors = MALE_BLUES if sex == "Male" else FEMALE_PINKS
    fig, ax = plt.subplots(figsize=(10, 4.6))
    ax.stackplot(pd.to_datetime(pivot.index), pivot.T.values,
                 labels=[f"{sex} {a}" for a in ages], colors=colors,
                 edgecolor="none")
    ax.set_xlim(pivot.index.min(), pivot.index.max())
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
    ax.yaxis.set_major_formatter(lambda v, p: f"{v:,.0f}")
    _clean(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=5,
              frameon=False, fontsize=9)
    return _save(fig, f"agesex_{sex.lower()}_weekly.png")


# ---------------------------------------------------------------------------
# Respiratory SDR weekly stack 2015-2025 (deck page 19)
# ---------------------------------------------------------------------------
def resp_stack():
    sdr = analysis.weekly_sdr_causes().sort_values(
        ["year", "week"]).reset_index(drop=True)
    sdr["x"] = np.arange(len(sdr))
    starts, ends = _year_starts(sdr)
    order = [r for r in RESP_STACK][::-1]
    fig, ax = plt.subplots(figsize=(12.5, 6.0))
    y = np.zeros(len(sdr))
    for key, color, label in RESP_STACK:
        # The deck's weekly figures are 9-week centred averages (Figs 10-12 do the same), so each band is
        # smoothed before it is stacked: a moving average of a sum equals the sum of moving averages, so
        # the top of this stack is the smoothed total the printed page draws.  A week left blank in the
        # sheet is drawn as no deaths, because an undefined baseline erases every band above it.
        vals = sdr[key].fillna(0).rolling(9, center=True, min_periods=1).mean().values
        ax.fill_between(sdr["x"], y, y + vals, color=color, label=label,
                        edgecolor="#8A8A8A", linewidth=0.3)
        y += vals
    for x in starts.values[1:]:
        ax.axvline(x, color="#A6A6A6", lw=0.8)
    ax.set_xticks(ends.values)
    ax.set_xticklabels([str(y) for y in ends.index])
    ax.set_ylabel("Weekly standardised death rate, 9-week centre average")
    ax.set_xlim(0, sdr["x"].max())
    ax.set_ylim(0, float(np.nanmax(y)) + 0.15)
    _clean(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=5,
              frameon=False)
    return _save(fig, "resp_stack_weekly.png")


def build_all():
    """Draw every figure the engine's own cards claim — this file keeps no list of them.

    Each ``fig-*`` card declares ``draws`` (``fn``, optional ``args``); this runs exactly
    those, in folder order. A study that adds a card gains its figure here; one that deletes
    a card stops drawing it, with nothing left behind in this file (D-782).
    """
    from pathlib import Path
    from . import enginefolder
    cards = enginefolder.scan(Path(__file__).resolve().parents[1] / "engine")["cards"]
    paths = []
    for c in sorted(cards, key=lambda c: str(c.get("file"))):
        d = c.get("draws") or {}
        fn = globals().get(str(d.get("fn") or ""))
        if callable(fn):
            paths.append(fn(*(d.get("args") or [])))
    return paths


# ---------------------------------------------------------------------------
# card API — the same figures, served to the Control page's answer cards
# ---------------------------------------------------------------------------
def figure(name: str, *args):
    """Return the live Figure a named figure function draws, without writing
    a PNG. The functions below save and close as a side effect; this spies on
    _save for the duration of one call."""
    keep = {}
    orig = _save

    def _spy(fig, fname):
        keep["fig"] = fig
        return fig

    globals()["_save"] = _spy
    try:
        globals()[name](*args)
    finally:
        globals()["_save"] = orig
    if "fig" not in keep:
        raise ValueError(f"{name} produced no Figure")
    return keep["fig"]


def card(name: str, *args) -> dict:
    """SVG markup of the named figure, in the shape the app's figure cards
    carry. Same call, same style — a card's picture and the deck's are drawn
    by one source: the function named above."""
    import io
    import re
    fig = figure(name, *args)
    buf = io.StringIO()
    fig.savefig(buf, format="svg", bbox_inches="tight")
    plt.close(fig)
    svg = buf.getvalue()
    svg = re.sub(r"<\?xml[^>]*\?>|<!DOCTYPE[^>]*>", "", svg)
    return {"name": name, "svg": svg.replace("<svg ", '<svg style="max-width:100%;height:auto" ', 1)}
