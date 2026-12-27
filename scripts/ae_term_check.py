"""ae_term_check — every definition the engine publishes is findable in the study's glossary.

The mortality term_check compared the app glossary to a workbook-vocabulary list. The A/E
study's vocabulary IS its definition store: each definition must appear in the shipped
terminology with its own name and formula, and nothing may appear that this study never
defined — a glossary entry nobody's arithmetic implements is a promise with no witness.

    .venv/bin/python scripts/ae_term_check.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "react_port" / "sample" / "bundle.json"


def main() -> int:
    b = json.loads(BUNDLE.read_text(encoding="utf-8"))
    defs = {d["name"]: d for d in b["control"]["defs"]}
    tables = [blk for blk in b["terminology"]["blocks"] if blk.get("k") == "table"]
    rows = [r for t in tables for r in t.get("rows") or []]
    glossary = {r.get("term"): r for r in rows}

    problems = []
    for name, d in defs.items():
        row = glossary.get(name)
        if row is None:
            problems.append(f"definition {name!r} is published by the engine but missing from the glossary")
        elif row.get("formula") != d.get("formula"):
            problems.append(f"glossary entry {name!r} states a different formula than the definition card")
    for term in glossary:
        if term not in defs:
            problems.append(f"glossary entry {term!r} matches no definition this study computes — "
                            "a term with no arithmetic behind it")
    if not rows:
        problems.append("the bundle ships no glossary table at all")

    for p in problems:
        print(f"  ✗ {p}")
    if problems:
        print(f"ae_term_check FAILED — {len(problems)} problem(s)")
        return 1
    print(f"ae_term_check OK — {len(rows)} glossary terms, each one a definition with a formula to match")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
