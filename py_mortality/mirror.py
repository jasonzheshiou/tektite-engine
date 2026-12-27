"""The workbook mirror: the map between the three MSC workbooks and this app.

Design rule for everything in here — **the workbooks are the source of record and
the app is their reproduction**. This module does not recompute anything; it answers
three questions and nothing else:

* ``inventory`` / ``walk`` — what tabs does this workbook have, in what order,
  which are hidden, how big, does a chart live on it (the Excel user's view).
* ``load_map`` — for every tab, is there a live Python twin, and where does that
  twin appear in the app (``data/bridge_map.csv``, one row per tab).
* ``twin`` — what the app actually produces from that tab, by calling the very
  function the app's own tabs call, so a mirror panel and a Cuts panel can never
  disagree.

Nothing here invents a range or a relationship: every ``python_fn`` in the map was
scanned out of this package (``scan_code``), and a tab with no reader says so.

``scripts/mirror_contract.py`` enforces that the map and the code agree.
"""
from __future__ import annotations

import csv
import datetime as dt
import functools
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from . import wbio
from .config import ANALYSIS_WB, BASELINE_WB, SDRPREP_WB

ROOT = Path(__file__).resolve().parent.parent
MAP_CSV = ROOT / "data" / "bridge_map.csv"

#: Mirror key -> the workbook it names, plus the one-line story the tab strip needs.
WORKBOOKS = {
    "Analysis": {
        "file": "Analysis_Weekly_byCause_Dec25 v3.xlsm",
        "role": "weekly deaths by cause, IBNR development, the deck's own tables",
        "attr": "ANALYSIS",
    },
    "Baseline": {
        "file": "Baseline_2026_LM.xlsx",
        "role": "trend fits, seasonality weights and the 2026 baseline build",
        "attr": "BASELINE",
    },
    "SDR prep": {
        "file": "SDR_data_prep_2026_LM2.xlsx",
        "role": "per-cause seasonality sheets that produce the weekly SDR grid",
        "attr": "SDRPREP",
    },
}

#: The six states a tab can be in. ``kind`` in the map is always one of these.
KINDS = {
    "live": "read by the Python code and shown by an app tab",
    "excel_input": "an input the workbook's own formulas use; Python reads its "
                   "output elsewhere, not this tab",
    "deck_print": "a sheet laid out to be pasted into the deck; its numbers are "
                  "rebuilt by Python from the tabs feeding it",
    "reference": "notes, commentary or a lookup with no calculation to reproduce",
    "separator": "an Excel section divider (the ‘>>’ tabs), not a data sheet",
}

#: Excel section dividers end with ">>"; a name starting with "<<" is a note sheet.
SEPARATOR_HINT = re.compile(r"^(?!<<).+>>$")


# ---------------------------------------------------------------------------
# where the workbooks are right now (uploads change these at runtime)
# ---------------------------------------------------------------------------
def path_for(key: str) -> Path:
    """The path the app is currently reading for this mirror workbook.

    ``app.apply_source`` repoints ``load.ANALYSIS`` etc. when a reviewer uploads
    their own copies, so the mirror has to follow the same variable — otherwise
    the mirror shows the bundled file while every other tab shows theirs.
    """
    from . import load
    attr = WORKBOOKS[key]["attr"]
    fallback = {"ANALYSIS": ANALYSIS_WB, "BASELINE": BASELINE_WB,
                "SDRPREP": SDRPREP_WB}[attr]
    for mod in (load, wbio):                     # apply_source repoints both
        p = getattr(mod, attr, None)
        if p:
            return Path(p)
    return Path(fallback)


# ---------------------------------------------------------------------------
# inventory: what the workbook actually contains
# ---------------------------------------------------------------------------
@dataclass
class SheetInfo:
    name: str
    hidden: bool
    rows: int
    cols: int
    charts: int
    separator: bool

    @property
    def shape(self) -> str:
        return f"{self.rows} × {self.cols}"


def _chart_counts(path: Path) -> dict:
    """sheet name -> number of charts anchored on it (read from the xlsx zip)."""
    out: dict = {}
    try:
        z = zipfile.ZipFile(path)
    except Exception:
        return out
    names = z.namelist()
    # workbook.xml keeps sheet order and rIds; each sheet's rels list its drawing.
    wb_xml = z.read("xl/workbook.xml").decode("utf-8", "ignore")
    rels_xml = z.read("xl/_rels/workbook.xml.rels").decode("utf-8", "ignore")
    rid_target = dict(re.findall(r'Id="(rId\d+)"[^>]*Target="([^"]+)"', rels_xml))
    order = re.findall(r'<sheet[^>]*name="([^"]+)"[^>]*r:id="(rId\d+)"', wb_xml)
    if not order:                      # some files order the attributes the other way
        order = [(n, r) for r, n in
                 re.findall(r'<sheet[^>]*r:id="(rId\d+)"[^>]*name="([^"]+)"', wb_xml)]
    for name, rid in order:
        target = rid_target.get(rid, "")
        m = re.search(r"worksheets[/\\]sheet(\d+)\.xml", target)
        n_charts = 0
        if m:
            rel_path = f"xl/worksheets/_rels/sheet{m.group(1)}.xml.rels"
            if rel_path in names:
                rel = z.read(rel_path).decode("utf-8", "ignore")
                drawing = re.search(r'Target="[^"]*drawings/(\w+)\.xml"', rel)
                if drawing:
                    d_path = f"xl/drawings/{drawing.group(1)}.xml"
                    d_rel = f"xl/drawings/_rels/{drawing.group(1)}.xml.rels"
                    if d_rel in names:
                        n_charts = len(re.findall(r"charts/chart\d+\.xml",
                                                  z.read(d_rel).decode("utf-8", "ignore")))
                    elif d_path in names:
                        n_charts = len(re.findall(r"<c:chart ",
                                                  z.read(d_path).decode("utf-8", "ignore")))
        out[_unesc(name)] = n_charts
    return out


def _unesc(s: str) -> str:
    for a, b in (("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'),
                 ("&apos;", "'")):
        s = s.replace(a, b)
    return s


@functools.lru_cache(maxsize=12)
def _inventory(path_str: str) -> tuple:
    path = Path(path_str)
    wb = wbio._load(path)
    charts = _chart_counts(path)
    out = []
    for ws in wb.worksheets:
        cols = ws.max_column or 1
        # openpyxl reports the whole formatted width on a couple of sheets
        # (Table 2.2 answers 16 383); trim to the last column holding a value.
        used = 0
        for row in ws.iter_rows(min_row=1, max_row=min(ws.max_row or 1, 60)):
            for c in row:
                if c.value not in (None, "") and c.column > used:
                    used = c.column
        out.append(SheetInfo(
            name=ws.title,
            hidden=(ws.sheet_state != "visible"),
            rows=ws.max_row or 1,
            cols=max(used, 1),
            charts=charts.get(ws.title, 0),
            separator=bool(SEPARATOR_HINT.search(ws.title)),
        ))
    return tuple(out)


def inventory(key: str) -> list:
    """Every tab in workbook order, with size, hidden flag and chart count."""
    return list(_inventory(str(path_for(key))))


def walk(key: str) -> pd.DataFrame:
    """The tab strip as a table — Excel's own order, nothing hidden from view."""
    kinds = load_map().query("workbook == @key").set_index("tab")["kind"].to_dict()
    return pd.DataFrame([{
        "tab": s.name,
        "hidden": "hidden" if s.hidden else "",
        "size": s.shape,
        "charts": s.charts,
        "kind": kinds.get(s.name, ""),
    } for s in inventory(key)])


# ---------------------------------------------------------------------------
# code scan: which tabs the Python actually reads
# ---------------------------------------------------------------------------
_SHEET_CALL = re.compile(r'sheet\(\s*(?:wbio\.)?([A-Z_]+)\s*,\s*["\']([^"\']+)["\']')
_ATTR_KEY = {"ANALYSIS": "Analysis", "BASELINE": "Baseline", "SDRPREP": "SDR prep"}


def scan_code() -> dict:
    """{(workbook, tab): ["load.weekly_sdr()", ...]} read out of py_mortality/*.py.

    Deliberately a text scan of ``wbio.sheet(...)`` call sites: it is what the
    code really does, and it cannot drift the way a hand-kept list does.
    """
    out: dict = {}
    pkg = Path(__file__).resolve().parent
    for p in sorted(pkg.glob("*.py")):
        if p.name == "mirror.py":
            continue
        src = p.read_text(encoding="utf-8")
        for m in _SHEET_CALL.finditer(src):
            wbkey = _ATTR_KEY.get(m.group(1).replace("_WB", ""))
            if wbkey is None:
                continue
            # find the enclosing def so the map can name the reader
            head = src[:m.start()]
            fn = None
            for dm in re.finditer(r"^def (\w+)", head, re.M):
                fn = dm.group(1)
            out.setdefault((wbkey, m.group(2)), []).append(f"{p.stem}.{fn}()")
    return {k: sorted(set(v)) for k, v in out.items()}


# ---------------------------------------------------------------------------
# the twins: what the app produces from a tab
# ---------------------------------------------------------------------------
@dataclass
class Twin:
    """One app output that a workbook tab is the source for."""
    label: str                       # plain words for what it produces
    app_tab: str                     # where the reviewer already sees it
    fn: object                       # callable the app itself uses
    kind: str = "auto"               # auto | table | figure | text
    note: str = ""


def _headline():
    from . import analysis
    hl = analysis.headline()
    return pd.DataFrame(
        {"measure": ["actual deaths (incl. IBNR)", "predicted deaths",
                     "excess", "% vs baseline"],
         "value": [hl["actual_incl_ibnr"], hl["pred_monthly_sum"],
                   hl["excess_raw"], hl["pct"]]})


def _week_ends():
    from . import load
    d = load.week_ending_dates(2025)
    return pd.DataFrame({"ISO week": range(1, len(d) + 1),
                         "week ending": [str(x) for x in d]})


def _covid_ibnr():
    from . import load
    t = load.covid_ibnr_triangle()
    if isinstance(t, dict):
        return pd.DataFrame({"key": list(t.keys()),
                             "value": [str(v)[:60] for v in t.values()]})
    return t


def _summary_rounded():
    """The workbook's own rounded summary block, as a table rather than dicts."""
    from . import load
    r = load.summary_annual()["rounded"]
    return pd.DataFrame(
        [{"cause": k, "actual": v.get("actual"), "predicted": v.get("predicted"),
          "excess": v.get("excess"),
          "pct vs baseline": (round(v["pct"], 1)
                              if isinstance(v.get("pct"), (int, float))
                              else v.get("pct"))} for k, v in r.items()])


def _predict_sdr():
    from . import load
    d, n = load.predicted_sdr_2025()
    return pd.DataFrame(d).head(n)


def _percentiles():
    """The weekly likely range: 2.5th vs 97.5th percentile of all-cause deaths.

    The sheet's own 'Predicted Deaths' block caches #REF! in this copy of the
    workbook, so the mirror shows the two percentile blocks, which do hold values.
    """
    from . import load
    lo = load.weekly_percentiles("2.5th percentile")
    hi = load.weekly_percentiles("97.5th percentile")
    col = "All deaths" if "All deaths" in lo.columns else lo.columns[1]
    return pd.DataFrame({"week": lo["week"], "2.5th percentile": lo[col],
                         "97.5th percentile": hi[col]})


def _b26():
    from . import load
    b = load.baseline26_annual()
    try:
        return pd.DataFrame({"item": list(b["ann26"].keys()),
                             "2026 annual SDR": list(b["ann26"].values())})
    except Exception:
        return pd.DataFrame({"key": [str(k) for k in b], "value": ["—" for _ in b]})


#: (workbook, tab) -> the app outputs it feeds. Keys are the tabs ``scan_code`` finds.
TWINS: dict = {}


def _reg(wb, tab, *twins):
    TWINS[(wb, tab)] = list(twins)


def _build_twins():
    from . import analysis, extras, load, tables, workbook_charts as wbc
    A, B, S = "Analysis", "Baseline", "SDR prep"
    _reg(A, "Analysis",
         Twin("headline actual / predicted / excess", "📊 Overview", _headline),
         Twin("weekly actual vs predicted grid", "🔪 Cuts", load.weekly_predict_2025))
    _reg(A, "Actual", Twin("weekly counts by cause", "🔪 Cuts",
                           load.weekly_actual_counts))
    _reg(A, "Actual mthly", Twin("calendar-month actuals", "📊 Overview",
                                 load.monthly_actuals))
    _reg(A, "Age-Sex", Twin("deaths by age band and sex", "🔪 Cuts",
                            load.agesex_monthly),
         Twin("age × sex table as the deck prints it", "🔪 Cuts",
             analysis.agesex_table))
    _reg(A, "COVID graph - 2025 public data",
         Twin("weekly COVID deaths, 2025 public series", "🧪 Cases",
              load.covid_weekly))
    _reg(A, "ISO Weeks", Twin("ISO week → week-ending date map", "🔬 Lab",
                              _week_ends))
    _reg(A, "Predict", Twin("predicted weekly SDRs by cause", "🔪 Cuts",
                            _predict_sdr))
    _reg(A, "SDR graph", Twin("vintage annual SDRs + 2015-19 trend",
                              "✅ Verification", load.sdr_graph_annual))
    _reg(A, "Table 4.1", Twin("May deaths by age — the deck's Table 4.1 cut",
                              "🧪 Cases", wbc.may_deaths, "figure"))
    _reg(A, "_factors", Twin("IBNR development factors", "🧪 Cases",
                             load.ibnr_factors),
         Twin("doctor-certified vs coroner IBNR", "🧪 Cases", extras.ibnr_split))
    _reg(A, "covid ibnr", Twin("COVID IBNR triangle", "🧪 Cases", _covid_ibnr))
    _reg(A, "summary table",
         Twin("the deck's excess-by-cause table", "📊 Overview",
              tables.deck_excess_table),
         Twin("the workbook's own rounded summary", "✅ Verification",
              _summary_rounded))
    _reg(A, "with covid deaths", Twin("deaths with vs from COVID-19", "🧪 Cases",
                                      extras.covid_comortality))
    _reg(A, "COVID additional info", Twin("age: died with vs died from", "🧪 Cases",
                                          wbc.age_from_with, "figure"))
    _reg(B, "Annual SDR", Twin("trend SDRs behind the baseline", "✅ Verification",
                               load.trend_sdrs))
    _reg(B, "2026 Annual SDR", Twin("2026 annual baseline by cause",
                                    "✅ Verification", _b26))
    _reg(B, "2026 Baseline", Twin("2026 weekly baseline (annual × seasonality ÷ 52)",
                                  "✅ Verification", load.baseline26_weekly))
    _reg(B, "Seasonality", Twin("the 52 seasonality weights", "🔪 Cuts",
                                load.seasonality))
    _reg(B, "2023 Percentiles",
         Twin("weekly likely range: 2.5th vs 97.5th percentile", "🧪 Cases",
              _percentiles))
    _reg(S, "Annual SDRs", Twin("annual SDR by cause, all years", "🔪 Cuts",
                                load.annual_sdr))
    _reg(S, "Weekly SDRs", Twin("the weekly SDR grid", "🔪 Cuts", load.weekly_sdr))


_build_twins()


# ---------------------------------------------------------------------------
# the map
# ---------------------------------------------------------------------------
MAP_COLUMNS = ["workbook", "tab", "hidden", "kind", "python_fn", "app_tab",
               "twin", "note"]

#: Hand-written reasons for every tab Python does not read. This is the part a
#: human owns: it is the answer to "why is this tab not in the app?"
NOTES: dict = {
    ("Analysis", "input>>"): "section divider: the ABS extract lands under it",
    ("Analysis", "Table 1.1"): "",
    ("Analysis", "models>>"): "section divider for the modelling sheets",
    ("Analysis", "predictions >>"): "section divider for the prediction block",
    ("Analysis", "additional data>>"): "section divider for extra reference tabs",
    ("Analysis", "Covid IBNR>>"): "section divider for the COVID IBNR block",
}


#: Tabs that exist to feed Excel's own formulas rather than to be read or printed.
EXCEL_INTERNAL = {("SDR prep", re.compile(r"^\d+_")),
                  ("Analysis", re.compile(r"^(Raw|Extract|Lookup|Codes)"))}


def _default_kind(wbkey, info, readers):
    """What a tab is, when the code gives no answer by reading it."""
    if info.separator:
        return "separator"
    if readers:
        return "live"
    for wb, rx in EXCEL_INTERNAL:
        if wb == wbkey and rx.search(info.name):
            return "excel_input"
    if info.name.startswith("Table"):
        return "deck_print"
    if info.charts:
        return "reference"
    return "reference"


def _default_note(wbkey, info, readers):
    if info.separator:
        return "Excel section divider — no data, no calculation to reproduce"
    if readers:
        return ""
    kind = _default_kind(wbkey, info, readers)
    if kind == "excel_input":
        return ("working sheet feeding Excel's own formulas; Python takes the "
                "answer from the tab that collects them, not from here")
    if kind == "deck_print":
        if info.hidden:
            return ("hidden deck cut; Python rebuilds the same cut from its "
                    "source tab")
        return "deck print sheet; the same numbers are rebuilt from the source tabs"
    if info.charts:
        return "chart tab: the workbook draws this picture, Python redrew it"
    return "reference sheet carried in the workbook; no calculation to reproduce"


def build_map(write: bool = False) -> pd.DataFrame:
    """Regenerate the map from the workbooks + the code scan + ``NOTES``."""
    readers = scan_code()
    rows = []
    for wbkey in WORKBOOKS:
        for info in inventory(wbkey):
            key = (wbkey, info.name)
            rd = readers.get(key, [])
            twins = TWINS.get(key, [])
            kind = _default_kind(wbkey, info, rd)
            rows.append({
                "workbook": wbkey,
                "tab": info.name,
                "hidden": "hidden" if info.hidden else "",
                "kind": kind,
                "python_fn": "; ".join(rd),
                "app_tab": "; ".join(sorted({t.app_tab for t in twins})),
                "twin": " | ".join(t.label for t in twins),
                "note": NOTES.get(key, _default_note(wbkey, info, rd)),
            })
    df = pd.DataFrame(rows, columns=MAP_COLUMNS)
    if write:
        MAP_CSV.parent.mkdir(parents=True, exist_ok=True)
        with MAP_CSV.open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(MAP_COLUMNS)
            for r in df.itertuples(index=False):
                w.writerow([getattr(r, c) for c in MAP_COLUMNS])
    return df


@functools.lru_cache(maxsize=4)
def _read_csv(path_str: str) -> pd.DataFrame:
    return pd.read_csv(path_str, dtype=str).fillna("")


def load_map(refresh: bool = False) -> pd.DataFrame:
    """The committed map (``data/bridge_map.csv``); rebuilt if absent."""
    if not MAP_CSV.exists():
        df = build_map(write=True)
    else:
        df = _read_csv(str(MAP_CSV))
    if refresh:
        _read_csv.cache_clear()
        return load_map()
    return df


def row_for(wbkey: str, tab: str) -> dict:
    df = load_map()
    hit = df[(df.workbook == wbkey) & (df.tab == tab)]
    return {} if hit.empty else hit.iloc[0].to_dict()


def twins_for(wbkey: str, tab: str) -> list:
    return TWINS.get((wbkey, tab), [])


def render_twin(t: Twin):
    """Call the app's own function and normalise what comes back."""
    out = t.fn()
    kind = t.kind
    if isinstance(out, tuple) and len(out) == 2 and hasattr(out[0], "savefig"):
        fig, data = out
        return "figure", fig, data
    if isinstance(out, tuple):
        out = out[0]
    if isinstance(out, dict):
        wide = all(isinstance(v, (list, tuple)) and len(v) == len(out[list(out)[0]])
                   for v in out.values()) and len(out) > 1
        if wide:
            return "table", None, pd.DataFrame(out)
        return "table", None, pd.DataFrame({"item": list(out),
                                            "value": [str(v)[:60] for v in out.values()]})
    if isinstance(out, (list, set)):
        return "table", None, pd.DataFrame({"value": list(out)})
    if isinstance(out, pd.Series):
        return "table", None, out.to_frame()
    return "table" if kind in ("auto", "table") else kind, None, out


# ---------------------------------------------------------------------------
# the snippet: Excel's cells, as the app renders them
# ---------------------------------------------------------------------------
def _fmt(v):
    if v is None or v == "":
        return ""
    if isinstance(v, (dt.datetime, dt.date)):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, float):
        if v == int(v) and abs(v) < 1e15:
            return f"{int(v):,}"
        return f"{v:,.4g}" if abs(v) < 1 else f"{v:,.1f}"
    s = str(v).strip()
    return s[:26] + "…" if len(s) > 27 else s


def used_block(key: str, tab: str, max_rows: int = 30, max_cols: int = 14):
    """Top-left populated block of a sheet, labelled with Excel's own A1 refs.

    Returns ``(display_df, info)`` where ``info`` says how much of the sheet the
    frame is showing — a 1 044 × 204 sheet never arrives whole.
    """
    ws = wbio.sheet(path_for(key), tab)
    r_hi = min(ws.max_row or 1, max_rows)
    grid = [[_fmt(c.value) for c in row[:max_cols]]
            for row in ws.iter_rows(min_row=1, max_row=r_hi, max_col=max_cols)]
    rows = [r for r in grid if any(v != "" for v in r)]
    cut = len(grid) - len(rows)
    cols = 0
    for r in rows:
        for i, v in enumerate(r):
            if v != "" and i + 1 > cols:
                cols = i + 1
    cols = max(cols, 1)
    rows = [r[:cols] for r in rows]

    def letter(i):
        s = ""
        i += 1
        while i:
            i, rem = divmod(i - 1, 26)
            s = chr(65 + rem) + s
        return s

    df = pd.DataFrame(rows, columns=[letter(i) for i in range(cols)]) if rows \
        else pd.DataFrame()
    info = {"sheet": tab, "sheet_rows": ws.max_row, "sheet_cols": ws.max_column,
            "shown_rows": len(rows), "shown_cols": cols,
            "truncated_rows": max(0, (ws.max_row or 1) - len(rows)),
            "truncated_cols": max(0, int(ws.max_column or 1) - cols),
            "blank_skipped": cut, "range": f"A1:{letter(max(cols, 1))}{len(rows)}"}
    return df, info


# ---------------------------------------------------------------------------
# the checks that tie a tab to the verification suite
# ---------------------------------------------------------------------------
#: tab -> name fragments of the verify.py checks that compare this tab's numbers.
CHECK_KEYS = {
    ("Analysis", "Analysis"): ["annual actual deaths", "annual predicted deaths",
                               "annual excess deaths", "annual % excess",
                               "2024 vs 2025 actual"],
    ("Analysis", "Actual"): ["weekly actual sum"],
    ("Analysis", "Predict"): ["weekly predicted sum"],
    ("Analysis", "summary table"): ["deck table"],
    ("Analysis", "Age-Sex"): ["age/sex"],
    ("Analysis", "SDR graph"): ["trend fit on vintage"],
    ("Baseline", "Seasonality"): ["seasonality column sums"],
    ("Baseline", "2026 Baseline"): ["2026 weekly baseline"],
    ("Baseline", "2026 Annual SDR"): ["2026 annual SDR = a + b",
                                      "2026 expected deaths"],
    ("SDR prep", "Annual SDRs"): ["annual all-cause SDR"],
}


@functools.lru_cache(maxsize=2)
def _all_checks(data_stamp: str):
    from . import verify
    return verify.run_checks()


def checks_for(wbkey: str, tab: str, data_stamp: str = ""):
    """The verification checks that compare this tab against Python."""
    keys = CHECK_KEYS.get((wbkey, tab))
    if not keys:
        return []
    return [c for c in _all_checks(data_stamp) if any(k in c.name for k in keys)]


# ---------------------------------------------------------------------------
# contract: the map must describe the code, and the code must match the map
# ---------------------------------------------------------------------------
def validate(run_twins: bool = False) -> list:
    """Return a list of human-readable problems. Empty means the map holds."""
    problems = []
    df = load_map()
    readers = scan_code()
    seen = set()

    for wbkey in WORKBOOKS:
        tabs = {i.name for i in inventory(wbkey)}
        mapped = set(df[df.workbook == wbkey].tab)
        for missing in sorted(tabs - mapped):
            problems.append(f"{wbkey}: tab {missing!r} exists in the workbook but "
                            "has no map row")
        for extra in sorted(mapped - tabs):
            problems.append(f"{wbkey}: map row {extra!r} is not a tab in the "
                            "workbook any more")
        for info in inventory(wbkey):
            row = row_for(wbkey, info.name)
            if not row:
                continue
            if (row["hidden"] == "hidden") != info.hidden:
                problems.append(f"{wbkey}/{info.name}: hidden flag disagrees with "
                                "the workbook")
            if row["kind"] not in KINDS:
                problems.append(f"{wbkey}/{info.name}: unknown kind {row['kind']!r}")
            if info.separator and row["kind"] != "separator":
                problems.append(f"{wbkey}/{info.name}: divider tab should be "
                                "kind=separator")
            if not info.separator and row["kind"] == "separator":
                problems.append(f"{wbkey}/{info.name}: data tab marked separator")

    for (wbkey, tab), fns in sorted(readers.items()):
        row = row_for(wbkey, tab)
        if not row:
            problems.append(f"{wbkey}/{tab}: read by {', '.join(fns)} but not in "
                            "the map")
            continue
        if row["kind"] != "live":
            problems.append(f"{wbkey}/{tab}: kind={row['kind']!r} but the code "
                            f"reads it ({', '.join(fns)})")
        if not twins_for(wbkey, tab):
            problems.append(f"{wbkey}/{tab}: the code reads it but no twin is "
                            "registered, so the mirror cannot show the match")
        seen.add((wbkey, tab))

    for (wbkey, tab) in sorted(TWINS):
        if (wbkey, tab) not in seen:
            problems.append(f"{wbkey}/{tab}: a twin is registered but no code "
                            "reads that tab")

    if run_twins:
        for (wbkey, tab), twins in sorted(TWINS.items()):
            for t in twins:
                try:
                    kind, _fig, data = render_twin(t)
                except Exception as exc:                      # noqa: BLE001
                    problems.append(f"{wbkey}/{tab}: twin {t.label!r} raised "
                                    f"{type(exc).__name__}: {exc}")
                    continue
                empty = (data is None or
                         (isinstance(data, pd.DataFrame) and data.empty))
                if empty:
                    problems.append(f"{wbkey}/{tab}: twin {t.label!r} produced "
                                    "nothing")
    return problems
