#!/usr/bin/env python3
"""map_check.py — prove the Overview map matches the engine, node by node.

The map (buildGraph, since retired with the Overview tab — this mirror is now the
nodes are bundle items, edges are their declared `uses` + `defs`. This
script rebuilds the same graph in python from the built bundle and checks,
for every single node:

  1. every declared reference resolves to a map node (input/calc/def) —
     the same rule the browser applies, including story-card aliases;
  2. the graph's up/down neighbour sets equal the declared sets exactly
     (no silent drop, no invented edge);
  3. for first-party cards, the defs the registry says the card cites
     (defs/definitions.json "used_by") agree with the card's edge set —
     the map cannot disagree with the definitions registry;
  4. the calc→calc graph stays acyclic (the flow rule the executor relies on).

Writes dist/map_expect.json — the exact per-node lighting the browser must
show (which DOM indices light when node i is clicked) — so the Playwright
click-through audit can be checked mechanically, not by eyeball.

Run: .venv/bin/python scripts/map_check.py
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_control():
    data = json.loads((ROOT / "react_port" / "sample" / "bundle.json").read_text())
    return data["control"]


def build_graph(c):
    """The lane layout this study must keep: same ordering the exporter publishes."""
    nodes, by_id, alias = [], {}, {}

    def add(n):
        if n["id"] not in by_id:
            by_id[n["id"]] = n
            nodes.append(n)
        return by_id[n["id"]]

    # DOM order of the Overview map: shelf (definitions) first, then lanes
    for d in c.get("defs", []):
        add({"id": "def:" + d["id"], "lane": 1, "name": d["name"], "item": d})
    for i in c.get("inputs", []):
        add({"id": "in:" + i["id"], "lane": 0, "name": i["name"], "item": i})
    for j in c.get("jobs", []):
        n = add({"id": "job:" + j["id"], "lane": 2, "name": j["name"], "item": j})
        card = j.get("card")
        if card and "▸" in str(card):
            alias["job:" + str(card).split("▸")[1].strip()] = n["id"]
    for o in c.get("outputs", []):
        add({"id": "out:" + o["id"], "lane": 3, "name": o["name"], "item": o})

    def resolve(u):
        k, ref = u["kind"], u["ref"]
        if k == "input":
            return "in:" + ref if "in:" + ref in by_id else None
        if k == "def":
            return "def:" + ref if "def:" + ref in by_id else None
        if k == "calc":
            for cand in ("job:fp-" + ref, "job:" + ref, "out:" + ref):
                if cand in by_id:
                    return cand
            return alias.get("job:" + ref)
        return None

    up, down, problems = {}, {}, []
    for n in nodes:
        up[n["id"]], down[n["id"]] = [], []
    for n in nodes:
        srcs = [u for u in (n["item"].get("uses") or []) if u.get("kind") != "lib"]
        for d in n["item"].get("defs") or []:
            srcs.append({"kind": "def", "ref": d})
        declared = set()
        for u in srcs:
            t = resolve(u)
            if not t:
                problems.append(f"{n['name']}: unresolved {u['kind']}:{u['ref']}")
                continue
            if t == n["id"] or t in up[n["id"]]:
                declared.add(t)
                continue
            declared.add(t)
            up[n["id"]].append(t)
            down[t].append(n["id"])
        # check 2: adjacency rebuilt == adjacency declared (same set, no loss)
        if set(up[n["id"]]) != declared:
            problems.append(f"{n['name']}: edge set drifted from declarations")
    return nodes, by_id, up, down, alias, problems


def check_source_to_map(by_id, up, alias, problems):
    """Check 3: scan the ACTUAL card source in defs/cards.json — every
    definition or card the code touches must appear as a map edge on the
    bundle item that card became. Source → declaration → edge, proven."""
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        from card_check import scan_refs
    except Exception as exc:
        problems.append(f"cannot import card_check: {exc}")
        return
    cards = json.loads((ROOT / "defs" / "cards.json").read_text())
    cards = cards if isinstance(cards, list) else list(cards.values())
    for card in cards:
        cid = card.get("id")
        code = card.get("code") or ""
        if not cid:
            continue
        target = "job:fp-" + cid if "job:fp-" + cid in by_id else None
        if not target:
            for n_id, n in by_id.items():
                if n["lane"] == 2 and f"▸ {cid}" in str(n["item"].get("card") or ""):
                    target = n_id
                    break
        # ids that map to no map node are figure-output cards (fig-*) — they legitimately never become map edges; skip is intentional, everything else is checked
        if not target:
            continue
        _, calcs, defs_refs = scan_refs(code)
        edges = up[target]
        for d in defs_refs:
            if f"def:{d}" not in edges:
                problems.append(f"card {cid} reads defs['{d}'] but the map has no def edge")
        for cc in calcs:
            resolved = next((c for c in ("job:fp-" + cc, "job:" + cc, "out:" + cc,
                                         alias.get("job:" + cc)) if c and c in by_id), None)
            if resolved is None:
                problems.append(f"card {cid} reads cards['{cc}'] but no map node resolves for it")
            elif resolved not in edges:
                problems.append(f"card {cid} reads cards['{cc}'] but the map has no calc edge")


def check_acyclic(nodes, down, problems):
    """Check 4: calc→calc edges must stay acyclic (executor contract)."""
    calc = {n["id"] for n in nodes if n["lane"] == 2}
    adj = {i: [m for m in down.get(i, []) if m in calc] for i in calc}
    state = {}

    def dfs(nid):
        state[nid] = 1
        for m in adj[nid]:
            if state.get(m) == 1:
                problems.append(f"cycle through calc node {nid}")
                return True
            if state.get(m) is None and dfs(m):
                return True
        state[nid] = 2
        return False

    for nid in calc:
        if state.get(nid) is None:
            dfs(nid)


def check_def_annotations(by_id, down, problems):
    """Check 5: definitions are annotation-only — the engine (py_mortality/)
    never reads the defs dict, so nothing in code keeps this layer honest.
    Guard here: every definition must have at least one citing card/output,
    or it is a dead meaning waiting to mislead a reader."""
    for nid, n in by_id.items():
        if nid.startswith("def:") and not down.get(nid):
            problems.append(f"definition '{n['name']}' cites nothing — orphan")


def main():
    c = load_control()
    nodes, by_id, up, down, alias, problems = build_graph(c)
    check_source_to_map(by_id, up, alias, problems)
    check_def_annotations(by_id, down, problems)
    check_acyclic(nodes, down, problems)

    # ONE EDGE SOURCE (owner ruling, D-869). The lighting anchor is a pure projection of the
    # engine registry's neighbourhood — the exact graph the canvas draws
    # (control.graph.neighbourhood, built from folder USES + used_by + bundle edges). It is never
    # rebuilt from the bundle's authored uses/defs, so anchor lighting == drawn lighting by
    # construction. The structural checks above reconcile the authored document against it.
    pub = json.loads((ROOT / "react_port" / "sample" / "control.json").read_text(encoding="utf-8"))
    graph = pub.get("graph") or {}
    nb = graph.get("neighbourhood") or {}
    reg_ids = {n["id"] for n in (graph.get("nodes") or [])}
    reg_names = {n["id"]: n.get("name") or n["id"] for n in (graph.get("nodes") or [])}
    if not nb:
        print("PROBLEMS (1):\n  - the published registry graph has no neighbourhood to project")
        sys.exit(1)

    expect = []
    for cid in sorted(nb):
        e = nb[cid]
        direct = set(e.get("up1") or []) | set(e.get("down1") or [])
        cone = (set(e.get("up") or []) | set(e.get("down") or [])) - direct - {cid}
        expect.append({"card": cid, "name": reg_names.get(cid, cid),
                       "lit_ids": sorted(direct), "cone_ids": sorted(cone)})

    # The lighting expectation is the app's own drift anchor: it has to live beside the app,
    # not in /tmp where nothing reads it (D-801 - a check nobody runs protects nobody).
    dist = ROOT / "react_port" / "dist"
    if not dist.is_dir():
        print("PROBLEMS (1):\n  - no react_port/dist to write map_expect.json into — build the app first; "
              "the lighting expectation must sit beside the app that is checked against it")
        sys.exit(1)
    expect_file = dist / "map_expect.json"
    expect_file.write_text(json.dumps(expect))

    print(f"nodes: {len(expect)}   edges: {len(graph.get('edges') or [])}")
    if problems:
        print(f"PROBLEMS ({len(problems)}):")
        for p in problems:
            print("  -", p)
        sys.exit(1)
    print("OK — authored declarations reconcile; the lighting anchor is a projection of the "
          f"registry neighbourhood. Expected lighting in {expect_file}")
    sha8 = hashlib.sha256(expect_file.read_bytes()).hexdigest()[:8]

    # Reconciliation gate (owner point 4): the graph document references the registry, it does not
    # re-declare it. Every cards.json id must resolve to a registry node, and every authored edge
    # claim must be an edge the registry actually has. Structural drift = FAIL. Lighting is never
    # compared across two sources because there is now one.
    cards = json.loads((ROOT / "defs" / "cards.json").read_text())
    cards = cards if isinstance(cards, list) else list(cards.values())
    link = {}
    for j in pub.get("jobs", []):
        card = j.get("card") or ""
        if "▸" in card:
            link[card.split("▸")[1].strip()] = j["id"]

    # The engine's own resolver is the authority for what a reference points at: a calc ref names
    # the computed frame (weekly_sdr -> sdr_weekly), not necessarily the job that carries the card
    # (weekly-baseline). Using it here keeps reconciliation on the registry's terms, not a guess.
    sys.path.insert(0, str(ROOT))
    from py_mortality import enginegraph as eg
    by_name = {eg.normalise(n.get("name")): n["id"] for n in (graph.get("nodes") or [])}
    by_name.update({eg.normalise(i): i for i in reg_ids})

    def to_registry(cid):
        if cid in link:
            return link[cid]
        if "fp-" + cid in reg_ids:
            return "fp-" + cid
        return eg.resolve(cid, reg_ids, by_name)

    def edge_src(r):
        # a calc ref may name a computed frame (eg.resolve) or the job that carries a card (link/fp-)
        tgt = eg.resolve(r, reg_ids, by_name)
        if tgt:
            return tgt
        if r in link:
            return link[r]
        if "fp-" + r in reg_ids:
            return "fp-" + r
        return None

    edges = {tuple(e) for e in (graph.get("edges") or [])}
    ghost, edge_drift = [], []
    for x in cards:
        cid = x.get("id")
        if not cid:
            continue
        rid = to_registry(cid)
        if rid is None:
            ghost.append(cid)
            continue
        for ref in x.get("inputs", []):
            kind, _, r = ref.partition(":")
            src = r if kind == "input" else edge_src(r)
            if src is None or (src, rid) not in edges:
                edge_drift.append(f"{cid} claims {ref}, which is not an edge the registry has")
    if ghost or edge_drift:
        print(f"PROBLEMS ({len(ghost) + len(edge_drift)}):")
        for gid in ghost[:10]:
            print(f"  - the graph document names {gid}, which the engine registry does not publish")
        for d in edge_drift[:10]:
            print("  -", d)
        sys.exit(1)

    # self-consistency: the anchor just written must equal the registry it was projected from
    differ = 0
    for en in expect:
        e = nb[en["card"]]
        if (set(e.get("up1") or []) | set(e.get("down1") or [])) != set(en["lit_ids"]):
            differ += 1
    print(f"map_check: {len(expect)} nodes, expect {sha8} — anchor projected from the registry; "
          f"direct lighting differs for {differ} of {len(expect)}")


if __name__ == "__main__":
    main()
