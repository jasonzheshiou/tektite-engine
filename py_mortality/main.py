"""One-command pipeline: verify -> tables -> figures -> report.

    python -m py_mortality.main [--skip-figures]
"""
from __future__ import annotations

import argparse
import time
import warnings

warnings.filterwarnings("ignore")


def run(skip_figures: bool = False) -> int:
    t0 = time.time()
    from . import figures, report, tables, verify

    checks, all_ok = verify.main(verbose=True)
    if not all_ok:
        print("\n!! verification failed - see above")
        return 1

    print("\nwriting tables...")
    names = tables.write_all()
    print(f"  {len(names)} tables -> output/tables/")

    if not skip_figures:
        print("rendering figures...")
        figs = figures.build_all()
        print(f"  {len(figs)} figures -> output/figures/")

    print("building report...")
    path = report.build()
    print(f"report at {path}  ({time.time() - t0:.1f}s)")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-figures", action="store_true")
    args = ap.parse_args()
    raise SystemExit(run(skip_figures=args.skip_figures))
