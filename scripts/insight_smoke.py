"""
insight_smoke.py — run the borrowed statistics kernel over the mortality frames, with
no browser involved.

This is the fast loop for checking the seam: it builds the store, runs every detector
and prints the findings in the words the screen will show. Run it after changing
anything in :mod:`insight_bridge` or after pulling a change to the dashboard:

    .venv/bin/python scripts/insight_smoke.py            # every detector
    .venv/bin/python insights_smoke.py d10_trend level    # a subset by detector id

Exit code 1 means the kernel or the frames broke, which is exactly the drift the
handshake in :mod:`insight_bridge.source` is there to catch.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from insight_bridge import frames, lexicon, source  # noqa: E402


def main(argv: list) -> int:
    status = source.install()
    print(f"[attach] {status.one_line()}")
    for problem in status.problems:
        print(f"  ! {problem}")
    if not status.ready:
        return 1

    lex = lexicon.install()
    print(f"[lexicon] {len(lex['installed'])} rules attached"
          + (f", failed: {lex['failed']}" if lex["failed"] else ""))

    store = frames.build()
    print(f"[frames] fingerprint={store['bundle_meta']['fingerprint']}")
    for key in ("ae_summary", "ae_by_year", "ae_by_factor", "ae_by_factor_year",
                "ae_spine", "credibility_scores", "chi_squared_test",
                "assumption_coverage"):
        frame = store[key]
        print(f"   {key:20s} {len(frame):5d} rows x {len(frame.columns)} cols")

    from pipeline.helpers._cache import AnalysisConfig
    from pipeline.insights.stats import StatContext, run_all

    scope = "All"
    factor = "No factor"
    for index, value in enumerate(argv):
        if value == "--scope" and index + 1 < len(argv):
            scope = argv[index + 1]
        if value == "--factor" and index + 1 < len(argv):
            factor = argv[index + 1]
    only = [a for a in argv if not a.startswith("--")
            and a not in (scope, factor)] or None

    ctx = StatContext(store=store, cfg=AnalysisConfig.from_store(store), scope=scope,
                      factor=factor, fingerprint=store["bundle_meta"]["fingerprint"])
    report = run_all(ctx, only=only)
    counts = report.counts()
    print(f"\n[screen] {len(report.findings)} findings · material {counts['material']} "
          f"· watch {counts['watch']} · info {counts['info']} "
          f"· {report.tests_run:,} tests at alpha={report.alpha} "
          f"· {report.duration_ms:.0f} ms")
    if report.detector_errors:
        print(f"[failed detectors] {report.detector_errors}")
    for finding in report.sorted():
        print(f"  [{finding.severity:8s}] {finding.detector:18s} "
              f"{finding.subject[:44]:44s} {finding.headline[:150]}")
    insurance = [f.headline for f in report.findings
                 if "claim" in f.headline.lower() or "benefit" in f.headline.lower()]
    if insurance:
        print(f"\n[lexicon] {len(insurance)} headlines still carry insurance wording:")
        for line in insurance[:5]:
            print("   ", line)
    return 0 if not report.detector_errors or len(report.findings) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
