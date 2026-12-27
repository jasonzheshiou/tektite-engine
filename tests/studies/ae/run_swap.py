#!/usr/bin/env python
"""run_swap.py — feed the A/E study to the MORTALITY kernel, swapping only cards.

The kernel (py_mortality/enginefolder.py, enginegraph.py) and the exporter
(scripts/export_control.py) and the page (react_port/src) are NOT edited. This harness loads the
A/E data READ-ONLY from the A/E repo, scans the fixture cards, and drives the kernel's own
measure_inputs + compute() closed world — the same reader the export uses (cf. study_swap_check).
It then ties the produced A/E numbers to the external workbook answer key.

Run:  .venv/bin/python tests/studies/ae/run_swap.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]          # the mortality repo
sys.path.insert(0, str(ROOT))
from py_mortality import enginefolder as ef          # noqa: E402
from py_mortality import enginegraph as eg           # noqa: E402

import pandas as pd                                   # noqa: E402

AE = Path("/run/media/jason/New Volume/GitHub_Projects/Actuarial-Calculation-Engine")
DATA = AE / "benchmarks" / "ae_excel_process" / "data"
KEY = AE / "benchmarks" / "ae_process" / "data" / "ae_process_answer_key.csv"
FIXTURE = Path(__file__).resolve().parent
BENEFITS = ["Death", "CI", "TPD", "IP"]
CLAIM_FILE = {"Death": "claims_death.csv", "CI": "claims_ci.csv",
              "TPD": "claims_tpd.csv", "IP": "claims_ip.csv"}
DATE_COLS = ["date_of_birth", "policy_issue_date", "policy_expiry_date",
             "death_lapse_date", "ci_lapse_date", "tpd_lapse_date", "ip_lapse_date"]


def load():
    pol = pd.read_csv(DATA / "exposure.csv", parse_dates=DATE_COLS)
    qtab = pd.read_csv(DATA / "q_table.csv")
    claims = []
    for b in BENEFITS:
        c = pd.read_csv(DATA / CLAIM_FILE[b], parse_dates=["claim_onset_date"])
        c = c.rename(columns={"claim_onset_date": "onset", "claim_outcome": "outcome",
                              "attained_age_at_onset": "age_at_onset"})
        c["benefit"] = b
        claims.append(c[["policy_id", "onset", "age_at_onset", "gender", "outcome", "benefit"]])
    cl = pd.concat(claims, ignore_index=True)
    key = pd.read_csv(KEY).rename(columns={"Benefit": "benefit", "Cut": "cut", "Level": "level"})
    return pol, cl, qtab, key


def main():
    pol, cl, qtab, key = load()
    scan = ef.scan(FIXTURE)
    if scan["problems"]:
        print("SCAN PROBLEMS:", scan["problems"])
        return 1
    cards = scan["cards"]
    print(f"fixture scanned: {len(cards)} cards, stages={scan['stages']}")

    # Input band through the kernel's own measure path
    ctx_data = {"exposure": pol, "claims": cl, "q_table": qtab}
    inputs = ef.measure_inputs(cards, ctx_data, engine_dir=FIXTURE)
    print("Input band:", [i["id"] for i in inputs])

    # Calculation chain through the kernel's closed-world compute(), in graph order
    ctx = {"facts": {"exposure": pol, "claims": cl, "q_table": qtab, "answer_key": key},
           "values": {}, "root": FIXTURE, "engineRoot": FIXTURE, "failed": set()}
    running = [c for c in cards if c["stage"] == "calculations" and c.get("computes")]
    uses = eg.declared_uses(engine_dir=FIXTURE)
    order = eg.execution_order(running, uses)
    print("compute order:", [c["id"] for c in order])
    result = None
    for card in order:
        ctx["card"] = card
        state = ef.compute(card, ctx)
        print(f"  {card['id']}: {state['state']} — {state.get('note', '')[:90]}")
        if state.get("state") == "computed":
            ctx["values"][card["id"]] = state.get("value")
            if card["id"] == "ae_result":
                result = state.get("value")
        else:
            ctx["failed"].add(card["id"])
            print("  REFUSED:", state.get("note"))
            return 1

    if result is None:
        print("ae_result produced nothing")
        return 1
    h = result["headlines"]
    print(f"\nanswer-key tie: {result['n_checks']}/{result['n_total']}")
    print(f"TOTAL claims {h['total_actual']} vs expected {h['total_expected']:.1f} "
          f"| A-E {h['a_minus_e']:.1f} | A/E {h['ae']:.4f}")
    for b in ["Death", "CI", "TPD", "IP"]:
        pb = h["per_book"][b]
        print(f"  {b:6} actual {pb['actual']:5} expected {pb['expected']:9.1f} A/E {pb['ae']:.4f}")

    # external-truth assertions (the task's known headlines)
    ok = (result["n_checks"] == result["n_total"] == 148
          and h["total_actual"] == 4710 and abs(h["total_expected"] - 4786.1) < 0.05
          and abs(h["ae"] - 0.9841) < 0.0005
          and [h["per_book"][b]["actual"] for b in ["Death", "CI", "TPD", "IP"]] == [593, 1394, 955, 1768])
    print("\nSWAP", "PASS — kernel ran A/E cards, numbers tie to the answer key" if ok
          else "FAIL — numbers did not tie")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
