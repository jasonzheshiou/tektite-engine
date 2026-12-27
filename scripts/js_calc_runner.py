"""Sandboxed runner for JavaScript calculation cards — the engine's second language.

Owner ruling 2026-12-18: the engine is not necessarily Python; JavaScript already lives
in it. The law keeps its teeth by moving WHERE js runs, not who signs it: a JS card is
executed HERE, engine-side, in a scrubbed node realm under limits — never in the reader's
browser. The browser still computes nothing (law 1, gate 22 untouched).

Contract, symmetric with calc_runner.run_code: the card code must define
`run(ctx)` where ctx = {cards: {card id: stored result}, defs: the definitions
registry as plain data}; return a JSON-able value. Returns {"ok": true, "result": …}
or {"ok": false, "error": …}.

Confinement (probe-proven by scripts/candidate_check.py, not asserted):
- a fresh `vm` realm whose context starts EMPTY: no require, no process, no fetch,
  no module scope — the realm holds intrinsics only, so there is no route to a module;
- the payload is deep-cloned INSIDE the realm (JSON round-trip) so no host-realm
  object identity crosses the boundary, then erased from the realm's global;
- a V8 interrupt timeout (45 s) stops synchronous loops from inside the realm;
- a RLIMIT_CPU on the node process (30 s) and a wall-clock kill (60 s) stop it from
  outside; --max-old-space-size caps the heap;
- the returned value is JSON round-tripped before it is trusted.
Like the python jail this guards honest code against its own mistakes on a local
trusted user's machine; the workspace user could run the same node by hand anyway.
"""
from __future__ import annotations

import json
import resource
import subprocess
import sys
from pathlib import Path

MAX_CODE = 64 * 1024
WALL = 60           # seconds before the process is killed from outside
VM_SLICE = 45_000   # ms of the in-realm interrupt timeout

_HARNESS = r'''
const fs = require("node:fs");
const vm = require("node:vm");
let raw = "";
try { raw = fs.readFileSync(0, "utf8"); }
catch (e) { console.log("::ERR::could not read the request"); process.exit(2); }
let payload;
try { payload = JSON.parse(raw); }
catch (e) { console.log("::ERR::the request did not arrive as readable JSON"); process.exit(2); }
if (typeof payload.code !== "string" || payload.code.length === 0 || payload.code.length > 65536) {
  console.log("::ERR::code must be 1–65536 characters"); process.exit(2);
}
try {
  const realm = vm.createContext({});
  realm.__payload = payload;
  const source = `(() => {
    const p = JSON.parse(JSON.stringify(globalThis.__payload));   // realm-native copy
    delete globalThis.__payload;                                  // then erase the host object
    const ctx = { cards: p.cards || {}, defs: p.defs || {} };
    const f = new Function("ctx", p.code +
      "\\n;if (typeof run !== 'function') throw new Error('code must define run(ctx)');\\nreturn run(ctx);");
    const out = f(ctx);
    if (out && typeof out.then === "function")
      throw new Error("run(ctx) must return a plain value — async cards are not supported");
    return JSON.parse(JSON.stringify(out === undefined ? null : out));
  })()`;
  const result = new vm.Script(source, { filename: "card.js" })
    .runInContext(realm, { timeout: %VMSLICE% });
  console.log("::RESULT::" + JSON.stringify({ ok: true, result }));
} catch (e) {
  const msg = (e && e.code === "ERR_SCRIPT_EXECUTION_TIMEOUT")
    ? "stopped: the card ran past its " + (%VMSEC%) + " s slice"
    : String((e && e.message) || e);
  console.log("::ERR::" + msg);
  process.exit(1);
}
'''.replace("%VMSLICE%", str(VM_SLICE)).replace("%VMSEC%", str(VM_SLICE // 1000))


def run_js(code: str, input_cards: dict | None = None, defs: dict | None = None) -> dict:
    """Run one JS card in a fresh limited node process; return a result dict."""
    if not code or len(code.encode("utf-8")) > MAX_CODE:
        return {"ok": False, "error": f"code must be 1–{MAX_CODE} bytes"}
    payload = json.dumps({"code": code, "cards": input_cards or {}, "defs": defs or {}})

    def _limits():  # applies in the child after fork
        resource.setrlimit(resource.RLIMIT_CPU, (30, 30))

    node = "node"
    try:
        p = subprocess.run(
            [node, "--max-old-space-size=1024", "-e", _HARNESS],
            input=payload.encode(), capture_output=True, timeout=WALL,
            cwd=Path(__file__).resolve().parent, preexec_fn=_limits,
        )
    except FileNotFoundError:
        return {"ok": False, "error": "node is not available on this machine — "
                                      "javascript cards cannot run here"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"stopped: ran over {WALL} s wall clock"}
    out = p.stdout.decode("utf-8", "replace")
    err = p.stderr.decode("utf-8", "replace").strip()
    for line in out.splitlines():
        if line.startswith("::RESULT::"):
            try:
                return json.loads(line[len("::RESULT::"):])
            except json.JSONDecodeError as e:
                return {"ok": False, "error": f"result not JSON-able: {e}"}
        if line.startswith("::ERR::"):
            return {"ok": False, "error": line[len("::ERR::"):][:1500]}
    return {"ok": False, "error": (err or out or f"exit {p.returncode}")[-1500:]}
