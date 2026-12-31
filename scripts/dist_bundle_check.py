#!/usr/bin/env python3
"""dist_bundle_check — the served app carries the engine's current bundle, not yesterday's.

`react_port/dist/index.html` embeds the snapshot as a gzipped base64 string in
`window.__OM_DATA__`. If an engine card changes and the exporter is run but the app is
not rebuilt (or dist is hand-edited), the served app silently shows numbers from the old
run while every gate is green. This gate decodes those bytes and requires them to equal
`react_port/sample/bundle.json` byte for byte.

The same law binds the second blob: `window.__OM_STORE__` must decode to
`react_port/sample/store.json` exactly — the shipped baseline and the published record
with its sign-off stamp, as the store holds them. A stale store blob would let the demo
show yesterday's approvals.

Fix when it fails: `npm --prefix react_port run build` (then restart the service).
"""
from __future__ import annotations

import base64
import gzip
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "react_port" / "dist" / "index.html"
BUNDLE = ROOT / "react_port" / "sample" / "bundle.json"
STORE = ROOT / "react_port" / "sample" / "store.json"


def main() -> int:
    if not DIST.exists():
        print("FAIL: react_port/dist/index.html is missing — run the build")
        return 1
    if not BUNDLE.exists():
        print("FAIL: react_port/sample/bundle.json is missing — run scripts/export_react_snapshot.py")
        return 1
    if not STORE.exists():
        print("FAIL: react_port/sample/store.json is missing — run scripts/export_react_snapshot.py")
        return 1
    html = DIST.read_text(encoding="utf-8", errors="replace")
    m = re.search(r'window\.__OM_DATA__="([A-Za-z0-9+/=]+)"', html)
    if not m:
        print("FAIL: dist/index.html carries no embedded __OM_DATA__ (hand-edited or template changed)")
        return 1
    try:
        embedded = gzip.decompress(base64.b64decode(m.group(1)))
    except Exception as e:
        print(f"FAIL: dist bundle does not decompress ({e})")
        return 1
    current = BUNDLE.read_bytes()
    if embedded != current:
        print("FAIL: the served dist carries a different bundle than sample/bundle.json "
              f"({len(embedded):,} vs {len(current):,} bytes) — run "
              "`npm --prefix react_port run build`")
        return 1
    m2 = re.search(r'window\.__OM_STORE__="([A-Za-z0-9+/=]+)"', html)
    if not m2:
        print("FAIL: dist/index.html carries no embedded __OM_STORE__ — rebuild with the store exporter")
        return 1
    try:
        embedded_store = gzip.decompress(base64.b64decode(m2.group(1)))
    except Exception as e:
        print(f"FAIL: dist store blob does not decompress ({e})")
        return 1
    want_store = STORE.read_bytes()
    if embedded_store != want_store:
        print("FAIL: the served dist carries a different store than sample/store.json "
              f"({len(embedded_store):,} vs {len(want_store):,} bytes) — run "
              "`npm --prefix react_port run build`")
        return 1
    print(f"dist bundle matches the engine's current snapshot ({len(current):,} bytes)")
    print(f"dist store matches the shipped store ({len(want_store):,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
