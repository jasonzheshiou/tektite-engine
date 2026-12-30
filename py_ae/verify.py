"""py_ae.verify — the study's check battery: every figure proved twice, inside this repo.

The engine is standalone: inputs + assumptions in, every answer out, and the audit that
proves the run lives beside it, not outside it (`py_ae/audit.py`). Nothing here reads a
stored answer key from another product — claims are counted once, totals cross-foot both
ways, expected claims re-price through a second independent path, two statistical methods
are forced to agree, and the whole build must recompute byte-identical. A failing figure
raises inside audit.run(): the build refuses, naming the cells; nothing here prints a PASS
the bytes don't earn.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import audit


@dataclass
class Check:
    k: str      # what was checked
    t: str      # what was seen, in words
    ok: bool
    stage: str = "calculation"


def run_checks() -> list[Check]:
    r = audit.run()          # raises with the offending cells on any miss
    return [Check(k, t, bool(ok)) for k, t, ok in r["labels"]]


if __name__ == "__main__":
    cs = run_checks()
    print(f"{sum(1 for c in cs if c.ok)}/{len(cs)} internal audit checks passed")
