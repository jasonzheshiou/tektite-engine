"""build_fresh.py — prove the served bundle is at least as new as its inputs.

The other gates read *sources* or the *built artifact*; none of them notices
when a source is edited and the build is skipped — then every content check
still passes because it reads the fresh source, while users are served the
stale dist/index.html. This gate closes that hole: it mirrors the exact input
set react_port/build.mjs reads and fails if any input is newer than the
bundle it feeds.

Input set, straight from build.mjs (react_port/build.mjs):
  - src/main.jsx is the esbuild entry (line 15) and esbuild follows every
    import from it, so the whole react_port/src/** tree is an input;
  - src/styles.css is read and inlined (line 28) — inside that tree;
  - sample/bundle.json is gzipped into the page (lines 33, 39);
  - template.html is the HTML shell (line 43).
Output checked: react_port/dist/index.html (line 53).

Pass: one summary line, exit 0. Fail: list each offender, exit 1.
--dist <path> overrides the bundle path (test only; default is the real one).

Run: .venv/bin/python scripts/build_fresh.py
"""
import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORT = ROOT / "react_port"


def inputs():
    """Every file build.mjs reads, resolved relative to repo root."""
    files = sorted(p for p in (PORT / "src").rglob("*") if p.is_file())
    files += [PORT / "sample" / "bundle.json", PORT / "template.html"]
    return [p for p in files if p.exists()]


def age(path, now):
    return max(0, int(now - path.stat().st_mtime))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dist", default=str(PORT / "dist" / "index.html"),
                    help="bundle path to check (default react_port/dist/index.html)")
    args = ap.parse_args()
    dist = Path(args.dist)
    if not dist.is_file():
        print(f"build_fresh: MISSING {dist.relative_to(ROOT) if dist.is_relative_to(ROOT) else dist}"
              " — the served bundle does not exist; run: node react_port/build.mjs")
        sys.exit(1)

    now = time.time()
    dist_mtime = dist.stat().st_mtime
    ins = inputs()
    offenders = [p for p in ins if p.stat().st_mtime > dist_mtime]
    if offenders:
        print(f"build_fresh: STALE BUNDLE — {len(offenders)} input(s) newer than "
              f"dist/index.html; rebuild: node react_port/build.mjs")
        for p in offenders:
            print(f"  stale bundle — newer than dist/index.html: "
                  f"{p.relative_to(ROOT)} (age {age(p, now)}s)")
        sys.exit(1)

    newest = max(ins, key=lambda p: p.stat().st_mtime)
    print(f"build_fresh: dist/index.html is fresh — {len(ins)} inputs checked, "
          f"newest input {newest.relative_to(ROOT)} age {age(newest, now)}s, "
          f"dist age {age(dist, now)}s")


if __name__ == "__main__":
    main()
