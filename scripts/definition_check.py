"""definition_check.py — the same definition is physically the one used, and its rules hold.

Two guarantees a standalone study needs once the Excel oracle is gone (D-875):

    1. PHYSICAL CONFORMANCE. A definition names the one function that computes it
       (`source_fn`); a calculation that claims to implement it (`defs: [id]`) must execute
       that exact function and wire it in USES. The engine runs the function a card names,
       so a second, divergent implementation of the same concept cannot pass. This is read
       straight off the cards and the store — independent of any export.

    2. INVARIANTS. Each definition declares relationships a wrong number must break (a rate
       is never negative, a rate is not a count, excess is observed minus expected). They are
       re-checked here against freshly loaded data, not against the export's own output, so
       the gate is a witness in its own right and not the export agreeing with itself.
       Where the fresh figures live is the study's to say: the study card that declares
       `invariant_values` names a module with an `invariant_values()` function. A study
       that declares none falls back to the kernel's own default witness — stated as a
       default, not smuggled in as a law. A rule the witness cannot see is published as
       missing, not skipped — a gate that cannot see a figure is blind, not green.

    .venv/bin/python scripts/definition_check.py

Exit 0 means every use is the definition's own function and every numeric rule holds. A
`declared` rule is one a person signs off that is not yet a numeric check; it is reported,
never failed. Tamper it: point a calculation's source_fn at another function, or break a
rule's bound, and this refuses.
"""
import importlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from py_mortality import enginefolder as ef  # noqa: E402


def legacy_kernel_values(load, analysis) -> dict:
    """The kernel's default witness, re-deriving the figures the kernel's own study publishes."""
    ws = load.weekly_sdr()
    h = analysis.headline()
    expected = float(h["pred_monthly_sum"])
    return {
        "actual": round(float(h["actual_incl_ibnr"])),
        "expected": round(expected),
        "excess": round(float(h["excess_raw"])),
        "pct": round(float(h["excess_raw"]) / expected * 100, 1),
        "sdr_values": [float(v) for v in ws["All Deaths"].dropna().tolist()],
    }


def main() -> int:
    store = json.loads((ROOT / "defs" / "definitions.json").read_text(encoding="utf-8"))
    cards = ef.scan(ROOT / "engine")["cards"]

    # where this study's fresh figures live: declared by a card, never hard-coded here.
    # With no declaration the kernel's own default witness answers — the mortality loader
    # that shipped inside the kernel package — so the gate runs unchanged in both studies;
    # a study's bytes are theirs to declare, the default stands until they do.
    conf = ef.definition_conflicts(cards, store) + ef.definition_conformance(cards, store)
    problems = list(conf)
    vcard = ef.declarer(cards, "invariant_values", "where its fresh figures live")
    if vcard is None:
        from py_mortality import load, analysis  # the kernel's default witness, not a study law
        values = legacy_kernel_values(load, analysis)
    else:
        try:
            mod = importlib.import_module(str(vcard["invariant_values"]))
            values = mod.invariant_values()
        except (ImportError, AttributeError, TypeError) as e:
            problems.append(f"the declared witness {vcard['invariant_values']!r} cannot answer: {e}")
            values = {}

    inv_fail, inv_pass, inv_declared, inv_nodata = [], 0, 0, 0
    for did, entry in store.items():
        if not isinstance(entry, dict):
            continue
        for r in ef.evaluate_invariants(entry.get("invariants"), values):
            if r["state"] == "fail":
                inv_fail.append(f"{did}/{r['id']}: {r['statement']} — {r['detail']}")
            elif r["state"] == "pass":
                inv_pass += 1
            elif r["state"] == "declared":
                inv_declared += 1
            elif r["state"] == "no_data":
                inv_nodata += 1
                inv_fail.append(f"{did}/{r['id']}: {r['statement']} — the study's witness publishes "
                                f"nothing for it ({r['detail']}); absence is published, not skipped")

    bound = sum(1 for e in store.values() if isinstance(e, dict) and e.get("source_fn"))
    print(f"definitions: {len(store)} stated · {bound} physically bound to a function")
    print(f"conformance: {'PASS — every use runs the definition’s own function' if not conf else 'FAIL'}")
    for w in conf:
        print(f"  ✗ {w}")
    print(f"invariants: {inv_pass} pass · {inv_declared} declared · {inv_nodata} without data · "
          f"{len(inv_fail) - inv_nodata} fail")
    for w in inv_fail:
        print(f"  ✗ {w}")

    if problems or inv_fail:
        print("definition_check: FAIL — the same definition must be the function actually run, "
              "and its rules must hold on the published figures")
        return 1
    print("definition_check: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
