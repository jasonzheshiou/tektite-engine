#!/usr/bin/env python3
"""study_check — read any study's engine folder the way the engine reads it.

Generic conformance for a study directory (this repo's `engine/`, a scaffold from
scripts/new_study.py, or the cashflow swap study): scan it, report every card, stage and
problem, and fail by name on anything the registry law forbids. It consults no bundle: the
bundle-specific cross-check for the mortality study stays in engine_folder_check.py.
This is the engine reading many studies (D-924), in one command.

    .venv/bin/python scripts/study_check.py [DIR]      # default: engine/
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from py_mortality import enginefolder  # noqa: E402


def main(argv: list[str]) -> int:
    target = Path(argv[1]) if len(argv) > 1 else ROOT / "engine"
    if not target.is_dir():
        print(f"study_check: no engine folder at {target}")
        return 1
    rep = enginefolder.scan(target)
    for p in rep["problems"]:
        print(f"  ✗ {p.get('file') or p.get('stage')}: {p.get('problem')}")
    if rep["problems"]:
        print(f"study_check: {target} — {len(rep['problems'])} problem(s), {len(rep['cards'])} cards")
        return 1
    by_stage: dict[str, int] = {}
    for c in rep["cards"]:
        by_stage[c.get("stage", "?")] = by_stage.get(c.get("stage", "?"), 0) + 1
    stages = " · ".join(f"{k} {v}" for k, v in sorted(by_stage.items()))
    print(f"study_check OK — {target}: {rep['files']} cards ({stages}); reads clean, ids unique")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
