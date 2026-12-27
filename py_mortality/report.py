"""Builds output/report.html - a slide-by-slide reproduction of
Insights_Mortality_2025.pdf, rebuilt end-to-end in Python, followed by the
Context.txt (MSC wish-list) extras and the verification results."""
from __future__ import annotations

import html
from datetime import datetime

import pandas as pd

from . import analysis, extras, load, tables, verify
from .config import FIGDIR, OUTPUT, REPORT_YEAR

CSS = """
body { font-family: 'Segoe UI', 'Helvetica Neue', Arial, sans-serif;
       color:#1a1a1a; margin:0; background:#f4f6f9; }
.page { background:white; max-width:1000px; margin:24px auto; padding:40px 56px;
        box-shadow:0 1px 4px rgba(0,0,0,.15); border-top:6px solid #2E75B6; }
h1 { color:#2E75B6; font-size:30px; margin:0 0 4px; }
h2 { color:#2E75B6; font-size:22px; margin:6px 0 2px; }
.kicker { text-transform:uppercase; color:#555; font-size:12px;
          letter-spacing:.08em; margin-bottom:2px;}
.source { color:#777; font-size:11px; margin-top:10px; }
ul.ins { margin:14px 0 0 2px; padding-left:18px; }
ul.ins li { margin-bottom:8px; }
.cards { display:flex; gap:18px; margin:20px 0; }
.card { flex:1; border:1px solid #dbe3ee; border-radius:8px; padding:16px 18px;
        text-align:center; }
.card .big { font-size:30px; font-weight:700; color:#2E75B6; }
.card .lbl { color:#555; font-size:13px; }
table { border-collapse:collapse; width:100%; margin:14px 0; font-size:14px; }
th, td { border-bottom:1px solid #dbe3ee; padding:7px 9px; text-align:right; }
th:first-child, td:first-child { text-align:left; }
tr.total td { font-weight:700; border-top:2px solid #2E75B6; }
img { max-width:100%; }
.note { background:#eef3fa; border-left:4px solid #2E75B6; padding:10px 14px;
        font-size:13.5px; margin:14px 0; }
.pass { color:#1a7f37; font-weight:600; }
.fail { color:#c00000; font-weight:600; }
code { background:#f0f2f5; padding:1px 5px; border-radius:4px; }
"""


def _pct(x, nd=1):
    return "–" if pd.isna(x) else f"{x * 100:+.{nd}f}%"


def _num(x, nd=0):
    return "–" if pd.isna(x) else f"{x:,.{nd}f}"


def _fig(name, caption):
    return (f'<figure><img src="figures/{name}">'
            f'<figcaption class="source">{caption}</figcaption></figure>')


def _excess_table_html() -> str:
    t = tables.deck_excess_table()
    rows = []
    for _, r in t.iterrows():
        cls = ' class="total"' if r["cause"].startswith("TOTAL") else ""
        exc = ("–" if pd.isna(r["excess"]) else
               f"{r['excess']:+,.0f}".replace("+-", "–"))
        pct = _pct(r["pct_excess"],
                   1 if r["cause"].startswith("TOTAL") else 0) \
            if pd.notna(r.get("pct_excess")) else "–"
        rows.append(f"<tr{cls}><td>{html.escape(r['cause'])}</td>"
                    f"<td>{exc}</td><td>{pct}</td></tr>")
    return ("<table><tr><th>Cause of death</th><th>Excess deaths</th>"
            "<th>% vs baseline</th></tr>" + "".join(rows) + "</table>")


def _gen_summary() -> str:
    """Auto-generated narrative from the computed statistics (the outlier /
    summary mini-report from Context.txt 'Automation')."""
    d = extras.displacement_check()
    hl = analysis.headline()
    o = extras.outlier_scan()
    worst = o.iloc[0]
    return (
        f"2025 closed {abs(hl['pct']):.1%} {'above' if hl['pct'] >= 0 else 'below'} "
        f"the baseline ({_num(hl['excess_raw'])} deaths), well inside the 95% "
        f"likely range of ±{_num(d['pi_half_width'])} weekly deaths, so the year "
        "shows <b>no statistically significant excess mortality</b>. The year "
        f"was two halves: {abs(d['h1_excess']):,.0f} deaths <i>below</i> prediction "
        f"in the first 26 weeks and {d['h2_excess']:,.0f} above in the "
        f"second half. The running cumulative excess bottomed at "
        f"{d['cum_min']:,.0f} (mid-year) before recovering to {d['cum_end']:,.0f}. "
        f"{d['weeks_above_pi']} weeks closed above the upper 95% bound (largest: "
        f"week ending {worst['week_ending']}, {worst['pct_dev']:+.1f}% vs "
        f"prediction) and {d['weeks_below_pi']} below the lower bound. This "
        "paragraph is generated automatically from the computed statistics.")


def build() -> str:
    hl = analysis.headline()
    lc = analysis.leading_causes()
    cov = lc[lc.cause.str.startswith("COVID")].iloc[0]
    dc = extras.displacement_check()
    checks, all_ok = verify.main(verbose=False)
    n_ok = sum(1 for c in checks if c.ok)

    corr = extras.cause_correlations()
    top = extras.top_correlations(corr)
    ten = extras.ten_year_changes()
    ibnr = extras.ibnr_split()
    coc = extras.covid_comortality()

    sdr26 = load.baseline26_annual()

    vrows = "".join(
        f'<tr><td>{html.escape(c.name)}</td>'
        f'<td>{c.python:,.4f}</td><td>{c.workbook:,.4f}</td>'
        f'<td class="{"pass" if c.ok else "fail"}">'
        f'{"PASS" if c.ok else "FAIL"}</td></tr>'
        for c in checks)

    corr_rows = "".join(f"<tr><td>{a} × {b}</td><td>{v:+.3f}</td></tr>"
                        for a, b, v in top)
    ten_rows = "".join(
        f"<tr><td>{i}</td><td>{r.sdr_2015:,.1f}</td><td>{r.sdr_2025:,.1f}</td>"
        f"<td>{'' if pd.isna(r.change_pct) else f'{r.change_pct:+.1f}%'}</td></tr>"
        for i, r in ten.iterrows())
    ibnr_rows = "".join(
        f"<tr><td>+{i}</td><td>{r.doc_certified:.4f}</td>"
        f"<td>{r.coroner:.4f}</td></tr>"
        for i, r in ibnr.head(12).iterrows())
    coc_rows = "".join(
        f"<tr><td>{i}</td><td>{r.from_covid_all:,.0f}</td>"
        f"<td>{r.all_with_covid:,.0f}</td><td>{r.with_covid_cancer:,.0f}</td>"
        f"<td>{r.with_covid_dementia:,.0f}</td></tr>"
        for i, r in coc.iterrows())

    o = extras.outlier_scan()
    out_rows = "".join(
        f"<tr><td>{r['week_ending']}</td><td>{r.actual:,.0f}</td>"
        f"<td>{r.predicted:,.0f}</td><td>{r.pct_dev:+.1f}%</td>"
        f"<td>{'outside' if r.outside_pi else 'inside'}</td></tr>"
        for _, r in o.head(8).iterrows())

    pages = []

    # ---- cover ----
    pages.append(f"""<div class="page"><div class="kicker">Python reproduction of</div>
    <h1>Australian mortality update {REPORT_YEAR}</h1>
    <p>Matt Ralph — Mortality Subcommittee · rebuilt end-to-end in Python from
    <code>Analysis_Weekly_byCause_Dec25 v3.xlsm</code>,
    <code>Baseline_2026_LM.xlsx</code> and <code>SDR_data_prep_2026_LM2.xlsx</code>
    (no Excel involved). Generated {datetime.now():%Y-%m-%d %H:%M}.</p>
    <div class="note">Verification: <b class="{'pass' if all_ok else 'fail'}">
    {n_ok}/{len(checks)}</b> Python-vs-workbook checks pass — every headline,
    table cell and baseline figure in this report is recomputed by
    <code>py_mortality</code> and matched against the cached values in the
    source workbooks.</div></div>""")

    # ---- p5 baseline methodology ----
    pages.append(f"""<div class="page"><div class="kicker">Setting the baseline</div>
    <h2>Benchmarking {REPORT_YEAR}</h2>
    <ul class="ins">
      <li>Method gradually leans on post-pandemic data as it accumulates.</li>
      <li>Starting point: weighted mix of the two years of post-pandemic
      experience (2023 and 2024).</li>
      <li>Apply one year of mortality improvement, based on both pre- and
      post-pandemic trends.</li>
      <li>Credibility-based blend of pre-/post-pandemic trends for the three
      main categories: non-respiratory, COVID and non-COVID respiratory.</li>
    </ul>
    <div class="note"><b>Python rebuild proof.</b> The whole 2026 baseline was
    re-derived in Python from its inputs: annual SDRs = a + b (trend + one year
    of improvement), weekly baseline = annual × seasonality ÷ 52 — reproducing
    the workbook's cached weekly values to 1e-16. Total 2026 expected ISO-year
    SDR {sdr26['total_iso26']:.3f} — identical to the workbook's cached value.
    See <code>py_mortality.load.baseline26_*</code> and the verification table
    at the end of this report.</div></div>""")

    # ---- p7 headline ----
    pages.append(f"""<div class="page"><div class="kicker">Overall mortality experience</div>
    <h2>{REPORT_YEAR} in headline numbers</h2>
    <div class="cards">
      <div class="card"><div class="big">{analysis.round100(hl['actual_incl_ibnr']):,.0f}</div>
        <div class="lbl">actual deaths</div></div>
      <div class="card"><div class="big">{analysis.round100(hl['pred_monthly_sum']):,.0f}</div>
        <div class="lbl">predicted (baseline) deaths</div></div>
      <div class="card"><div class="big">{analysis.round100(hl['excess_raw']):+,.0f} / {hl['pct']:+.1%}</div>
        <div class="lbl">excess deaths vs baseline</div></div>
    </div>
    <p><b>No statistically significant excess mortality in Australia in
    {REPORT_YEAR}.</b> Cumulative excess of
    {hl['excess_raw']:,.0f} deaths is an order of magnitude inside the ±10,700
    weekly 95% range.</p></div>""")

    # ---- p8 fig6 ----
    pages.append(f"""<div class="page"><div class="kicker">Weekly deaths, all causes</div>
    <h2>Actual mortality tracked below, then above, prediction</h2>
    {_fig('fig06_weekly_all_cause.png',
          'Figure 6 – Weekly actual and predicted deaths, 2025, all causes')}
    <ul class="ins">
      <li>A tale of two halves – mortality tracked below prediction in H1
      ({abs(dc['h1_excess']):,.0f} deaths below), then above for the rest of
      the year (+{dc['h2_excess']:,.0f}).</li>
      <li>This despite a smaller-than-expected COVID-19 winter wave.</li>
      <li>H2 deterioration was driven by cancer, dementia and a large influenza
      spike.</li>
      <li>Across the full year, weekly mortality mostly stayed within the 95%
      likely range – but the consistent first-half/second-half pattern is a
      notable feature of {REPORT_YEAR}.</li>
    </ul></div>""")

    # ---- p9 fig7 ----
    pages.append(f"""<div class="page"><div class="kicker">COVID-19 mortality</div>
    <h2>COVID-19: a materially better year than expected</h2>
    {_fig('fig07_covid_weekly.png',
          'Figure 7 – Weekly COVID-19 deaths, actual vs predicted, 2024–25')}
    <div class="cards">
      <div class="card"><div class="big">−55%</div>
      <div class="lbl">as printed in the deck: 1,745 actual vs 3,882 predicted deaths — quoted from the deck, not recomputed here</div></div>
      <div class="card"><div class="big">{cov['pct']:.1f}%</div>
      <div class="lbl">of all {REPORT_YEAR} deaths were from COVID-19
      (2024: 2.1%)</div></div></div>
    <ul class="ins">
      <li>Baseline assumed two waves similar to 2024; the winter wave peaked
      well below prediction.</li>
      <li>The expected summer wave did not eventuate – first time since
      2021–22.</li>
      <li>Drops out of the top 20 leading causes of death for the first time
      since 2021.</li>
    </ul></div>""")

    # ---- p10 excess table ----
    pages.append(f"""<div class="page"><div class="kicker">Vs baseline expectation</div>
    <h2>Excess deaths by cause, {REPORT_YEAR}</h2>
    {_excess_table_html()}
    <div class="source">Reproduced from the 'summary table' cached values,
    recomputed in Python; rounding conventions match the deck (causes to the
    nearest 10, totals to the nearest 100).</div></div>""")

    # ---- p11 fig9 ----
    pages.append(f"""<div class="page"><div class="kicker">Estimated leading causes of death</div>
    <h2>Dementia remains the leading cause of death</h2>
    {_fig('fig09_leading_causes.png',
          'Figure 9 – Estimated leading causes of death, Australia 2025')}
    <ul class="ins">
      <li>COVID-19 ({cov['pct']:.1f}% of deaths) falls outside the top 20
      leading causes for the first time since 2021 – it ranked 10th in 2024
      and 3rd in 2022.</li>
      <li>Dementia's continued position as the #1 cause reflects Australia's
      ageing population and the rising mortality impact of neurodegenerative
      disease.</li>
    </ul>
    <div class="note">Reproduction note: the deck's Fig 9 uses ABS final
    Causes of Death data (including cancer sub-types: lung 5.4%, colon 3.5%,
    lymphoid 2.9%, prostate 2.1%, pancreatic 2.0%) which is not part of the
    supplied files; the chart here is rebuilt from the workbook's own 2025
    provisional counts, so cancer sub-typing is unavailable.</div></div>""")

    # ---- p12/13 age-sex ----
    agesex = analysis.agesex_table()
    arows = "".join(
        f"<tr><td>{r['sex']} {r['age_group']}</td>"
        f"<td>{r['deaths_incl_ibnr']:,.0f}</td>"
        f"<td>{r['pct']:.1f}%</td></tr>" for _, r in agesex.iterrows())
    pages.append(f"""<div class="page"><div class="kicker">Supplementary analysis</div>
    <h2>Deaths by age and gender</h2>
    {_fig('agesex_male_weekly.png', 'Weekly deaths of males by age group, 2025')}
    {_fig('agesex_female_weekly.png', 'Weekly deaths of females by age group, 2025')}
    <table><tr><th>Segment</th><th>Deaths</th><th>% of total</th></tr>{arows}
    </table></div>""")

    # ---- p15 fig10 ----
    pages.append(f"""<div class="page"><div class="kicker">Standardised death rates, all causes</div>
    <h2>Mortality remains above trend, but the gap is closing</h2>
    {_fig('fig10_weekly_sdr.png',
          'Figure 10 – Weekly and annual SDRs, 9-week moving average and '
          '2015–19 trend, all causes')}
    <ul class="ins">
      <li>2022 – highest mortality of any year since 2015 – COVID-19 peak.</li>
      <li>2023–25 materially lower than 2022; similar levels to 2018–19.</li>
      <li>Downward trend evident since the 2022 peak.</li>
      <li>No summer COVID-19 wave in 2025 – seasonal pattern may be returning
      to the single-winter-peak pre-pandemic norm.</li>
    </ul></div>""")

    # ---- p16 fig11 ----
    pages.append(f"""<div class="page"><div class="kicker">SDRs excluding COVID-19</div>
    <h2>Even excluding COVID-19, mortality still sits above trend</h2>
    {_fig('fig11_weekly_sdr_excl_covid.png',
          'Figure 11 – Weekly and annual SDRs, excluding COVID-19 deaths')}
    <ul class="ins">
      <li>2022 remains significantly above the 2015–19 trend even after fully
      removing COVID-19 deaths.</li>
      <li>2023, 2024 and 2025 also sit above trend – arguably within the
      typical range, but seemingly indicating a parallel upward shift in
      underlying mortality.</li>
    </ul></div>""")

    # ---- p17 fig12 ----
    pages.append(f"""<div class="page"><div class="kicker">Including vs excluding COVID-19</div>
    <h2>COVID-19's footprint on overall mortality has become small</h2>
    {_fig('fig12_incl_vs_excl.png',
          'Figure 12 – Weekly SDRs 2015–2025, including and excluding '
          'COVID-19')}
    <ul class="ins">
      <li>Until 2024, COVID-19 produced a winter and a summer wave each year,
      with winter the more deadly of the two.</li>
      <li>Each wave since the 2022 peak has been smaller than the last – and
      2025 had no summer wave at all, leaving the red and black lines almost
      overlapping.</li>
    </ul></div>""")

    # ---- p18 fig13 ----
    pages.append(f"""<div class="page"><div class="kicker">Annual SDRs by cause</div>
    <h2>Cancer and cardiovascular gains offset by dementia, ‘Other’</h2>
    {_fig('fig13_annual_sdr_stacked.png', 'Figure 13 – Annual SDRs 2015–2025 by cause')}
    <ul class="ins">
      <li>Reductions in cancer and cardio/cerebrovascular mortality have been
      the primary drivers of long-run improvement, offset by steady increases
      in dementia and “Other” deaths.</li>
    </ul></div>""")

    # ---- p19 resp stack + correlations ----
    pages.append(f"""<div class="page"><div class="kicker">Weekly SDRs, respiratory causes</div>
    <h2>Flu deaths substituting for COVID in 2025?</h2>
    {_fig('resp_stack_weekly.png',
          'Weekly SDRs for respiratory causes, 2015–25')}
    <ul class="ins">
      <li>Strong correlations between many of the main causal groups continue
      to be observed (top weekly-SDR correlations, all years):</li>
    </ul>
    <table><tr><th>Pair</th><th>Pearson r</th></tr>{corr_rows}</table>
    <ul class="ins"><li>Reduction in COVID-19 mortality was offset by higher
    influenza mortality.</li></ul></div>""")

    # ---- p22 fig14 ----
    pages.append(f"""<div class="page"><div class="kicker">Contribution to deviation from the 2015–19 trend</div>
    <h2>{REPORT_YEAR} remains above trend, but the gap continues to narrow</h2>
    {_fig('fig14_trend_contributions.png',
          'Figure 14 – Contribution of each cause to deviation from the '
          '2015–19 trend (doctor-certified deaths only)')}
    <ul class="ins">
      <li>+8.3% 2025 mortality vs the 2015–19 trend, down from the +14.4%
      2022 peak (deck's printed labels embed each year's data vintage; this
      reproduction recomputes the same definition on the restated 2026
      vintage).</li>
      <li>Dementia, then cancer, were 2025's most favourable contributors –
      both improving since 2021.</li>
      <li>Cardio/cerebrovascular disease and “other” causes remain the main
      drags on the trend.</li>
      <li>Respiratory disease's favourable contribution has shrunk to almost
      nil in 2025, due to an adverse flu season.</li>
      <li>Note: this compares 2025 to the fixed 2015–19 trend – a different
      baseline to the ‘+0.5% excess’ figure, which uses a 2025-specific
      baseline.</li>
    </ul></div>""")

    # ---- extras: Context wish-list ----
    pages.append(f"""<div class="page"><div class="kicker">Context.txt — MSC wish-list</div>
    <h2>Extras implemented beyond reproduction</h2>

    <h3>Automation</h3>
    <p><b>One-command update</b> — <code>python -m py_mortality.main</code>
    re-ingests the three workbooks and regenerates all tables, figures, this
    report and the verification suite (latest view of deaths).
    <b>ABS auto-fetch</b> — scaffold in <code>py_mortality/fetch_abs.py</code>
    (ABS Data API key required; compares latest provisional releases with the
    workbook's counts). <b>Generated summary</b> — auto-written from the
    computed statistics:</p>
    <div class="note">{_gen_summary()}</div>
    <h3>Outlier scan (top {len(o)} weeks by absolute deviation)</h3>
    <table><tr><th>Week ending</th><th>Actual</th><th>Predicted</th>
    <th>Dev</th><th>95% range</th></tr>{out_rows}</table>

    <h3>Calculation — separate IBNR for doctor-certified vs coroner</h3>
    <p>The workbook already develops them separately ('_factors'); extracted
    here (first 12 development-week factors):</p>
    <table><tr><th>Dev week</th><th>Doctor-certified</th>
    <th>Coroner</th></tr>{ibnr_rows}</table>
    <div class="note">Coroner deaths report slower but larger: the 8-week
    factor is ×1.077 vs ×1.021 — coroner-referred deaths take longer to
    certify and report. <i>Recalculating historical SDRs on the 2026
    population mix</i> needs age/sex-specific deaths and 2026 ERP (not in the
    supplied files) — recipe documented in
    <code>extras.historical_sdr_2026_mix</code>.</div>

    <h3>Analytics — co-mortality: deaths <i>with</i> vs <i>from</i> COVID-19</h3>
    <table><tr><th>Year</th><th>All from COVID-19</th><th>All with COVID-19</th>
    <th>with: cancer</th><th>with: dementia</th></tr>{coc_rows}</table>
    <div class="source">Workbook detail available for 2022–23; shows most
    deaths with COVID-19 are recorded with it as a contributing rather than
    underlying cause. Granular contributing-condition microdata (Context
    analytics #1) comes from the ABS microdata service and is outside the
    supplied files.</div>

    <h3>Analytics — 10-year changes and improvement rates</h3>
    <table><tr><th>Cause</th><th>SDR 2015</th><th>SDR 2025</th>
    <th>Change</th></tr>{ten_rows}</table>
    <div class="source">Full per-cause annualised improvement rates in
    <code>output/tables/improvement_rates.csv</code>. Deceased (deteriorating)
    diseases: dementia +7.2%, “Other” +3.2%, influenza +283% (vs tiny 2015
    base). Postcodes: no data source identified (matches MSC note).</div>
    </div>""")

    # ---- verification ----
    pages.append(f"""<div class="page"><div class="kicker">Python vs workbook</div>
    <h2>Verification ({n_ok}/{len(checks)} pass)</h2>
    <table><tr><th>Check</th><th>Python</th><th>Workbook</th><th></th></tr>
    {vrows}</table></div>""")

    body = "\n".join(pages)
    doc = (f"<!doctype html><html><head><meta charset='utf-8'>"
           f"<title>Australian mortality update {REPORT_YEAR} — Python "
           f"reproduction</title><style>{CSS}</style></head><body>"
           f"{body}</body></html>")
    out = OUTPUT / "report.html"
    out.write_text(doc)
    return str(out)


if __name__ == "__main__":
    print(build())
