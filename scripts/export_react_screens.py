"""
export_react_screens.py — the four remaining Streamlit screens as block streams.

Split out of ``export_react_snapshot.py`` only so each file stays readable; the
bundle is still one JSON document. Every label, caption and verdict here is copied
from ``app.py`` character-for-character (including its U+2212 minus signs and curly
quotes), because the point of the port is that a reviewer recognises their own words.

Figures are exported as PNG bytes: ``py_mortality.figures`` already saves them, and
``workbook_charts`` returns ``(fig, data)`` so the figure is saved here at the same
110 dpi the app's own viewer uses.
"""

from __future__ import annotations

import base64
import re
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from py_mortality import (analysis, extras, insights, load, tables,  # noqa: E402
                          workbook_charts as wb)

FIGS = Path(__file__).resolve().parents[1] / "react_port" / "sample" / "figures"

# app.py 56-64 — axis labels for the correlation heatmap and the Lab panels.
CAUSE_LABELS = {"Flu Only": "Influenza", "PNE Only": "Pneumonia",
                "Lower Resp": "Lower respiratory", "Other Resp": "Other respiratory",
                "Cancer": "Cancer", "Heart": "Ischaemic heart",
                "Other Heart": "Other cardiac", "Vascular": "Cerebrovascular",
                "Diabetes": "Diabetes", "Dementia": "Dementia", "Other": "Other",
                "COVID": "COVID-19", "CoronerRef": "Coroner-referred",
                "Coroner": "Coroner-referred"}


def jsonable(v):
    from export_react_snapshot import jsonable as j
    return j(v)


def frame(df: pd.DataFrame, index: bool = True) -> list:
    from export_react_snapshot import frame as f
    return f(df, index=index)


def table_block(df: pd.DataFrame, title: str = "", rnd: int | None = 2,
                index_name: str = "index") -> dict:
    """A DataFrame as a table block, index column kept when the app shows it."""
    d = df.round(rnd) if rnd is not None else df
    if d.index.name or not isinstance(d.index, pd.RangeIndex):
        d = d.reset_index().rename(columns={d.index.name or "index": index_name})
    return {"k": "table", "title": title, "rows": frame(d, index=False)}


def img(name: str, obj) -> dict:
    """Embed a figure. Matplotlib SVG where we can get it: a chart as vector markup
    gzips to a fraction of the PNG and stays sharp on a phone, which matters because
    the whole build is one file the reviewer may open on a train.
    """
    FIGS.mkdir(parents=True, exist_ok=True)
    if hasattr(obj, "savefig"):
        path = FIGS / f"{name}.svg"
        obj.savefig(path, bbox_inches="tight")
        plt.close(obj)
        svg = path.read_text(encoding="utf-8")
        svg = re.sub(r"<\?xml[^>]*\?>|<!DOCTYPE[^>]*>", "", svg)
        svg = svg.replace("<svg ", '<svg style="max-width:100%;height:auto" ', 1)
        return {"k": "figure", "name": path.name, "title": name, "svg": svg}
    path = Path(obj)
    if not path.exists():
        return {"k": "warn", "text": f"figure `{name}` was not produced"}
    return {"k": "figure", "name": path.name, "title": name,
            "b64": base64.b64encode(path.read_bytes()).decode()}


def grab(fn, *args):
    """Call a ``py_mortality.figures`` function and take the live Figure.

    Those functions save a PNG and return its path; the app does the same trick
    (``app.deck_fig``) so it can show the figure and offer the PNG. Here the figure
    is what we want, so ``figures._save`` is patched for the call.
    """
    from py_mortality import figures
    keep = {}
    orig = figures._save

    def _save(fig, fname):
        keep["fig"] = fig
        return fig

    figures._save = _save
    try:
        out = fn(*args)
    finally:
        figures._save = orig
    if "fig" in keep:
        return keep["fig"]
    return out[0] if isinstance(out, tuple) else out


def vault(fn, name: str, caption: str = "", show_data: bool | None = None) -> list:
    """Reproduce ``app.vault_block``: caption, figure, then "Underlying data" only
    when the payload really is a DataFrame (Series and dicts are not shown)."""
    fig, data = fn()
    out = ([{"k": "caption", "text": caption}] if caption else []) + [img(name, fig)]
    if isinstance(data, pd.DataFrame) and (show_data or show_data is None):
        out.append({"k": "expander", "title": "Underlying data",
                    "blocks": [table_block(data, "")]})
    return out


def figblock(name: str, fn, *args, caption: str = "") -> list:
    """Reproduce ``app.fig_block``: subheader (the raw name), caption, figure."""
    out = [{"k": "h3", "text": name}]
    if caption:
        out.append({"k": "caption", "text": caption})
    out.append(img(name, grab(fn, *args)))
    return out


def chart(kind: str, series: dict, title: str = "", height: int = 300,
          x: str | None = None, value_name: str = "value") -> dict:
    """A Streamlit ``st.bar_chart`` / ``line_chart`` equivalent as a block.

    Two shapes, because Streamlit accepts both. ``{label: scalar}`` (a keyed
    Series, e.g. the top correlations) becomes label/value rows. ``{column:
    values}`` uses the first column as the axis and the rest as series, which is
    what the app does when it hands a frame slice to ``st.bar_chart``.
    """
    vals = list(series.values())
    if vals and all(not isinstance(v, (list, tuple)) for v in vals):
        rows = [{"label": k, "value": jsonable(v)} for k, v in series.items()]
        return {"k": kind, "title": title, "height": height, "rows": rows,
                "x": "label", "series": [{"key": "value", "name": value_name}]}
    cols = list(series)
    rows = [{c: jsonable(series[c][i]) for c in cols} for i in range(len(series[cols[0]]))]
    return {"k": kind, "title": title, "height": height, "rows": rows,
            "x": x or cols[0],
            "series": [{"key": c, "name": c} for c in cols[1:]]}


# --------------------------------------------------------------------------
# 🔪 Cuts  (app.py 325-452) — eight branches off one radio
# --------------------------------------------------------------------------
CUT_OPTIONS = ["Cause of death", "Age & sex", "Time (seasonality)",
               "Standardised death rates", "Trend contribution",
               "COVID-19 (with vs from)", "Respiratory bundle",
               "Reporting & data quality"]


def _cuts_cause_of_death() -> list:
    from py_mortality import figures
    _, rel = wb.cause_year_heatmap()
    _, h1h2 = wb.h1h2_by_cause()
    blocks = figblock("fig13", figures.fig13,
                      caption="Annual SDR by cause — the 2015–2025 story")
    blocks += vault(wb.cause_year_heatmap, "cause_year_heatmap",
                    caption="Blue = better than pre-pandemic, red = worse.")
    blocks += [{"k": "h3", "text": "Excess by cause — first vs second half 2025"},
               *vault(wb.h1h2_by_cause, "h1h2_by_cause"),
               {"k": "md", "text": ("- The whole year's story is the H1→H2 swing: "
                                    "cancer −779 → +169, coroner +136 → +1,086, "
                                    "flu +126 → +506")},
               {"k": "h3", "text": "Figure 9 — leading causes of death (2025)"},
               chart("barchart", {"pct": list(analysis.leading_causes()["pct"]),
                                  "cause": list(analysis.leading_causes()["cause"])}),
               {"k": "expander", "title": "Deck-style Fig 9 + p10 excess table",
                "blocks": figblock("fig9", figures.fig09) + [_deck_disp()]}]
    return blocks


def _deck_disp() -> dict:
    """app.py builds `disp` in Overview and reuses it here: excess and pct come
    through as formatted strings, with an en dash for the missing subtotals."""
    t = tables.deck_excess_table()
    disp = t.copy()
    disp["excess"] = disp["excess"].map(
        lambda v: "–" if pd.isna(v) else f"{v:+,.0f}")
    disp["pct_excess"] = disp["pct_excess"].map(
        lambda v: "–" if pd.isna(v) else f"{v:+.0%}")
    disp = disp[["cause", "actual", "predicted", "excess", "pct_excess"]]
    return {"k": "table", "rows": frame(disp, index=False)}


def _cuts_age_sex() -> list:
    from py_mortality import figures
    piv = load.agesex_weekly().pivot_table(index="week_ending",
                                           columns=["sex", "age_group"],
                                           values="count", aggfunc="sum")
    piv.columns = [f"{s} {a}" for s, a in piv.columns]
    sel = [c for c in piv.columns if c.startswith("Female")]
    blocks = [{"k": "h2", "text": "Weekly deaths by age group (2025)"},
              {"k": "multiselect", "label": "Segments", "options": list(piv.columns),
               "default": sel, "key": "agesex_segments"},
              {"k": "areachart", "height": 420, "select": "agesex_segments",
               "rows": [{"week_ending": d.strftime("%Y-%m-%d"), **{c: jsonable(piv.loc[d, c]) for c in piv.columns}}
                        for d in piv.index]}]
    blocks += figblock("male", figures.agesex_stack, "Male")
    blocks += figblock("female", figures.agesex_stack, "Female")
    blocks += [table_block(analysis.agesex_table(), "", rnd=None)]
    return blocks


def _cuts_time() -> list:
    blocks = [{"k": "caption",
               "text": "Each year's running total vs the same weeks of 2019."}]
    blocks += vault(wb.cum_sdr_vs2019, "cum_sdr_vs2019")
    blocks += [{"k": "md", "text": ("- 2025 tracked below raw-2019 pace all year "
                                    "(trough −6.5% at week 11); the deck’s "
                                    "‘above trend’ compares with the rising "
                                    "2015–19 *trend line*, not raw 2019")},
               {"k": "h3", "text": "Monthly actual vs predicted (2025)"}]
    m = analysis.monthly_all_causes()
    m = m[m.cause == "AllCauses"]
    blocks += [{"k": "table", "rows": frame(m, index=False), "height": 300}]
    blocks += vault(wb.may_deaths, "may_deaths")
    return blocks


def _cuts_sdr() -> list:
    from py_mortality import figures
    return ([{"k": "h3", "text": "All causes"}] + figblock("fig10", figures.fig10)
            + [{"k": "h3", "text": "Excluding COVID-19"}]
            + figblock("fig11", figures.fig11)
            + [{"k": "h3", "text": "Including vs excluding"}]
            + figblock("fig12", figures.fig12))


def _cuts_trend() -> list:
    from py_mortality import figures
    return (figblock("fig14", figures.fig14,
                     caption="Doctor-certified SDR vs its own 2015–19 trend; "
                             "segments sum to the printed label.")
            + [{"k": "md", "text": ("- Dementia then cancer were 2025's most "
                                    "favourable contributors; cardio and ‘other’ "
                                    "the drags\n- Respiratory's contribution "
                                    "shrank to almost nil (adverse flu season)")},
               {"k": "expander", "title": "Contribution matrix (% of fitted trend)",
                "blocks": [table_block(analysis.fig14_contributions(), "")]}])


def _cuts_covid() -> list:
    lc = analysis.leading_causes()
    cov = lc[lc.cause.str.startswith("COVID")].iloc[0]
    cw = load.covid_weekly()
    blocks = [{"k": "metrics", "items": [
        {"label": "2025 vs prediction, as printed in the deck", "value": "−55%",
         "delta": "1,745 actual vs 3,882 predicted — the deck’s vintage, quoted not recomputed", "good": True},
        {"label": "Share of all deaths", "value": f"{cov['pct']:.1f}%",
         "delta": "2024: 2.1%"},
        {"label": "Leading causes rank", "value": "outside top 20",
         "delta": "first time since 2021"}]}]
    blocks += [{"k": "linechart", "height": 360, "x": "week_ending",
                "rows": frame(cw, index=False),
                "series": [{"key": k, "name": k}
                           for k in ("from_covid", "pred_2024", "pred_2025")]}]
    blocks += vault(wb.age_from_with, "age_from_with",
                    caption="Age mix, deaths due to vs with (2024 — the workbook "
                            "block's coverage).")
    blocks += [{"k": "h3", "text":
                "Deaths with vs from COVID-19 (workbook detail 2022–23)"},
               table_block(extras.covid_comortality(), "", rnd=1)]
    return blocks


def _cuts_resp() -> list:
    from py_mortality import figures
    blocks = figblock("resp", figures.resp_stack)
    blocks += vault(wb.flu_seasons, "flu_seasons",
                    caption="Weekly flu SDR by season (2025 bold).")
    blocks += [{"k": "h3", "text":
                "Cause correlations (weekly SDRs) — respiratory substitution "
                "evidence"}, _corr_figure()]
    return blocks


def _corr_figure():
    """app.corr_heatmap's figure, redrawn the same way (RdBu_r, −1…1, labelled)."""
    corr = extras.cause_correlations()
    fig = plt.figure(figsize=(7.5, 6))
    ax = fig.add_subplot(111)
    ax.imshow(corr.values, cmap="RdBu_r", vmin=-1, vmax=1)
    labels = [CAUSE_LABELS.get(c, c) for c in corr.columns]
    ax.set_xticks(range(len(labels)), labels, rotation=45, ha="right", fontsize=8)
    ax.set_yticks(range(len(labels)), labels, fontsize=8)
    for i in range(len(corr)):
        for j in range(len(corr)):
            ax.text(j, i, f"{corr.values[i, j]:.2f}", ha="center", va="center",
                    fontsize=7)
    fig.tight_layout()
    return img("cause_correlations", fig)


def _cuts_quality() -> list:
    blocks = [{"k": "h3", "text": "Coroner-referred share of all deaths"},
              img("coroner_share", wb.coroner_share()[0])]
    split = extras.ibnr_split().head(19)
    blocks += [{"k": "h3", "text":
                "IBNR development factors — doctor-certified vs coroner "
                "(first 19 dev weeks)"},
               {"k": "linechart", "height": 300, "x": "dev_week",
                "rows": [{"dev_week": i, "doc_certified": jsonable(r.doc_certified),
                          "coroner": jsonable(r.coroner)}
                         for i, r in split.reset_index().iterrows()],
                "series": [{"key": "doc_certified", "name": "Doctor-certified"},
                           {"key": "coroner", "name": "Coroner-referred"}]},
               {"k": "caption",
                "text": "Coroner deaths report slower but larger — longer "
                        "certification delays."},
               {"k": "h3", "text": "Outlier weeks 2025 (largest deviations)"}]
    o = extras.outlier_scan()[["week_ending", "actual", "predicted", "pct_dev",
                               "outside_pi"]].round(1)
    blocks += [{"k": "table", "rows": frame(o, index=False)}]
    return blocks


def build_cuts() -> dict:
    branches = {
        "Cause of death": _cuts_cause_of_death, "Age & sex": _cuts_age_sex,
        "Time (seasonality)": _cuts_time, "Standardised death rates": _cuts_sdr,
        "Trend contribution": _cuts_trend, "COVID-19 (with vs from)": _cuts_covid,
        "Respiratory bundle": _cuts_resp, "Reporting & data quality": _cuts_quality,
    }
    return {"blocks": [{"k": "branches", "label": "Cut the data by",
                        "options": CUT_OPTIONS,
                        "panels": [{"label": k, "blocks": f()}
                                   for k, f in branches.items()]}]}


# --------------------------------------------------------------------------
# 🧪 Cases  (app.py 455-602) — eight case studies off one selectbox
# --------------------------------------------------------------------------
CASE_OPTIONS = ["The two halves of 2025", "The flu that filled the COVID hole",
                "The coroner drift",
                "Above trend, below 2019 — a tale of two baselines",
                "The summer wave that never came",
                "Dementia: Australia's biggest killer is still growing",
                "A decade of improvement, in deaths",
                "Cause correlations & substitution"]


def _case_halves() -> list:
    wp = analysis.weekly_2025()
    return [{"k": "md", "text": ("Total excess was only **+879 (+0.5%)** — but "
                                 "under the surface H1 ran **−2,086 below** "
                                 "prediction and H2 **+3,023 above**. Which causes "
                                 "flipped the year?")},
            *vault(wb.h1h2_by_cause, "h1h2_by_cause"),
            {"k": "linechart", "height": 260, "x": "week_ending", "zero_line": True,
             "rows": frame(wp, index=True),
             "series": [{"key": "cum_excess", "name": "cum_excess"}]},
            {"k": "md", "text": ("- Cancer’s ‘favourable’ −600 year hides −779 in "
                                 "H1 reversed by +169 in H2\n- Coroner +136 → +1,086 "
                                 "and ‘other unspecified’ +32 → +772 carry most of "
                                 "the flip\n- The running total bottomed around "
                                 "week 22 (−2,294) before climbing back to +937")}]


def _case_flu() -> list:
    wc = load.weekly_actual_counts()
    fd = wc[wc.cause == "Flu Only"].groupby("year")["count"].sum()
    return [{"k": "md", "text": ("2025's flu deaths (1,349) were **≈2.2× the "
                                 "2015–19 average** and peaked early (week 29). The "
                                 "good-news COVID story (−55% vs prediction, as the deck printed it) "
                                 "partly became a flu story.")},
            *vault(wb.flu_seasons, "flu_seasons_case"),
            {"k": "h3", "text": "Annual flu deaths"},
            chart("barchart", {"year": [int(y) for y in fd.index],
                               "count": jsonable(list(fd.values))}),
            {"k": "caption", "text": "2024 not in the weekly sheet; 2025 total from "
                                     "workbook 1,360 incl. IBNR."},
            {"k": "md", "text": ("- The respiratory stack (Cuts → Respiratory "
                                 "bundle) shows flu taking winter space that "
                                 "COVID vacated")}]


def _case_coroner() -> list:
    split = extras.ibnr_split().head(19)
    return [{"k": "metrics", "items": [
        {"label": "Coroner share 2025", "value": "13.0%", "delta": "decade high"},
        {"label": "Coroner excess", "value": "+1,222", "delta": "> the +879 total"},
        {"label": "Doctor-certified excess", "value": "−343",
         "delta": "below prediction for the first time"}]},
        img("coroner_share_case", wb.coroner_share()[0]),
        {"k": "md", "text": ("- Coroners decide manner of death where certification "
                             "is unclear — a rising share suggests more deaths "
                             "routed away from routine certification\n- Coroner IBNR "
                             "factors are slower and larger (Cuts → Reporting), so "
                             "recent coroner numbers carry the most revision "
                             "risk\n- Excluding coroner cases, doctor-certified 2025 "
                             "finished *below* prediction")},
        {"k": "h3", "text": "IBNR development: coroner lags doctor-certified"},
        {"k": "linechart", "height": 260, "x": "dev_week",
         "rows": [{"dev_week": i, "doc_certified": jsonable(r.doc_certified),
                   "coroner": jsonable(r.coroner)}
                  for i, r in split.reset_index().iterrows()],
         "series": [{"key": "doc_certified", "name": "Doctor-certified"},
                    {"key": "coroner", "name": "Coroner-referred"}]}]


def _case_baselines() -> list:
    ends = insights.cum_vs2019_facts()["ends"]
    s = pd.Series(ends, name="year-end % vs same weeks of 2019").round(1).to_frame()
    return [{"k": "md", "text": ("The deck says 2025 was **+4.9% above the 2015–19 "
                                 "trend** — yet versus raw 2019 it was **−4.2%**. "
                                 "Both true: the 2015–19 trend is a *rising* line, "
                                 "and 2019 itself sat below its own trend fit.")},
            *vault(wb.cum_sdr_vs2019, "cum_sdr_vs2019_case"),
            {"k": "table", "rows": [{"year": int(k),
                                     "year-end % vs same weeks of 2019": jsonable(v)}
                                    for k, v in ends.items()]},
            {"k": "md", "text": ("- 2025 tracked below 2019's pace all year (trough "
                                 "−6.5% at week 11)\n- 2022 was the only above-2019 "
                                 "pandemic year (+6.6%)\n- Framing changes: ‘still "
                                 "elevated vs trend’ vs ‘lowest since the pandemic "
                                 "trough’")}]


def _case_summer() -> list:
    cw = load.covid_weekly()
    sm = load.summary_monthly()
    cm = sm[sm.cause == "COVID"].set_index("month")["actual"].round(0)
    return [{"k": "linechart", "height": 360, "x": "week_ending",
             "rows": frame(cw, index=False),
             "series": [{"key": k, "name": k}
                        for k in ("from_covid", "pred_2024", "pred_2025")]},
            {"k": "h3", "text": "Monthly COVID deaths 2025"},
            chart("barchart", {"month": jsonable(list(cm.index)),
                               "actual": jsonable(list(cm.values))}),
            {"k": "md", "text": ("- The first time since 2021–22 with **no Dec–Feb "
                                 "wave**\n- The baseline assumed two waves like 2024 "
                                 "— the deck’s COVID prediction (3,882) became the single "
                                 "biggest source of the year's predicted excess\n- "
                                 "Whether flu's early peak displaced COVID "
                                 "testing/coding is an open question worth "
                                 "watching")}]


def _case_dementia() -> list:
    ann = analysis.annual_sdr_frame().astype(float)
    fig = plt.figure(figsize=(8, 4))
    ax = fig.add_subplot(111)
    ax.plot(ann.index, ann["Dementia"], marker="o", color="#ED7D31")
    ax.set_title("Dementia annual SDR, 2015–2025", loc="left")
    ax.set_ylabel("SDR per 100,000")
    fig.tight_layout()
    f14 = analysis.fig14_contributions()
    return [img("dementia_sdr", fig),
            {"k": "md", "text": ("- Dementia is the **#1 cause of death** (9.9% "
                                 "provisional share) and its SDR is **+7.2% since "
                                 "2015** — the decade's biggest deteriorating "
                                 "disease\n- Its 2025 excess (−290) was "
                                 "‘favourable’ — it only *decelerated*; the "
                                 "underlying level keeps climbing\n- Fig 14: its "
                                 "contribution to the deviation is deeply favourable "
                                 "— meaning non-dementia causes account for the "
                                 "whole above-trend gap")},
            {"k": "expander", "title": "Dementia in Fig 14 contributions",
             "blocks": [table_block(f14[["Dementia", "All causes"]], "")]}]


def _case_decade() -> list:
    return [{"k": "md", "text": ("Standardised rates aren't intuitive — convert "
                                 "them to deaths. If each cause's 2015 "
                                 "age-standardised rate had persisted through 2025:")},
            *vault(wb.improvement_counterfactual, "improvement_counterfactual"),
            table_block(extras.improvement_rates().round(2), "", rnd=None),
            {"k": "caption", "text": ("Approximation via the standard-population "
                                      "effective population (deaths ÷ SDR); see "
                                      "README caveats.")}]


def _case_corr() -> list:
    corr = extras.cause_correlations()
    pairs = extras.top_correlations(corr, 8)
    return [_corr_figure(),
            chart("barchart", {f"{a} × {b}": jsonable(v) for a, b, v in pairs}),
            {"k": "md", "text": ("- Heart × Vascular +0.94, Cancer × Vascular +0.88: "
                                 "shared seasonal/co-morbid behaviour (deck p19 "
                                 "'strong correlations' quantified)\n- Flu ↔ PNE ↔ "
                                 "Lower-resp stay tightly linked; the 2025 flu wave "
                                 "rode their common seasonal pattern while COVID's "
                                 "independent signal collapsed to noise")}]


def build_cases() -> dict:
    branches = {"The two halves of 2025": _case_halves,
                "The flu that filled the COVID hole": _case_flu,
                "The coroner drift": _case_coroner,
                "Above trend, below 2019 — a tale of two baselines": _case_baselines,
                "The summer wave that never came": _case_summer,
                "Dementia: Australia's biggest killer is still growing":
                    _case_dementia,
                "A decade of improvement, in deaths": _case_decade,
                "Cause correlations & substitution": _case_corr}
    return {"blocks": [{"k": "branches", "label": "Pick a case study",
                        "options": CASE_OPTIONS, "control": "select",
                        "panels": [{"label": k, "blocks": f()}
                                   for k, f in branches.items()]}]}


# --------------------------------------------------------------------------
# 🔬 Lab  (app.py 605-751) — the free-form builder, rebuilt on exported frames
# --------------------------------------------------------------------------
LABS = [("Weekly deaths by cause (counts, 2015–25)", "weekly_counts"),
        ("Weekly SDR by cause (reconstructed, 2015–25)", "weekly_sdr"),
        ("2025 weekly: actual vs predicted vs 95% band", "weekly_2025"),
        ("Monthly deaths by cause (2025)", "monthly_counts"),
        ("Monthly excess by cause (2025)", "monthly_excess"),
        ("Weekly deaths by age & sex (2025)", "agesex"),
        ("Annual deaths by cause (2015–25)", "annual_counts"),
        ("Annual SDR by cause (2015–25)", "annual_sdr"),
        ("Cumulative all-cause SDR vs 2019 (%)", "cum2019"),
        ("IBNR development factors", "ibnr"),
        ("With/from COVID (annual)", "cocovid")]
KIND = {"weekly_counts": "weekly", "weekly_sdr": "weekly", "weekly_2025": "weekly",
        "agesex": "weekly", "monthly_counts": "monthly", "monthly_excess": "monthly",
        "annual_counts": "annual", "annual_sdr": "annual", "cum2019": "annual",
        "cocovid": "annual", "ibnr": "other"}


def _iso_sunday(year: int, week: int) -> str:
    """The Sunday that ends ISO week `week` of `year` — the app indexes weekly
    frames by week-ending date, and the monthly/annual transforms resample on it."""
    import datetime as dt
    try:
        return dt.date.fromisocalendar(int(year), int(week), 7).isoformat()
    except ValueError:                              # a 53rd week that ISO omits
        return f"{int(year)}-W{int(week)}"


def _lab_frames(cards=None) -> dict:
    # cards = first-party card results from export_control.LAST_CARDS: the
    # Lab charts the SAME computed frames every other page renders — a
    # dataset is never computed twice. Direct mirror calls remain as fallback.
    cards = cards or {}

    def src(key, fn):
        v = cards.get(key)
        return fn() if v is None else v

    wc = src("weekly_actuals", load.weekly_actual_counts)
    out = {}
    pw = wc.pivot_table(index=["year", "week"], columns="cause", values="count",
                        aggfunc="sum")
    out["weekly_counts"] = ("week_ending",
                            [_iso_sunday(y, w) for y, w in pw.index],
                            [str(c) for c in pw.columns],
                            jsonable(pw.values.tolist()))
    ws = src("weekly_sdr_causes", analysis.weekly_sdr_causes).set_index(["year", "week"])
    out["weekly_sdr"] = ("week_ending", [_iso_sunday(y, w) for y, w in ws.index],
                         [str(c) for c in ws.columns], jsonable(ws.values.tolist()))
    wp = src("weekly_2025", analysis.weekly_2025)
    out["weekly_2025"] = ("week_ending",
                          [d.strftime("%Y-%m-%d") if hasattr(d, "strftime") else str(d)
                           for d in wp["week_ending"]],
                          ["actual", "predicted", "pred_low", "pred_high", "ma9",
                           "cum_excess"],
                          jsonable(wp[["actual", "predicted", "pred_low", "pred_high",
                                       "ma9", "cum_excess"]].values.tolist()))
    sm = src("summary_monthly", load.summary_monthly)
    for key, val in (("monthly_counts", "actual"), ("monthly_excess", "excess")):
        p = sm.pivot_table(index="month", columns="cause", values=val, aggfunc="sum")
        out[key] = ("month", [str(i) for i in p.index], [str(c) for c in p.columns],
                    jsonable(p.values.tolist()))
    ax = src("agesex_weekly", load.agesex_weekly).pivot_table(index="week_ending",
                                          columns=["sex", "age_group"],
                                          values="count", aggfunc="sum")
    ax.columns = [f"{s} {a}" for s, a in ax.columns]
    out["agesex"] = ("week_ending", [d.strftime("%Y-%m-%d") for d in ax.index],
                     [str(c) for c in ax.columns], jsonable(ax.values.tolist()))
    pa = wc.pivot_table(index="year", columns="cause", values="count", aggfunc="sum")
    out["annual_counts"] = ("year", [str(i) for i in pa.index],
                            [str(c) for c in pa.columns], jsonable(pa.values.tolist()))
    ann = src("annual_sdr", analysis.annual_sdr_frame).astype(float)
    out["annual_sdr"] = ("year", [str(i) for i in ann.index],
                         [str(c) for c in ann.columns], jsonable(ann.values.tolist()))
    rel = src("cum2019", lambda: wb.cum_sdr_vs2019()[1])
    out["cum2019"] = ("week", [str(i) for i in rel.index], [str(c) for c in rel.columns],
                      jsonable(rel.values.tolist()))
    sp = src("ibnr_split", extras.ibnr_split)
    out["ibnr"] = ("dev_week", [str(i) for i in sp.index],
                   [str(c) for c in sp.columns], jsonable(sp.values.tolist()))
    cc = src("cocovid", extras.covid_comortality)
    out["cocovid"] = ("year", [str(i) for i in cc.index], [str(c) for c in cc.columns],
                      jsonable(cc.values.tolist()))
    return out


def build_lab(cards=None) -> dict:
    return {"blocks": [
        {"k": "md", "text": ("Build your own views: pick a dataset, filter, "
                             "transform, chart it — then stack panels in any "
                             "combination. Panels are independent.")},
        {"k": "lab", "labels": [[a, b] for a, b in LABS], "kind": KIND,
         "transforms": ["raw", "9-wk MA", "monthly", "annual"],
         "charts": ["line", "area", "bar"],
         "cause_labels": CAUSE_LABELS,
         "datasets": {k: {"index": v[0], "rows": v[1], "columns": v[2], "values": v[3]}
                      for k, v in _lab_frames(cards).items()}}]}


# --------------------------------------------------------------------------
# 📖 Terminology  (app.py 780-898) — the searchable glossary
# --------------------------------------------------------------------------
GLOSSARY = [
    ("Actual deaths (occurrence basis)",
     "Deaths registered by the ABS attributed to the week in which the death "
     "**occurred** (not when it was registered). The 2025 figures add the IBNR "
     "adjustment to the published counts, giving **188,300** for the year (deck "
     "rounding)."),
    ("IBNR (incomplete notification of registrations)",
     "Deaths take weeks to be registered, so the most recent counts are "
     "systematically too low. The workbook estimates weekly **development factors** "
     "and multiplies them through: e.g. a death week with 8 weeks of lag gets "
     "×1.021 if doctor-certified, ×1.077 if coroner-referred (coroner cases "
     "register later). “Actual incl. IBNR” = published count × factor."),
    ("Dev week",
     "In the IBNR grid, the number of weeks between a death's occurrence week and "
     "the estimate. Development factors rise toward 1.0 as dev week grows — "
     "registration completeness takes months, and longer for coroner cases."),
    ("Predicted deaths / the baseline",
     "What the model expected 2025 to look like *if pre-pandemic patterns "
     "continued*. Method: per cause, a straight line (OLS) fitted to 2015–2019 "
     "age-standardised rates, extended to 2025, then reshaped to the typical "
     "within-year pattern via seasonality weights (weekly predicted = annual × "
     "seasonality ÷ 52; the weekly weights sum to 52). It is a counterfactual, not "
     "a forecast: the deck’s COVID prediction of 3,882 assumed 2024's two-wave shape "
     "repeated — its actual was 1,745, the year's single biggest forecast miss. The deck's "
     "2025 predicted total: **187,400**."),
    ("Excess deaths",
     "Actual − predicted. Positive = more deaths than the model expected; negative "
     "(a *deficit*) = fewer. 2025: **+900 rounded** (+0.5% of prediction), which "
     "does **not** mean “avoidable deaths” — it is a comparison to a statistical "
     "baseline. Deck rounding: totals to the nearest 100, causes to the nearest 10."),
    ("Cumulative excess",
     "The running total of weekly excess from week 1 to the current week — “so far "
     "this year we have X more (or fewer) deaths than predicted”. 2025's cumulative "
     "line fell to **−2,294** around week 22 (the year was tracking well below "
     "prediction), crossed zero in August, and finished near **+937** — a tale of "
     "two halves."),
    ("95% likely range (prediction interval)",
     "The uncertainty band around weekly predictions (the `pred_low` / `pred_high` "
     "lines) — where weekly totals normally land by chance. At the annual scale it "
     "is about **±10,700 deaths**."),
    ("“No statistically significant excess”",
     "The year's cumulative excess (+900) sits far inside the 95% likely range "
     "(±10,700), so 2025 mortality was not unusually high in a way that exceeds "
     "normal model noise — even though the *mix* of causes shifted a lot (flu up, "
     "COVID down)."),
    ("SDR (standardised death rate)",
     "Deaths per **100,000** standard population per year, reweighted to the **2001 Australian "
     "standard population** so that population growth and ageing don't distort "
     "comparisons over time. Weekly SDRs sum to the annual figure. 2025 all-cause: "
     "491.7 per 100,000; the 2015 figure was 553.5."),
    ("2015–19 trend line",
     "A straight line fitted (OLS) to each cause's 2015–2019 SDRs and extended to "
     "2025 — the “what was already trending up/down before the pandemic” reference. "
     "Fig 14 measures each cause's deviation from *its own* trend line."),
    ("“Vs baseline” vs “vs trend” vs “vs 2019”",
     "Three honest answers to “was 2025 high?”: **+0.5%** vs the 2025 prediction "
     "(baseline), **+4.9%** vs the 2015–19 trend line, and **−4.2%** vs raw 2019's "
     "actual pace (cumulative). They differ because the trend line is rising while "
     "2019's level sat below its own trend."),
    ("Seasonality weights",
     "Each cause's weekly curve describing how its annual deaths distribute over "
     "the year (flu spikes in winter etc.). Weights sum to 52; predicted weekly = "
     "annual predicted × weight ÷ 52."),
    ("ISO week / week ending",
     "ABS weeks end on **Sunday**; 2025 week 1 ended 2025-01-05. Chart x-axes use "
     "the week-ending date or the ISO week number."),
    ("9-week moving average (MA9)",
     "Centred moving average over ±4 weeks — smooths registration noise so the true "
     "trend of the weekly counts is visible (the green line on Fig 6)."),
    ("Doctor-certified vs coroner-referred",
     "How a death entered the statistics. Doctor-certified (~87% of deaths) are "
     "expected deaths signed off by a treating doctor; coroner-referred (~13% in "
     "2025 — the decade's high) cover unclear, drug-related or violent deaths and "
     "carry larger, slower IBNR factors. The workbook tracks coroner cases as its "
     "own “cause”."),
    ("Favourable / adverse",
     "Deck language. Favourable = deaths ran *below* prediction or trend (negative "
     "excess); adverse = above."),
    ("H1 / H2",
     "First and second halves of the year (weeks 1–26 / 27–52). 2025: H1 excess "
     "**−2,086**, H2 **+3,023** — the whole year's story is in the flip."),
    ("Cumulative SDR vs same weeks of 2019",
     "Running sum of the year's weekly SDRs ÷ 2019's running sum for the same "
     "weeks, − 1. Shows whether the year tracks hotter or cooler than raw 2019: "
     "2025 ran below all year (trough −6.5% at week 11) and closed **−4.2%**."),
    ("Leading causes",
     "The largest causes of death by share of all deaths (2025: dementia 9.9% "
     "first). COVID-19 fell out of the top 20 for the first time since 2021."),
]


def build_terminology() -> dict:
    return {"blocks": [
        {"k": "h2", "text": "Searchable glossary"},
        {"k": "caption", "text": ("Plain-English definitions of every term used in "
                                  "this app — including how each number is "
                                  "calculated and its 2025 value.")},
        {"k": "glossary", "terms": [[t, d] for t, d in GLOSSARY],
         "placeholder": "e.g. prediction, excess, IBNR, SDR, cumulative, coroner…",
         "nomatch": "No matches — try “excess”, “IBNR”, “trend”, “SDR” or "
                    "“seasonality”."}]}
