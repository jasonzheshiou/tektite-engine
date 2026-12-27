"""verify_claim.py — the README's flagship honesty number has to be true.

README.md:8 promises "**89/89 verification checks pass**". Until now nothing
checked it: the number lived in prose while its evidence lived in the exported
bundle, so a check added or retired in ``py_mortality/verify.py`` could leave
the docs quietly lying with every other gate still green. This gate compares
the two using the same enumeration the app itself displays.

How the app counts — mirrored, not invented:
  - the Verification tab is ``slides.jsx:157`` ``screen("verification")`` →
    ``Screen`` (``react_port/src/ui/blocks.jsx:357``) → ``Blocks`` over
    ``bundle.verification.blocks``;
  - blocks render on their ``k`` (``blocks.jsx:307``) and only the
    ``k === "table"`` block enumerates checks: ``blocks.jsx:328`` renders
    ``b.rows``, so **one row = one check**;
  - the pass flag is that row's ``result`` cell, rendered verbatim as a column
    (``blocks.jsx:47`` marks ``result`` non-numeric), so a row counts as
    passed when its ``result`` text starts with ``PASS``;
  - the bundle's own summary is the ``k === "metrics"`` block, read the way
    ``detaillevel.jsx:19`` reads it (``items[0].value``, e.g. ``"89/89"``).
    Blocks have varied shapes — some carry ``items``, most do not — so every
    field here is read with ``.get()`` and never indexed.

The claimed integer is parsed out of README.md itself (the flagship
``N/N verification checks pass`` sentence, README.md:8), never hardcoded — so
the guard follows the docs instead of dying before them.

Pass: one summary line, exit 0. Fail: one problem line each, exit 1.

Run: .venv/bin/python scripts/verify_claim.py [--bundle path/to/bundle.json]
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUNDLE = ROOT / "react_port" / "sample" / "bundle.json"
README = ROOT / "README.md"

#: the flagship sentence — "89/89 verification checks pass"
#: the screen claim — "490 tests · 62 findings (13 material / 2 watch)"
SCREEN_CLAIM = re.compile(r"(\d+) tests · (\d+) findings \((\d+) material / (\d+) watch\)")
LIVE_SCREEN = ROOT / "benchmarks" / "eid_screen" / "live_250k.json"
CLAIM = re.compile(r"(\d+)/(\d+) verification checks pass")
#: the bundle's own summary tile — "89/89"
SUMMARY = re.compile(r"(\d+)/(\d+)")


def count_checks(blocks):
    """(total, passed) the way the Verification tab shows them: every row of
    every ``table`` block is a check, its ``result`` text is the pass flag.
    Returns None when no block enumerates anything."""
    rows = [r for b in blocks
            if isinstance(b, dict) and b.get("k") == "table"
            for r in (b.get("rows") or []) if isinstance(r, dict)]
    if not rows:
        return None
    passed = sum(1 for r in rows if str(r.get("result", "")).startswith("PASS"))
    return len(rows), passed


def summary_claim(blocks):
    """(passed, total) from the bundle's own metrics tile, or None if absent."""
    for b in blocks:
        if not isinstance(b, dict) or b.get("k") != "metrics":
            continue
        for item in (b.get("items") or []):
            m = SUMMARY.match(str((item or {}).get("value", "")).strip())
            if m:
                return int(m.group(1)), int(m.group(2))
    return None


def main():
    ap = argparse.ArgumentParser(
        description="README verification count must match the bundle's real checks.")
    ap.add_argument("--bundle", default=str(BUNDLE),
                    help="bundle JSON to read (default react_port/sample/bundle.json)")
    args = ap.parse_args()
    path = Path(args.bundle)
    problems = []

    if not README.is_file():
        print(f"verify_claim: no README.md at {README} — nothing to check the claim against.")
        return 1
    text = README.read_text(encoding="utf-8")
    m = CLAIM.search(text)
    if not m:
        print('verify_claim: README.md carries no "N/N verification checks pass" sentence '
              f"(expected at README.md:8) — restore the claim or retarget this guard.")
        return 1
    line = text[:m.start()].count("\n") + 1
    claim_pass, claim_total = int(m.group(1)), int(m.group(2))
    if claim_pass != claim_total:
        problems.append(f"README.md:{line} claims {claim_pass}/{claim_total} checks pass — "
                        "the flagship sentence is not an all-passing N/N claim")

    total = passed = None
    bundle = None
    if not path.is_file():
        problems.append(f"no bundle at {path} — the claim has nothing to be checked against")
    else:
        try:
            bundle = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            problems.append(f"bundle at {path} is not readable JSON: {exc}")

    if bundle is not None:
        blocks = (bundle.get("verification") or {}).get("blocks")
        if not isinstance(blocks, list):
            problems.append(f"{path}: no verification.blocks list to enumerate checks from")
        elif not blocks:
            problems.append(f"{path}: verification.blocks is empty — the bundle carries no checks")
        else:
            counted = count_checks(blocks)
            if counted is None:
                problems.append(f"{path}: no verification table block enumerates any check "
                                "(the tab would show an empty proof table)")
            else:
                total, passed = counted
                if (claim_pass, claim_total) != (passed, total):
                    problems.append(
                        f"README.md:{line} says {claim_pass}/{claim_total} verification checks "
                        f"pass but {path} carries {total} checks with {passed} passing")
                tile = summary_claim(blocks)
                if tile and tile != (passed, total):
                    problems.append(
                        f"{path}: its own metrics tile says {tile[0]}/{tile[1]} while the table "
                        f"enumerates {total} checks with {passed} passing — the bundle disagrees")

    m2 = SCREEN_CLAIM.search(text)
    if m2:
        c_tests, c_findings, c_mat, c_watch = (int(x) for x in m2.groups())
        line2 = text[:m2.start()].count("\n") + 1
        if not LIVE_SCREEN.is_file():
            problems.append(f"README.md:{line2} claims the full screen but {LIVE_SCREEN} "
                            "is missing — the live-feed witness is gone")
        else:
            live = json.loads(LIVE_SCREEN.read_text(encoding="utf-8"))
            fl = live["findings"] if isinstance(live, dict) and "findings" in live else live
            n_tests = sum(max(1, int(f.get("tests_run") or 0)) for f in fl)
            sev = [f.get("severity") for f in fl]
            got = (n_tests, len(fl), sev.count("material"), sev.count("watch"))
            want = (c_tests, c_findings, c_mat, c_watch)
            if got != want:
                problems.append(
                    f"README.md:{line2} says {c_tests} tests · {c_findings} findings "
                    f"({c_mat} material / {c_watch} watch) but {LIVE_SCREEN} counts "
                    f"{got[0]} · {got[1]} ({got[2]} material / {got[3]} watch)")

    if problems:
        for p in problems:
            print("FAIL ", p)
        print(f"\n{len(problems)} problem(s). The verification count is a promise to a reader: "
              "fix the docs or the bundle, never this guard.")
        return 1
    print(f"verify_claim: README says {claim_pass}/{claim_total} — bundle carries {total} "
          f"checks, {passed} pass — MATCH")
    return 0


if __name__ == "__main__":
    sys.exit(main())
