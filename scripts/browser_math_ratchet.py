#!/usr/bin/env python3
"""browser_math_ratchet — the browser may place, slice, filter and draw; it may not calculate.

Found by tamper test (2026-12-17): `a * b + 1` added to app source passed every gate and
was committed — because containment only walks the Python run closure. This gate is the
missing physical lock: every JS/JSX file under react_port/src (the app) and engine/
(code cards) has a frozen arithmetic ceiling, measured today.

What counts: arithmetic on values — binary + - * / % **, compound assignment, ++/--,
and Math.* calls. Layout/drawing arithmetic counts too: the ceiling is a per-file ratchet,
so a new drawing formula needs a named raise here, in a commit (a frozen ceiling is a
design signal, not a bug). Comparisons and logical operators are not arithmetic — sorting,
filtering and slicing stay free.

A file not listed must have ZERO arithmetic. `--measure` prints today's table; raising a
number is a decision recorded in the diff of this file.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# frozen 2026-12-17 (measured by --measure) — raise only by a named decision
CEILINGS = {
    # named raise 2026-12-27 (170 → 272): the insight charts insightSeries/dotsAe — the owner's
    # reference-dashboard card in this app's skin. They place the engine-exported A/E paths
    # (py_ae/screen._plot_for ships every row, band bound, segment, marker and label); this
    # file only maps those numbers to pixels — the same drawing-arithmetic family as the
    # spark lines already inside the old ceiling. No statistic is computed on this side.
    'engine/inference/inference-code.jsx': 272,
    'engine/outputs/ai-kit.js': 46,
    # named raise 2026-12-19: the AI frame's run card — the ledger guard (number-token
    # normalisation and the ratio×100 check, the python card's rule in the second language,
    # the standing that asks-router's 41 records) plus recHm, which formats run durations;
    # +7 same day for the server-relay transport (URL completion and timeout arithmetic)
    'engine/outputs/ai-rec.js': 36,
    'engine/outputs/ask-grounding.js': 3,
    'engine/outputs/ask-model.js': 17,
    'engine/outputs/ask-router.js': 41,
    'engine/pivots/pivot-lab.jsx': 500,
    'react_port/src/main.jsx': 8,
    'react_port/src/ui/App.jsx': 13,
    'react_port/src/ui/ask.jsx': 46,
    'react_port/src/ui/blocks.jsx': 72,
    'react_port/src/ui/chartkit.jsx': 52,
    'react_port/src/ui/charts.jsx': 117,
    'react_port/src/ui/common.jsx': 35,
    'react_port/src/ui/control.jsx': 190,
    'react_port/src/ui/defs_views.jsx': 16,
    'react_port/src/ui/enginecanvas.jsx': 22,
    'react_port/src/ui/glyphs.jsx': 18,
    # 249→303 named 2026-12-19: the Findings frame's two placement charts (aeYearSvg,
    # aeFactorSvg) — pixel mapping of the engine-exported A/E grids, the same drawing
    # arithmetic the mortality drill charts already spend here. No study figure is computed.
    # 303 held 2026-12-19: linesSvg was retired the same day (the Assumptions frame shows
    # its inputs as input rows, not drawn charts), so the named raise to 370 is taken back.
    'react_port/src/ui/overview3.jsx': 303,
    'react_port/src/ui/pipeline.jsx': 51,
    'react_port/src/ui/reportdoor.jsx': 3,
    'react_port/src/ui/slides.jsx': 0,
    # 2026-12-17: 454→460. The saved-run work (sign-off on records, picker states, remove)
    # added display-only counts of failed checks (`total - passed`, the pre-existing pattern)
    # and string joins in the new rows — no statistic is computed here; the store does the math.
    'react_port/src/ui/story.jsx': 460,
    'react_port/src/ui/wheeldoor.jsx': 3,
}


def _mask(src: str) -> str:
    """Blank comments/strings/template text/regexes to the placeholder token S, keeping
    `${...}` template expressions as code."""
    out: list[str] = []
    i, n = 0, len(src)

    def read_string(i: int, q: str) -> int:
        # i at opening quote
        i += 1
        while i < n:
            if src[i] == "\\":
                i += 2
                continue
            if src[i] == q:
                return i + 1
            if src[i] == "\n":
                return i
            i += 1
        return n

    while i < n:
        c = src[i]
        nx = src[i + 1] if i + 1 < n else ""
        if c == "/" and nx == "/":
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        if c == "/" and nx == "*":
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c in "'\"":
            i = read_string(i, c)
            out.append(" S ")
            continue
        if c == "`":
            out.append(" S ")
            i += 1
            while i < n:
                if src[i] == "\\":
                    i += 2
                    continue
                if src[i] == "`":
                    i += 1
                    break
                if src[i] == "$" and i + 1 < n and src[i + 1] == "{":
                    # scan the expression to its matching } and keep it as code
                    j = i + 2
                    depth = 1
                    while j < n and depth:
                        ch = src[j]
                        if ch == "\\":
                            j += 2
                            continue
                        if ch in "'\"`":
                            if ch == "`":
                                # nested template: skip to close (approximate, balanced)
                                k = j + 1
                                while k < n:
                                    if src[k] == "\\":
                                        k += 2
                                        continue
                                    if src[k] == "`":
                                        k += 1
                                        break
                                    k += 1
                                j = k
                                continue
                            j = read_string(j, ch)
                            continue
                        if ch == "{":
                            depth += 1
                        elif ch == "}":
                            depth -= 1
                        j += 1
                    out.append(" " + _mask(src[i + 2:j - 1]) + " ")
                    i = j
                    continue
                i += 1
            continue
        if c == "/":
            # regex literal or division? look at previous non-space code char
            p = i - 1
            while p >= 0 and src[p].isspace():
                p -= 1
            prev = src[p] if p >= 0 else "("
            if prev in "(,=:[!&|?{};+-*%<>~^":
                j = i + 1
                in_cls = False
                while j < n:
                    ch = src[j]
                    if ch == "\\":
                        j += 2
                        continue
                    if ch == "[":
                        in_cls = True
                    elif ch == "]":
                        in_cls = False
                    elif ch == "/" and not in_cls:
                        j += 1
                        break
                    elif ch == "\n":
                        break
                    j += 1
                i = j
                out.append(" S ")
                continue
        out.append(c)
        i += 1
    return "".join(out)


TOKEN = re.compile(r"[A-Za-z_$][\w$]*|S|\d+(?:\.\d+)?|\*\*|[+\-*/%]=|\+\+|--|=>|[+\-*/%]|[^\s]")
ARITH = {"+", "-", "*", "/", "%", "**", "+=", "-=", "*=", "/=", "%=", "++", "--"}


def arithmetic_hits(src: str) -> list[tuple[int, str]]:
    """Return [(line, snippet)] for every arithmetic token in code."""
    code = _mask(src)
    toks = TOKEN.findall(code)
    # line numbers by walking offsets
    pos = 0
    lines: list[int] = []
    for m in TOKEN.finditer(code):
        lines.append(code.count("\n", 0, m.start()) + 1)
    hits: list[tuple[int, str]] = []
    valueish = lambda t: bool(re.match(r"^[A-Za-z_$][\w$]*$|^\d", t)) or t in (")", "]", "S")
    for k, t in enumerate(toks):
        if t in ARITH:
            if t in ("+", "-"):
                # binary only: needs a value-ish left token and a value-ish/opening right token
                prev = toks[k - 1] if k else ")("
                nxt = toks[k + 1] if k + 1 < len(toks) else ")"
                if not (valueish(prev) and (valueish(nxt) or nxt in ("(", "!", "S"))):
                    continue
            hits.append((lines[k] if k < len(lines) else 0, t))
        elif t == "Math" and k + 2 < len(toks) and toks[k + 1] == ".":
            hits.append((lines[k] if k < len(lines) else 0, "Math." + toks[k + 2]))
    return hits


def scan() -> list[Path]:
    files = []
    for pat in ("react_port/src/**/*.js", "react_port/src/**/*.jsx",
                "engine/**/*.js", "engine/**/*.jsx"):
        files.extend(ROOT.glob(pat))
    return sorted(set(f for f in files if f.is_file()))


def main(argv: list[str]) -> int:
    measure = "--measure" in argv
    bad = []
    table = {}
    for f in scan():
        rel = str(f.relative_to(ROOT))
        hits = arithmetic_hits(f.read_text(encoding="utf-8"))
        table[rel] = len(hits)
        ceiling = CEILINGS.get(rel, 0)
        if measure:
            continue
        if len(hits) > ceiling:
            excess = len(hits) - ceiling
            where = ", ".join(f":{ln} {s}" for ln, s in hits[-excess:][:8])
            bad.append(f"{rel}: {len(hits)} arithmetic instances, ceiling {ceiling} "
                       f"(+{excess}) — {where}")
        elif len(hits) < ceiling and rel in CEILINGS:
            pass  # a decrease is fine
    if measure:
        print("CEILINGS = {")
        for k in sorted(table):
            print(f'    {k!r}: {table[k]},')
        print("}")
        return 0
    if bad:
        print("FAIL: new arithmetic in app/engine JS — the browser may not calculate; "
              "the number belongs in a python card (docs/engine-laws.md).")
        for b in bad:
            print("  " + b)
        return 1
    total = sum(table.values())
    print(f"browser_math_ratchet OK — {len(table)} files, {total} frozen arithmetic instances, "
          "no file above its ceiling")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
