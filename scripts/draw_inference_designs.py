"""
draw_inference_designs.py — five SVG concept mocks for making the Inference lab
readable (docs/redesign/inference_designs.svg).

The problem (measured 2026-12-06): the lab renders 33 tests as ~40 text-only rows
of the same shape — a long sentence left, `stat · p-value` right. 565 words with
17 parentheticals in one column; significant and non-significant rows differ only
by a small ✓; jargon (Welch t-test, Bonferroni, ±SE, "100th pct") sits inline;
nothing is drawn even though the header promises "each with its evidence graph".

Five concepts, each attacking a different failure:

  A  verdict-first cards     plain sentence in charge, stats demoted   -> no verdicts
  B  evidence graphs         per-row sparkline + ONE number           -> wall of text
  C  significance filter     "19 of 33 hold" bar, exploratory folded  -> uniform weight
  D  cause × test heatmap    one glance answers "what about dementia?" -> scanning cost
  E  story ladder            5 questions, one card each               -> no narrative

Static UI mocks on purpose: these are drawings of screens, not screens.
House style (palette/fonts/helpers) follows scripts/draw_concepts.py.
"""
from __future__ import annotations

from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "docs" / "redesign"

PAPER, PANEL, CELL, HAIR = "#121310", "#191a16", "#1e1f1a", "#2c2d26"
INK, SOFT, FAINT = "#e9e5db", "#9a9587", "#6b685e"
AMBER, GREEN, PURPLE, RED, BLUE = "#e2a63f", "#7dc96e", "#b48ae2", "#e06c5f", "#79a8d0"
AMBER_BG, GREEN_BG, PURPLE_BG, RED_BG = "#2b2313", "#1c2818", "#251f2e", "#2a1a18"

SANS = "Carlito, 'DejaVu Sans', sans-serif"
SERIF = "Caladea, 'DejaVu Serif', serif"
MONO = "'DejaVu Sans Mono', ui-monospace, monospace"

W = 2160
PW, PH = 672, 604          # panel w/h
GAP = 24


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def T(x, y, s, size=14, color=INK, weight="normal", family=SANS, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" '
            f'fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{esc(s)}</text>')


def BOX(x, y, w, h, fill=PANEL, rx=8, stroke=None, sw=1, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    st = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"{st}{d}/>'


def chip(x, y, s, fg=GREEN, bg=None, size=11.5, mono=False):
    w = len(s) * (size * 0.60) + 16
    bg = bg or PANEL
    return (f'<rect x="{x}" y="{y}" width="{w:.0f}" height="{size + 11:.0f}" rx="{(size + 11) / 2:.0f}" fill="{bg}" stroke="{fg}" stroke-width="1"/>'
            + T(x + w / 2, y + size + 2, s, size, fg, "bold", MONO if mono else SANS, "middle"))


def wrap(s, n):
    words, lines, cur = s.split(), [], ""
    for w_ in words:
        if len(cur) + len(w_) + 1 > n:
            lines.append(cur); cur = w_
        else:
            cur = (cur + " " + w_).strip()
    if cur:
        lines.append(cur)
    return lines


def para(x, y, s, n=64, size=12.5, color=SOFT, lh=17):
    out, yy = "", y
    for ln in wrap(s, n):
        out += T(x, yy, ln, size, color)
        yy += lh
    return out


def spark(x, y, w, h, vals, color=GREEN, dot=4.5, last=None):
    lo, hi = min(vals), max(vals)
    pts = []
    for i, v in enumerate(vals):
        px = x + w * i / (len(vals) - 1)
        py = y + h - h * (v - lo) / (hi - lo or 1)
        pts.append(f"{px:.1f},{py:.1f}")
    line = f'<polyline points="{" ".join(pts)}" fill="none" stroke="{color}" stroke-width="2.5" stroke-linejoin="round"/>'
    line += f'<circle cx="{pts[-1].split(",")[0]}" cy="{pts[-1].split(",")[1]}" r="4" fill="{color}"/>'
    return line


def row(x, y, w, h, left, right, rc=FAINT, size=13):
    return (BOX(x, y, w, h, CELL, 6, HAIR)
            + T(x + 12, y + h / 2 + 4.5, left, size, INK)
            + T(x + w - 12, y + h / 2 + 4.5, right, size, rc, "bold", MONO, "end"))


def panel(x, y, tag, title, fixes, cost, inner, star=False):
    o = BOX(x, y, PW, PH, PANEL, 10, HAIR, 1.5)
    o += f'<rect x="{x}" y="{y}" width="{PW}" height="44" rx="10" fill="{CELL}"/>'
    o += T(x + 16, y + 28.5, f"{tag} · {title}", 17, AMBER, "bold")
    if star:
        o += chip(x + PW - 158, y + 10, "★ RECOMMENDED", AMBER, AMBER_BG, 12)
    o += inner
    fy = y + PH - 74
    o += f'<line x1="{x + 16}" y1="{fy - 14}" x2="{x + PW - 16}" y2="{fy - 14}" stroke="{HAIR}"/>'
    o += para(x + 16, fy, "fixes: " + fixes, 78, 12, GREEN)
    o += para(x + 16, fy + 34, "cost: " + cost, 78, 12, FAINT)
    return o


# ── problem banner (the "today" mock) ─────────────────────────────────
def problem():
    x, y, w, h = GAP, 96, W - 2 * GAP, 118
    o = BOX(x, y, w, h, PANEL, 10, HAIR, 1.5)
    o += T(x + 18, y + 26, "Today — one shape, 33 times: a sentence, five numbers, a whisper of a p-value", 16, RED, "bold")
    o += row(x + 18, y + 40, w - 36, 26, "Dementia: 2022–25 mean 17,675 vs 2015–19 14,175 deaths — shift +3,501 ±1,281", "+3,501/yr · p=0.003")
    probs = ["5 numbers per row", "no visuals at all", "jargon inline (Welch · Bonferroni · ±SE)",
             "significant vs not: only a tiny ✓", "no plain-language verdict", "565 words, 17 parentheticals"]
    cx = x + 18
    for p in probs:
        o += chip(cx, y + 78, p, FAINT, CELL)
        cx += len(p) * 6.5 + 30
    return o


# ── A · verdict-first cards ───────────────────────────────────────────
def concept_a(ox, oy):
    def inner():
        o, y = "", oy + 58
        o += T(ox + 16, y, "F2 · era shift — answered:", 12.5, FAINT); y += 26
        o += BOX(ox + 16, y, PW - 32, 112, CELL, 8, HAIR)
        o += T(ox + 32, y + 34, "Dementia deaths jumped since 2022 —", 21, INK, "bold")
        o += T(ox + 32, y + 62, "roughly +3,500 a year over 2015–19.", 21, GREEN, "bold")
        o += chip(ox + 32, y + 76, "holds after correction", GREEN, GREEN_BG, 11)
        o += T(ox + 230, y + 87, "Welch t-test · p=0.003", 11, FAINT, family=MONO); y += 126
        for verb, stat, col, mark in [
                ("Cancer is also climbing: +4,722 a year.", "p<0.001 · ✓ holds", GREEN, GREEN),
                ("Heart deaths actually fell: −902 a year.", "p=0.023 · exploratory", FAINT, FAINT)]:
            o += BOX(ox + 16, y, PW - 32, 56, CELL, 7, HAIR)
            o += T(ox + 30, y + 24, verb, 15, INK, "bold")
            o += T(ox + 30, y + 44, stat, 11.5, col, family=MONO)
            o += T(ox + PW - 30, y + 34, "▸ show numbers", 11.5, FAINT, anchor="end")
            y += 64
        o += T(ox + 16, y + 6, "one sentence per finding — the reader never has to decode the row", 11.5, FAINT)
        return o
    return inner()


# ── B · evidence graphs ───────────────────────────────────────────────
def concept_b(ox, oy):
    def inner():
        o, y = "", oy + 60
        rows_ = [("Dementia", [3.1, 3.3, 3.4, 3.6, 3.9, 4.2, 4.6, 5.0, 5.5, 6.1, 6.6], "+3.5%/yr", GREEN, "✓"),
                 ("Cancer", [7.0, 7.2, 7.4, 7.6, 7.9, 8.2, 8.6, 8.9, 9.4, 9.9, 10.4], "+1.5%/yr", GREEN, "✓"),
                 ("Heart", [6.5, 6.4, 6.3, 6.2, 6.1, 6.0, 5.9, 5.8, 5.7, 5.6, 5.5], "−2.3%/yr", RED, "✓"),
                 ("Other Heart", [1.7, 1.7, 1.8, 1.8, 1.9, 1.9, 2.0, 2.0, 2.1, 2.1, 2.2], "+2.0%/yr", FAINT, "·")]
        for name, vals, num, col, mark in rows_:
            o += BOX(ox + 16, y, PW - 32, 64, CELL, 7, HAIR)
            o += T(ox + 30, y + 38, name, 14.5, INK, "bold")
            o += spark(ox + 180, y + 12, 240, 40, vals, col)
            o += T(ox + 470, y + 39, num, 17, col, "bold", MONO)
            o += T(ox + PW - 30, y + 39, mark, 17, GREEN if mark == "✓" else FAINT, "bold", anchor="end")
            y += 72
        o += T(ox + 16, y + 4, "the line IS the finding; p-value and ±SE live in a caption under the graph", 11.5, FAINT)
        o += T(ox + 16, y + 21, "the header's promise — “each with its evidence graph” — finally true", 11.5, FAINT)
        return o
    return inner()


# ── C · significance filter ───────────────────────────────────────────
def concept_c(ox, oy):
    def inner():
        o, y = "", oy + 58
        o += BOX(ox + 16, y, PW - 32, 58, AMBER_BG, 8, AMBER)
        o += T(ox + 32, y + 36, "19 of 33 tests survive correction — that's the answer; the other 14 are leads", 14.5, AMBER, "bold")
        y += 72
        o += f'<rect x="{ox + 16}" y="{y}" width="196" height="30" rx="15" fill="{AMBER_BG}" stroke="{AMBER}"/>'
        o += T(ox + 114, y + 20, "what holds (19)", 12.5, AMBER, "bold", anchor="middle")
        o += f'<rect x="{ox + 224}" y="{y}" width="130" height="30" rx="15" fill="{PAPER}" stroke="{HAIR}"/>'
        o += T(ox + 289, y + 20, "all (33)", 12.5, FAINT, anchor="middle")
        y += 40
        o += row(ox + 16, y, PW - 32, 40, "Dementia is rising fastest — +3.5%/yr", "✓ p=0.003", GREEN, 14); y += 48
        o += row(ox + 16, y, PW - 32, 40, "Coroner-referred deaths hit a record share", "✓ p<0.001", GREEN, 14); y += 48
        o += BOX(ox + 16, y, PW - 32, 34, PANEL, 6, HAIR, 1, dash="5 4")
        o += T(ox + PW / 2, y + 22, "+ 14 exploratory rows — folded, one click to open", 12.5, FAINT, anchor="middle")
        y += 52
        o += para(ox + 16, y, "the Bonferroni rule is stated once as a headline count instead of α=0.0015 prose; readers who want the raw list flip the toggle — nothing is deleted.", 74, 12)
        return o
    return inner()


# ── D · cause × test heatmap ──────────────────────────────────────────
def concept_d(ox, oy):
    def inner():
        o, y = "", oy + 58
        tests = ["F1 trend", "F2 era", "F3 winter", "F5 link", "F6 2025"]
        cw, x0 = (PW - 32 - 108) / len(tests), ox + 124
        for i, t in enumerate(tests):
            o += T(x0 + cw * i + cw / 2, y + 10, t, 11.5, FAINT, anchor="middle")
        y += 24
        grid = [("Dementia", [GREEN, GREEN, None, None, GREEN]),
                ("Cancer", [GREEN, GREEN, None, GREEN, GREEN]),
                ("Heart", [RED, RED, None, GREEN, None]),
                ("Flu", [None, None, GREEN, GREEN, None]),
                ("Coroner", [GREEN, None, None, None, AMBER])]
        for name, cells in grid:
            o += BOX(ox + 16, y, 100, 40, CELL, 6, HAIR)
            o += T(ox + 66, y + 25, name, 13, INK, "bold", anchor="middle")
            for i, c in enumerate(cells):
                cx = x0 + cw * i + cw / 2
                if c:
                    o += f'<circle cx="{cx}" cy="{y + 20}" r="9" fill="{c}"/>'
                    o += T(cx, y + 24.5, "↑" if c == GREEN else ("↓" if c == RED else "!"), 11, PAPER, "bold", anchor="middle")
                else:
                    o += f'<circle cx="{cx}" cy="{y + 20}" r="3" fill="{HAIR}"/>'
            y += 46
        y += 8
        o += chip(ox + 16, y, "↑ rose · held", GREEN, GREEN_BG, 11.5) + chip(ox + 118, y, "↓ fell · held", RED, RED_BG, 11.5) + chip(ox + 224, y, "· nothing significant", FAINT, CELL, 11.5)
        y += 40
        o += para(ox + 16, y, "one glance answers “what happened to cause X?” — click a dot and the detail card (A-style) opens under the grid. The 33 findings become a map instead of a list.", 74, 12)
        return o
    return inner()


# ── E · story ladder ──────────────────────────────────────────────────
def concept_e(ox, oy):
    def inner():
        o, y = "", oy + 58
        steps = [("Q1 · Are deaths drifting?", "Six causes climb; two fall. Dementia is fastest (+3.5%/yr).", GREEN, True),
                 ("Q2 · Did 2022–25 break the pattern?", "Yes for dementia and cancer; heart kept falling.", GREEN, True),
                 ("Q3 · Was 2025 extreme?", "Coroner-referred deaths hit their highest of 11 years.", AMBER, False),
                 ("Q4 · Show me the tests", "the full 33-test bench — today's screen, one click away", FAINT, False)]
        for i, (q, a, col, open_) in enumerate(steps):
            h = 84 if open_ else 40
            o += f'<line x1="{ox + 34}" y1="{y}" x2="{ox + 34}" y2="{y + h}" stroke="{HAIR}" stroke-width="2"/>'
            o += f'<circle cx="{ox + 34}" cy="{y + 10}" r="10" fill="{PAPER}" stroke="{col}" stroke-width="2"/>'
            o += T(ox + 34, y + 14, str(i + 1), 11, col, "bold", anchor="middle")
            bx = ox + 62
            o += BOX(bx, y, PW - 78, h, CELL, 7, HAIR)
            o += T(bx + 16, y + 26, q, 14.5, INK, "bold")
            if open_:
                o += T(bx + 16, y + 52, a, 13.5, col)
                o += T(bx + 16, y + 72, "evidence: sparkline + ONE number · ▸ show the test", 11, FAINT)
            else:
                o += T(ox + PW - 30, y + 26, "▸", 15, FAINT, anchor="end")
            y += h + 18
        o += para(ox + 16, y + 4, "the intro paragraph becomes four questions; the reader climbs the ladder in any order, and each rung answers in one sentence before any math.", 72, 12)
        return o
    return inner()


# ── recommendation panel ──────────────────────────────────────────────
def rec(x, y):
    o = BOX(x, y, PW, PH, PANEL, 10, AMBER, 2)
    o += f'<rect x="{x}" y="{y}" width="{PW}" height="44" rx="10" fill="{AMBER_BG}"/>'
    o += T(x + 16, y + 28.5, "★ The pick — A + C together, then B", 17, AMBER, "bold")
    y2 = y + 70
    for t, d in [
        ("Step 1 · A + C", "verdict sentences + the “19 of 33” fold. No new data — re-lay what exists. Words drop ~60%, every row answers “so what?”."),
        ("Step 2 · B", "per-finding sparkline (the cubes already ship weekly + yearly series in the bundle — same facts, drawn)."),
        ("Later · D, E", "heatmap and story ladder after the first two prove the reading order works."),
        ("Non-negotiables", "every number unchanged and click-traceable to its Engine job; exploratory stays visible, only folded; all existing deep links keep working.")]:
        o += T(x + 16, y2, t, 14, INK, "bold")
        o += para(x + 16, y2 + 20, d, 70, 12.5, SOFT)
        y2 += 20 + 17 * len(wrap(d, 70)) + 22
    return o


def main() -> None:
    H = 100 + 118 + GAP + PH + GAP + PH + 36
    inner = problem()
    xs = [GAP, GAP + PW + GAP, GAP + 2 * (PW + GAP)]
    r1 = 100 + 118 + GAP
    inner += panel(xs[0], r1, "A", "verdict-first cards", "no plain verdict — the sentence leads, stats become a caption",
                   "cheap: same rows, re-laid out; copy only", concept_a(xs[0], r1), star=True)
    inner += panel(xs[1], r1, "B", "evidence graphs per finding", "wall of text — the eye compares shapes before reading numbers",
                   "medium: draw from cubes already in the bundle", concept_b(xs[1], r1))
    inner += panel(xs[2], r1, "C", "significance filter up top", "everything-weighs-the-same — 14 exploratory rows folded away",
                   "cheap: a toggle + counts; nothing deleted", concept_c(xs[2], r1))
    r2 = r1 + PH + GAP
    inner += panel(xs[0], r2, "D", "cause × test heatmap", "scanning 33 rows to answer one cause — a dot-grid answers at a glance",
                   "bigger: new grid view + detail drawer", concept_d(xs[0], r2))
    inner += panel(xs[1], r2, "E", "story ladder", "no narrative — four questions replace the 60-word statistics intro",
                   "biggest: re-ordering + guided copy; risks hiding rows", concept_e(xs[1], r2))
    inner += rec(xs[2], r2)
    head = T(GAP, 56, "Inference lab — five ways to make it readable", 30, INK, "bold", SERIF) \
        + T(GAP, 82, "each panel mocks the SAME dementia finding; the problem is 33 findings told as 33 identical text rows", 14, SOFT)
    out = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
           f'<rect width="{W}" height="{H}" fill="{PAPER}"/>{head}{inner}</svg>')
    dest = OUT / "inference_designs.svg"
    dest.write_text(out, encoding="utf-8")
    print(f"wrote {dest} ({len(out) // 1024} KiB)")


if __name__ == "__main__":
    main()
