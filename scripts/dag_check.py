#!/usr/bin/env python3
"""dag_check — the diagram is a claim, so it gets audited like one.

Run inside every rebuild, after the folder check. It rebuilds the graph the engine publishes and
refuses the build when:

  * a card's USES list names something that is not a published card, or names itself;
  * the declared edges contain a cycle — a circle of dependencies has no order to run in,
    so a diagram drawn over one is a picture of nothing;
  * a card is missing from the graph, meaning the page would open it with no diagram at all;
  * a card that computes a figure has no declared parents and no declared exemption — a figure
    that appears from nowhere is exactly what the containment gate exists to stop.
  * a published value carries no **lineage digest**, or the digest on the card disagrees with the
    graph's, or rebuilding the graph does not reproduce the same digests. A digest is the card's own
    bytes plus its declared parents' digests plus the value it published: it is how "did this number
    move?" is answered from the data instead of from the build clock (D-786).

Prints what it found, in plain words, and exits non-zero on any problem.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from py_mortality import enginegraph  # noqa: E402


def _topo_has_cycle(edges):
    """Kahn's algorithm, so the gate needs no third-party import of its own."""
    from collections import defaultdict, deque
    indeg, out = {}, defaultdict(list)
    nodes = set()
    for a, b in edges:
        nodes.add(a); nodes.add(b)
        out[a].append(b)
        indeg[b] = indeg.get(b, 0) + 1
    for n in nodes:
        indeg.setdefault(n, 0)
    ready = deque(n for n, d in indeg.items() if d == 0)
    seen = 0
    while ready:
        n = ready.popleft(); seen += 1
        for m in out[n]:
            indeg[m] -= 1
            if indeg[m] == 0:
                ready.append(m)
    return seen != len(nodes)


def check(path=None):
    if path:                                     # an explicit path is honoured or the gate says so
        path = Path(path)
        if not path.exists():
            print(f"dag_check — the registry you named does not exist: {path}")
            return 1
        path = str(path)
    else:
        path = ROOT / "react_port" / "sample" / "bundle.json"
        if not path.exists():
            path = ROOT / "react_port" / "sample" / "control.json"
        if not Path(path).exists():
            print("dag_check — no published registry found; run scripts/export_control.py first")
            return 1
    control = json.loads(Path(path).read_text(encoding="utf-8"))
    if "control" in control:                       # the bundle wraps the registry
        control = control["control"]
    payload = {k: control.get(k) or [] for k in ("jobs", "outputs", "inputs", "defs", "words")}
    graph, problems = enginegraph.build(payload, ROOT / "engine")
    edges = [tuple(e) for e in graph["edges"]]
    ids = {n["id"] for n in graph["nodes"]}
    # published figures are printed pages, not diagram machinery (owner 2026-12-16):
    # they deliberately leave the map, and every section that shows one links to its card
    published = {c["id"] for grp in payload.values() for c in grp if not c.get("figure")}

    problems = list(problems)
    if _topo_has_cycle(edges):
        problems.append("the declared edges contain a cycle — nothing downstream has an order to run in")
    missing = sorted(published - set(graph["neighbourhood"]))
    if missing:
        problems.append("no diagram would open for: " + ", ".join(missing))
    parents = {b for _, b in edges}
    inert = {c["id"] for grp in payload.values() for c in grp if c.get("calculates") is False}
    stage_of = {n["id"]: n["stage"] for n in graph["nodes"]}
    # a calculation or output that consumes nothing could only be inventing its figure
    silent = sorted(i for i in published
                    if i not in inert and stage_of.get(i) in ("calculations", "outputs")
                    and i not in parents)
    if silent:
        problems.append("computes a figure but declares no parent and no exemption: " + ", ".join(silent))

    # a dragged arrangement is a claim too: a layout naming a card that no longer exists
    # would quietly lose where someone put it, so it stops the build rather than shrugging.
    try:
        moved = enginegraph.saved_positions(ROOT)
        stray = sorted(k for k in moved if k not in ids)
        if stray:
            problems.append("the saved layout names cards that are not in the graph: " + ", ".join(stray[:6]))
    except ValueError as exc:
        problems.append(str(exc))

    # the corridor a wire runs down is part of what the engine publishes, so it is checked
    # too: a gap that lands on a card would paint every wire of that column through the card.
    gaps = graph["layout"].get("gaps") or {}
    by_stage: dict = {}
    for nid, p in graph["layout"]["positions"].items():
        by_stage.setdefault(stage_of.get(nid), []).append(p)
    order = [s for s, _ in sorted(enginegraph.STAGE_COLUMN.items(), key=lambda kv: kv[1])]
    for i, stage in enumerate(order[:-1]):
        here, nxt_stage = gaps.get(stage), order[i + 1]
        left_col, right_col = by_stage.get(stage) or [], by_stage.get(nxt_stage) or []
        if not left_col or not right_col:
            continue  # an emptied column (everything re-homed) has no wires to corridor
        if here is None:
            problems.append(f"no wire corridor published for the {stage} column")
            continue
        right_edge = max(p["x"] + p["w"] for p in left_col)
        next_edge = min(p["x"] for p in right_col)
        if not (right_edge < here < next_edge):
            problems.append(f"the {stage} corridor at {here} is not in the gap between its columns "
                            f"({right_edge} … {next_edge})")

    # a folded stage is a card the engine publishes too, so its stand-in is checked like any
    # other figure: the same members, the same column, and it must not lean on a neighbour.
    folds = {f["stage"]: f for f in graph["layout"].get("folds") or []}
    members_by_stage: dict = {}
    for n in graph["nodes"]:
        members_by_stage.setdefault(n["stage"], []).append(n["id"])
    for stage, members in members_by_stage.items():
        f = folds.get(stage)
        if f is None:
            problems.append(f"no folded card published for the {stage} stage")
            continue
        if sorted(f["members"]) != sorted(members):
            problems.append(f"the folded {stage} card stands for the wrong cards")
        if f["count"] != len(members):
            problems.append(f"the folded {stage} card says {f['count']} cards, the stage has {len(members)}")
        col_x = {pos["x"] for pos in map(graph["layout"]["positions"].get, members) if pos}
        if f["x"] not in col_x:
            problems.append(f"the folded {stage} card does not stand in its own column")
        ys = [graph["layout"]["positions"][m]["y"] for m in members if m in graph["layout"]["positions"]]
        if ys and not (min(ys) <= f["y"] <= max(ys) + enginegraph.NODE_H):
            problems.append(f"the folded {stage} card sits outside its column, at y {f['y']}")
    for extra in set(folds) - set(members_by_stage):
        problems.append(f"a folded card is published for {extra}, which has no cards")

    # ---- lineage: every published value carries a digest, and it re-derives exactly.
    # The invariant is deliberately narrow: the PUBLISHED bytes of the study, read through the
    # PUBLISHED graph, must reproduce each stamp. Re-deriving the edges a second way would test
    # the graph twice instead of testing the stamp, and the graph has its own rules above.
    import copy as _copy
    import re as _re
    published_graph = control.get("graph") or {}
    pub_edges = [tuple(e) for e in published_graph.get("edges") or []]
    pub_nodes = [n.get("id") for n in published_graph.get("nodes") or []]

    def _redigest():
        g = {"nodes": [{"id": i} for i in pub_nodes], "edges": pub_edges}
        enginegraph.stamp_values(g, _copy.deepcopy(payload))
        return {n["id"]: n.get("digest") or "" for n in g["nodes"]}

    dig = _redigest()
    for nid, d in sorted(dig.items()):
        if not _re.fullmatch(r"[0-9a-f]{16}", d):
            problems.append(f"{nid}: publishes no lineage digest, so nothing can tell whether it moved")
    drift = sorted(i for i, d in dig.items() if d != _redigest().get(i))
    if drift:
        problems.append("the digests are not reproducible — reading the same study twice named them "
                        f"differently for {', '.join(drift[:5])}" + ("…" if len(drift) > 5 else ""))
    stamped = {n.get("id"): n.get("digest") for n in published_graph.get("nodes") or []}
    for group in ("inputs", "defs", "jobs", "outputs"):
        for card in payload.get(group) or []:
            nid = str(card.get("id"))
            if nid in dig and card.get("digest") != dig[nid]:
                problems.append(f"{nid}: the published value carries no digest matching what its own "
                                f"bytes and edges produce, so the figure left the run without its lineage")

    for p in problems:
        print(f"  ✗ {p}")
    if problems:
        print(f"dag_check FAILED — {len(problems)} problem(s); the build stops here")
        return 1
    roots = sorted(i for i in ids if not any(b == i for _, b in edges))
    lin = (published_graph.get("lineage")) or {}
    print(f"dag_check OK — {len(graph['nodes'])} cards each stamped with a lineage digest "
          f"({len(lin.get('changed') or [])} moved since the last build), {len(edges)} declared edges, "
          f"{len(moved)} positions moved by hand, "
          f"{len(graph['layout']['positions'])} positions computed in python, "
          f"{len(graph['layout'].get('gaps') or {})} wire corridors in the column gaps, "f"{len(graph['layout'].get('folds') or {})} stage fold-cards, "
          f"{len(roots)} roots ({', '.join(roots[:4])}…); acyclic, every card drawable")
    return 0


if __name__ == "__main__":
    sys.exit(check(sys.argv[1] if len(sys.argv) > 1 else None))
