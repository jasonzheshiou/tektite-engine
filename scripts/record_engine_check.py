#!/usr/bin/env python
"""record_engine_check.py — every saved report is a STATIC engine, byte-proved (owner 2026-12-17).

A saved record is the engine as it ran: its bundle bytes must be complete, self-consistent,
and immutable. This gate checks, for every record in the shared store:

1. the bytes on disk hash to the stamp the store wrote at save time (the store hashes with
   hashlib at save; nobody — not a browser, not an editor — chooses their own pin);
2. the bundle unpacks and carries the WHOLE engine: a graph with nodes AND edges (the map the
   frozen Calculations tab renders), plus defs and the folder band;
3. the index row and the bundle agree on which build generated them;
4. the published pointer (latest.json) names a record that is actually in the store.

Tampering with a stored record's bytes fails here at the next rebuild/commit, and the running
app refuses to open such a record in words (pipeline.jsx openReportBundle). Absence of the
stamp is a failure, never a pass: the migration that stamped the pre-existing records shipped
with this gate.

Run: .venv/bin/python scripts/record_engine_check.py
"""
from __future__ import annotations

import base64
import gzip
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "data" / "reports"


def main() -> int:
    problems: list[str] = []
    try:
        idx = json.loads((REPORTS / "index.json").read_text())
    except FileNotFoundError:
        # A fresh clone has no store: saved records are runtime state that lives beside the
        # running app (bytes the owner's studies produced), never shipped in git. Absence is
        # published, not raised — but a record file with no index to publish it is a lie.
        strays = sorted(p.name for p in REPORTS.glob("*.json")) if REPORTS.is_dir() else []
        strays = [n for n in strays if n != "latest.json"]
        if strays:
            print(f"FAIL: record files with no index to publish them: {', '.join(strays[:5])}")
            return 1
        print("OK — no report store in this checkout (records are runtime state beside the app); "
              "nothing saved, nothing to hide")
        return 0
    except Exception as e:
        print(f"FAIL: the report store index is unreadable: {e}")
        return 1
    ids = {str(r.get("id")) for r in idx}
    for row in idx:
        rid = str(row.get("id"))
        f = REPORTS / f"{rid}.json"
        if not f.is_file():
            problems.append(f"{rid}: index row has no record file")
            continue
        try:
            b64 = json.loads(f.read_text()).get("b64") or ""
        except Exception as e:
            problems.append(f"{rid}: record file is not readable JSON ({e})")
            continue
        if not b64:
            problems.append(f"{rid}: record carries no bytes")
            continue
        pin = (row.get("engine") or {}).get("bundleSha")
        want = hashlib.sha256(str(b64).encode()).hexdigest()
        if not pin:
            problems.append(f"{rid}: no engine.bundleSha stamp — the store writes one at save; this record escaped it")
        elif pin != want:
            problems.append(f"{rid}: bytes no longer match their saved stamp — the record was edited after it was saved")
        try:
            bundle = json.loads(gzip.decompress(base64.b64decode(b64)))
        except Exception as e:
            problems.append(f"{rid}: bundle bytes do not unpack ({e})")
            continue
        ctrl = bundle.get("control") or {}
        graph = ctrl.get("graph") or {}
        if not graph.get("nodes"):
            problems.append(f"{rid}: frozen engine has no map nodes — the Calculations tab could not show the engine as it ran")
        if not graph.get("edges"):
            problems.append(f"{rid}: frozen engine has no map edges")
        if not isinstance(ctrl.get("defs"), list):
            problems.append(f"{rid}: frozen engine carries no definitions band")
        folder = ctrl.get("folder")
        if not isinstance(folder, dict) or not folder.get("stages"):
            problems.append(f"{rid}: frozen engine carries no calculation folder band with stages")
        gen_row, gen_bundle = row.get("generated"), (bundle.get("meta") or {}).get("generated")
        if gen_row and gen_bundle and gen_row != gen_bundle:
            problems.append(f"{rid}: index says generated {gen_row!r}, the bundle says {gen_bundle!r}")
    try:
        latest = json.loads((REPORTS / "latest.json").read_text()).get("id")
        if latest and str(latest) not in ids:
            problems.append(f"latest.json points at {latest!r}, which is not in the store")
    except FileNotFoundError:
        pass
    except Exception as e:
        problems.append(f"latest.json is unreadable ({e})")

    if problems:
        print("FAIL: saved records are not byte-honest static engines:")
        for p in problems:
            print("  -", p)
        return 1
    print(f"OK — {len(idx)} saved records each hash to their stamp and carry the whole engine, map included")
    return 0


if __name__ == "__main__":
    sys.exit(main())
