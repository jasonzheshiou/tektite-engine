#!/usr/bin/env python3
"""Gate: no calculation reaches the published study from outside the engine.

The engine folder proves *registration*. This gate proves *containment* — that nothing
computes a figure this app publishes off the books. Two rules, both fatal.

**R1 — containment.** The run's own import closure is walked (the exporter, the snapshot
writer, both servers: whatever actually executes when a build runs). Every repo file it
reaches must live inside an engine root (`engine/`, `py_mortality/`) or be listed below as
plumbing with a frozen allowance. Plumbing may do sums about bytes and seconds; it may not
grow. A new file that computes, or an existing one whose arithmetic count rises above its
allowance, **fails the build** and the run stops before anything is published.

**R2 — registration.** Every card the app publishes (jobs and outputs) must prove where its
arithmetic is:

* a resolved `srcId` — the Engine prints that function's own source, or
* `code` carried on the card — a sandbox card whose code *is* the card, or
* a folder file that defines `compute(ctx)` — the arithmetic lives in the registry file, or
* an explicit declaration that it calculates nothing: `calculates: False` plus a reason,
  set on the card's own file under `engine/`. Frames and inventories say so out loud;
  a card that stays silent is treated as hiding a calculation, and fails.

Exit 0 = contained and registered. Exit 1 = the run stops, and every violation is named.
"""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

ENGINE_ROOTS = ("engine/", "py_mortality/")
# A study may declare its own calculation modules as computation roots on its study card
# (the card that names what computes) — where arithmetic is allowed to live stays a study
# decision, decided once on a card, read here by every run. Additive: a study with no such
# card gets exactly the roots it always had (D-924 engine independence).
from py_mortality import enginefolder as _ef  # noqa: E402
_roots_card = _ef.declarer(_ef.scan(ROOT / "engine")["cards"], "computation_roots",
                           "the study's computation roots") or {}
ENGINE_ROOTS = ENGINE_ROOTS + tuple(str(x) for x in (_roots_card.get("computation_roots") or []))

# Files outside the roots that the run legitimately executes. Each ceiling is (arithmetic
# operators, statistics calls) as measured, not estimated — raising one is a decision made
# here, in this file, in a commit. `export_control` carries a statistics debt of one
# groupby, which goes to zero as card bodies move into engine/ files.
PLUMBING = {
    "scripts/export_control.py": (63, 1),      # assembles card records; operators ceiling is dead for this file — see RATCHET (D-927)
    "py_ae/export_control.py": (43, 0),      # A/E study assembler: bands, digests, code attachment — raised 28→30 for the job/fig code proof, 2026-12-17; 30→31 to match the committed file (published-frames input band), 2026-12-18; 31→43 for the custom-card rebuild band (sandboxed saved cards re-run into the bundle, engine-drawn pictures included), 2026-12-18
    "scripts/export_react_snapshot.py": (13, 0),  # gzips and writes the bundle — same: RATCHET governs
    "scripts/serve_control.py": (64, 0),       # HTTP: byte counts, durations, sizes — incl. the input
                                               # store's sha/byte bookkeeping (raised 43→62 by purpose, 2026-12-15);
                                               # 62→64 for the AI frame's /api/llm relay — URL completion and the
                                               # timeout note, transport concat, no study figure (2026-12-19)
    "scripts/pipeline_serve.py": (37, 0),      # process plumbing for the companion endpoints
    "py_ae/staged.py": (18, 0),                # python engine runner — repricing IS arithmetic, owned by py_ae
    "py_ae/audit.py": (30, 6),                  # Ring 1 internal audit: crossfoot joins, dual-path re-pricing, determinism bytes —
                                               # the standalone answer-key-free proof the run prints (owner law 2026-12-30)
}

# The exporter law is a PROPERTY, not a count of every `+` in the file: arithmetic that
# touches a number is arithmetic on study values, and the set of those in the exporters must
# never grow. The frozen numbers below are today's measured debt — each instance is named
# line and expression by this gate and disappears into engine/ cards one at a time. An
# increase fails the build; a decrease is welcomed by the same run. Raising a ratchet is a
# decision made here, in a commit, naming the expression that moved it.
RATCHET = {
    "scripts/export_control.py": 14,        # percent-change re-shapes and weekly boundaries still in the exporter
    "scripts/export_react_snapshot.py": 1,  # byte display only since the AE snapshot validator cut the chart math
}
_ARITH = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.FloorDiv, ast.Mod)


def _touches_number(n):
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
        return True
    if isinstance(n, ast.BinOp) and isinstance(n.op, _ARITH):
        return _touches_number(n.left) or _touches_number(n.right)
    if isinstance(n, ast.UnaryOp):
        return _touches_number(n.operand)
    if isinstance(n, ast.Call):
        return any(_touches_number(x) for x in n.args)
    return False


def numeric_arith(rel: str):
    """The named set: every arithmetic expression in a file that touches a number."""
    try:
        src = Path(rel).read_text(encoding="utf-8")
        tree = ast.parse(src)
    except (UnicodeDecodeError, SyntaxError, OSError):
        return []
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.BinOp) and isinstance(n.op, _ARITH) \
                and (_touches_number(n.left) or _touches_number(n.right)):
            seg = (ast.get_source_segment(src, n) or "").replace("\n", " ")
            out.append(f"line {n.lineno}: {' '.join(seg.split())[:70]}")
    return sorted(set(out))


STAT_NAMES = {"mean", "median", "std", "var", "corr", "cov", "groupby", "merge", "cumsum",
              "polyfit", "percentile", "sqrt", "ttest_ind", "pearsonr", "spearmanr",
              "linregress", "normal", "poisson", "loggamma", "gammaln", "erf", "quantile"}


def _import_the_run():
    """Pull in everything a build executes, so the import closure is the real one."""
    import export_control            # noqa: F401
    import export_react_snapshot     # noqa: F401
    import pipeline_serve            # noqa: F401
    import serve_control             # noqa: F401


def compute_count(rel: str):
    """How much a file computes: arithmetic operators plus statistics calls."""
    try:
        tree = ast.parse(Path(rel).read_text(encoding="utf-8"))
    except (UnicodeDecodeError, SyntaxError, OSError):
        return None
    ops = sum(1 for n in ast.walk(tree) if isinstance(n, ast.BinOp)
              and isinstance(n.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.MatMult)))
    stats = sorted({n.func.attr for n in ast.walk(tree)
                    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                    and n.func.attr in STAT_NAMES})
    return ops, stats


def repo_modules():
    """Repo files imported by the current process, excluding site-packages and the venv."""
    out = set()
    for mod in sys.modules.values():
        if getattr(mod, "__name__", "") == "__main__":
            continue                                  # this checker is not part of the run
        f = getattr(mod, "__file__", None)
        if not f:
            continue
        try:
            rel = Path(f).resolve().relative_to(ROOT)
        except (ValueError, OSError):
            continue
        if ".venv" in rel.parts or "site-packages" in rel.parts:
            continue
        out.add(str(rel).replace("\\", "/"))
    return out


def check_containment():
    _import_the_run()
    mods = repo_modules()
    inside = sorted(m for m in mods if m.startswith(ENGINE_ROOTS))
    outside = sorted(m for m in mods if not m.startswith(ENGINE_ROOTS))
    bad, warn, debt = [], [], []
    computed_inside = 0
    for m in outside:
        n = compute_count(m)
        if n is None or (n[0] == 0 and not n[1]):
            continue                                  # plumbing that does no arithmetic at all
        allow = PLUMBING.get(m)
        if allow is None:
            bad.append(f"{m} computes ({n[0]} operators"
                       + (f", stats: {', '.join(n[1])}" if n[1] else "")
                       + ") but is not inside engine/ or py_mortality/ and is not declared plumbing")
            continue
        max_ops, max_stats = allow
        if m in RATCHET:
            named = numeric_arith(m)
            if len(named) > RATCHET[m]:
                bad.append(f"{m} grows the exporter's arithmetic set to {len(named)}, ratcheted at {RATCHET[m]} — "
                           "the exporter may not calculate; name the expression and move it into an engine/ card "
                           "or raise the ratchet here on purpose, in a commit")
                for x in named:
                    bad.append(f"  · {x}")
            elif len(named) < RATCHET[m]:
                print(f"{m}: arithmetic debt shrank to {len(named)} — ratchet may be lowered here")
        elif n[0] > max_ops:
            bad.append(f"{m} computes {n[0]} operators, above its ceiling of {max_ops}"
                       f" — move it into engine/ or py_mortality/, or raise the number here on purpose")
        if len(n[1]) > max_stats:
            bad.append(f"{m} calls {len(n[1])} statistics ({', '.join(n[1])}), above its ceiling of "
                       f"{max_stats} — a figure worked out outside the engine folder")
        elif n[1]:
            debt.append(f"{m}: {', '.join(n[1])}")
    for m in inside:
        n = compute_count(m)
        if n and n[0]:
            computed_inside += 1
    warn.append("declared plumbing ceilings (operators, statistics): "
                + ", ".join(f"{k} ≤ {v[0]},{v[1]}" for k, v in sorted(PLUMBING.items()) if k not in RATCHET)
                + "; ratchets (value-arithmetic, named instances): "
                + ", ".join(f"{k} ≤ {v}" for k, v in sorted(RATCHET.items())))
    if debt:
        warn.append("statistics still worked outside the engine folder, counted as debt and "
                    "frozen at today's number: " + "; ".join(debt))
    return inside, warn, bad, computed_inside


def check_registration():
    try:
        bundle = json.loads((ROOT / "react_port" / "sample" / "bundle.json").read_text())
    except FileNotFoundError:
        return [], ["no bundle to check — export first"]
    c = bundle["control"]
    cards = list(c.get("jobs") or []) + list(c.get("outputs") or [])
    bad, proved = [], []
    for card in cards:
        cid = card.get("id")
        if card.get("srcId"):
            proved.append((cid, "function"))
        elif (card.get("code") or "").strip():
            proved.append((cid, "code on the card"))
        elif card.get("folderFile") and _computes_in_folder(card["folderFile"]):
            proved.append((cid, f"engine/{card['folderFile']}"))
        elif card.get("calculates") is False and str(card.get("exemptReason") or "").strip():
            proved.append((cid, f"declares it calculates nothing: {card['exemptReason']}"))
        else:
            bad.append(f"{cid} ({card.get('name')}) publishes without naming its arithmetic: "
                       "no srcId, no code, no engine file, and no declaration that it calculates nothing")
    return proved, bad


def _folder_cards():
    from py_mortality import enginefolder
    return enginefolder.scan(ROOT / "engine")["cards"]


def _computes_in_folder(rel: str) -> bool:
    try:
        return "def compute(" in (ROOT / "engine" / rel).read_text(encoding="utf-8")
    except OSError:
        return False


def check(when: str) -> int:
    """`before` runs before anything is computed; `after` runs before anything is published."""
    inside, warn, bad, computed_inside = check_containment()
    proved = []
    if when == "after":
        proved, bad_reg = check_registration()
        bad = bad + bad_reg
    for line in warn:
        print("WARN " + line)
    if bad:
        print(f"calculation_containment ({when}): {len(bad)} problem(s) — the run stops here")
        for line in bad[:30]:
            print("  ✗ " + line)
        if len(bad) > 30:
            print(f"  … {len(bad) - 30} more")
        return 1
    if when == "before":
        print(f"calculation_containment OK (before) — the run imports {len(inside)} files from engine/ "
              f"and py_mortality/ ({computed_inside} carry arithmetic); outside the roots only "
              f"{len(PLUMBING)} declared plumbing files execute, each at or under its ceiling")
        return 0
    print(f"calculation_containment OK (after) — all {len(proved)} published cards name their arithmetic "
          f"({sum(1 for _, how in proved if how == 'function')} by function, "
          f"{sum(1 for _, how in proved if how.startswith('engine/'))} by engine file, "
          f"{sum(1 for _, how in proved if how.startswith('code'))} by code on the card, "
          f"{sum(1 for _, how in proved if how.startswith('declares'))} declared inert)")
    return 0


if __name__ == "__main__":
    sys.exit(check("after" if "--after" in sys.argv else "before" if "--before" in sys.argv else "after"))
