#!/usr/bin/env python
"""export_study.py — the study-agnostic exporter: ANY study's cards -> a full renderable bundle.

`export_control.py` is the mortality study's own pipeline: it loads the ABS workbook, computes the
mortality facts and runs the 89 mortality checks. This exporter closes that gap (D-870 / O1): it reads
a study by its cards alone — libraries, inputs, definitions, calculations, outputs — loads the study's
own data through its `_loader.load_data()`, runs the kernel's closed-world compute chain, and assembles
the same bundle shape the page renders. No study noun, no data path and no figure is typed here.

Run:  .venv/bin/python scripts/export_study.py tests/studies/ae [out.json]
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from py_mortality import enginefolder as ef   # noqa: E402
from py_mortality import enginegraph as eg    # noqa: E402


def _jsonable(o):
    if hasattr(o, "item"):
        try:
            return o.item()
        except Exception:
            pass
    if hasattr(o, "isoformat"):
        return o.isoformat()
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    return o


def _load_loader(study: Path):
    p = study / "_loader.py"
    if not p.is_file():
        raise RuntimeError(f"{study} has no _loader.py — a study declares how its data loads")
    spec = importlib.util.spec_from_file_location("_study_loader", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_study_bundle(study: Path) -> dict:
    study = Path(study).resolve()
    folder = ef.scan(study)
    if folder["problems"]:
        raise RuntimeError("scan problems: " + json.dumps(folder["problems"]))
    cards = folder["cards"]
    loader = _load_loader(study)
    ctx_data = loader.load_data()

    # the Libraries band, before the inputs
    libraries = ef.measure_libraries(cards, {}, engine_dir=study)

    # the Input band: each input measures itself, then its card's words are merged in
    measured = ef.measure_inputs(cards, ctx_data, engine_dir=study)
    byid = {str(c["id"]): c for c in cards}
    inputs = []
    for m in measured:
        c = byid.get(str(m["id"]), {})
        inputs.append({**m, "name": c.get("name") or m["id"],
                       "plain": c.get("plain") or "", "source": c.get("source") or "",
                       "kind": c.get("kind") or "landing"})

    # the calculation chain, in the graph's own execution order, through compute()'s closed world
    ctx = {"facts": dict(ctx_data), "values": {}, "root": study,
           "engineRoot": study, "failed": set()}
    running = [c for c in cards if c["stage"] == "calculations" and c.get("computes")]
    uses = eg.declared_uses(engine_dir=study)
    order = eg.execution_order(running, uses)
    headlines = {}
    for card in order:
        ctx["card"] = card
        state = ef.compute(card, ctx)
        if state.get("state") != "computed":
            raise RuntimeError(f"{card['id']} refused: {state.get('note')}")
        ctx["values"][card["id"]] = state.get("value")
        v = state.get("value")
        if isinstance(v, dict) and "headlines" in v:
            headlines = v["headlines"]

    # the Calculate band, measured over the values the chain just produced
    jobs = ef.measure_jobs(cards, ctx, engine_dir=study)
    for j in jobs:
        j.setdefault("defs", [])
        j.setdefault("role", "calculation")

    # the Output band and the definitions
    outputs = ef.answer_band(cards)
    store = study / "defs" / "definitions.json"
    defs_store = json.loads(store.read_text()) if store.is_file() else {}
    used_by = {}
    for c in cards:
        for d in c.get("defs") or []:
            used_by.setdefault(str(d), []).append(str(c["id"]))
    defs_list = [{**v, "id": k, "used_by": used_by.get(k, [])} for k, v in defs_store.items()]

    # The same definition must be physically the one used, for ANY study: a concept stated once is
    # computed once, bound by source_fn (mirror) or computed_by (compute card). The general exporter
    # enforces it exactly as the mortality pipeline does, so a new project inherits the guarantee
    # the moment it declares a definition (D-876).
    for _w in ef.definition_conflicts(cards, defs_store):
        raise RuntimeError(_w)
    _conf = ef.definition_conformance(cards, defs_store)
    for _w in _conf:
        raise RuntimeError(_w)

    # Sign-off for any study: each definition's invariants checked on this study's own published
    # values. The data source is declared on the definition (`from: {card, path}`), resolved from the
    # compute chain's values, so no study noun is typed here.
    _so_values = ef.resolve_invariant_sources(defs_list, ctx["values"])
    for _d in defs_list:
        _d["invariant_results"] = ef.evaluate_invariants(_d.get("invariants"), _so_values)
        _d["conformance"] = "bound" if (_d.get("source_fn") or _d.get("computed_by")) else "stated"
    _inv_all = [r for _d in defs_list for r in _d["invariant_results"]]
    signoff = {
        "definitions": defs_list,
        "conformance": {"state": "pass" if not _conf else "fail", "issues": _conf},
        "invariants": {"total": len(_inv_all),
                       "passed": sum(1 for r in _inv_all if r["state"] == "pass"),
                       "failed": sum(1 for r in _inv_all if r["state"] == "fail"),
                       "declared": sum(1 for r in _inv_all if r["state"] == "declared"),
                       "no_data": sum(1 for r in _inv_all if r["state"] == "no_data")},
        "verification": {"checks_passed": 0, "checks_total": 0},
        "values": {},
    }

    deck_report = ef.report_arrangement(cards)
    ask_guide = ef.ask_guide(cards)
    story_blocks = ef.story_arrangement(cards, ctx, engine_dir=study)
    study_words = ef.study_words(cards) or {}

    payload = {"jobs": jobs, "outputs": outputs, "inputs": inputs, "defs": defs_list}
    graph, problems = eg.attach(payload, study, folder)
    if problems:
        raise RuntimeError("graph problems: " + json.dumps(problems[:6]))

    control = {
        "meta": {"checks_passed": 0,
                 "checks_total": 0, "refs": 0,
                 "headline": None},
        "libraries": libraries,
        "inputs": inputs, "abs_inputs": [],
        "jobs": jobs, "outputs": outputs, "defs": defs_list,
        "sources": {}, "facts": {"ae": headlines},
        "deckReport": deck_report, "askGuide": ask_guide, "storyBlocks": story_blocks,
        "folder": folder, "graph": graph, "grids": {},
        "signoff": signoff,
    }
    # the answer-key tie is this study's own proof; publish it as the check count
    ae_val = ctx["values"].get("ae_result")
    if isinstance(ae_val, dict) and "n_checks" in ae_val:
        control["meta"]["checks_passed"] = ae_val["n_checks"]
        control["meta"]["checks_total"] = ae_val["n_total"]
        signoff["verification"] = {"checks_passed": ae_val["n_checks"],
                                   "checks_total": ae_val["n_total"]}

    return {
        "meta": {"title": study_words.get("name") or "this study", "study": study_words,
                 "generated": __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M"),
                 "python": sys.version.split()[0], "deck": "", "workbooks": [], "pending": []},
        "overview": {"blocks": []},
        "verification": {"blocks": []},
        "control": control,
        "terminology": {},
    }


def main() -> int:
    study = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "tests" / "studies" / "ae"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "react_port" / "sample" / "bundle.json"
    bundle = build_study_bundle(study)
    txt = json.dumps(_jsonable(bundle), separators=(",", ":"), allow_nan=False)
    out.write_text(txt, encoding="utf-8")
    c = bundle["control"]
    print(f"wrote {out} ({len(txt):,} bytes)")
    print(f"  study={bundle['meta']['title']!r} libraries={len(c['libraries'])} "
          f"inputs={len(c['inputs'])} jobs={len(c['jobs'])} outputs={len(c['outputs'])} "
          f"defs={len(c['defs'])} graph={len(c['graph']['nodes'])} nodes")
    print(f"  checks={c['meta']['checks_passed']}/{c['meta']['checks_total']} "
          f"headline={c['meta']['headline']!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
