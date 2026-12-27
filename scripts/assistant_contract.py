#!/usr/bin/env python3
"""assistant_contract — the assistant module gate: cards boot, order holds, dock promises exist.

Thin wrapper: node runs scripts/assistant_contract.mjs (see that file for the four refusals).
A card that free-names a word nothing publishes currently explodes only in the browser; this
moves that failure to build time (D-926).
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    r = subprocess.run(["node", str(ROOT / "scripts" / "assistant_contract.mjs")],
                       cwd=ROOT, capture_output=True, text=True, timeout=120)
    out = (r.stdout + r.stderr).strip()
    print(out if out else "assistant_contract: no output")
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
