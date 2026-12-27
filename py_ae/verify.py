"""py_ae.verify — the study's check battery: one check per published figure.

The dashboard's stored A/E frames are the answer medium of record
(`benchmarks/eid_published/`, a frozen copy of the experience dashboard's own
published frames). This battery ties the engine's recomputed figures against
them — benefit totals with Byar intervals, every benefit-year, every benefit's
χ² on the cell spine, and every credibility row. A failing figure raises inside
steps.tie(): the build refuses, naming the cells; nothing here prints a PASS the
bytes don't earn.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import steps


@dataclass
class Check:
    k: str      # what was checked
    t: str      # what was seen, in words
    ok: bool
    stage: str = "calculation"


def run_checks() -> list[Check]:
    tie = steps.tie()          # raises with the offending cells on any miss
    return [Check(k, t, bool(ok)) for k, t, ok in tie["labels"]]


if __name__ == "__main__":
    cs = run_checks()
    print(f"{sum(1 for c in cs if c.ok)}/{len(cs)} checks tie the dashboard's published frames")
