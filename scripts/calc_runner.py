"""Sandboxed runner for calculation-card code (shared by the API and exporter).

Contract for a card's code: define run(ctx) and return a JSON-able result
(DataFrame, list of rows, dict, number). ctx carries:
    ctx["pd"]      pandas
    ctx["load"]    py_mortality.load   (weekly_sdr(), summary_monthly(), ...)
    ctx["cards"]   {other card id: that card's stored result} — so a card can
                   take the output of another calculation card as its input
                   (modular breakdown: small cards chained, no mega-calc)

Safety posture (local trusted-user tool): separate process, CPU 30 s /
memory 2 GB rlimits, wall-clock timeout, import of py_mortality + pandas only
by default — review code before saving. Not a hostile-attacker jail; the
workspace user could always run the same code by hand.
"""
from __future__ import annotations

import json
import resource
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_CODE = 64 * 1024
WALL = 60          # seconds wall clock
CPU = 30           # rlimit cpu seconds
MEM = 2 * 1024 ** 3

_CHILD = '''
import json, sys, types
sys.path.insert(0, %r)
from py_mortality import confine as _confine   # the jail: no writes, no network, no escapes
_confine.install(read_roots=[sys.path[0]],
                   warm=("pandas", "numpy", "py_mortality.load", "py_mortality.analysis"))
import pandas as pd
from py_mortality import load, analysis
_defs = json.loads(open("defs/definitions.json").read())
_cards = json.loads(sys.stdin.buffer.read().decode() or "{}")
_ctx = {"pd": pd, "load": load, "analysis": analysis, "cards": _cards["inputs"], "defs": _defs}
_code = _cards["code"]
exec(compile(_code, "<calc-card>", "exec"), _ctx)
if not callable(_ctx.get("run")):
    raise SystemExit(json.dumps({"ok": False, "error": "code must define run(ctx)"}))
_r = _ctx["run"](_ctx)
if hasattr(_r, "to_dict"):                     # DataFrame / Series
    import pandas as _pd
    if isinstance(_r, _pd.DataFrame):
        _out = {"cols": [str(c) for c in _r.columns], "rows": _r.head(200).values.tolist()}
    else:
        _out = {"head": _r.head(20).tolist()}
    _out["n"] = len(_r)
else:
    _out = _r

def _clean(o):
    import datetime, math
    if hasattr(o, "item"):  # numpy scalar -> plain python
        try:
            o = o.item()
        except Exception:
            pass
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in list(o.items())[:200]}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in list(o)[:500]]
    if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
        return None
    if isinstance(o, (int, float, str, bool)) or o is None:
        return o
    if isinstance(o, (datetime.date, datetime.datetime)):
        return o.isoformat()
    return str(o)

print("::RESULT::" + json.dumps({"ok": True, "result": _clean(_out)}, default=str))
'''


def run_code(code: str, input_cards: dict | None = None) -> dict:
    """Run one card's code in a fresh limited process; return a result dict."""
    if not code or len(code) > MAX_CODE:
        return {"ok": False, "error": f"code must be 1–{MAX_CODE} bytes"}
    payload = json.dumps({"code": code, "inputs": input_cards or {}})

    def _limits():  # applies in the child after fork
        resource.setrlimit(resource.RLIMIT_CPU, (CPU, CPU))
        resource.setrlimit(resource.RLIMIT_AS, (MEM, MEM))

    try:
        p = subprocess.run(
            [sys.executable, "-c", _CHILD % str(ROOT)],
            input=payload.encode(), capture_output=True, timeout=WALL,
            cwd=ROOT, preexec_fn=_limits,
        )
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
    return {"ok": False, "error": (err or out or f"exit {p.returncode}")[-1500:]}
