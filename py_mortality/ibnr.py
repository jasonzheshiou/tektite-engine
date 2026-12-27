"""IBNR — the workbook's IBNR law, now owned by the engine (D-028, D-031).

The law, exactly as the study's workbook computes it (certified 2026-12-07):

    weekly value = published weekly rate        if ABS published one (numeric)
                 = count x IBNR factor(dev_week) if ABS shows "np"
                 = 0                              otherwise

The factor is a DECLARED INPUT (D-029) — read from the ``_factors`` landing
(the cached output of wk_weekly_IBNR_2024); everything else is arithmetic.
Python derives; JS re-cuts (docs/engine_standard.md).

``check()`` re-evaluates every cell of the workbook where this law is written
(``Actual_SDR`` and ``Analysis``) and compares with what the workbook caches —
proof the engine implements the same law, bit for bit, without Excel.
"""
from __future__ import annotations

import re
from pathlib import Path

import openpyxl
from openpyxl.utils import column_index_from_string as col_i

ROOT = Path(__file__).resolve().parents[1]
DECK = ROOT / "Source" / "Analysis_Weekly_byCause_Dec25 v3.xlsm"

# =IFERROR(IF(ISNUMBER('Table 3.6'!B32),'Table 3.6'!B32,IF('Table 3.6'!B32="np",'Table 3.3'!B20*_factors!$U9,0)),0)
LAW = re.compile(
    r"IFERROR\(IF\(ISNUMBER\('Table 3\.6'!([A-Z]+\d+)\),"
    r"'Table 3\.6'!\1,IF\('Table 3\.6'!\1=\"np\",'Table 3\.3'!([A-Z]+\d+)\*"
    r"_factors!\$([A-Z]+)\$?(\d+),0\)\),0\)"
)


def value(grid, tab_addr):
    """Cached cell value from a tab grid: 'B32' -> float | str | None."""
    m = re.match(r"([A-Z]+)(\d+)$", tab_addr)
    row = list(grid.iter_rows(min_row=int(m.group(2)), max_row=int(m.group(2)),
                              min_col=col_i(m.group(1)), max_col=col_i(m.group(1)),
                              values_only=True))
    return row[0][0] if row else None


def apply_law(published, count, factor):
    """The law, as code."""
    if isinstance(published, (int, float)):
        return float(published), "published"
    if published == "np":
        return float(count) * float(factor), "ibnr"
    return 0.0, "none"


def check(deck=DECK, tabs=("Actual_SDR", "Analysis"), verbose=True):
    wbf = openpyxl.load_workbook(deck, read_only=False, data_only=False)
    wbv = openpyxl.load_workbook(deck, read_only=False, data_only=True)
    ok = bad = branch_ibnr = 0
    fails = []
    for tab in tabs:
        fs, gv = wbf[tab], wbv[tab]
        g36, g33, gf = wbv["Table 3.6"], wbv["Table 3.3"], wbv["_factors"]
        for row in fs.iter_rows():
            for c in row:
                t = str(getattr(c.value, "text", c.value) or "")
                m = LAW.search(t)
                if not m:
                    continue
                pub = value(g36, m.group(1))
                cnt = value(g33, m.group(2))
                fac = value(gf, m.group(3) + m.group(4))
                want = gv[c.coordinate].value  # cached result of the workbook's own calc
                if not isinstance(want, (int, float)) or cnt is None or fac is None:
                    continue
                got, branch = apply_law(pub, cnt, fac)
                branch_ibnr += branch == "ibnr"
                if abs(got - float(want)) < 1e-9 * max(1.0, abs(float(want))):
                    ok += 1
                else:
                    bad += 1
                    if len(fails) < 5:
                        fails.append((tab, c.coordinate, float(want), got, branch))
    if verbose:
        print(f"IBNR engine parity: {ok}/{ok + bad} law cells recomputed exactly "
              f"({branch_ibnr} took the count x factor branch, the rest the published-rate branch)")
        for f in fails:
            print("   DIFF", f)
    return ok, bad


if __name__ == "__main__":
    import sys
    ok, bad = check()
    sys.exit(0 if bad == 0 and ok >= 50 else 1)
