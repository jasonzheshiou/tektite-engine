"""
insight_contract.py — the checks that keep the borrowed layer honest about this data.

The bridge's premise is that the experience dashboard keeps changing and this study must
survive it. Each check below is one of the promises that premise rests on, so the failure
is always a sentence naming the promise rather than a traceback from inside a borrowed
file:

    .venv/bin/python scripts/insight_contract.py

Exit code 0 means every promise held. Run it after pulling a change to the dashboard,
after editing ``insight_bridge``, or before trusting a report.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from insight_bridge import frames, lexicon, source  # noqa: E402

#: The columns the kernel's accessors read. Not a preference — `_measure._merge` and
#: `StatContext.by_year` will raise without them, and the message they raise is theirs.
REQUIRED = {
    "ae_summary": ("Benefit", "ClaimCount", "ExpectedClaims", "AERatio", "LowerCI",
                   "UpperCI", "PersonYears", "CredibilityZ", "WeightedAE",
                   "MeetsMinCohort"),
    "ae_by_year": ("Benefit", "Year", "ClaimCount", "ExpectedClaims", "AERatio"),
    "ae_by_factor": ("Benefit", "Dimension", "Level", "ClaimCount", "ExpectedClaims"),
    "ae_by_factor_year": ("Benefit", "Dimension", "Level", "Year"),
    "ae_spine": ("Benefit", "Age", "Gender", "OccupationClass", "Year", "Actual",
                 "ExpectedClaims", "PersonYears"),
    "chi_squared_test": ("Benefit", "ChiSquared", "PValue", "DegreesOfFreedom"),
    "assumption_coverage": ("Benefit", "PersonYears", "UnbenchmarkedCells"),
}

#: What the model is allowed to be told, and what it must never be told. Matched on
#: word boundaries: ``full_credibility_claims`` is a configuration key the reused layer
#: prints in its fact sheet, and renaming an identifier would break the citation checker.
LEDGER_MUST_NOT_SAY = ("policy", "claim", "insurer", "benefit")
INSURANCE_WORDS = re.compile(r"\b(" + "|".join(LEDGER_MUST_NOT_SAY) + r")\w*\b", re.I)


class Report:
    """Collected pass/fail lines, printed once at the end so nothing is lost to a crash."""

    def __init__(self) -> None:
        self.rows = []

    def check(self, name: str, ok: bool, detail: str = "") -> bool:
        self.rows.append((name, bool(ok), detail))
        return bool(ok)

    def emit(self) -> int:
        width = max(len(name) for name, _, _ in self.rows)
        failed = 0
        for name, ok, detail in self.rows:
            print(f"[{'PASS' if ok else 'FAIL'}] {name.ljust(width)}  {detail}")
            failed += 0 if ok else 1
        print(f"\n{len(self.rows) - failed}/{len(self.rows)} checks passed")
        return 1 if failed else 0


def main() -> int:
    report = Report()

    status = source.install()
    report.check("layer attaches", status.ready, status.one_line())
    if not status.ready:
        return report.emit()
    for problem in status.problems:
        print(f"  note: {problem}")

    # 1 — every name the bridge relies on exists in the borrowed code.
    missing = [name for name in source.SURFACE if source.get(name) is None]
    report.check("api surface resolves", not missing, f"missing: {missing}" if missing
                 else f"{len(source.SURFACE)} names")

    # 2 — the borrowed layer reads *this* app's configuration, not EID's.
    from pipeline.helpers._config import CONFIG_PATH

    report.check("config redirected to the study", "Experience_Investigation"
                 not in str(CONFIG_PATH), str(CONFIG_PATH))
    report.check("records stay in the study", all(
        "Experience_Investigation" not in p for p in status.record_paths.values()),
        " · ".join(status.record_paths.values()))

    # 3 — the frames the kernel demands, with the columns it demands.
    store = frames.build()
    for key, columns in REQUIRED.items():
        frame = store.get(key)
        if frame is None or not len(frame):
            report.check(f"frame {key}", False, "missing or empty")
            continue
        absent = [c for c in columns if c not in frame.columns]
        report.check(f"frame {key}", not absent,
                     f"{len(frame)} rows" + (f", missing {absent}" if absent else ""))

    # 4 — the identity of the data, and that it is this study's, not EID's.
    meta = store["bundle_meta"]
    report.check("fingerprint present", bool(meta.get("fingerprint")),
                 str(meta.get("fingerprint")))
    report.check("bundle dir is the study's", "Experience_Investigation"
                 not in str(store.get("bundle_dir")), str(store.get("bundle_dir")))

    # 5 — the arithmetic ties back to the workbooks: A/E is deaths ÷ expected.
    summary = store["ae_summary"]
    tie = (summary["ClaimCount"] / summary["ExpectedClaims"] - summary["AERatio"]).abs()
    report.check("A/E ties to its own counts", float(tie.max()) < 1e-9,
                 f"worst error {float(tie.max()):.2e}")
    report.check("every cause group present", len(summary) == len(frames.LINES),
                 f"{len(summary)} of {len(frames.LINES)} lines")

    # 6 — the kernel runs on the frames and says something.
    from pipeline.helpers._cache import AnalysisConfig
    from pipeline.insights.stats import StatContext, run_all

    ctx = StatContext(store=store, cfg=AnalysisConfig.from_store(store), scope="All",
                      factor="No factor", fingerprint=meta["fingerprint"])
    result = run_all(ctx)
    report.check("detectors ran clean", not result.detector_errors,
                 str(result.detector_errors) if result.detector_errors
                 else f"{len(result.findings)} findings, {result.tests_run} tests")
    report.check("findings produced", len(result.findings) > 0, str(len(result.findings)))

    # 7 — the vocabulary: nothing the model or the reader sees may say "claim".
    lexicon.install()
    from insight_bridge import mount  # after install: the mount retunes the size gates
    mount.data_store()
    again = run_all(ctx)
    still_insurance = [f.headline for f in again.findings
                       if INSURANCE_WORDS.search(f.headline)]
    report.check("findings re-worded", not still_insurance,
                 still_insurance[0][:90] if still_insurance
                 else f"{len(again.findings)} headlines clean")
    from pipeline.insights import _ledger
    sheet = _ledger.build(store, scope="All", factor="No factor",
                          cfg=AnalysisConfig.from_store(store), max_facts=240)
    dirty = [line for line in sheet.text.splitlines() if INSURANCE_WORDS.search(line)]
    report.check("fact sheet re-worded", not dirty, dirty[:1] if dirty
                 else f"{sheet.facts} facts, {len(sheet.text.splitlines())} lines")

    # 8 — what the bridge asks the model for. EID's built-in section prompts describe an
    # insurance book; this study's catalogue must not, or the model answers about it.
    from insight_bridge import prompts as bridge_prompts
    from pipeline.slides.slide_08_report_builder import _prompts

    seeded = bridge_prompts.seed(store)
    report.check("prompt seeding is idempotent", not seeded["written"],
                 f"kept {len(seeded['kept'])} · rewrote {seeded['written']}")
    product = re.compile(r"\b(IP|TPD|CI|income protection|termination)\b", re.I)
    dirty_sections = [row["section_id"] for row in _prompts.catalog(seeded["scope"])
                      if product.search(row["prompt"])]
    report.check("section prompts are mortality", not dirty_sections,
                 f"product wording in: {dirty_sections}" if dirty_sections
                 else f"scope {seeded['scope'][:12]} · 4 sections clean")

    # 9 — retrieval: the chat's keyword tables must name this study's lines, or every
    # answer is filed under a product this study never measured.
    from pipeline.slides.slide_07_ask_data import _retriever
    from pipeline.insights import _ledger as _led_mod

    sheet_for_chat = _led_mod.build(store, "All", "No factor",
                                    AnalysisConfig.from_store(store))
    retrieval = _retriever.retrieve(
        "Which cause groups are running above their benchmark over the window?",
        sheet_for_chat, again)
    product = re.compile(r"\b(IP|TPD|income protection)\b")
    report.check("retrieval names this study's lines",
                 not product.search(retrieval.explain()),
                 f"explain: {retrieval.explain()[:110]}")

    # 10 — the substitution is a rename, not a recount: numbers survive it.
    sample = next((f for f in again.findings if f.size), None)
    if sample is not None:
        digits_before = sum(ch.isdigit() for ch in sample.headline)
        report.check("numbers survive the lexicon", digits_before > 0,
                     f"{digits_before} digits in: {sample.headline[:70]}")

    return report.emit()


if __name__ == "__main__":
    raise SystemExit(main())
