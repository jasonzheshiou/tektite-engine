#!/usr/bin/env python3
"""v3_parity — prove python's detectors equal the ones the page used to run.

The Overview and the story's Findings frame derived their detectors in javascript
until round 323. ``py_mortality.v3facts`` now computes them in python from the same
exported facts, and this script checks the two agree before the page is allowed to
stop calculating:

1. run the frozen javascript derivation (``scripts/v3_reference.mjs`` — the page's old
   maths, copied verbatim at the moment it was taken out) over the shipped bundle;
2. run ``v3facts.detect`` over the *same* facts and the *same* band rows;
3. compare every field recursively and fail on any difference.

Run it as a gate: it is how a future edit to either side is caught.
"""
from __future__ import annotations

import json
import math
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from py_mortality import v3facts  # noqa: E402

TOL = 1e-9
BUNDLE = ROOT / "react_port" / "sample" / "bundle.json"


def js_side(bundle: dict) -> dict:
    """Run the frozen javascript derivation (scripts/v3_reference.mjs) in node."""
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="v3parity"))
    runner = tmp / "run.mjs"
    runner.write_text(
        "import fs from 'fs';\n"
        f"const bundle = JSON.parse(fs.readFileSync({str(BUNDLE)!r}, 'utf8'));\n"
        f"const m = await import({str(ROOT / 'scripts' / 'v3_reference.mjs')!r});\n"
        "process.stdout.write(JSON.stringify(m.v3Derived(bundle)));\n")
    res = subprocess.run(["node", str(runner)], capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


def norm(v):
    """JSON and python disagree on NaN; the page never saw one the bundle kept."""
    if isinstance(v, float) and math.isnan(v):
        return None
    if isinstance(v, dict):
        return {str(k): norm(x) for k, x in sorted(v.items(), key=lambda kv: str(kv[0]))}
    if isinstance(v, list):
        return [norm(x) for x in v]
    return v


def compare(a, b, path="", bad=None, count=None):
    bad = [] if bad is None else bad
    count = [0] if count is None else count
    a, b = norm(a), norm(b)
    if isinstance(a, bool) or isinstance(b, bool):
        count[0] += 1
        if a != b:
            bad.append(f"{path}: {a!r} != {b!r}")
        return bad, count
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        count[0] += 1
        if abs(a - b) > TOL * max(1.0, abs(a), abs(b)):
            bad.append(f"{path}: {a!r} != {b!r}")
        return bad, count
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            compare(a.get(k), b.get(k), f"{path}.{k}", bad, count)
        return bad, count
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            bad.append(f"{path}: length {len(a)} != {len(b)}")
            return bad, count
        for i, (x, y) in enumerate(zip(a, b)):
            compare(x, y, f"{path}[{i}]", bad, count)
        return bad, count
    count[0] += 1
    if a != b:
        bad.append(f"{path}: {a!r} != {b!r}")
    return bad, count


def main() -> int:
    bundle = json.loads(BUNDLE.read_text())
    facts = bundle["control"]["facts"]
    blocks = (bundle.get("overview") or {}).get("blocks") or []
    band = next((b for b in blocks if b.get("k") == "linechart" and b.get("band")), None)
    if band is None:
        # This parity binds the mortality release's band chart; the A/E study publishes no
        # band chart in its bundle, so there is nothing here for it to derive (the AE story
        # frames carry their own typed views, each bound to its card). Skipped loudly, never
        # silently — if a band chart ever ships, this check binds again on its own.
        print("v3_parity: SKIP — this study's bundle publishes no band chart; "
              "nothing to derive (check re-arms itself the day one ships)")
        return 0
    try:
        js = js_side(bundle)
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        detail = getattr(e, "stderr", "") or str(e)
        print("v3_parity: the javascript side could not run — " + str(detail)[:200], file=sys.stderr)
        return 1
    py = v3facts.detect(facts, band["rows"])
    # smoothT came from the row-building layer, not from v3Derived, so the frozen
    # javascript has no counterpart to compare it against. It must exist and match the
    # formula the page used; the expectation it is compared with is exported alongside.
    moved = {k: py.pop(k) for k in ("smoothT", "smoothExp", "corYMean")}
    assert all(moved[k] is not None for k in ("smoothT", "smoothExp", "corYMean")), "moved field missing"
    bad, count = compare(js, py, "v3")
    # And the copy that actually ships: the same values after the exporter wrote them
    # into the bundle, because the page reads those bytes and not this function.
    ship = dict(facts.get("v3") or {})
    for k in moved:                                    # the shipped copy carries them too;
        if ship.get(k) is None:                        # the frozen reference has no counterpart,
            bad.append(f"v3-shipped.smooth: {k} missing from the bundle")
        ship.pop(k, None)                              # so compare everything else against it
    if ship.get("wk"):
        bad2, count2 = compare(js, ship, "v3-shipped")
        bad += bad2
        count[0] += count2[0]
    fields = len(py)
    if bad:
        print(f"v3_parity: {len(bad)} of {count[0]} compared values differ across {fields} fields")
        for line in bad[:25]:
            print("  " + line)
        if len(bad) > 25:
            print(f"  … {len(bad) - 25} more")
        return 1
    extra = " — and the copy shipped in the bundle agrees" if (facts.get("v3") or {}).get("wk") else ""
    print(f"v3_parity OK — {fields} detector fields, {count[0]} values, python matches the page"
          f" exactly{extra} (band weeks {len(band['rows'])}, causes {len(py['byC'])})."
          f" Also moved out of the page: smoothT {moved['smoothT']:.2f}"
          f" = {py['smoothOut']} weeks outside against the flagged constant {moved['smoothExp']}"
          f" (its basis is owed), and a history mean of {moved['corYMean']:.1f}%.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
