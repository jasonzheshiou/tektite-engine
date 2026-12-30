"""study_gates — the whole method suite in one honest command.

Seventeen checks guard how this study may be computed, worded, wired and exported; they lived
as an untracked shell loop, which meant a fresh clone had no single place to see or run the law.
This is that place: run it before any commit, and the served rebuild runs it too (a check that
lives only in the gate protects nobody, D-801). One failing check names itself and its output;
nothing is swallowed.

The A/E swap kept every kernel-generic gate and replaced the five that witnessed mortality
artifacts (workbook mirror, v3 deck parity, pair-sheet behaviour, door goldens, assistant
goldens) with A/E witnesses of the same kind — see docs/MIGRATION.md R4.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATES = [
    # — where arithmetic may live, and every published number names it
    ["scripts/calculation_containment.py", "--before"],
    ["scripts/calculation_containment.py", "--after"],
    ["scripts/card_check.py"],
    # — the A/E study's own witnesses: glossary, the README claim
    ["scripts/ae_term_check.py"],
    ["scripts/verify_claim.py"],
    # — lineage: every published value carries a digest that re-derives exactly
    ["scripts/dag_check.py"],
    # — engine independence: the kernel must run a foreign study (cashflow fixture) untouched
    ["scripts/study_swap_check.py"],
    # — registry laws the kernel enforces for any study (R6: these two run byte-identical
    #    in both studies — figures module and invariant witness are declared, not hard-coded)
    ["scripts/engine_folder_check.py"],
    ["scripts/definition_check.py"],
    ["scripts/library_check.py"],
    ["scripts/inputs_store_check.py"],
    ["scripts/assistant_contract.py"],
    ["scripts/study_check.py"],
    ["scripts/confinement_check.py"],
    ["scripts/candidate_check.py"],
    # — the physical lock and the served artifact's honesty
    ["scripts/hooks_check.py"],
    ["scripts/two_repos_check.py"],
    ["scripts/browser_math_ratchet.py"],
    ["scripts/dist_bundle_check.py"],
    ["scripts/record_engine_check.py"],
    ["scripts/run_reproducibility_check.py"],
]


def main(argv: list[str]) -> int:
    py = sys.executable
    fails = 0
    for gate in GATES:
        name = " ".join(gate)
        print(f"{name:<40}", end=" ", flush=True)
        try:
            r = subprocess.run([py, str(ROOT / gate[0]), *gate[1:]], cwd=ROOT,
                               capture_output=True, text=True, timeout=240)
        except subprocess.TimeoutExpired:
            print("FAIL (timeout 240 s)")
            fails += 1
            continue
        if r.returncode == 0:
            print("OK")
        else:
            print("FAIL")
            for line in (r.stdout + "\n" + r.stderr).strip().splitlines()[-4:]:
                print("  " + line)
            fails += 1
    print(f"failures: {fails}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
