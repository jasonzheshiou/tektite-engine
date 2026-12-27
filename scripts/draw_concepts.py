"""
draw_concepts.py — four SVG concept mocks for the redesign (docs/redesign/).

The pitch: stop shipping a dashboard of answers; ship a bench the actuaries
already know how to stand at. Four concepts, one per adoption problem from
docs/redesign/RESEARCH.md:

  c1_sidecar     the engine lives INSIDE Excel (task pane)      -> friction
  c2_grid_bench  web app shaped like a spreadsheet             -> identity+friction
  c3_whatif_bench scenario dials + "what changes" deltas       -> identity+fear
  c4_pain_door   entry screen + wording strategy               -> fear

Static UI mocks on purpose: these are drawings of screens, not screens.
"""
from __future__ import annotations

from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "docs" / "redesign"

PAPER, PANEL, CELL, HAIR = "#121310", "#191a16", "#1e1f1a", "#2c2d26"
INK, SOFT, FAINT = "#e9e5db", "#9a9587", "#6b685e"
AMBER, GREEN, PURPLE, RED = "#e2a63f", "#7dc96e", "#b48ae2", "#e06c5f"
AMBER_BG, GREEN_BG, PURPLE_BG = "#2b2313", "#1c2818", "#251f2e"

SANS = "Carlito, 'DejaVu Sans', sans-serif"
SERIF = "Caladea, 'DejaVu Serif', serif"
MONO = "'DejaVu Sans Mono', ui-monospace, monospace"

STYLE = ""


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def svg(w: int, h: int, inner: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}">{STYLE}'
            f'<rect width="{w}" height="{h}" fill="{PAPER}"/>{inner}</svg>')


def T(x, y, s, size=13, fill=INK, weight=None, fam=SANS, anchor=None, spacing=None):
    a = f' text-anchor="{anchor}"' if anchor else ""
    if spacing:
        a += f' letter-spacing="{spacing}"'
    w = f' font-weight="{weight}"' if weight else ""
    return (f'<text x="{x}" y="{y}" font-family="{fam}" font-size="{size}" '
            f'fill="{fill}"{w}{a}>{esc(s)}</text>')


def R(x, y, w, h, fill=PANEL, rx=0, stroke=None, sw=1, dash=None):
    s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
    if dash:
        s += f' stroke-dasharray="{dash}"'
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"{s}/>'


def LN(x1, y1, x2, y2, stroke=HAIR, sw=1, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="{sw}"{d}/>'


def CIR(cx, cy, r, fill=PANEL, stroke=None, sw=1):
    s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}"{s}/>'


def chip(x, y, label, colour=AMBER, bg=None, size=11.5, pad=8):
    tw = len(label) * (size * 0.62) + pad * 2
    b = bg or PANEL
    out = R(x, y, tw, 22, b, rx=11, stroke=colour, sw=1)
    out += T(x + tw / 2, y + 15, label, size, colour, 600, SANS, "middle")
    return out, x + tw


def header(kicker, title, sub):
    out = T(40, 50, kicker, 11.5, AMBER, 600, MONO, None, "2.2")
    out += T(40, 86, title, 27, INK, 600, SERIF)
    out += T(40, 112, sub, 13.5, SOFT)
    return out


def footer(y, lead, why):
    out = T(40, y, lead, 13, AMBER, 600, SANS)
    lw = len(lead) * 7.2
    out += T(40 + lw + 10, y, why, 13, SOFT)
    return out


def win(x, y, w, h, titlebar=True, tb_title=""):
    out = R(x, y, w, h, PANEL, rx=12, stroke=HAIR, sw=1.5)
    if titlebar:
        out += LN(x, y + 38, x + w, y + 38)
        for i, c in enumerate((RED, AMBER, GREEN)):
            out += CIR(x + 22 + i * 18, y + 19, 5, c)
        out += T(x + w / 2, y + 24, tb_title, 12, SOFT, None, SANS, "middle")
    return out


# ---------------------------------------------------------------- spreadsheet

def sheet_grid(x, y, w, headers, widths, rows, y0_off=0, col_marks=None,
               cell_marks=None, active_col=None, row_h=30):
    """headers: list of (label) per data column; widths: same-length list."""
    col_marks = col_marks or {}     # col idx -> amber 'INPUT' marker above
    cell_marks = cell_marks or {}   # (row_idx, col_idx) -> dict(kind=...)
    label_w = 38
    x0 = x + label_w
    out = R(x, y, w, 26 + row_h * (len(rows) + 1), CELL)
    # column letters row
    cx = x0
    letters = "ABCDEFGH"
    out += R(x, y, label_w, 26, PANEL)
    for i, wd in enumerate(widths):
        out += R(cx, y, wd, 26, PANEL)
        out += T(cx + wd / 2, y + 17, letters[i], 11, FAINT, 600, MONO, "middle")
        if i in col_marks:
            out += R(cx + 4, y + 3, wd - 8, 4, col_marks[i], rx=2)
        cx += wd
    # header labels row
    ry = y + 26
    out += R(x, ry, label_w, row_h, PANEL)
    out += T(x + label_w / 2, ry + row_h / 2 + 4, "1", 11, FAINT, 600, MONO, "middle")
    cx = x0
    for i, (hd, wd) in enumerate(zip(headers, widths)):
        out += LN(cx, ry, cx, ry + 26 + row_h * len(rows))
        out += T(cx + 8, ry + row_h / 2 + 4, hd, 12, SOFT, 600, SANS)
        cx += wd
    out += LN(x, ry + row_h, x + w, ry + row_h)
    # data rows
    for r_i, row in enumerate(rows):
        ry = y + 26 + row_h * (r_i + 1)
        out += R(x, ry, label_w, row_h, PANEL)
        out += T(x + label_w / 2, ry + row_h / 2 + 4, str(r_i + 2), 11, FAINT, 600, MONO, "middle")
        cx = x0
        for c_i, (val, wd) in enumerate(zip(row, widths)):
            mark = cell_marks.get((r_i, c_i))
            if mark:
                bg = {"input": AMBER_BG, "override": PURPLE_BG, "engine": "#171a13"}[mark["kind"]]
                br = {"input": AMBER, "override": PURPLE, "engine": None}[mark["kind"]]
                out += R(cx + 1, ry + 1, wd - 2, row_h - 2, bg)
                if br:
                    out += R(cx + 1, ry + 1, wd - 2, row_h - 2, "none", stroke=br, sw=1.4)
                dot = {"input": AMBER, "override": PURPLE, "engine": GREEN}[mark["kind"]]
                out += f'<path d="M {cx + wd - 1} {ry + 1} L {cx + wd - 11} {ry + 1} L {cx + wd - 1} {ry + 11} Z" fill="{dot}"/>'
            out += T(cx + 8, ry + row_h / 2 + 4, str(val), 12, INK if not mark else INK, None, SANS)
            cx += wd
        out += LN(x, ry + row_h, x + w, ry + row_h)
    for i in range(len(widths) + 1):
        cx = x0 + sum(widths[:i])
        out += LN(cx, y, cx, y + 26 + row_h * (len(rows) + 1))
    return out


def sheet_tabs(x, y, names, active_idx=0):
    out = ""
    cx = x
    for i, n in enumerate(names):
        tw = len(n) * 7.6 + 28
        col = INK if i == active_idx else SOFT
        out += T(cx, y, n, 12.5, col, 600 if i == active_idx else 400, SANS)
        if i == active_idx:
            out += R(cx - 4, y + 6, tw - 16, 3, AMBER, rx=1.5)
        cx += tw + 6
    return out


def checkline(x, y, ok_text, colour=GREEN, glyph="✓"):
    out = T(x, y, glyph, 13, colour, 600, SANS)
    return out + T(x + 20, y, ok_text, 12.5, INK)


# ================================================================ concept 1

def c1():
    W, H = 1240, 756
    wx, wy, ww, wh = 30, 132, 1180, 560
    inner = header(
        "CONCEPT 1  ·  ANSWERS: MENTAL FRICTION",
        "The Sidecar — the engine lives inside Excel, not next to it",
        "Same workbook, same cells, same shortcuts. A task pane does the copying, checking and rebuilding. Precedent: Power Query won from inside Excel's ribbon.")

    inner += win(wx, wy, ww, wh, True, "2026_Annual_SDR_Rebuild.xlsx  —  Excel")
    # ribbon
    ry = wy + 38
    tabs = ["File", "Home", "Insert", "Formulas", "Data", "Review", "View", "Mortality"]
    tx = wx + 24
    for t in tabs:
        tw = len(t) * 7.8 + 20
        hot = t == "Mortality"
        if hot:
            inner += R(tx, ry + 6, tw, 30, "#241d0f", rx=6, stroke=AMBER, sw=1)
        inner += T(tx + tw / 2, ry + 26, t, 12.5, AMBER if hot else SOFT, 600 if hot else 400, SANS, "middle")
        tx += tw + 4
    inner += LN(wx, ry + 44, wx + ww, ry + 44)
    # formula bar
    fy = ry + 44
    inner += R(wx + 18, fy + 7, 46, 24, CELL, rx=5)
    inner += T(wx + 41, fy + 23, "fx", 12, SOFT, 600, MONO, "middle")
    inner += R(wx + 74, fy + 7, 452, 24, CELL, rx=5)
    inner += T(wx + 86, fy + 23, "=INDEX(Actual!$D:$D, MATCH($A2 + $B2, 'Table 3.3'!$B:$B, 0))", 11.5, INK, None, MONO)
    inner += LN(wx, fy + 38, wx + ww, fy + 38)

    # sheet grid (left 800px)
    gx, gy = wx + 18, fy + 50
    headers = ["Year", "Month", "Exposure", "Deaths", "SDR", "Source"]
    widths = [64, 68, 96, 74, 62, 120]
    rows = [
        ["2026", "Jan", "5,412,300", "312", "0.982", "Actual"],
        ["2026", "Feb", "5,398,100", "318", "0.994", "Actual"],
        ["2026", "Mar", "5,376,600", "—", "—", "Imp_Base"],
        ["2026", "Apr", "5,359,800", "—", "—", "Imp_Base"],
        ["2026", "May", "5,338,200", "331", "1.013", "Actual"],
        ["2026", "Jun", "5,315,900", "326", "1.005", "Actual"],
        ["2026", "Jul", "5,297,700", "340", "1.031", "Actual"],
        ["2026", "Aug", "5,276,100", "329", "1.015", "Actual"],
    ]
    marks = {}
    for r_i, row in enumerate(rows):
        if row[5] == "Imp_Base":
            marks[(r_i, 2)] = {"kind": "engine"}
            marks[(r_i, 3)] = {"kind": "engine"}
            marks[(r_i, 4)] = {"kind": "engine"}
        marks[(r_i, 3)] = marks.get((r_i, 3)) or ({"kind": "input"} if row[3] != "—" else {"kind": "engine"})
        marks[(r_i, 4)] = marks.get((r_i, 4)) or ({"kind": "engine"} if row[4] != "—" else {"kind": "engine"})
    gw = 38 + sum(widths) + 4
    inner += sheet_grid(gx, gy, gw, headers, widths, rows, cell_marks=marks)
    inner += sheet_tabs(gx, wy + wh - 22, ["Actual", "Imp_Base", "Predict", "Analysis", "Table 3.3", "2026 Baseline"], 0)
    inner += T(gx, gy + 26 + 30 * 9 + 26, "green corner = written by the engine's last run  ·  amber = yours", 11.5, FAINT)

    # task pane
    px = wx + gw + 34
    pw = wx + ww - px - 16
    inner += LN(px - 16, wy + 38, px - 16, wy + wh)
    inner += T(px, gy - 16, "MORTALITY ENGINE", 10.5, SOFT, 600, MONO, None, "2.5")
    cy = gy + 10
    inner += checkline(px, cy, "77 tabs · all links intact")
    inner += checkline(px, cy + 26, "89/89 checks match your workbook")
    inner += checkline(px, cy + 52, "chain ready: Actual → Imp_Base → Predict → Analysis")
    inner += T(px, cy + 80, "● waiting for your call", 12.5, SOFT)
    # primary button
    by = cy + 102
    inner += R(px, by, pw, 46, AMBER, rx=9)
    inner += T(px + pw / 2, by + 29, "⟳  Rebuild everything", 15, "#20180a", 600, SANS, "middle")
    inner += T(px, by + 68, "runs the chain · writes engine-marked cells only", 11.5, SOFT)
    inner += R(px, by + 84, pw, 36, PANEL, rx=9, stroke=HAIR, sw=1.2)
    inner += T(px + pw / 2, by + 107, "Check links only", 12.5, INK, 500, SANS, "middle")
    inner += LN(px, by + 140, px + pw, by + 140)
    inner += T(px, by + 166, "Last run 09:42 · 4.1 s", 11.5, SOFT)
    inner += T(px, by + 188, "receipt: matches your workbook, 89/89", 11.5, GREEN)
    inner += T(px, by + 210, "nothing you did is logged as an error —", 11.5, FAINT)
    inner += T(px, by + 228, "differences are a queue for your judgement", 11.5, FAINT)

    inner += footer(H - 26, "Why it lands:", "nothing to learn — one extra ribbon tab. The adoption path Power Query proved.")
    return svg(W, H, inner)


# ================================================================ concept 2

def c2():
    W, H = 1240, 756
    wx, wy, ww, wh = 30, 132, 1180, 568
    inner = header(
        "CONCEPT 2  ·  ANSWERS: IDENTITY + MENTAL FRICTION",
        "The Grid Bench — a web app shaped like the workbook",
        "Sheet tabs, column letters, keyboard-first. Only two kinds of cells are yours: INPUTS and OVERRIDES. Everything else is engine-owned and click-traceable.")

    inner += win(wx, wy, ww, wh, True, "")
    inner += R(wx + 480, wy + 8, 360, 24, CELL, rx=12)
    inner += T(wx + 660, wy + 24, "bench.mortality / 2026-rebuild / board-base", 11.5, SOFT, None, MONO, "middle")

    # app bar
    ay = wy + 38
    inner += T(wx + 24, ay + 30, "MORTALITY BENCH", 13, INK, 600, MONO, None, "1.5")
    inner += T(wx + 210, ay + 30, "2026 rebuild  ·  scenario: board base", 12.5, SOFT)
    inner += R(wx + ww - 178, ay + 10, 156, 32, GREEN, rx=8)
    inner += T(wx + ww - 100, ay + 31, "Run chain ▸", 13, "#12210f", 600, SANS, "middle")
    inner += LN(wx, ay + 52, wx + ww, ay + 52)

    # provenance bar (the formula bar re-invented)
    fy = ay + 52
    inner += R(wx + 16, fy + 9, 52, 26, CELL, rx=5)
    inner += T(wx + 42, fy + 26, "D9", 12, INK, 600, MONO, "middle")
    inner += R(wx + 78, fy + 9, ww - 110, 26, "#241d0f", rx=5)
    inner += T(wx + 92, fy + 26, "your input — 6,411 cells downstream read this cell (click to walk them)", 11.5, AMBER, None, MONO)
    inner += LN(wx, fy + 44, wx + ww, fy + 44)

    # grid
    gx, gy = wx + 16, fy + 56
    headers = ["Year", "Month", "Exposure", "Deaths", "SDR", "Flag"]
    widths = [70, 74, 104, 80, 70, 108]
    rows = [
        ["2026", "Jan", "5,412,300", "312", "0.982", ""],
        ["2026", "Feb", "5,398,100", "318", "0.994", ""],
        ["2026", "Mar", "5,376,600", "305", "0.953", ""],
        ["2026", "Apr", "5,359,800", "322", "1.007", "override"],
        ["2026", "May", "5,338,200", "331", "1.013", ""],
        ["2026", "Jun", "5,315,900", "326", "1.005", ""],
        ["2026", "Jul", "5,297,700", "340", "1.031", ""],
        ["2026", "Aug", "5,276,100", "319", "0.984", "your input"],
        ["2026", "Sep", "5,258,400", "—", "—", "your input"],
    ]
    marks = {}
    for r_i, row in enumerate(rows):
        marks[(r_i, 3)] = {"kind": "input" if row[5] == "your input" else "engine"}
        marks[(r_i, 4)] = {"kind": "override"} if row[5] == "override" else {"kind": "engine"}
    gw = 38 + sum(widths) + 4
    inner += sheet_grid(gx, gy, gw, headers, widths, rows, cell_marks=marks, row_h=34)
    inner += sheet_tabs(gx, wy + wh - 24, ["Actual", "Imp_Base", "Predict", "Analysis", "+ what-if"], 0)

    # right column: callouts
    rx = wx + 578
    ry0 = gy + 6
    inner += R(rx, ry0, 585, 118, CELL, rx=10, stroke=HAIR)
    inner += T(rx + 20, ry0 + 30, "what the cells mean", 10.5, SOFT, 600, MONO, None, "2")
    inner += CIR(rx + 26, ry0 + 56, 9, AMBER_BG, AMBER)
    inner += T(rx + 26, ry0 + 60, "1", 10.5, AMBER, 600, SANS, "middle")
    inner += T(rx + 44, ry0 + 60, "input cell — yours; the chain recomputes downstream in seconds", 12, INK)
    inner += CIR(rx + 26, ry0 + 86, 9, "#171a13", GREEN)
    inner += T(rx + 26, ry0 + 90, "2", 10.5, GREEN, 600, SANS, "middle")
    inner += T(rx + 44, ry0 + 90, "engine cell — click to see its chain and its check receipt", 12, INK)
    inner += CIR(rx + 26, ry0 + 116, 9, PURPLE_BG, PURPLE)
    inner += T(rx + 26, ry0 + 120, "3", 10.5, PURPLE, 600, SANS, "middle")
    inner += T(rx + 44, ry0 + 120, "override — your hand on the answer, with a note and your name", 12, INK)

    # override note card
    ny = ry0 + 140
    inner += R(rx, ny, 585, 150, CELL, rx=10, stroke=PURPLE, sw=1.2)
    inner += T(rx + 20, ny + 30, "OVERRIDE  ·  Apr SDR 1.007", 12, PURPLE, 600, MONO)
    inner += T(rx + 20, ny + 58, "note   “board stress case — hold SDR flat”, J.Z., today 11:04", 12.5, INK)
    inner += T(rx + 20, ny + 84, "downstream   Predict · Analysis · 2026 Baseline  (recomputed 4.1 s)", 12, SOFT)
    inner += T(rx + 20, ny + 110, "undo   one click — the engine's value is never deleted", 12, SOFT)
    inner += T(rx + 20, ny + 134, "written back to workbook?   ○ no   ● yes, as a marked cell", 12, SOFT)

    # chain strip
    cy2 = ny + 176
    inner += R(rx, cy2, 585, 44, PANEL, rx=10, stroke=HAIR)
    inner += T(rx + 18, cy2 + 27, "chain", 10.5, SOFT, 600, MONO, None, "2")
    inner += T(rx + 66, cy2 + 27, "Actual → Imp_Base → Predict → Analysis   ·   88,526 refs", 12.5, INK, None, MONO)

    inner += footer(H - 26, "Why it lands:", "identity kept — they type, override, sign. Deleted is the copy-paste, not the judgement.")
    return svg(W, H, inner)


# ================================================================ concept 3

def c3():
    W, H = 1240, 872
    wx, wy, ww, wh = 30, 132, 1180, 650
    inner = header(
        "CONCEPT 3  ·  ANSWERS: IDENTITY + FEAR",
        "The What-if Bench — the manipulation becomes the point",
        "The one question Excel punishes you for — “what if the numbers come in differently?” — becomes a dial and a 4-second run. Sells as a headache-killer, never as modernisation.")

    inner += win(wx, wy, ww, wh, True, "")
    # question bar
    qy = wy + 38
    inner += R(wx + 20, qy + 12, ww - 140, 44, CELL, rx=10, stroke=AMBER, sw=1.2)
    inner += T(wx + 40, qy + 40, "If 2026 SDRs come in 8% better than baseline, what do we book?", 14.5, INK)
    inner += R(wx + 30 + len("If 2026 SDRs come in 8% better than baseline, what do we book?") * 7.7 + 8, qy + 26, 2, 16, AMBER)
    inner += R(wx + ww - 104, qy + 12, 84, 44, AMBER, rx=10)
    inner += T(wx + ww - 62, qy + 40, "Ask", 14.5, "#20180a", 600, SANS, "middle")

    # left pane: dials
    lx, ly = wx + 20, qy + 78
    lw = 420
    inner += T(lx, ly, "SCENARIO DIALS", 10.5, SOFT, 600, MONO, None, "2")
    inner += T(lx + 150, ly, "one dial = one input cell the bench owns", 11, FAINT)
    dials = [
        ("2026 annual SDR vs baseline", 0.68, "+8%", AMBER),
        ("long-run trend improvement / yr", 0.34, "1.5%", AMBER),
        ("missing-week imputation", None, "auto", AMBER),
    ]
    dy = ly + 30
    for name, frac, val, col in dials:
        inner += T(lx, dy, name, 12.5, INK)
        if frac is not None:
            track_w = lw - 90
            inner += R(lx, dy + 16, track_w, 6, "#26271f", rx=3)
            inner += R(lx, dy + 16, track_w * frac, 6, col, rx=3)
            knob_x = lx + track_w * frac
            inner += CIR(knob_x, dy + 19, 9, PAPER, col, 2)
            vtw = len(val) * 8 + 18
            inner += R(lx + track_w + 14, dy + 6, vtw, 26, AMBER_BG, rx=6, stroke=col, sw=1)
            inner += T(lx + track_w + 14 + vtw / 2, dy + 24, val, 12.5, col, 600, MONO, "middle")
        else:
            segs = ["auto", "hold flat", "linear"]
            sx = lx
            for s_i, s in enumerate(segs):
                sw_ = len(s) * 8 + 22
                on = s == "auto"
                inner += R(sx, dy + 10, sw_, 30, AMBER_BG if on else CELL, rx=7, stroke=col if on else HAIR, sw=1.2)
                inner += T(sx + sw_ / 2, dy + 30, s, 12, col if on else SOFT, 600 if on else 400, SANS, "middle")
                sx += sw_ + 8
        dy += 74
    inner += LN(lx, dy + 4, lx + lw, dy + 4)
    inner += T(lx, dy + 30, "① you never touch formulas — you set the year's answer", 12, SOFT)
    inner += T(lx, dy + 54, "② dials live on the sheet too (see Concept 2's amber cells)", 12, SOFT)
    inner += T(lx, dy + 78, "③ save as scenario → it becomes a sibling of board base", 12, SOFT)

    # divider
    div = lx + lw + 30
    inner += LN(div, qy + 12, div, wy + wh - 20)

    # right pane: what changes
    rx = div + 26
    rw = wx + ww - rx - 20
    inner += T(rx, ly, "WHAT CHANGES  ·  vs board base", 10.5, SOFT, 600, MONO, None, "1.5")
    trows = [
        ("2026 expected deaths", "188,300", "182,100", "−6,200", GREEN),
        ("2026 overall SDR", "1.005", "0.925", "−0.080", GREEN),
        ("quickest prior board case", "—", "185,040", "−2,940", GREEN),
        ("cells you touched", "0", "0", "0", GREEN),
    ]
    ty = ly + 26
    inner += T(rx, ty, "measure", 11, FAINT, 600, SANS)
    inner += T(rx + 250, ty, "base", 11, FAINT, 600, MONO, "end")
    inner += T(rx + 340, ty, "what-if", 11, FAINT, 600, MONO, "end")
    inner += T(rx + 430, ty, "Δ", 11, FAINT, 600, MONO, "end")
    for i, (m, b, s, d, dc) in enumerate(trows):
        yy = ty + 26 + i * 34
        if i % 2 == 0:
            inner += R(rx - 8, yy - 18, rw, 30, CELL, rx=6)
        inner += T(rx, yy, m, 12.5, INK)
        inner += T(rx + 250, yy, b, 12.5, SOFT, None, MONO, "end")
        inner += T(rx + 340, yy, s, 12.5, INK, 600, MONO, "end")
        inner += T(rx + 430, yy, d, 12.5, dc, 600, MONO, "end")
    # mini bars
    by2 = ty + 26 + 4 * 34 + 24
    inner += T(rx, by2 - 10, "expected deaths, 2026", 11, FAINT)
    bars = [("board base", 188.3, 1.0, SOFT), ("what-if", 182.1, 0.966, AMBER), ("prior case", 185.0, 0.982, PURPLE)]
    bx = rx
    for name, v, hfrac, col in bars:
        bh = 44 + (v - 180) * 4  # illustrative scale, truncated axis
        inner += R(bx, by2 + 88 - bh, 92, bh, col, rx=4)
        inner += T(bx + 46, by2 + 88 - bh - 8, f"{v:.1f}k", 11.5, INK, 600, MONO, "middle")
        inner += T(bx + 46, by2 + 108, name, 11, SOFT, None, SANS, "middle")
        bx += 120
    inner += T(rx, by2 + 128, "axis truncated — the deltas are the point", 10.5, FAINT)
    inner += R(rx, by2 + 140, rw, 40, GREEN_BG, rx=9)
    inner += T(rx + 16, by2 + 165, "computed in 4.1 s  ·  your workbook untouched  ·  receipt saved next to your base", 12.5, GREEN)

    # bottom banner inside window
    by = wy + wh - 20
    inner += T(wx + 20, by, "the sell: “next time the board asks what-if” — not “we modernised your Excel”", 12.5, FAINT)

    inner += footer(H - 26, "Why it lands:", "it gives the manipulation back — easier than Excel, unmistakably theirs.")
    return svg(W, H, inner)


# ================================================================ concept 4

def c4():
    W, H = 1240, 836
    inner = header(
        "CONCEPT 4  ·  ANSWERS: FEAR",
        "The pain front door — speak headaches, never sophistication",
        "The tool has no opinion about the actuary. It kills errands. Nothing on screen ever says what they did was waste; everything says their afternoon is theirs again.")

    inner += T(W / 2, 178, "What hurts today?", 30, INK, 600, SERIF, "middle")

    cards = [
        ("clock", "Rebuilds take all morning",
         ["One run does the chain. You review a",
          "diff instead of retyping columns."],
         "opens: the bench"),
        ("link", "Links break between files",
         ["77 tabs checked cell-by-cell — 88,526",
          "references — a receipt saved every run."],
         "opens: link check"),
        ("check", "Nobody trusts last quarter's number",
         ["89 checks against your own workbook.",
          "Everything that changed is named."],
         "opens: proof drawer"),
    ]
    cw, ch, gap = 376, 250, 16
    x0 = (W - (cw * 3 + gap * 2)) / 2
    cy = 220
    for i, (glyph, title, lines, link) in enumerate(cards):
        cx = x0 + i * (cw + gap)
        inner += R(cx, cy, cw, ch, PANEL, rx=16, stroke=HAIR, sw=1.5)
        icx, icy = cx + 46, cy + 46
        inner += CIR(icx, icy, 17, "#241d0f", AMBER, 1.3)
        if glyph == "clock":
            inner += LN(icx, icy - 7, icx, icy, AMBER, 1.8)
            inner += LN(icx, icy, icx + 6, icy + 3, AMBER, 1.8)
        elif glyph == "link":
            inner += (f'<circle cx="{icx - 4}" cy="{icy}" r="6" fill="none" '
                      f'stroke="{AMBER}" stroke-width="1.8"/>'
                      f'<circle cx="{icx + 5}" cy="{icy}" r="6" fill="none" '
                      f'stroke="{AMBER}" stroke-width="1.8"/>')
        else:
            inner += T(icx, icy + 6, "✓", 17, AMBER, 600, SANS, "middle")
        inner += T(cx + 78, cy + 52, title, 16.5, INK, 600, SANS)
        for l_i, ln_ in enumerate(lines):
            inner += T(cx + 30, cy + 108 + l_i * 22, ln_, 12.5, SOFT)
        inner += LN(cx + 30, cy + ch - 56, cx + cw - 30, cy + ch - 56)
        inner += T(cx + 30, cy + ch - 28, link + "  →", 12.5, AMBER, 600, SANS)

    # receipt strip
    ry = cy + ch + 34
    inner += R(x0, ry, cw * 3 + gap * 2, 96, CELL, rx=14, stroke=GREEN, sw=1.2)
    inner += T(x0 + 26, ry + 34, "the house rules", 10.5, GREEN, 600, MONO, None, "2")
    inner += T(x0 + 26, ry + 62, "your name signs the answer — the engine carries the boxes.   "
                                "wording rule: never “errors found in your file”, only “matches” and “worth a look”.", 13, INK)
    inner += T(x0 + 26, ry + 84, "last run: matches your workbook · 89/89 · differences: 0 — the review queue is empty", 12, SOFT)

    inner += footer(H - 26, "Why it lands:", "the product is introduced as the painkiller for today's errands, never as proof they were slow.")
    return svg(W, H, inner)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in [("c1_sidecar", c1), ("c2_grid_bench", c2),
                     ("c3_whatif_bench", c3), ("c4_pain_door", c4)]:
        (OUT / f"{name}.svg").write_text(fn(), encoding="utf-8")
        print("wrote", name)


if __name__ == "__main__":
    main()
