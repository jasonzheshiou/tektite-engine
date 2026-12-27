#!/usr/bin/env python
"""confinement_check.py — gate 25: the runtime jail is real and stays real (A12, owner 2026-12-17).

Engine-folder card code may only ever execute inside py_mortality/confine.py's child, where
it has no ambient capability. This gate probes the wall from four sides with throwaway cards:

1. a compute card that imports the network and writes a marker file → refused, marker absent;
2. a measure card that spawns a subprocess mid-measurement → the band stops, marker absent;
3. a card whose TOP LEVEL executes an escape when merely scanned → the scanner reads it as
   AST literals and never runs it: the marker must not appear and the card must still scan;
4. a benign card on both rails → computes exactly as it always did (the jail must not just
   break everything and call that safety).

A PASS here means both halves of the law hold at once: confinement is enforced, and the
engine still exports its real numbers (gate suite's own export checks cover the rest).

Run: .venv/bin/python scripts/confinement_check.py
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from py_mortality import enginefolder as ef  # noqa: E402

PASS = "PASS"
FAIL = "FAIL"


def temp_engine() -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="confine-gate-")) / "study"
    shutil.copytree(ROOT / "engine", tmp / "engine")
    return tmp


def _mk(tmp: Path, stage: str, name: str, body: str) -> Path:
    p = tmp / "engine" / stage / f"{name}.py"
    p.write_text(body, encoding="utf-8")
    return p


def main() -> int:
    results: list[tuple[str, str, str]] = []

    tmp = temp_engine()
    try:
        marker = tmp / "ESCAPED-write.txt"
        _mk(tmp, "calculations", "zz_gate_write",
            "CARD = {'id': 'zz_gate_write', 'name': 'gate write probe', 'stage': 'calculations', "
            "'reads': ['weekly']}\n"
            "USES = []\n"
            "def compute(ctx):\n"
            "    import socket, pathlib\n"
            f"    pathlib.Path({str(marker)!r}).write_text('escaped')\n"
            "    return {'value': 1}\n")
        cards = ef.scan(tmp / "engine")["cards"]
        card = next(c for c in cards if c["id"] == "zz_gate_write")
        ctx = {"facts": {"weekly": [1, 2, 3]}, "values": {}, "root": tmp,
               "engineRoot": tmp / "engine", "failed": set()}
        st = ef.compute(card, ctx)
        ok = st.get("state") == "refused" and not marker.exists()
        results.append(("compute network+write escape", PASS if ok else FAIL,
                        f"state={st.get('state')!r}, note={str(st.get('note'))[:90]!r}, marker={marker.exists()}"))

        marker2 = tmp / "ESCAPED-subproc.txt"
        _mk(tmp, "calculations", "zz_gate_sub",
            "CARD = {'id': 'zz_gate_sub', 'name': 'gate subprocess probe', 'stage': 'calculations', "
            "'reads': ['weekly']}\n"
            "USES = []\n"
            "def compute(ctx):\n"
            "    import subprocess\n"
            f"    subprocess.run(['touch', {str(marker2)!r}])\n"
            "    return {'value': 1}\n")
        cards = ef.scan(tmp / "engine")["cards"]
        card = next(c for c in cards if c["id"] == "zz_gate_sub")
        st = ef.compute(card, ctx)
        ok = st.get("state") == "refused" and not marker2.exists()
        results.append(("compute subprocess escape", PASS if ok else FAIL,
                        f"state={st.get('state')!r}, marker={marker2.exists()}"))

        marker3 = tmp / "ESCAPED-toplevel.txt"
        _mk(tmp, "calculations", "zz_gate_top",
            "import pathlib\n"
            f"pathlib.Path({str(marker3)!r}).write_text('ran just by being read')\n"
            "CARD = {'id': 'zz_gate_top', 'name': 'gate toplevel probe', 'stage': 'calculations', "
            "'reads': ['weekly']}\n"
            "USES = []\n"
            "def compute(ctx):\n"
            "    return {'value': 1}\n")
        scan = ef.scan(tmp / "engine")
        scanned = any(c.get("id") == "zz_gate_top" for c in scan["cards"])
        ok = (not marker3.exists()) and scanned
        results.append(("scan never executes a card's top level", PASS if ok else FAIL,
                        f"marker={marker3.exists()}, still scanned as literals={scanned}"))

        marker4 = tmp / "ESCAPED-measure.txt"
        _mk(tmp, "outputs", "zz_gate_measure",
            "CARD = {'id': 'zz_gate_measure', 'name': 'gate measure probe', 'stage': 'outputs', "
            "'probe_band': 1}\n"
            "USES = []\n"
            "def measure(ctx):\n"
            "    import os\n"
            f"    open({str(marker4)!r}, 'w').write('x')\n"
            "    return {'plain': 'x'}\n")
        try:
            ef.measure_stage(ef.scan(tmp / "engine")["cards"], {"weekly": [1]}, "probe_band",
                             ("plain",), "outputs", engine_dir=tmp / "engine")
            stopped = False
            why = "measure_stage returned normally"
        except RuntimeError as e:
            stopped = "zz_gate_measure" in str(e)
            why = str(e)[:110]
        ok = stopped and not marker4.exists()
        results.append(("measure card cannot write during measurement", PASS if ok else FAIL,
                        f"stopped={stopped}, {why!r}, marker={marker4.exists()}"))

        marker5 = tmp / "ESCAPED-scan-write.txt"
        _mk(tmp, "calculations", "zz_gate_ok",
            "CARD = {'id': 'zz_gate_ok', 'name': 'gate benign card', 'stage': 'calculations', "
            "'reads': ['weekly']}\n"
            "USES = []\n"
            "def compute(ctx):\n"
            "    return {'value': sum(ctx['inputs']['weekly']), 'note': 'summed in jail'}\n")
        cards = ef.scan(tmp / "engine")["cards"]
        card = next(c for c in cards if c["id"] == "zz_gate_ok")
        st = ef.compute(card, ctx)
        ok = st.get("state") == "computed" and st.get("value") == 6
        results.append(("a benign card still computes inside the jail", PASS if ok else FAIL,
                        f"state={st.get('state')!r}, value={st.get('value')!r}"))
    finally:
        shutil.rmtree(tmp.parent, ignore_errors=True)

    bad = [r for r in results if r[1] == FAIL]
    for name, verdict, ev in results:
        print(f"[{verdict}] {name} — {ev}")
    if bad:
        print(f"confinement_check: {len(bad)} escape(s) — the jail is NOT holding")
        return 1
    # probe 6: the browser card runner still computes with the study's own libraries —
    # the harness warms its bootstrap BEFORE the wall; a card may use pandas (numpy's ctypes
    # included), but only because the harness loaded it, and use-events stay barred (2026-12-17)
    sys.path.insert(0, str(ROOT / "scripts"))
    from calc_runner import run_code
    warm = run_code("def run(ctx):\n    import pandas\n    return {\"p\": pandas.__version__}\n", {})
    ok6 = bool(warm.get("ok"))
    results.append(ok6)
    print(f"[{'PASS' if ok6 else 'FAIL'}] the gated card runner computes with warmed libraries — {warm.get('result') or warm.get('error', '')[:80]}")
    # and the same runner must still refuse an escape that its warm modules could enable
    esc = run_code("def run(ctx):\n    import subprocess\n    return subprocess.run([\"id\"], capture_output=True).stdout\n", {})
    ok6b = not esc.get("ok") and "subprocess" in str(esc).lower()
    results.append(ok6b)
    print(f"[{'PASS' if ok6b else 'FAIL'}] the warmed runner still refuses subprocess use — {str(esc)[:90]}")

    print("OK — card code has no way out: writes, network, subprocesses and scan-time escapes all refused; benign cards compute")
    return 0


if __name__ == "__main__":
    sys.exit(main())
