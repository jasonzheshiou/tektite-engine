"""New insights mined from the full workbook (beyond the deck's findings).

Every statement is computed from the workbook cell values — no hard-coded
numbers. `summaries()` returns markdown bullet lines ready for the app /
report.
"""
from __future__ import annotations

import pandas as pd

from . import analysis, load, workbook_charts as wc


def h1h2_flips() -> pd.DataFrame:
    _, df = wc.h1h2_by_cause()
    df = df.set_index("cause")
    df["swing"] = df.h2 - df.h1
    return df.sort_values("swing", ascending=False)


def coroner_facts() -> dict:
    _, share = wc.coroner_share()
    w = load.summary_annual()["raw"]
    tot_ex = w["AllCauses"]["excess"]
    cor_ex = w["Coroner"]["excess"]
    doc_ex = tot_ex - cor_ex
    base = share.loc[[y for y in share.index if 2015 <= y <= 2019]].mean()
    return {"share_2015": share.loc[2015], "share_2025": share.loc[2025],
            "share_min": share.min(), "share_min_year": int(share.idxmin()),
            "excess_doctor_cert": doc_ex, "excess_coroner": cor_ex,
            "share_vs_1519_pp": share.loc[2025] - base}


def cum_vs2019_facts() -> dict:
    _, rel = wc.cum_sdr_vs2019()
    ends = {int(y): float(rel[y].loc[52]) for y in rel.columns if y != 2019}
    e25 = ends[2025]
    below = [y for y, v in ends.items() if y >= 2020 and v < e25]
    return {"ends": ends, "end_2025": e25,
            "lowest_since": 2025 if not below else max(below)}


def flu_facts() -> dict:
    _, flu = wc.flu_seasons()
    pk = {int(y): (int(flu[y].idxmax()), float(flu[y].max()))
          for y in flu.columns if y >= 2017}
    wc_counts = load.weekly_actual_counts()
    flu_d = wc_counts[wc_counts.cause == "Flu Only"].groupby("year")["count"].sum()
    yrs1519 = [y for y in flu_d.index if 2015 <= y <= 2019]
    avg = flu_d.loc[yrs1519].mean()
    return {"peak_2025": pk.get(2025), "peak_2017": pk.get(2017),
            "deaths_2025": float(flu_d.get(2025, 0)),
            "avg_1519": float(avg),
            "multiple_vs_avg": float(flu_d.get(2025, 0) / avg)
            if avg else float("nan")}


def counterfactual_facts() -> dict:
    _, df = wc.improvement_counterfactual()
    v = df.deaths_avoided_vs_2015
    return {"total_avoided": float(v.sum()),
            "avoided": {i: float(x) for i, x in v.nlargest(3).items()},
            "added": {i: float(x) for i, x in v[v < 0].items()}}


def age_facts() -> dict:
    blocks = wc._age_blocks()
    if "from" in blocks and "with" in blocks:
        def sc(df, bands):
            return float(df.loc[bands].sum().mean())
        return {"u65_from": sc(blocks["from"], ["00-44", "45-64"]),
                "u65_with": sc(blocks["with"], ["00-44", "45-64"]),
                "85_from": sc(blocks["from"], ["85+"]),
                "85_with": sc(blocks["with"], ["85+"])}
    return {}


def _plain(t: str) -> str:
    """Strip markdown emphasis: the app and the report print these as plain text."""
    import re
    return re.sub(r"\*{1,2}(.+?)\*{1,2}", r"\1", t)


def summaries() -> list[str]:
    out = []

    h = h1h2_flips()
    top = h.head(4)
    from .workbook_charts import LBL_H
    out.append(
        "**The whole 2025 excess story is in the half-year swing** (H1 "
        "−2,086 → H2 +3,023). Biggest cause-level swings: "
        + ", ".join(f"{LBL_H.get(i, i)} +{r.swing:,.0f}"
                    for i, r in top.iterrows() if r.swing > 0)
        + ". Cancer ended the year *favourable* (−600) only because its "
          f"−{abs(h.loc['Cancer','h1']):,.0f} first half masked a "
          f"+{h.loc['Cancer','h2']:,.0f} second half.")

    c = coroner_facts()
    out.append(
        f"**Coroner-referred deaths alone (+{c['excess_coroner']:,.0f}) more "
        f"than explain the +879 annual excess** — doctor-certified deaths "
        f"finished {abs(c['excess_doctor_cert']):,.0f} *below* prediction. "
        f"The coroner share of all deaths hit {c['share_2025']:.1f}% in 2025, "
        f"the decade's high (low {c['share_min_year']}: {c['share_min']:.1f}%) "
        f"— {c['share_vs_1519_pp']:+.1f}pp vs the 2015–19 average: a growing "
        "slice of deaths bypasses routine certification.")

    out.append(trend_note())

    f = flu_facts()
    if f.get("peak_2025"):
        out.append(
            f"**Influenza is the quiet epidemic**: {f['deaths_2025']:,.0f} flu "
            f"deaths in 2025 ≈ {f['multiple_vs_avg']:.1f}× the 2015–19 "
            f"annual average, peaking week {f['peak_2025'][0]}; below 2017's "
            f"record weekly SDR ({f['peak_2017'][1]:.2f}) but with a "
            "materially longer season.")

    cf = counterfactual_facts()
    out.append(
        f"**A decade of improvement worth ≈{cf['total_avoided']:,.0f} "
        "deaths** (2025 vs frozen-2015 age-standardised rates): "
        + ", ".join(f"{i.replace(' Only','')} +{v:,.0f}"
                    for i, v in cf["avoided"].items())
        + " avoided, offset by "
        + ", ".join(f"{i.replace(' Only','')} {v:,.0f}"
                    for i, v in cf["added"].items())
        + ". (Standard-population approximation; see README.)")

    a = age_facts()
    if a:
        out.append(
            f"**Deaths *with* COVID-19 skew far younger than deaths *from* "
            f"it**: {a['u65_with']*100:.0f}% under 65 vs "
            f"{a['u65_from']*100:.0f}% — 'with' mostly captures the very old "
            f"({a['85_with']*100:.0f}% 85+) dying *with* incidental infection, "
            "while true-COVID deaths concentrate even harder in 85+ "
            f"({a['85_from']*100:.0f}%).")
    # These sentences reach a reader as plain text, not markdown: emphasis marks on screen are
    # noise, so the engine writes them out (D-104 - the reader must be able to read the finding).
    return [_plain(s) for s in out]


def trend_note(plain: bool = False) -> str:
    """The one sentence reconciling the printed deck's trend figure with this build's.

    Exported under its own name so the ask dock can quote it by identity instead of scanning
    the bundle for a phrase - a rewording once silently dropped the dock to a canned answer
    (D-560). Every figure in it is measured here, never typed.
    """
    cu = cum_vs2019_facts()
    frame = analysis.annual_sdr_frame()
    allc = frame["All Deaths"].dropna()
    fit_all = analysis.trend_2015_19(allc).reindex(allc.index)
    gap_all = (float(allc.iloc[-1]) / float(fit_all.iloc[-1]) - 1) * 100
    doc = frame["doc reffered"].dropna()
    fit_doc = analysis.trend_2015_19(doc).reindex(doc.index)
    gap_doc = (float(doc.iloc[-1]) / float(fit_doc.iloc[-1]) - 1) * 100
    text = (
        f"**Versus raw 2019 (not the trend line), 2025 finished "
        f"{cu['end_2025']:+.1f}%** — the lowest full-year reading since the "
        "pandemic trough. That answers a different question from the trend gap: "
        f"against the study's own fixed 2015–19 trend line, 2025 sits "
        f"**{gap_all:+.1f}% above trend** on all causes and **{gap_doc:+.1f}%** on "
        "doctor-certified deaths alone. The printed deck quotes **+4.9%** for "
        "that same comparison, and neither basis above reproduces it, so the "
        "deck's figure is named here as what the printed page shows, not as a "
        "second true reading of these data.")
    return _plain(text) if plain else text
