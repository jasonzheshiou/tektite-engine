#!/usr/bin/env python3
"""candidate_check — the candidate-chain gate (draft → approve → run-once → promote).

Every refusal this chain makes gets a fresh probe here, because a check that lives only
in prose protects nobody (D-801) and a refusal never tamper-proved is a refusal nobody
can trust (D-816). Probes cover both executors' lawfulness and the JS realm's walls;
python's own jail is confinement_check.py's job (gate 25) — no duplication here.

The probes run against a throwaway approval ledger (OM_CANDIDATE_STORE), never the live one.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ["OM_CANDIDATE_STORE"] = str(Path(tempfile.mkdtemp(prefix="om-cc-")) / "approvals.json")
sys.path.insert(0, str(ROOT / "scripts"))

import card_check_js            # noqa: E402
import candidate_chain as cc    # noqa: E402
from js_calc_runner import run_js  # noqa: E402

FAILS: list[str] = []


def want(name: str, cond: bool, detail: str = "") -> None:
    print(f"  {name:<46} {'ok' if cond else 'FAIL ' + detail}")
    if not cond:
        FAILS.append(name)


def main() -> int:
    print("fingerprint — bytes are the contract")
    fp = cc.fingerprint("python", "def run(ctx): return 1", [], [])
    fp_edit = cc.fingerprint("python", "def run(ctx): return 2", [], [])
    fp_lang = cc.fingerprint("javascript", "function run(ctx){return 1}", [], [])
    want("one-character edit moves the fingerprint", fp != fp_edit)
    want("language binds the fingerprint too", fp != fp_lang)
    want("same bytes hash the same", fp == cc.fingerprint("python", "def run(ctx): return 1", [], []))

    print("approval lifecycle — granted once, spent once")
    ap = cc.grant(fp, "python")
    bad, why = cc.consume("nonexistent-id", fp, True)
    want("unknown approval id refused", bad is None and "nothing was run" in why)
    bad, why = cc.consume(ap["id"], fp_edit, True)
    want("edit invalidates: other fingerprint refused", bad is None and "different bytes" in why)
    want("promotion closed before any run", not cc.ran_ok_once(fp))
    ap2, _ = cc.consume(ap["id"], fp, False)
    want("a failed run consumes but never promotes", ap2 and not cc.ran_ok_once(fp))
    ap3 = cc.grant(fp, "python")
    ap4, _ = cc.consume(ap3["id"], fp, True)
    want("a successful run opens promotion", ap4 and cc.ran_ok_once(fp))
    bad, why = cc.consume(ap3["id"], fp, True)
    want("replay of a consumed approval refused", bad is None and "cannot be replayed" in why)

    print("javascript card checker — the one-hop law, in JS")
    want("undeclared card use refused", bool(card_check_js.check(
        'function run(ctx){ return ctx["cards"]["c999"]; }', [], [], None)))
    want("declared card use passes", not card_check_js.check(
        'function run(ctx){ return ctx["cards"]["c999"]; }', ["calc:c999"], [], None))
    want("missing run(ctx) refused", bool(card_check_js.check("const x = 1;", [], [], None)))
    want("arrow run(ctx) accepted", not card_check_js.check(
        "const run = (ctx) => ({ n: 1 });", [], [], None))

    print("javascript realm — walls proven, not assumed")
    r = run_js("function run(ctx){ return { s: [1,2,3].reduce((a,b)=>a+b,0) }; }")
    want("a benign JS card computes", r.get("ok") and r.get("result", {}).get("s") == 6, str(r))
    r = run_js('function run(ctx){ require("fs").writeFileSync("/tmp/OM_JS_BREACH","x"); return 1; }')
    want("fs write refused", not r.get("ok") and not Path("/tmp/OM_JS_BREACH").exists(), str(r))
    r = run_js("function run(ctx){ return { r: typeof require, p: typeof process, f: typeof fetch }; }")
    absent = (r.get("result") or {}) if r.get("ok") else {}
    want("require/process/fetch absent from the realm",
         all(absent.get(k) == "undefined" for k in ("r", "p", "f")), str(r))
    r = run_js('async function run(ctx){ await fetch("http://example.com"); return 1; }')
    want("async cards refused (no side-effect promises)", not r.get("ok"), str(r))
    r = run_js('function run(ctx){ return Object.getPrototypeOf(ctx.cards) === null ? "x" : typeof process; }',
               {"c1": {"result": 7}})
    leak = isinstance(r.get("result"), dict) and r["result"] == "function"
    want("host-realm identity never crosses into the card", not leak, str(r))
    r = run_js("function run(ctx){ while (true); }")
    want("a runaway loop is stopped, never hangs", not r.get("ok"), str(r))

    print("server wiring — the chain is the only door")
    src = (ROOT / "scripts" / "serve_control.py").read_text()
    want('/api/calcs routes approve_run', '"approve_run"' in src)
    want("save refuses without a successful approved run", "ran_ok_once" in src)
    want("save re-checks the fingerprint", "changed since the run you saw" in src)
    want("saved cards carry language + fingerprint", '"language": lang' in src and '"fingerprint": fp' in src)

    print(f"candidate_check: {'FAILURES: ' + ', '.join(FAILS) if FAILS else 'all probes hold'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
