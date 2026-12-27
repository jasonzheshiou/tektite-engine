#!/usr/bin/env python3
"""new_study — scaffold a study the engine already knows how to read.

The template is the cashflow swap study (tests/studies/cashflow): it is the artefact that
proves the engine reads a study with no mortality word in it, so a new study starts from a
folder that already passes the same law — not from invented prose. The scaffold lands in
`studies/<name>/`, gets checked the moment it is written, and prints what to do next.

    .venv/bin/python scripts/new_study.py earnings [--dir PATH]
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "tests" / "studies" / "cashflow"


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if not a.startswith("--")]
    if not args:
        print("usage: new_study.py NAME [--dir PATH]")
        return 2
    name = args[0]
    dest = Path(argv[argv.index("--dir") + 1]) if "--dir" in argv else ROOT / "studies" / name
    if dest.exists():
        print(f"new_study: {dest} already exists — a study folder is never overwritten")
        return 1
    shutil.copytree(TEMPLATE, dest)
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "study_check.py"), str(dest)],
                       capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip())
    if r.returncode:
        return r.returncode
    print(f"""
study scaffolded at {dest}

next steps —
  1. rename the cards: each file's CARD passport (name, plain, uses, exempt) is the study's own words
  2. replace calculations/* with your run: a card computes, a file per figure it publishes
  3. run your gates against it: study_check reads the folder the way every surface does
  4. when it publishes facts, wire the exporter the way this repo's export_control.py does —
     the engine is the calculator; the reader only slices what the cards exported
""")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
