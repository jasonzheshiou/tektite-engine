"""
draw_flow.py — round-2 concepts: no spreadsheet metaphor anywhere.

f0_real_flow    the actual files compressed to INPUTS -> CALCULATE -> ANSWER
                (every number measured from docs/mirror_graph/links.json)
f1_flowboard    home = the flow itself: 5 step-cards, status dots, one action
f2_run_checklist a run = a checklist that ticks itself; human only looks + signs
f3_answer_card  one number first; the path on click; the tabs only on demand

Import the drawing primitives from round 1 so the style stays identical.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from draw_concepts import (AMBER, AMBER_BG, CELL, FAINT, GREEN, GREEN_BG, HAIR,
                           INK, LN, MONO, PANEL, PAPER, PURPLE, PURPLE_BG,
                           R, CIR, SANS, SERIF, T, esc, footer, header, svg,
                           win, OUT)


def arr_down(x, y1, y2, colour=HAIR, w=8):
    return (f'<line x1="{x}" y1="{y1}" x2="{x}" y2="{y2 - 2}" stroke="{colour}" stroke-width="1.6"/>'
            f'<path d="M {x - w / 2} {y2 - 6} L {x + w / 2} {y2 - 6} L {x} {y2} Z" fill="{colour}"/>')


def arr_right(x1, y, x2, colour=HAIR):
    return (f'<line x1="{x1}" y1="{y}" x2="{x2 - 4}" y2="{y}" stroke="{colour}" stroke-width="1.6"/>'
            f'<path d="M {x2 - 8} {y - 5} L {x2} {y} L {x2 - 8} {y + 5} Z" fill="{colour}"/>')


def chipbox(x, y, text, colour=INK, bg=None, size=10.5, stroke=None):
    w = len(text) * (size * 0.62) + 14
    return (R(x, y, w, 22, bg or CELL, rx=6, stroke=stroke or HAIR, sw=1),
            T(x + w / 2, y + 15, text, size, colour, 500, MONO, "middle"),
            w)


def band_label(y, text, colour=AMBER):
    return T(40, y, text, 11, colour, 600, MONO, None, "2.5")


def info_card(x, y, w, h, title, line, stat, dot=None):
    out = R(x, y, w, h, PANEL, rx=12, stroke=HAIR, sw=1.4)
    if dot:
        out += CIR(x + 22, y + 26, 5, dot)
        out += T(x + 36, y + 31, title, 14.5, INK, 600)
    else:
        out += T(x + 18, y + 31, title, 14.5, INK, 600)
    out += T(x + 18, y + 55, line, 11.5, SOFT_ := "#9a9587")
    out += T(x + 18, y + h - 16, stat, 11, AMBER, None, MONO)
    return out


SOFT = "#9a9587"


# ================================================================= f0 real flow

def f0():
    W, H = 1240, 790
    inner = header("THE REAL FILES, ABSTRACTED — EVERY NUMBER MEASURED FROM THE FILES",
                   "Inputs → Calculations → Answer: the whole study on one page",
                   "77 tabs, 88,526 formula references, compressed to three bands. This is what to show first — not the workbooks.")

    # ---- band 1: inputs
    inner += band_label(158, "1 · INPUTS — what you hand over")
    cards = [
        ("latest death counts", "Dec25 data + 8 cause files", "9,735 + 8 × 2,071 cells"),
        ("reference tables", "population / exposure denominators", "Table 3.3 read by 6,755 cells"),
        ("the SDR record so far", "every week's expected deaths to date", "28,179 formulas · fed 14,695×"),
        ("prediction inputs", "Pred_Data", "read by 4,522 cells"),
    ]
    xs = [40, 340, 640, 940]
    for (t, l, s), x in zip(cards, xs):
        inner += info_card(x, 170, 284, 92, t, l, s, AMBER)

    arr = arr_down(620, 266, 312)
    inner += arr

    # ---- band 2: calculations
    inner += band_label(306, "2 · CALCULATE — the engine does exactly three jobs", GREEN)
    jobs = [
        (40, "the weekly baseline",
         [["SDRs", "Weekly SDRs"], ["Annual SDRs", "check"]],
         "9,513 + 21,591 formulas"),
        (430, "fill the missing weeks",
         [["Actual + Actual_SDR", "Imp_Base"], ["→ Predict"]],
         "Imp_Base alone: 30,602 formulas"),
        (820, "assemble the expectation",
         [["Seasonality", "2023 Percentiles"], ["2026 Annual SDR → 2026 Baseline"]],
         "2026 Baseline: nothing feeds it — pure answer"),
    ]
    for x, name, rows, note in jobs:
        inner += R(x, 318, 380, 168, PANEL, rx=12, stroke=HAIR, sw=1.4)
        inner += T(x + 18, 344, name, 14.5, INK, 600)
        yy = 358
        for row in rows:
            cx = x + 14
            for i, lbl in enumerate(row):
                c1, c2, cw = chipbox(cx, yy, lbl, GREEN, bg="#171a13")
                inner += c1 + c2
                cx += cw
                if i < len(row) - 1:
                    inner += arr_right(cx + 2, yy + 11, cx + 20, GREEN)
                    cx += 22
            yy += 32
        inner += T(x + 18, 462, note, 11, SOFT, None, MONO)

    inner += arr_down(620, 490, 536)

    # ---- band 3: answers
    inner += band_label(530, "3 · ANSWER — where it goes", PURPLE)
    outs = [
        ("verification", "89 checks · 2026 Baseline · SDR graph", GREEN),
        ("Cuts", "Actual · Predict · Age-Sex cuts", AMBER),
        ("Cases", "covid tables · COVID graph · Percentiles", PURPLE),
        ("deck + graphs", "Table 1.5 · excess-by-cause graphs", SOFT),
    ]
    for (t, l, d), x in zip(outs, xs):
        out = R(x, 542, 284, 78, PANEL, rx=12, stroke=HAIR, sw=1.4)
        out += CIR(x + 22, 568, 5, d)
        out += T(x + 36, 573, t, 14.5, INK, 600)
        out += T(x + 18, 598, l, 11.5, SOFT)
        inner += out

    inner += footer(H - 26, "the whole study, one sentence:",
                    "count the deaths → work out what we would expect → show the gap. the 77 tabs are plumbing under this sentence.")
    return svg(W, H, inner)


# ================================================================= f1 flowboard

def f1():
    W, H = 1240, 640
    wx, wy, ww, wh = 30, 132, 1180, 424
    inner = header("CONCEPT F1  ·  HOME = THE FLOW ITSELF",
                   "The Flowboard — five cards, one action, zero cells",
                   "The home screen is the flow from f0, live: every step as a card with a status dot. Green done · amber you · grey waiting.")

    inner += win(wx, wy, ww, wh, True, "mortality.study / this week")
    hy = wy + 38
    inner += T(wx + 26, hy + 34, "Mortality study — week ending 29 Nov", 16, INK, 600, SERIF)
    inner += CIR(wx + ww - 260, hy + 29, 5, AMBER)
    inner += T(wx + ww - 248, hy + 34, "1 thing waiting on you", 12.5, AMBER)

    steps = [
        ("data in", "done 09:12", ["Dec25 drop landed", "(8 cause files)"], GREEN),
        ("weekly baseline", "done · 4.1 s", ["expected-per-week", "refreshed"], GREEN),
        ("2026 expectation", "done · 1.9 s", ["percentiles +", "seasonality joined"], GREEN),
        ("cross-check", "WAITING ON YOU", ["2 small differences", "to glance at"], AMBER),
        ("ready to send", "after your sign-off", ["names your answer,", "files the receipt"], "#4a4a42"),
    ]
    cw, ch, pitch = 204, 172, 228
    x0 = wx + 26
    y0 = hy + 62
    for i, (t, st, lines, d) in enumerate(steps):
        x = x0 + i * pitch
        hl = d == AMBER
        inner += R(x, y0, cw, ch, PANEL if not hl else "#241d0f", rx=12,
                   stroke=AMBER if hl else HAIR, sw=1.6 if hl else 1.2)
        inner += CIR(x + 22, y0 + 28, 6, d)
        inner += T(x + 18, y0 + 62, t, 15, INK, 600)
        inner += T(x + 18, y0 + 86, st, 11.5, d if hl else SOFT, 600 if hl else 400)
        for li, seg in enumerate(lines):
            inner += T(x + 18, y0 + 116 + li * 18, seg, 11.5, SOFT)
        if i < 4:
            inner += arr_right(x + cw + 2, y0 + ch / 2, x + cw + 22)

    ab = y0 + ch + 30
    inner += R(wx + 26, ab, ww - 52, 62, AMBER_BG, rx=12, stroke=AMBER, sw=1.2)
    inner += T(wx + 48, ab + 38, "waiting on you (one thing): 2 differences worth a glance — nothing else open", 14, INK)
    inner += R(wx + ww - 168, ab + 13, 128, 36, AMBER, rx=8)
    inner += T(wx + ww - 104, ab + 36, "Open them ▸", 13, "#20180a", 600, SANS, "middle")
    inner += T(wx + 26, ab + 92, "everything else already ran · nothing to type · click any card for that step's own story", 12, FAINT)

    inner += footer(H - 26, "why this is easier than a grid:",
                    "status is colour, work is a card, your only move is one button — nothing to learn.")
    return svg(W, H, inner)


# ================================================================= f2 checklist

def f2():
    W, H = 1240, 760
    wx, wy, ww, wh = 190, 132, 860, 552
    inner = header("CONCEPT F2  ·  A RUN = A CHECKLIST",
                   "The Run Sheet — it ticks itself, you look and sign",
                   "Preflight-listing (Gawande): one line per step. Of seven steps, you ever do three — place the file, look at differences, sign.")

    inner += win(wx, wy, ww, wh, True, "this week's run")
    ty = wy + 38
    inner += T(wx + 26, ty + 34, "Run this week's update", 16, INK, 600, SERIF)
    inner += R(wx + 26, ty + 52, ww - 52, 5, CELL, rx=2)
    inner += R(wx + 26, ty + 52, (ww - 52) * 0.55, 5, AMBER, rx=2)

    rows = [
        ("✓", GREEN, "09:42:01", "new files arrived (Dec25 + 8 cause files)", "you"),
        ("✓", GREEN, "09:42:02", "links intact — 88,526 references checked", ""),
        ("✓", GREEN, "09:42:06", "weekly baseline recomputed — 9,513 formulas", ""),
        ("●", AMBER, "09:42:07", "assembling the 2026 expectation … 2 s", ""),
        ("○", FAINT, "—", "cross-check against verification — 89 checks", ""),
        ("○", FAINT, "—", "differences worth a glance — will wait for your eyes", "you"),
        ("○", FAINT, "—", "sign-off — your name goes on the answer", "you"),
    ]
    ry = ty + 84
    for glyph, col, ts, txt, who in rows:
        inner += T(wx + 30, ry + 5, glyph, 14, col, 600, SANS)
        inner += T(wx + 58, ry + 5, ts, 11, FAINT, None, MONO)
        inner += T(wx + 140, ry + 5, txt, 13.5, INK if col != FAINT else SOFT)
        if who:
            inner += T(wx + ww - 40, ry + 5, who, 11, FAINT, None, MONO, "end")
        inner += LN(wx + 26, ry + 20, wx + ww - 26, ry + 20)
        ry += 46

    by = ry + 20
    inner += R(wx + 26, by, 236, 44, AMBER, rx=9)
    inner += T(wx + 144, by + 28, "Open the differences", 13.5, "#20180a", 600, SANS, "middle")
    inner += R(wx + 278, by, 250, 44, PANEL, rx=9, stroke=HAIR, sw=1.4)
    inner += T(wx + 403, by + 28, "Sign off — J.Z. (after review)", 12.5, FAINT, 500, SANS, "middle")
    inner += T(wx + 26, by + 76, "the only human acts in the whole run: look at the differences · sign", 12.5, SOFT)

    inner += footer(H - 26, "why this is easier than Excel:",
                    "the job becomes watching green lines appear, and one signature — competence untouched, errands gone.")
    return svg(W, H, inner)


# ================================================================= f3 answer card

def f3():
    W, H = 1240, 700
    wx, wy, ww, wh = 30, 132, 1180, 480
    inner = header("CONCEPT F3  ·  ONE NUMBER, THEN THE PATH, THEN THE CELLS",
                   "The Answer Card — progressive disclosure, three levels",
                   "NN/g: show a few things first, disclose depth on request. A new analyst sees one number and one sentence; the full grid is two clicks deep, never on the home screen.")

    inner += win(wx, wy, ww, wh, True, "")
    qy = wy + 38
    inner += T(wx + 26, qy + 38, "What did the data say this year?", 17, INK, 600, SERIF)
    inner += R(wx + ww - 152, qy + 16, 126, 36, PANEL, rx=9, stroke=HAIR, sw=1.3)
    inner += T(wx + ww - 89, qy + 39, "ask another ▸", 12, SOFT, None, SANS, "middle")

    # the one number
    ax, ay, aw, ah = wx + 26, qy + 66, ww - 52, 150
    inner += R(ax, ay, aw, ah, PANEL, rx=14, stroke=AMBER, sw=1.4)
    inner += T(ax + 40, ay + 96, "+900", 58, AMBER, 600, SERIF)
    inner += T(ax + 240, ay + 52, "more deaths than expected · 2026", 16, INK, 600)
    inner += T(ax + 240, ay + 82, "actual 188,300   ·   expected 187,400   ·   SDR 1.005   ·   (+0.5%)", 13.5, SOFT, None, MONO)
    inner += T(ax + 240, ay + 110, "source: verification — 89/89 checks match · run 09:42", 12, GREEN)

    # level-2 pills
    py = ay + ah + 20
    pills = ["see the path — 3 steps", "change a number", "compare versions"]
    px = ax
    for i, p in enumerate(pills):
        on = i == 0
        w_ = len(p) * 7.6 + 34
        inner += R(px, py, w_, 38, AMBER_BG if on else PANEL, rx=19,
                   stroke=AMBER if on else HAIR, sw=1.3)
        inner += T(px + w_ / 2, py + 24, p, 13, AMBER if on else INK, 600 if on else 400, SANS, "middle")
        px += w_ + 12

    # the disclosed path
    ly = py + 62
    inner += R(ax, ly, aw, 128, CELL, rx=12)
    inner += T(ax + 22, ly + 30, "THE PATH — one click deep:", 10.5, SOFT, 600, MONO, None, "2")
    stepsx = ax + 22
    path = [("count the deaths", "Dec25 + causes → Actual"),
            ("work out expected", "SDRs + Percentiles → 2026 Baseline"),
            ("show the gap", "188,300 ÷ 187,400 = 1.005")]
    for i, (t, s) in enumerate(path):
        inner += T(stepsx, ly + 62, f"{i + 1}.", 13, AMBER, 600, MONO)
        inner += T(stepsx + 22, ly + 62, t, 14, INK, 600)
        inner += T(stepsx + 22, ly + 86, s, 11.5, SOFT, None, MONO)
        if i < 2:
            inner += arr_right(stepsx + 250, ly + 66, stepsx + 268)
        stepsx += 288
    inner += T(ax + 22, ly + 116, "click any step → that step's story (file → tab → cells) — the third level, only for whoever wants it", 11.5, FAINT)

    inner += footer(H - 26, "why this is easier than a dashboard:",
                    "level one answers the question; the workbook never needs to be mentioned until level three.")
    return svg(W, H, inner)


# ================================================================= f4 control page

def f4():
    W, H = 1240, 856
    inner = header("YOUR THREE BANDS, ANNOTATED — CALLED A PIPELINE CANVAS / DATA APP",
                   "The Control Page — every band gets click-through",
                   "inputs: load / replace / add · calculations: ego-view showing what flows in and out · outputs: pivot-style re-cuts that save back as cards.")

    # ---- band 1
    inner += band_label(150, "1 · INPUTS — cards, not cells: every load versioned + validated")
    c = R(40, 160, 380, 86, PANEL, rx=12, stroke=HAIR, sw=1.4)
    c += CIR(394, 176, 7, GREEN)
    c += T(394, 180, "✓", 9, "#0d1408", 600, SANS, "middle")
    c += T(58, 188, "Dec25 data", 14.5, INK, 600)
    c += T(58, 210, "12,480 rows · latest drop", 11.5, SOFT)
    c1, c2, cw = chipbox(58, 218, "v3 · today 09:12", GREEN, bg="#171a13")
    c += c1 + c2
    c += R(58 + cw + 10, 218, 74, 22, CELL, rx=6, stroke=HAIR, sw=1)
    c += T(58 + cw + 47, 233, "Replace ▸", 10, AMBER, 500, MONO, "middle")
    inner += c

    c = R(430, 160, 380, 86, PANEL, rx=12, stroke=HAIR, sw=1.4)
    c += CIR(784, 176, 7, GREEN)
    c += T(784, 180, "✓", 9, "#0d1408", 600, SANS, "middle")
    c += T(448, 188, "cause files × 8", 14.5, INK, 600)
    c += T(448, 210, "FLU · PNE · CANCER · HEART …", 11.5, SOFT)
    c1, c2, cw = chipbox(448, 218, "all aligned to SDRs weeks", GREEN, bg="#171a13")
    c += c1 + c2
    inner += c

    inner += R(820, 160, 380, 86, "none", rx=12, stroke=FAINT, sw=1.4, dash="5 4")
    inner += T(1010, 196, "+ add input", 14.5, AMBER, 600, SANS, "middle")
    inner += T(1010, 220, "a new file becomes a new card here", 11.5, FAINT, None, SANS, "middle")

    inner += arr_down(620, 250, 294)

    # ---- band 2
    inner += band_label(284, "2 · CALCULATE — click a job: its ego-view, one hop deep")
    jobs = [
        (40, "the weekly baseline", "ran 4.1 s · fresh", GREEN),
        (430, "fill the missing weeks", "clicked", AMBER),
        (820, "2026 expectation", "STALE — new drop since", AMBER),
    ]
    for x, name, st, col in jobs:
        hl = (x == 430)
        inner += R(x, 294, 380, 96, "#241d0f" if hl else PANEL, rx=12,
                   stroke=AMBER if hl else HAIR, sw=1.6 if hl else 1.2)
        inner += T(x + 18, 322, name, 14, INK, 600)
        c1, c2, cw = chipbox(x + 18, 336, st, col, bg="#171a13")
        inner += c1 + c2
        inner += T(x + 18, 380, "click → what flows in · what it does · what flows out", 11, FAINT)

    # ego-view popover for the clicked job
    px, py, pw, ph = 430, 402, 660, 148
    inner += f'<path d="M 620 390 L 612 402 L 628 402 Z" fill="{PANEL}" stroke="{AMBER}"/>'
    inner += R(px, py, pw, ph, PANEL, rx=12, stroke=AMBER, sw=1.5)
    inner += T(px + 20, py + 26, "EGO-VIEW — fill the missing weeks", 11, AMBER, 600, MONO, None, "1.5")
    inner += T(px + 20, py + 52, "in", 11, SOFT, 600, MONO)
    inner += T(px + 52, py + 52, "Actual (9,550 refs)  +  Actual_SDR (9,550 refs)", 12.5, INK)
    inner += T(px + 20, py + 76, "does", 11, SOFT, 600, MONO)
    inner += T(px + 52, py + 76, "fills gaps in the death record — 30,602 formulas of imputation", 12.5, INK)
    inner += T(px + 20, py + 100, "out", 11, SOFT, 600, MONO)
    inner += T(px + 52, py + 100, "Predict → feeds the weekly answer", 12.5, INK)
    inner += R(px + 20, py + 112, 150, 26, AMBER_BG, rx=6, stroke=AMBER, sw=1)
    inner += T(px + 95, py + 129, "show 20 rows in", 11, AMBER, 500, MONO, "middle")
    inner += R(px + 180, py + 112, 150, 26, CELL, rx=6, stroke=HAIR, sw=1)
    inner += T(px + 255, py + 129, "show the rules", 11, SOFT, 500, MONO, "middle")

    inner += arr_down(500, 556, 598)

    # ---- band 3
    inner += band_label(590, "3 · ANSWER — re-cut PivotTable-style")
    inner += R(40, 600, 250, 110, PANEL, rx=12, stroke=GREEN, sw=1.4)
    inner += T(58, 630, "verification", 14.5, INK, 600)
    inner += T(58, 654, "89/89 checks match", 12.5, GREEN)
    inner += T(58, 678, "your name signed 09:42", 11, FAINT)

    inner += R(306, 600, 566, 110, PANEL, rx=12, stroke=HAIR, sw=1.4)
    # hover lineage strip
    inner += R(560, 578, 300, 20, "#0c0d0a", rx=6, stroke=HAIR, sw=1)
    inner += T(336, 592, "from 2026 Baseline + Actual · 4.1 s ago", 10, SOFT, None, MONO)
    inner += T(324, 626, "SDR by quarter", 14.5, INK, 600)
    facets = ["year ▾", "cause ▾", "age ▾", "sex ▾", "covid ▾"]
    fx = 324
    for f_ in facets:
        c1, c2, cw = chipbox(fx, 638, f_, AMBER, bg="#241d0f", size=10)
        inner_ = c1 + c2
        inner += inner_
        fx += cw + 8
    inner += T(324, 700, "drag a facet onto rows / columns / filters — instant re-cut", 11, FAINT)
    for bi, bh in enumerate((18, 26, 34, 28)):
        inner += R(700 + bi * 42, 692 - bh, 30, bh, AMBER if bi == 2 else "#3a3a30", rx=3)
    inner += T(700, 706, "", 9)

    inner += R(888, 600, 312, 110, "none", rx=12, stroke=FAINT, sw=1.4, dash="5 4")
    inner += T(1044, 646, "+ re-cut", 14.5, AMBER, 600, SANS, "middle")
    inner += T(1044, 670, "every saved view lands here as a new card", 11, FAINT, None, SANS, "middle")

    inner += footer(H - 24, "the names to use:",
                    "Alteryx-style pipeline canvas · dbt-style lineage ego-view · a data app — and a PivotTable for the answer band.")
    return svg(W, H, inner)


def main():
    for name, fn in [("f0_real_flow", f0), ("f1_flowboard", f1),
                     ("f2_run_checklist", f2), ("f3_answer_card", f3),
                     ("f4_control_page", f4)]:
        (OUT / f"{name}.svg").write_text(fn(), encoding="utf-8")
        print("wrote", name)


if __name__ == "__main__":
    main()
