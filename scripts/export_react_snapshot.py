#!/usr/bin/env python3
"""export_react_snapshot — the build-contract check between export and bundle.

The mortality study's snapshot builder assembled the bundle's block streams from
mortality modules. Here the study's own assembler (`py_ae/export_control.py`) already
emits the complete bundle — so this step verifies the handoff instead of rebuilding it:
`sample/bundle.json` must exist with the five bundle keys, the nineteen control keys, and
a verification count that agrees with itself. `react_port/build.mjs` then gzips it whole
into the single-file app. Run after export_control, before npm build.

    .venv/bin/python scripts/export_react_snapshot.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "react_port" / "sample" / "bundle.json"

CONTROL_KEYS = {"abs_inputs", "ai", "askGuide", "deckReport", "defs", "facts", "folder",
                "graph", "grids", "inference", "inputs", "jobs", "libraries", "meta",
                "outputs", "pivots", "signoff", "sources", "words"}
BUNDLE_KEYS = {"control", "meta", "overview", "terminology", "verification"}


def main() -> int:
    if not BUNDLE.is_file():
        print("bundle.json is missing — run scripts/export_control.py first")
        return 1
    b = json.loads(BUNDLE.read_text(encoding="utf-8"))
    missing = BUNDLE_KEYS - set(b)
    if missing:
        print(f"bundle.json is missing keys: {sorted(missing)}")
        return 1
    ctl = b["control"]
    absent = CONTROL_KEYS - set(ctl)
    if absent:
        print(f"control is missing keys: {sorted(absent)}")
        return 1
    v = ctl["signoff"]["verification"]
    if v["checks_passed"] != v["checks_total"]:
        print(f"refusing to ship a failing study: {v['checks_passed']}/{v['checks_total']} checks pass")
        return 1
    print(f"snapshot ok: {len(ctl['jobs'])} jobs · {v['checks_passed']}/{v['checks_total']} checks · "
          f"{len(b['verification']['blocks'])} verification blocks · "
          f"{BUNDLE.stat().st_size / 1e6:.2f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
