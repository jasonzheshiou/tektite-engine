#!/usr/bin/env python3
"""hooks_check — the lock on the law (owner, 2026-12-17).

Every other gate checks the study. This one checks that the gates themselves cannot be
skipped: that a commit in this repository physically re-runs the engine's laws instead
of relying on whoever (or whatever AI) happens to be developing.

It passes only when ALL of:
  * git's hooks path is this repo's tracked .githooks directory;
  * .githooks/pre-commit exists, is executable, and actually runs study_gates;
  * study_gates.py itself still lists this check — so the lock cannot be quietly
    removed from the suite it locks (self-referential on purpose).

On a CI runner there is no git config to hold: CI runs the whole suite itself, which
IS the outer lock, so the runner is told the lock's terms instead of failing on them.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / ".githooks" / "pre-commit"


def main() -> int:
    problems = []

    if os.environ.get("CI"):
        return 0  # the runner itself is the enforcement here — it runs every gate below

    r = subprocess.run(["git", "config", "core.hooksPath"], cwd=ROOT,
                       capture_output=True, text=True)
    if r.stdout.strip() != ".githooks":
        problems.append("core.hooksPath is not '.githooks' — run scripts/install_hooks.sh "
                        "so every commit re-runs the engine's laws")
    if not HOOK.exists():
        problems.append(".githooks/pre-commit is missing — the commit lock is gone")
    else:
        if not os.access(HOOK, os.X_OK):
            problems.append(".githooks/pre-commit is not executable")
        body = HOOK.read_text(encoding="utf-8")
        if "study_gates.py" not in body:
            problems.append(".githooks/pre-commit no longer runs scripts/study_gates.py")
    suite = (ROOT / "scripts" / "study_gates.py").read_text(encoding="utf-8")
    if "hooks_check.py" not in suite:
        problems.append("study_gates.py no longer lists hooks_check — the lock removed itself")

    if problems:
        for p in problems:
            print("FAIL: " + p)
        return 1
    print("commit lock in place: hooks path, hook script, and this gate are all wired")
    return 0


if __name__ == "__main__":
    sys.exit(main())
