"""py_ae.analysis — the whole study in one call (compat seam over py_ae.steps).

Every step lives in `steps.py`, one cached function per engine card; this module
only assembles them for callers that want the whole run at once (smoke tests,
the companion, anything outside the exporter).
"""
from __future__ import annotations

from . import steps


def compute() -> dict:
    t = steps.tie()
    return {
        "grid": steps.grid(), "q_all": steps.q_all(), "py_factor": steps.py_factor(),
        "res": steps.results(), "pooled": steps.pooled(), "by_year": steps.by_year(),
        "claims": steps.claims_window(), "policies": steps.policies(),
        "metrics": steps.metrics(), "n_checks": t["n"],
    }


if __name__ == "__main__":
    out = compute()
    print(f"published-frames tie: {out['n_checks']} checks, all passing (a miss raises)")
    print(steps.headline())
