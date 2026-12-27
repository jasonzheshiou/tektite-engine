#!/usr/bin/env python3
"""behaviour_check.py — the app behaviour contract, checked instead of remembered.

Contract: docs/APP_BEHAVIOUR.md. Report-only by default (exit 0 with WARN lines);
`--strict` turns every warning into a failure, which is how this gate becomes blocking
once the shared overlay helper exists.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UI = ROOT / "react_port" / "src" / "ui"
CSS = ROOT / "react_port" / "src" / "styles.css"
warn = []

files = sorted(UI.glob("*.jsx"))
src = {f.name: f.read_text(encoding="utf-8") for f in files}
css = CSS.read_text(encoding="utf-8")

# ── O1/O2/O3/O4: every dialog declares itself, can be dismissed four ways, and owns focus ──
NEED = [
    ('aria-modal="true"', "O1 aria-modal is missing"),
    ("Escape", "O2 no Escape path"),
    ("stopPropagation", "O2 no backdrop dismiss (the panel must stop the click the backdrop closes on)"),
    (("overflow", "classList.add(", "useOverlay("), "O4 nothing locks the page behind it from scrolling"),
    (("focus", "useOverlay("), "O3 nothing moves or returns focus"),
]
TOP = re.compile(r"^(?:export\s+)?(?:function\s+\w+|const\s+\w+\s*=\s*[(<])")


def scope(lines, i):
    """The top-level function the dialog sits in: an overlay's Escape/scroll/focus handling
    normally lives in that component's own effects, not beside its JSX."""
    a = max(0, i - 1)
    while a > 0 and not TOP.match(lines[a]):
        a -= 1
    b = min(len(lines), i + 1)
    while b < len(lines) and not TOP.match(lines[b]):
        b += 1
    return "\n".join(lines[a:b + 1])


overlays = 0
for name, body in src.items():
    lines = body.splitlines()
    for m in re.finditer(r'role="dialog"', body):
        overlays += 1
        i = body.count("\n", 0, m.start())
        window = scope(lines, i)
        for needle, why in NEED:
            needles = (needle,) if isinstance(needle, str) else needle
            if not any(n in window for n in needles):
                warn.append(f"WARN {name}:{i + 1} overlay — {why}")
if overlays == 0:
    warn.append("WARN no overlay found at all — did the dialog markup change shape?")

# ── O2, Back: every overlay owes it, so the rule is driven off the overlays that exist ──
for name, body in src.items():
    if 'role="dialog"' not in body:
        continue
    for m in re.finditer(r'role="dialog"', body):
        i = body.count("\n", 0, m.start())
        if "popstate" not in scope(body.splitlines(), i) and "popstate" not in body:
            warn.append(f"WARN {name}:{i + 1} overlay — O2 nothing listens for popstate, so Back cannot close it")

# ── O6: the ask dock must never float above an open overlay ──
def z(sel):
    m = re.search(re.escape(sel) + r"\s*\{[^}]*z-index:\s*(\d+)", css)
    return int(m.group(1)) if m else None

dock = max([z(".ask-fab") or 0, z(".ask-dock") or 0])
for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
    if "position: fixed" not in body or "inset" not in body:
        continue
    zz = re.search(r"z-index:\s*(\d+)", body)
    for part in sel.split(","):
        cls = part.strip().split()[-1] if part.strip() else ""
        if not cls.startswith("."):
            continue
        if zz is None:
            warn.append(f"WARN {cls} is a fixed backdrop with no z-index — the ask dock ({dock}) floats over it (O6)")
        elif int(zz.group(1)) < dock:
            warn.append(f"WARN {cls} is a fixed backdrop at z-index {zz.group(1)}, under the ask dock ({dock}) (O6)")

# ── O5: motion must be bounded and reducible ──
kf = len(re.findall(r"@keyframes", css))
rm = len(re.findall(r"prefers-reduced-motion", css))
if kf and rm < kf:
    warn.append(f"WARN O5 {kf} @keyframes sets but only {rm} prefers-reduced-motion guard — the rest animate regardless")

# ── D1: the printed deck's graphs are in the report by default, one row at a time ──
# The Output frame claims "one block for every graph the printed deck shows". That claim is made by
# three things that can drift apart on their own — the deck inventory (docs/figure_parity/DECK_VS_APP.md),
# the reconciliation the ENGINE publishes (control.deckReport, authored by engine/outputs/report.py),
# and the drawings python actually ran — so they are compared here instead of trusted. The rows are
# study content, so the page is not allowed to hold them: a build that types them into story.jsx fails
# here, and a study that edits its report card changes its readers' default report with no page edit.
# A deck graph that quietly loses its default block is a wrong sentence on the reader's report, not a
# cosmetic miss (D-031, D-703, D-707).
import json
hard = []
story = src.get("story.jsx", "")
_bundle = json.loads((ROOT / "react_port" / "sample" / "bundle.json").read_text(encoding="utf-8"))
_ctrl = _bundle.get("control") or {}
_rep = _ctrl.get("deckReport") or {}
rows = [((r.get("page") or ""), (r.get("block") or ""), (r.get("drawn") or ""))
        for r in (_rep.get("deck") or []) if isinstance(r, dict)]
five_txt = list(_rep.get("questions") or [])
nd = list(_rep.get("notDrawn") or [])
if not (rows and five_txt and nd):
    hard.append("D1 the engine published no report card — control.deckReport has no deck, questions or "
                "notDrawn, so nothing can say which printed page each block answers")
if re.search(r'\{\s*page:\s*"[^"]+",\s*deck:', story):
    hard.append("D1 story.jsx types the deck reconciliation again — those rows belong on "
                "engine/outputs/report.py and reach the page as control.deckReport")
if re.search(r"const BLOCKS\s*=\s*\[\s*\{", story):
    hard.append("D1 story.jsx types its block names again — what a block is called belongs on "
                "engine/outputs/report.py and reaches the page as control.deckReport.blocks")
_blocks = {str(b.get("id")): str(b.get("name") or "") for b in (_rep.get("blocks") or [])
           if isinstance(b, dict)}
_default = list(five_txt) + [b for _, b, _ in rows if b not in five_txt]
page = story + src.get("ask.jsx", "")
if "AGGREGATE_CAUSE" in page or re.search(r"replace\(/?\[\+,\]/g", page):
    hard.append("C1 the page decides which cause rows are totals again — that rule is a card "
                "(engine/outputs/causes.py) and python stamps the rows")
_cause_rows = next((b.get("rows") or [] for b in ((_bundle.get("overview") or {}).get("blocks") or [])
                    if isinstance(b, dict) and b.get("k") == "table"), [])
_unstamped = [str(r.get("Cause of death")) for r in _cause_rows if isinstance(r, dict)
              and "aggregate" not in r]
if _cause_rows and _unstamped:
    hard.append("C1 these published cause rows carry no `aggregate` stamp: " + ", ".join(_unstamped[:4])
                + " — the page is not allowed to guess (D-796)")
if _cause_rows and all(r.get("aggregate") for r in _cause_rows if isinstance(r, dict)):
    hard.append("C1 every published cause row is stamped an aggregate — the card's aggregate_keys "
                "name whole totals, not the whole table")
_exporter = (ROOT / "scripts" / "export_control.py").read_text(encoding="utf-8")
_serve = (ROOT / "scripts" / "serve_control.py").read_text(encoding="utf-8")
if '"defs" / "definitions.json"' in _exporter or '"defs" / "definitions.json"' in _serve:
    hard.append("I1 the pipeline spells out where assumptions live — the study's name card declares "
                "`assumption_store`, and `enginefolder.assumption_store_for` reads it (D-796)")
for _n in ("Inputs", "Assumptions", "Run", "Findings"):
    if f'<h2 className="stx-h">{_n}</h2>' in src.get("story.jsx", ""):
        hard.append(f"I1 the story types the frame heading {_n} again — a frame's name is card data and the "
                    "page reads `frameTitle` (D-856)")
if 'stx-h">your report<' in src.get("story.jsx", ""):
    hard.append("I1 the story types the Output frame's heading again — the frame publishes `tagline` (D-856)")
if "Add a figure from Findings" in src.get("story.jsx", ""):
    hard.append("I1 the story names the frames that feed the report — those frames declare "
                "`addable` and the page joins their published names (D-859)")
if "against the Excel workb" in src.get("story.jsx", ""):
    hard.append("I1 the story explains the baseline in study words again — the frame "
                "publishes `hint` and the page fills its own counts (D-860)")
if '"vs baseline mortality"' in src.get("story.jsx", ""):
    hard.append("I1 the story types its finding questions again — the study publishes "
                "`findings` and the page binds the keys (D-867)")
if "Provisional Mortality" in src.get("story.jsx", ""):
    hard.append("I1 the story types this study's file name again — the study publishes the "
                "name_rule and fileKind strips what it is told (D-868)")
_ec = src.get("enginecanvas.jsx", "")
if "map_expect.json" not in _ec or "ec-selfcheck" not in _ec:
    hard.append("I1 the live map dropped its lighting self-check — the canvas must prove itself "
                "against the registry-projected anchor beside the app (D-869)")
if "answer from the exported facts" in src.get("ask.jsx", ""):
    hard.append("I1 the dock types this study's greeting — the study publishes "
                "`greeting` and the dock renders it (D-863)")
if "chip(\"Excess deaths last year?\")" in src.get("ask.jsx", ""):
    hard.append("I1 the dock types this study's suggested questions again — they are "
                "published as `knows_chips` (D-862)")
if "I know: totals & excess" in src.get("ask.jsx", ""):
    hard.append("I1 the dock types this study's capability list — the study publishes "
                "`knows` and the dock joins it (D-861)")
if "build the cut you want" in src.get("story.jsx", ""):
    hard.append("I1 the Pivot lab frame types its own heading again — the frame card "
                "publishes `tagline` and `lead` and the story renders them (D-856)")
if "const STAGE_BLURB" in src.get("story.jsx", ""):
    hard.append("I1 the story types what each stage checks again — the guide card declares `stage_blurbs` "
                "and the page reads `askGuide.stageBlurbs` (D-853)")
if "const SUGGEST_BY" in src.get("ask.jsx", ""):
    hard.append("I1 the dock types each frame's questions again — a frame publishes them as `suggests` "
                "on its card and the dock reads `ASK_SUGGEST` (D-840)")
if "|| 2025" in src.get("ask.jsx", ""):
    hard.append("I1 the dock names a calendar year again — the build publishes what \"this year\""
                " and \"the year before\" mean through `askGuide.years` (D-827)")
if '"Inputs", "Assumptions", "Run"' in src.get("ask.jsx", ""):
    hard.append("I1 the dock names the study's frames again — it reads each name from the ask card's "
                "published `frames` through `STORY_FRAME` (D-796, D-820)")
if "const FRAMES = [" in src.get("story.jsx", ""):
    hard.append("I1 the page names the study's frames again — each frame's route key, name and icon are "
                "published from engine/outputs/ask.py and read off `askGuide` (D-796)")
if re.search(r"^FACT_CAUSES\s*=\s*\[", _exporter, re.M) or '"Flu Only"' in _exporter:
    hard.append("I1 the pipeline names the study's causes again — the cause columns and the source's "
                "own spellings are declared on engine/outputs/causes.py as `fact_columns` and "
                "`column_renames` (D-796)")
_job_assigns = [ln.strip() for ln in _exporter.splitlines() if ln.strip().startswith("jobs = ")]
if ('"tone": "' in _exporter or '"dataset": "' in _exporter
        or len(_job_assigns) != 1 or "measure_jobs" not in "".join(_job_assigns)):
    hard.append("I1 the pipeline writes a band entry again — an output declares its place, view, tone, "
                "dataset and defs on engine/outputs/<id>.py, and a calculation says what it did on "
                "engine/calculations/<id>.py via `measure(ctx)` (D-796)")
_assigns = [ln.strip() for ln in _exporter.splitlines() if "_measured =" in ln]
if '"badge": "ok"' in _exporter or len(_assigns) != 1 or "measure_inputs" not in "".join(_assigns):
    hard.append("I1 the pipeline measures an input again — each engine/inputs/<id>.py card returns its "
                "own badge, stats, preview, checks and sheets via `measure(ctx)` (D-796)")
_study = (_bundle.get("meta") or {}).get("study") or {}
_page_words = story + src.get("ask.jsx", "") + src.get("control.jsx", "") + (
    ROOT / "react_port" / "template.html").read_text(encoding="utf-8")
if not _study.get("name"):
    hard.append("S1 the study published no name — control.meta.study is empty, so the app is naming "
                "itself from somewhere else")
_typed = sorted({v for k, v in _study.items() if v and k != "reportStem" and v in _page_words})
if _typed:
    hard.append("S1 the study's own words are typed into the page again: " + " ; ".join(_typed)
                + " — they belong on engine/outputs/study.py (D-796)")
ask = src.get("ask.jsx", "")
_guide = _ctrl.get("askGuide") or {}
_ident = str(_guide.get("identity") or "")
_frames = [f for f in (_guide.get("frames") or []) if isinstance(f, dict)]
if not (_ident and _frames):
    hard.append("A1 the study published no ask guide — control.askGuide has no identity or frames, so "
                "the dock has nothing to say about what this study is or which frame the reader is in")
if _ident and _ident in ask:
    hard.append("A1 ask.jsx types the study's own name again — what this study calls itself belongs on "
                "engine/outputs/ask.py and reaches the dock as control.askGuide.identity")
repeated = [str(f.get("frame")) for f in _frames
            if f.get("describes") and str(f.get("describes")) in ask]
if repeated:
    hard.append("A1 these frame descriptions are typed into ask.jsx as well as the ask card: frames "
                + ", ".join(sorted(repeated)) + " — a study fact has one home (D-796)")
duplicated = [b for b, nm in _blocks.items() if nm and f"<h3>{nm}</h3>" in story]
if duplicated:
    hard.append("D1 these block captions are typed into story.jsx as well as the report card: "
                + ", ".join(sorted(duplicated)) + " — a study fact has one home (D-796)")
nameless = [b for b in _default if not _blocks.get(b)]
if nameless:
    hard.append("D1 these report blocks have no name published by the report card: " + ", ".join(nameless)
                + " — the page prints a bare id rather than inventing a caption (D-707)")
default = list(five_txt) + [b for _, b, _ in rows if b not in five_txt]
doc = (ROOT / "docs" / "figure_parity" / "DECK_VS_APP.md").read_text(encoding="utf-8")
doc_pages = {}
for line in doc.splitlines():
    m = re.match(r"\|\s*(p\d+(?:/p?\d+)*)\s+([^|]*)\|([^|]*)\|", line)
    if m:
        doc_pages.setdefault(m.group(1), m.group(3).strip())
for pg, surface in doc_pages.items():
    if pg in nd:
        if "nothing" not in surface:
            hard.append(f"D1 the deck's {pg} is named as never drawn here, but the parity doc now says it lives in: {surface[:60]}")
    elif not any(r[0] == pg for r in rows):
        hard.append(f"D1 the deck's {pg} has no row in the report's reconciliation, so it is not in the default report")
for pg in sorted({r[0] for r in rows}):
    if pg not in doc_pages:
        hard.append(f"D1 the reconciliation names {pg}, which the parity doc does not list as a printed graph")
try:
    outs = _ctrl.get("outputs") or []
    figs = {o.get("id"): o for o in outs if isinstance(o, dict)}
    for _, block, drawn in rows:
        if block.startswith("fig-"):
            if block not in figs or not (figs[block].get("figure") or "").strip():
                hard.append(f"D1 the report defaults to {block}, which this bundle publishes no drawing for")
            elif drawn != "python":
                hard.append(f"D1 {block} is python's own drawing but the row says it is drawn by {drawn}")
        elif not str(_blocks.get(block) or ""):
            hard.append(f"D1 the report defaults to {block}, which the report card publishes no name for")
except FileNotFoundError:
    hard.append("D1 no react_port/sample/bundle.json to check the published drawings against")

# D2: the pair sheet is the evidence for the sentence above, so it is checked image by image.
# Every screenshot on it comes from the Output frame of the running app — not from Findings, the
# Pivot lab or a reader's own cut — and every deck crop in this folder must appear on it once.
# D3: a published stack that drops a band must say so. resp_stack can only draw what this release has
# weekly weights for, so the engine publishes fluPneWeeks and the block that mounts the figure must
# quote it — an absent band must never be hidden by a shrinking axis (D-031).
facts = json.loads((ROOT / "react_port" / "sample" / "bundle.json").read_text(encoding="utf-8"))["control"].get("facts") or {}
flupne = ((facts.get("deckBasis") or {}).get("fluPneWeeks")) or ""
if not flupne:
    hard.append("D3 this release publishes no fluPneWeeks count, so nobody can tell how thin the respiratory stack's weights are")
elif "fluPneWeeks" not in story:
    hard.append("D3 the respiratory stack prints no gap notice, so its missing bands hide behind a shrinking axis")
_GLOBALS = {"Object", "Math", "JSON", "Number", "String", "Array", "Boolean", "Date", "Intl", "Promise",
            "Error", "RegExp", "Set", "Map", "Infinity", "NaN", "undefined", "window", "document",
            "navigator", "localStorage", "console"}


def _undefined_interpolations(txt):
    """Identifiers used as ${name} that the file never declares for itself."""
    names = set(re.findall(r"\$\{\s*([A-Za-z_$][\w$]*)", txt)) - _GLOBALS
    bad = []
    for name in sorted(names):
        declared = 0
        for m in re.finditer(r"(?<![.\w$])" + re.escape(name) + r"\b", txt):
            before = txt[:m.start()].rstrip()
            if before.endswith(".") or before.endswith("${"):
                continue                       # a property read, or the interpolation itself
            declared += 1
        if declared == 0:
            bad.append(name)
    return bad


for ui in sorted((ROOT / "react_port" / "src" / "ui").glob("*.jsx")):
    for name in _undefined_interpolations(ui.read_text(encoding="utf-8")):
        hard.append(f"D4 {ui.name}: ${{{name}}} is interpolated but never declared in the file, "
                    f"so the page dies at render with a ReferenceError")

sheet = ROOT / "docs" / "figure_parity" / "OUTPUT_VS_PDF.md"
if not sheet.exists():
    hard.append("D2 no OUTPUT_VS_PDF.md pair sheet to prove the deck against the Output frame")
else:
    refs = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", sheet.read_text(encoding="utf-8"))
    FIGDIR = ROOT / "docs" / "figure_parity"
    for miss in sorted({r for r in refs if not (FIGDIR / r).exists()}):
        hard.append(f"D2 the pair sheet names {miss}, which is not in docs/figure_parity")
    for _, block, _ in rows:
        if f"out-{block.replace('_', '-')}.png" not in refs:
            hard.append(f"D2 the pair sheet shows no Output-frame screenshot for {block}")
    for crop in sorted(x.name for x in FIGDIR.glob("deck-*.png")):
        if refs.count(crop) != 1:
            hard.append(f"D2 the deck crop {crop} appears {refs.count(crop)} time(s) on the pair sheet, not once")

# Hit targets are deliberately NOT checked here: a stylesheet substring test passes on a box-shadow
# blur radius. They are proved by the rendered-pixel check the contract requires (D-680).

print(f"app behaviour contract: {overlays} overlay(s) inspected, {len(warn)} warning(s), "
      f"{len(rows)} deck graph(s) reconciled into {len(default)} default block(s)")
for h in hard:
    print("FAIL " + h)
if hard:
    sys.exit(1)
for w in warn:
    print(w)
if warn and "--strict" in sys.argv:
    print("strict mode: contract violations above are blocking")
    sys.exit(1)
