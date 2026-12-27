"""py_ae.figures — every figure the A/E study publishes, drawn in python.

One function per figure card (`draws.fn` on the card names it); each runs the real
data out of `py_ae.steps` and returns {"name", "svg"} — the SVG the page shows IS
this code's output. The browser re-cuts exported bytes; it never draws a figure
from numbers it computed itself (engine law 1).
"""
from __future__ import annotations

import io
import re

import polars as pl

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from . import steps

C = {"Death": "#1f6feb", "CI": "#f97316", "TPD": "#16a34a", "IP": "#9333ea"}
GRID = dict(color="#d8dee6", lw=0.7)

# The exported SVG must be a function of the DATA alone. Matplotlib stamps <dc:date>
# with the draw time and gives every clipPath/marker a uuid-derived id, so two exports
# of identical bytes carried different figure strings (2026-12-28 reproducibility audit
# — the same law the numbers obey: same inputs, byte-identical outputs). The date is
# dropped (the export already stamps when it ran); the ids are renamed in order of first
# appearance, which is fixed by the drawing order.
_IDS = re.compile(r"\b(image|[pm])[0-9a-f]{8,12}\b")


def _canon_ids(svg: str) -> str:
    seen: dict[str, str] = {}

    def sub(m):
        key = m.group(0)
        if key not in seen:
            seen[key] = m.group(1) + str(len(seen) + 1)
        return seen[key]

    return _IDS.sub(sub, svg)


def _ae_or_nan(df):
    """one A/E cell that may be a zero-exposure completion row (null) — null draws as a gap, never a zero."""
    v = df["ae"][0] if df.height else None
    return float(v) if v is not None else float("nan")


def _svg(fig, name: str) -> dict:
    buf = io.StringIO()
    fig.savefig(buf, format="svg", bbox_inches="tight")
    plt.close(fig)
    svg = buf.getvalue()
    svg = re.sub(r"<\?xml[^>]*\?>|<!DOCTYPE[^>]*>", "", svg)
    svg = re.sub(r"<dc:date>[^<]*</dc:date>", "", svg)
    svg = _canon_ids(svg)
    return {"name": name, "svg": svg.replace("<svg ", '<svg style="max-width:100%;height:auto" ', 1)}


def fig_ae_by_year():
    """A/E by claim year, one line per benefit — the trend question."""
    by = steps.by_year()
    fig, ax = plt.subplots(figsize=(10, 5.2))
    for b in steps.BENEFITS:
        d = by.filter(by["benefit"] == b)
        ax.plot(d["year"], d["ae"], marker="o", ms=4, lw=2, color=C[b], label=b)
    ax.axhline(1.0, color="#555", lw=1.2, ls="--", label="expectation (A/E = 1)")
    ax.set_xlabel("claim year")
    ax.set_ylabel("A/E ratio")
    ax.set_title(f"A/E by claim year · {steps.headline()['window']}")
    ax.grid(**GRID)
    ax.legend(frameon=False, ncol=5, fontsize=9)
    return _svg(fig, "A/E by claim year, by benefit")


def fig_ae_by_ageband():
    """A/E by attained-age band — grouped bars per benefit (pooled over the window)."""
    p = steps.pooled().filter(pl.col("cut") == "AgeBand")
    bands = [lab for lab, _, _ in steps.BANDS]
    fig, ax = plt.subplots(figsize=(10, 5.2))
    width = 0.2
    for i, b in enumerate(steps.BENEFITS):
        vals = [_ae_or_nan(p.filter((p["benefit"] == b) & (p["level"] == band))) for band in bands]
        xs = [j + (i - 1.5) * width for j in range(len(bands))]
        ax.bar(xs, vals, width, color=C[b], label=b)
    ax.axhline(1.0, color="#555", lw=1.2, ls="--")
    ax.set_xticks(range(len(bands)), bands, fontsize=8)
    ax.set_xlabel("attained age band at 31 December")
    ax.set_ylabel("A/E ratio")
    ax.set_title("A/E by attained-age band (pooled 2015–2024)")
    ax.grid(axis="y", **GRID)
    ax.legend(frameon=False, fontsize=9)
    return _svg(fig, "A/E by attained-age band")


def fig_ae_by_gender():
    """A/E by gender per benefit — the split the underwriting never asked for."""
    p = steps.pooled().filter(pl.col("cut") == "Gender")
    fig, ax = plt.subplots(figsize=(9, 4.6))
    levels = ["Female", "Male"]
    width = 0.35
    for i, b in enumerate(steps.BENEFITS):
        vals = [_ae_or_nan(p.filter((p["benefit"] == b) & (p["level"] == lv))) for lv in levels]
        xs = [j + (i - 1.5) * width for j in range(len(levels))]
        ax.bar(xs, vals, width, color=C[b], label=b)
    ax.axhline(1.0, color="#555", lw=1.2, ls="--")
    ax.set_xticks(range(len(levels)), levels)
    ax.set_ylabel("A/E ratio")
    ax.set_title("A/E by gender, by benefit (pooled 2015–2024)")
    ax.grid(axis="y", **GRID)
    ax.legend(frameon=False, fontsize=9)
    return _svg(fig, "A/E by gender")


def fig_exposure_py():
    """person-years of exposure by claim year — what the A/E stands on."""
    by = steps.by_year()
    fig, ax = plt.subplots(figsize=(10, 4.8))
    for b in steps.BENEFITS:
        d = by.filter(by["benefit"] == b)
        ax.plot(d["year"], d["py"] / 1000.0, marker="o", ms=4, lw=2, color=C[b], label=b)
    ax.set_xlabel("claim year")
    ax.set_ylabel("person-years (thousands)")
    ax.set_title("in-force exposure by claim year")
    ax.grid(**GRID)
    ax.legend(frameon=False, ncol=4, fontsize=9)
    return _svg(fig, "exposure by claim year")


def fig_claims_vs_expected():
    """actual claims vs expected claims, by benefit — the headline identity drawn."""
    tbl = steps.benefit_table()
    fig, ax = plt.subplots(figsize=(9, 4.6))
    xs = range(len(tbl))
    ax.bar([x - 0.18 for x in xs], [r["actual"] for r in tbl], 0.36, color="#1f6feb", label="actual claims")
    ax.bar([x + 0.18 for x in xs], [r["expected"] for r in tbl], 0.36, color="#9aa7b8", label="expected claims")
    ax.set_xticks(list(xs), [f"{r['benefit']}\nA/E {r['ae']:.3f}" for r in tbl])
    ax.set_ylabel("claims, 2015–2024")
    ax.set_title("actual vs expected claims by benefit")
    ax.grid(axis="y", **GRID)
    ax.legend(frameon=False, fontsize=9)
    return _svg(fig, "actual vs expected claims")


def fig_factor_heat():
    """A/E heat across the risk-factor cuts — where experience deviates, by benefit."""
    p = steps.pooled().filter(pl.col("cut").is_in(list(steps.FACTOR_DIMS.keys())))
    rows = (p.with_columns((pl.col("cut") + " · " + pl.col("level")).alias("lab"))
            .unique(subset=["lab"]).sort(["cut", "level"]))
    matrix, row_labels = [], []
    for lab in rows["lab"].to_list():
        cut, _, level = lab.partition(" · ")
        row = []
        for b in steps.BENEFITS:
            r = p.filter((p["cut"] == cut) & (p["level"] == level) & (p["benefit"] == b))
            row.append(_ae_or_nan(r))
        matrix.append(row)
        row_labels.append(lab)
    fig, ax = plt.subplots(figsize=(8, max(4.0, 0.30 * len(row_labels) + 1.6)))
    im = ax.imshow(matrix, cmap="RdYlBu_r", vmin=0.7, vmax=1.3, aspect="auto")
    ax.set_xticks(range(len(steps.BENEFITS)), steps.BENEFITS)
    ax.set_yticks(range(len(row_labels)), row_labels, fontsize=7)
    for i, row in enumerate(matrix):
        for j, v in enumerate(row):
            if v == v:
                ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=7)
    ax.set_title("A/E by risk factor × benefit (pooled 2015–2024)")
    fig.colorbar(im, ax=ax, shrink=0.7, label="A/E")
    return _svg(fig, "A/E heat by factor and benefit")
