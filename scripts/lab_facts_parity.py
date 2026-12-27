#!/usr/bin/env python3
"""lab_facts_parity — the Pivot lab's weekly cubes must carry the FIGURES' own bytes.

Two exported facts exist so the lab can cut the weekly-SDR and COVID-prediction figures
(declared homes, docs/owner/FULL_WALK_2026-12-15.md). They are only honest while they are
the exact numbers the python figures draw: ``figures._sdr_timeline`` produces Fig 10-12's
weekly line (and its ex-COVID column is Fig 11's line), and ``load.covid_weekly`` filtered
to 2024-on is what Fig 7 plots. If an export drifts from its figure, the lab quietly becomes
a second calculator — the one thing the law forbids (D-079). This gate is that drift catch.

1. read the shipped bundle (the bytes the app actually carries);
2. recompute each figure's own source frame in python, exactly as the figure reads it;
3. compare week by week, cause by cause; fail on any difference beyond rounding.
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

BUNDLE = ROOT / "react_port" / "sample" / "bundle.json"
TOL = 0.0011   # facts round to 3 dp; 1e-3 + float noise


def main() -> int:
    bundle = json.loads(BUNDLE.read_text())
    facts = bundle["control"]["facts"]
    ws = facts.get("weeklySdr")
    cw = facts.get("covidWeekly")
    problems = []
    if not ws or not cw:
        print("FAIL: bundle is missing weeklySdr or covidWeekly — run scripts/export_control.py "
              "and scripts/export_react_snapshot.py")
        return 1

    # ---- weeklySdr vs the figures' own producer --------------------------------
    from py_mortality import figures
    tl_in = figures._sdr_timeline("All Deaths", excl_covid=False)
    tl_ex = figures._sdr_timeline("All Deaths", excl_covid=True)
    causes = ws["causes"]
    idx = {c: i for i, c in enumerate(causes)}
    if "Ex-COVID" not in idx:
        problems.append("weeklySdr carries no 'Ex-COVID' column — Fig 11's line cannot be cut")
    by_yw = {}
    for r in ws["rows"]:
        by_yw.setdefault((r[0], r[1]), {})[r[2]] = r[3]
    checked_in = checked_ex = 0
    for t in tl_in.itertuples(index=False):
        got = by_yw.get((int(t.year), int(t.week)), {}).get(idx["All Deaths"])
        want = float(t.val)
        checked_in += 1
        if got is None or abs(got - want) > TOL:
            problems.append(f"weeklySdr All Deaths {t.year}-W{int(t.week):02d}: bundle {got} vs figure {want}")
    for t in tl_ex.itertuples(index=False):
        got = by_yw.get((int(t.year), int(t.week)), {}).get(idx.get("Ex-COVID", -1))
        want = float(t.val)
        checked_ex += 1
        if got is None or abs(got - want) > TOL:
            problems.append(f"weeklySdr Ex-COVID {t.year}-W{int(t.week):02d}: bundle {got} vs figure {want}")

    # ---- covidWeekly vs what Fig 7 actually plots ------------------------------
    from py_mortality import load
    fig7 = load.covid_weekly()
    fig7 = fig7[fig7.week_ending >= dt.date(2024, 1, 1)]
    rows_by_we = {r[0]: r for r in cw["rows"]}
    checked_7 = 0
    for r in fig7.itertuples(index=False):
        we = str(r.week_ending)
        row = rows_by_we.get(we)
        if row is None:
            problems.append(f"covidWeekly missing week {we} that Fig 7 plots")
            continue
        checked_7 += 1
        for col, got, want in (("from", row[1], r.from_covid), ("pred24", row[2], r.pred_2024),
                               ("pred25", row[3], r.pred_2025)):
            import math
            if want is None or (isinstance(want, float) and math.isnan(want)):
                if got is not None:
                    problems.append(f"covidWeekly {we} {col}: bundle {got}, figure publishes blank")
            elif got is None or abs(got - float(want)) > 0.06:   # facts round to 1 dp
                problems.append(f"covidWeekly {we} {col}: bundle {got} vs figure {want}")

    if problems:
        for p in problems[:12]:
            print("FAIL:", p)
        print(f"({len(problems)} problems)")
        return 1
    print(f"PASS · weeklySdr ties the figures' own timeline on all {checked_in} weeks incl "
          f"and {checked_ex} ex-COVID · covidWeekly ties Fig 7 on all {checked_7} weeks "
          f"it plots from 2024 on")
    return 0


if __name__ == "__main__":
    sys.exit(main())
