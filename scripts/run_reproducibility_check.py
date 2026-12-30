#!/usr/bin/env python3
"""run_reproducibility_check.py — Ring 2: the workshop proves the calculator never drifted.

The app (Ring 1) audits itself internally on every run — no external answer key, by owner
law 2026-12-30. But the CODE still needs a witness: a library bump or a bad edit can move a
figure while every internal check stays green. Ring 2 answers that where users never see it:
this gate recomputes the study from the shipped inputs and assumptions and requires the
published record's printed figures to reproduce EXACTLY at their printed rounding — benefit
counts to the claim, person-years and expected to 0.1, A/E to 4dp, the headline to the
same digits. A moved figure fails the commit and names the cell.

The expected side is the study's OWN last signed output, frozen inside data/reports/ —
this repo checking itself against its own certified history, forever, standalone.

Run: .venv/bin/python scripts/run_reproducibility_check.py
"""
from __future__ import annotations

import base64
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    from py_ae import steps

    store = ROOT / "data" / "reports"
    latest = store / "latest.json"
    if not latest.exists():
        print("run_reproducibility_check: no published record to reproduce — nothing to prove yet")
        return 0
    rid = json.loads(latest.read_text()).get("id") or json.loads(latest.read_text()).get("latest")
    rec_path = store / f"{rid}.json"
    if not rec_path.exists():
        print(f"run_reproducibility_check: latest.json names {rid!r}, which is not in the store")
        return 1
    rec = json.loads(rec_path.read_text())
    d = json.loads(gzip.decompress(base64.b64decode(rec["b64"])))
    ctrl = d.get("control") or {}
    want_facts = ctrl.get("facts", {}).get("benefits") or []
    want_head = ctrl.get("meta", {}).get("headline") or {}
    if not want_facts or not want_head:
        print("run_reproducibility_check: the published record carries no figures to reproduce")
        return 1

    misses: list[str] = []
    got = {r["benefit"]: r for r in steps.benefit_table()}
    for w in want_facts:
        g = got.get(w["benefit"])
        if g is None:
            misses.append(f"{w['benefit']}: benefit missing from today's recompute")
            continue
        for key, label in (("actual", "claims"), ("py", "PY"), ("expected", "expected"), ("ae", "A/E")):
            if g[key] != w[key]:
                misses.append(f"{w['benefit']} {label}: published record prints {w[key]}, "
                              f"today's engine recomputes {g[key]}")
    head = steps.headline()
    for key in ("claims", "expected", "py", "ae", "window"):
        if head.get(key) != want_head.get(key):
            misses.append(f"headline {key}: record prints {want_head.get(key)!r}, engine now says {head.get(key)!r}")

    if misses:
        print("run_reproducibility_check: today's engine NO LONGER reproduces the published record "
              f"{rid} — {len(misses)} figure(s) moved:")
        for m in misses[:20]:
            print(f"  ✗ {m}")
        return 1
    print(f"run_reproducibility_check OK — the fresh engine reproduces every printed figure of "
          f"the published record {rid} exactly (Ring 2 witness for a standalone calculator)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
