#!/usr/bin/env python3
"""Two repos, one body — the A/E study and its canonical twin must never drift.

The canonical twin is https://github.com/jasonzheshiou/tektite-engine, checked
out beside this repo (default: /run/media/jason/New Volume/GitHub_Projects/tektite-engine,
override with TEKTITE_SIBLING). This gate compares every curated path — the
engine, the scripts, the built app, the requirements pins — byte for byte, in
both directions, and fails on any difference or any one-sided file.

This is a gate on purpose: a study commit cannot pass while its canonical twin
carries different bytes. The fix is never to relax the gate; it is
`scripts/sync_tektite.py`, which copies, commits and pushes the twin in one move.
Run from the twin itself it does nothing — there is no twin of the twin.
"""
import os
import sys
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SIBLING = Path(os.environ.get("TEKTITE_SIBLING", "/run/media/jason/New Volume/GitHub_Projects/tektite-engine"))

# the curated contract: what this study owes its canonical twin, and nothing more
# (README.md differs on purpose; film media, Source docs and mortality benchmarks stay out)
DIRS = ["engine", "py_mortality", "py_ae", "scripts", "tests", "react_port/src", "react_port/dist", "react_port/sample", "defs",
        "benchmarks", "Source/mixed_signals"]
FILES = ["requirements.txt", "data/digests.json"]  # LICENSE and the workbook are the twin's own, not study-body
SKIP_NAMES = {"__pycache__", ".ombuild", "node_modules", ".git"}


def blob(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:12]


def walk(base: Path, rel: str):
    root = base / rel
    if not root.is_dir():
        return
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_NAMES]
        for f in sorted(filenames):
            yield Path(dirpath, f).relative_to(base)


def is_twin() -> bool:
    import subprocess
    url = subprocess.run(["git", "-C", str(ROOT), "remote", "get-url", "origin"],
                         text=True, capture_output=True).stdout
    return "tektite-engine" in url


def main() -> int:
    if is_twin():
        print("two_repos_check: this IS the canonical twin — nothing to compare against. OK")
        return 0
    if not (SIBLING / ".git").exists():
        print(f"two_repos_check: SKIP — no canonical twin checkout at {SIBLING}")
        print("  (run scripts/sync_tektite.py once to create it; a fresh clone elsewhere may skip)")
        return 0
    problems = []
    mine = {}
    theirs = {}
    for rel in DIRS:
        for p in walk(ROOT, rel):
            mine[str(p)] = blob(ROOT / p)
        for p in walk(SIBLING, rel):
            theirs[str(p)] = blob(SIBLING / p)
    for rel in FILES:
        if (ROOT / rel).is_file():
            mine[rel] = blob(ROOT / rel)
        if (SIBLING / rel).is_file():
            theirs[rel] = blob(SIBLING / rel)
    for k in sorted(set(mine) | set(theirs)):
        if k in mine and k not in theirs:
            problems.append(f"  only in THIS study: {k}")
        elif k in theirs and k not in mine:
            problems.append(f"  only in canonical twin: {k}")
        elif mine[k] != theirs[k]:
            problems.append(f"  differs: {k}  (study {mine[k]} vs twin {theirs[k]})")
    if problems:
        print(f"two_repos_check: FAIL — {len(problems)} drift(s) between this study and {SIBLING}:")
        print("\n".join(problems[:20]))
        if len(problems) > 20:
            print(f"  ... and {len(problems) - 20} more")
        print("run: .venv/bin/python scripts/sync_tektite.py   (copies, commits and pushes the twin)")
        return 1
    print(f"two_repos_check: OK — {len(mine)} curated files byte-identical with the canonical twin")
    return 0


if __name__ == "__main__":
    sys.exit(main())
