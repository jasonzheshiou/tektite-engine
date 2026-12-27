#!/usr/bin/env python3
"""Gate: the engine folder is the registry, and it holds to its own rules.

Checks four things, every rebuild:

1. **The folder reads cleanly** — every required stage folder present, only `.py` cards inside them, every
   file importing, defining `CARD`, its id equal to its own filename, no id used twice.
2. **The folder matches what the app publishes.** Every input, definition, job and output in
   `react_port/sample/bundle.json` has a file here. A card added to the exporter without a file
   fails the build, so the folder cannot quietly stop being the registry.
3. **Every card that claims a source really has one** — `src` names a file that exists.
4. **Every figure card draws something real** — a `fig-*` card declares `draws` naming a function
   the study's declared figures module actually has (the card naming that module is the study's
   own; absent a declaration, the kernel's default), no two cards claim the same drawing, and no
   drawing the app publishes is left unclaimed by a card.

Exit 0 means the folder is the registry; exit 1 names every drift found.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from py_mortality import enginefolder  # noqa: E402


def _compute_fn(path: Path):
    """The `compute` function defined in a card file, read as syntax — a card is a claim about
    what it does, and a comment or a string must not be able to hide a reach."""
    import ast
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return None
    return next((n for n in tree.body
                 if isinstance(n, ast.FunctionDef) and n.name == "compute"), None)


def main() -> int:
    rep = enginefolder.scan(ROOT / "engine")
    bad: list[str] = []
    for p in rep["problems"]:
        bad.append(f"{'?' if not p.get('file') else p['file']}: {p['problem']}")

    # 4. every figure card must draw something the engine can actually run, and claim it
    #    alone: a `fig-*` card with no `draws` is a card that shows nothing, and a drawing
    #    the app publishes that no card declared is the old hard-coded list coming back.
    #    Where the drawings live is the study's to say — the card that declares
    #    `figures_module` names it; a study that says nothing falls back to the kernel's
    #    own default module, which is nobody else's study named as a law.
    _fm = enginefolder.declarer(rep["cards"], "figures_module", "where its drawings live")
    _figmod_name = str(_fm["figures_module"]) if _fm else "py_mortality.figures"
    try:
        import importlib
        _figmod = importlib.import_module(_figmod_name)
    except ImportError as e:
        _figmod = None
        bad.append(f"the study's figures live in {_figmod_name!r}, which cannot be imported: {e}")
    figcards = [x for x in rep["cards"] if str(x.get("id", "")).startswith("fig-")]
    claimed: dict[tuple, str] = {}
    for x in figcards:
        d = x.get("draws") or {}
        fn = str(d.get("fn") or "")
        if not fn:
            bad.append(f"{x['file']}: a figure card that declares no `draws` draws nothing")
            continue
        if _figmod is not None and not callable(getattr(_figmod, fn, None)):
            bad.append(f"{x['file']}: declares draws fn {fn!r}, which {_figmod_name} has no such function")
            continue
        key = (fn, tuple(d.get("args") or []))
        if key in claimed:
            bad.append(f"{x['file']}: draws the same {fn} as {claimed[key]} — which card is the study's figure?")
        claimed[key] = str(x["file"])
    try:
        bundle = json.loads((ROOT / "react_port" / "sample" / "bundle.json").read_text())
    except FileNotFoundError:
        print("engine_folder_check: no bundle to compare against — export first")
        return 1
    c = bundle["control"]
    # 4d. a figure cannot be worked out from a refusal: if a card published a figure while a card
    #     it declares refused, errored or went stale, the number on screen has nothing behind it.
    #     The run refuses this itself; this is the same rule witnessed at the surface (D-790).
    from py_mortality import enginegraph as _eg
    GOOD = {"fresh", "computed", "ok", "defined"}
    states = {}
    for grp in ("jobs", "outputs"):
        for pub in (c.get(grp) or []):
            states[str(pub.get("id"))] = ((pub.get("status") or {}).get("state"))
    edges = _eg.declared_uses()
    for cid, my_state in sorted(states.items()):
        if my_state not in GOOD or cid not in edges:
            continue
        for ref in edges[cid]:
            up = states.get(str(ref))
            if up is not None and up not in GOOD:
                bad.append(f"{cid}: published a figure ({my_state}) while the card it declares "
                           f"({ref}) is {up} — a figure cannot be worked out from a refusal")

    # 4c. a card that computes must publish the arithmetic it ran: its own `compute` source, and a
    #     source entry naming files that exist. A figure whose code nobody can read is a figure the
    #     reader cannot check, whatever the card's name claims (D-724).
    # 4f. an assumption exists once. `defs/definitions.json` is the store the app edits; the card
    #     file registers that the study has the assumption at all. One side without the other is a
    #     study that contradicts itself, and a card that re-types the store's wording is a second
    #     copy nobody checks (D-796).
    # read the store the app edits, not the last published bundle — a failed export leaves the
    # bundle stale, and a gate that reads stale bytes goes green on a study that is broken
    store = {str(k): v for k, v in json.loads(
        (ROOT / "defs" / "definitions.json").read_text(encoding="utf-8")).items()}
    bad.extend(enginefolder.definition_conflicts(rep["cards"], store))
    bad.extend(enginefolder.input_conflicts(rep["cards"], c.get("inputs") or []))
    for x in rep["cards"]:
        if x.get("stage") != "definitions":
            continue
        for key in ("plain", "where"):
            if str(x.get(key) or "").strip():
                bad.append(f"engine/definitions/{x['id']}.py carries {key}, a second copy of wording "
                           "the study already states in defs/definitions.json")

    # 4e. a calculation lives in exactly one place. `defs/cards.json` used to be the only place a
    #     first-party card's code could sit; a card file may now define `run(ctx)` instead — but not
    #     both, and not neither: arithmetic that is ambiguous is arithmetic nobody can audit (D-792).
    #     The rule fires for a study that keeps the store; a study whose calculations all live in
    #     card files has nothing there to police.
    card_json_path = ROOT / "defs" / "cards.json"
    card_json = json.loads(card_json_path.read_text(encoding="utf-8")) if card_json_path.exists() else []
    from_engine = enginefolder.executable(rep["cards"])
    for entry in card_json:
        cid = str(entry.get("id"))
        if str(entry.get("code") or "").strip():
            bad.append(f"defs/cards.json ▸ {cid}: carries code, and defs/cards.json is metadata now — "
                       "the calculation belongs in its card file's run(ctx)")
        if cid not in from_engine:
            bad.append(f"defs/cards.json ▸ {cid}: no engine card file defines run(ctx) for it, so "
                       "nothing in this study calculates it")

    published_cards = {j.get("id"): j for j in (c.get("jobs") or []) + (c.get("outputs") or [])}
    for x in rep["cards"]:
        if not x.get("computes"):
            continue
        pub = published_cards.get(x["id"]) or {}
        if not str(pub.get("code") or "").strip():
            bad.append(f"{x['file']}: computes a figure and publishes no code, so nothing on screen "
                       "can show how the number was worked out")
        entry = (c.get("sources") or {}).get(x["id"])
        if not entry:
            bad.append(f"{x['file']}: computes a figure with no source entry naming what ran")
        else:
            for f in entry.get("files") or []:
                if not (ROOT / f).exists():
                    bad.append(f"{x['file']}: its source entry names {f}, which does not exist")

    # 5. a card that computes is a node, not a second pipeline. It may touch only the two keys
    #    the engine hands it; it must name the figure groups it reads; and those groups must
    #    exist in the study it is standing in — otherwise swapping studies leaves a card quietly
    #    reaching for a world that is no longer there (D-788).
    import ast as _ast
    groups = set((c.get("facts") or {}).keys())
    for x in rep["cards"]:
        if not x.get("computes"):
            continue
        fn = _compute_fn(ROOT / "engine" / str(x["file"]))
        if fn is None:
            continue
        reached = set()
        for node in _ast.walk(fn):
            if isinstance(node, _ast.Subscript) and isinstance(node.value, _ast.Name) \
                    and node.value.id == "ctx" and isinstance(node.slice, _ast.Constant) \
                    and isinstance(node.slice.value, str):
                reached.add(node.slice.value)
            elif isinstance(node, _ast.Call) and isinstance(node.func, _ast.Attribute) \
                    and node.func.attr == "get" and isinstance(node.func.value, _ast.Name) \
                    and node.func.value.id == "ctx" and node.args \
                    and isinstance(node.args[0], _ast.Constant) and isinstance(node.args[0].value, str):
                reached.add(node.args[0].value)
        for key in sorted(reached - {"inputs", "card"}):
            bad.append(f"{x['file']}: reaches ctx[{key!r}], but a card may only touch what it "
                       "declared — name the figure group in `reads` and it arrives in ctx['inputs']")
        declared = list(x.get("reads") or [])
        if not declared:
            bad.append(f"{x['file']}: computes a figure and declares no `reads`, so what it printed "
                       "could have come from anywhere")
        for name in declared:
            if groups and str(name) not in groups:
                bad.append(f"{x['file']}: declares it reads {name!r}, which this study publishes "
                           "nothing for")

    # ...and a drawing the app shows that no card declared is the old hard-coded list creeping
    # back in: the card is the only place a study's figures may be named.
    for _o in c.get("outputs", []):
        if str(_o.get("id", "")).startswith("fig-") and (_o.get("figure") or "").strip() \
                and str(_o.get("id")) not in {str(x.get("id")) for x in figcards}:
            bad.append(f"the app publishes a drawing for {_o['id']} that no engine card declares")
    published = ([i["id"] for i in c.get("inputs", [])]
                 + [d["id"] for d in c.get("defs", [])]
                 + [j["id"] for j in c.get("jobs", [])]
                 + [o["id"] for o in c.get("outputs", [])])
    by_id = {card["id"]: card for card in rep["cards"]}
    missing = [cid for cid in published if cid not in by_id]
    if missing:
        bad.append(f"{len(missing)} published card(s) have no file in engine/: {', '.join(missing[:8])}")
    for card in rep["cards"]:
        src = card.get("src")
        if src:
            f = src.split(" · ")[0]
            if not (ROOT / f).exists():
                bad.append(f"{card['file']}: src points at {f}, which does not exist")

    if bad:
        print(f"engine_folder_check: {len(bad)} problem(s)")
        for line in bad[:25]:
            print("  " + line)
        if len(bad) > 25:
            print(f"  … {len(bad) - 25} more")
        return 1
    s = rep["stages"]
    print(f"engine_folder_check OK — {rep['files']} cards across the stages "
          f"(inputs {s['inputs']}, definitions {s['definitions']}, calculations {s['calculations']}, "
          f"outputs {s['outputs']}); only .py read, ids unique, every src pointer resolves")
    return 0


if __name__ == "__main__":
    sys.exit(main())
