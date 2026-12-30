#!/usr/bin/env python3
"""One command, both repos. Copies the curated body of this study into the
canonical twin (github.com/jasonzheshiou/tektite-engine), commits it there with
this study's commit line, and pushes. Film media, README and the twin's own
records stay untouched — the curated list is scripts/two_repos_check.py's.

Usage:  .venv/bin/python scripts/sync_tektite.py [message]
Run it BEFORE committing the study commit, then commit the study; its gate
(two_repos_check) proves the twin carries the same bytes. Clone-on-first-use:
if the twin checkout is missing it is cloned from origin first.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SIBLING = Path(os.environ.get("TEKTITE_SIBLING", "/run/media/jason/New Volume/GitHub_Projects/tektite-engine"))
ORIGIN = "git@github.com:jasonzheshiou/tektite-engine.git"
RS = ["rsync", "-a", "--delete", "--exclude", "__pycache__", "--exclude", "*.pyc", "--exclude", "node_modules", "--exclude", "build/"]
DIRS = ["engine", "py_mortality", "py_ae", "scripts", "tests", "react_port/src", "react_port/dist", "react_port/sample", "defs",
        "benchmarks", "Source/mixed_signals"]
FILES = ["requirements.txt", "data/digests.json"]  # LICENSE and the workbook belong to the twin, not the study body


def sh(*args, cwd=None):
    r = subprocess.run(args, cwd=cwd, text=True, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"FAILED {' '.join(args)}\n{r.stdout}{r.stderr}")
    return (r.stdout or "").strip()


def main() -> int:
    if not (ROOT / "docs").is_dir():
        sys.exit("sync_tektite.py runs from the study repo, never from the twin.")
    if not (SIBLING / ".git").exists():
        SIBLING.parent.mkdir(parents=True, exist_ok=True)
        sh("git", "clone", "--quiet", ORIGIN, str(SIBLING))
        print(f"cloned canonical twin at {SIBLING}")
    sh("git", "-C", str(SIBLING), "checkout", "--quiet", "main")
    # a twin worktree is derived content: leftovers from an interrupted earlier sync are reset,
    # never kept — the study is the only source of truth for curated paths
    if sh("git", "-C", str(SIBLING), "status", "--porcelain"):
        sh("git", "-C", str(SIBLING), "reset", "--hard", "--quiet")
    sh("git", "-C", str(SIBLING), "pull", "--quiet", "--rebase", "origin", "main")
    # a twin must run the same gates as any clone: it gets the same setup, once
    if not (SIBLING / ".venv/bin/python").exists():
        sh("python3", "-m", "venv", ".venv", cwd=str(SIBLING))
        sh(".venv/bin/pip", "install", "-q", "-r", "requirements.txt", cwd=str(SIBLING))
    if not (SIBLING / "react_port/node_modules/acorn").exists():
        sh("npm", "--prefix", "react_port", "install", "--silent", cwd=str(SIBLING))
    if (SIBLING / ".githooks").is_dir():
        hp = subprocess.run(["git", "-C", str(SIBLING), "config", "--get", "core.hooksPath"],
                            text=True, capture_output=True).stdout.strip()
        if hp != ".githooks":
            sh("bash", "scripts/install_hooks.sh", cwd=str(SIBLING))
    for d in DIRS:
        src = ROOT / d
        if src.is_dir():
            subprocess.run(RS + [f"{src}/", f"{SIBLING / d}/"], check=True)
    for f in FILES:
        src = ROOT / f
        if src.is_file():
            (SIBLING / f).parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(RS + [str(src), str(SIBLING / f)], check=True)
    dirty = sh("git", "-C", str(SIBLING), "status", "--porcelain")
    if not dirty:
        print("canonical twin already carries these exact bytes — nothing to commit.")
        return 0
    head = sh("git", "-C", str(ROOT), "log", "--format=%h %s", "-1")
    msg = sys.argv[1] if len(sys.argv) > 1 else f"sync from A/E study {head}"
    sh("git", "-C", str(SIBLING), "add", "-A")
    sh("git", "-C", str(SIBLING), "-c", "user.name=jason", "-c", "user.email=jasonzheshiou@users.noreply.github.com",
       "commit", "-q", "-m", msg)
    sh("git", "-C", str(SIBLING), "push", "-q", "origin", "main")
    tip = sh("git", "-C", str(SIBLING), "log", "--oneline", "-1")
    print(f"canonical twin committed and pushed: {tip}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
