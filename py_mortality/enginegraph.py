"""The study as a graph: what feeds what, computed by the engine, laid out by the engine.

The diagram a modeller expects from Prophet is a *precedents and dependents* view: pick a quantity,
see what it consumes and what consumes it, with the values the run produced. This module builds that
graph from the engine's own registry — one file per card under `engine/`, each declaring

    USES = ["cube", "weekly_sdr", ...]      # ids of the cards this card consumes

and then does the two things the browser must not have to do: it checks the graph (unknown ids,
cycles) and it computes the layout — stage columns from the folder, and an order within each column
that reduces crossed lines. What reaches the app is a picture already drawn: node boxes, coordinates
and edges. The page paints; it arranges nothing and calculates nothing.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from . import enginefolder

STAGE_COLUMN = {"inputs": 0, "definitions": 1, "calculations": 2, "outputs": 3,
                "inference": 4, "pivots": 5, "assistant": 6}
COL_W, ROW_H, NODE_W, NODE_H = 232.0, 76.0, 196.0, 70.0
X0, Y0 = 24.0, 30.0
FOLD_H = 46.0

REF_ALIASES = ("", "fp-", "fig-")


POSITIONS_REL = ("data", "engine_positions.json")


def saved_positions(root):
    """The layout the owner dragged into the map, read back as a fact of the study.

    Python still authors the layout — stage columns, the barycenter sweep, every default
    position. What this file holds is only the exceptions: cards someone moved on the canvas.
    A file that cannot be read is an error, never an excuse to draw something else: the page
    would silently lose the arrangement someone spent time on.
    """
    fp = Path(root).joinpath(*POSITIONS_REL)
    try:
        raw = json.loads(fp.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except json.JSONDecodeError as exc:
        raise ValueError(f"{'/'.join(POSITIONS_REL)} is not readable JSON: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError(f"{'/'.join(POSITIONS_REL)} must be a JSON object of card id to [x, y]")
    out = {}
    for nid, xy in raw.items():
        try:
            out[str(nid)] = (float(xy[0]), float(xy[1]))
        except (TypeError, ValueError, IndexError) as exc:
            raise ValueError(f"saved position for {nid} is not a pair of numbers: {xy!r}") from exc
    return out


def normalise(s) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()


def resolve(ref, ids, by_name):
    """A declared reference is an id, an id with a known prefix, or — only for the definition
    links the exporter already carries — an exact card name."""
    r = str(ref).strip()
    stem = r.split("::")[-1].strip()
    for cand in [stem] + [p + stem for p in REF_ALIASES if not stem.startswith(p)]:
        if cand in ids:
            return cand
    return by_name.get(normalise(stem))


def _declared_uses(engine_dir: Path) -> dict:
    """Every card file's own USES list, read the same way the scanner reads CARD."""
    out = {}
    for stage in enginefolder.STAGES:
        d = Path(engine_dir) / stage
        if not d.is_dir():
            continue
        for p in sorted(d.glob("[!_]*.py")):
            try:
                facts = enginefolder.module_facts(p)   # read, never run: a card declares without executing (A12)
            except Exception:                        # noqa: BLE001 — reported by the scanner
                continue
            if facts["declares_uses"]:
                out[p.stem] = [str(u) for u in (facts["uses"] or [])]
        for p in sorted(d.glob("[!_]*.js*")):        # browser cards declare USES in their front-matter
            fm = enginefolder.front_matter(p.read_text(encoding="utf-8", errors="replace"))
            if fm and fm.get("uses"):
                out[p.stem] = [str(u) for u in fm["uses"]]
    return out


def _from_bundle(control: dict) -> dict:
    """Edges the exporter already declares on each card (`uses` refs and the defs' `used_by`),
    kept as a cross-check that a folder file never claims less than the page shows."""
    out = {}
    for grp in ("jobs", "outputs"):
        for card in control.get(grp) or []:
            refs = []
            for u in card.get("uses") or []:
                refs.append(u.get("ref") if isinstance(u, dict) else u)
            out.setdefault(card["id"], []).extend(str(r) for r in refs if r)
    for d in control.get("defs") or []:
        # a definition is consumed BY its users, so the link is stored on the user's side:
        # `used_by` names cards, and the card must be the one that USES the definition
        for u in d.get("used_by") or []:
            out.setdefault(str(u), []).append(d["id"])
    return {k: v for k, v in out.items() if v}


def _own_bytes(card: dict) -> str:
    """What the card itself contributes to its digest: its code if it carries any, else its
    own file hash, else the words it publishes under."""
    for key in ("code", "sha", "src"):
        v = card.get(key)
        if v:
            return str(v)
    return json.dumps({k: card.get(k) for k in ("id", "name", "plain")}, sort_keys=True, default=str)


def digests(cards: dict, edges) -> dict:
    """Content-addressed lineage: a card's digest is its own bytes, plus the digests of every
    card it declares, plus the value it published — so it moves exactly when its code, an
    upstream figure, or its own result moves, and not otherwise (D-786).

    Computed in dependency order; a cycle is named by `dag_check`, so if one is present the
    cards caught in it fall back to their own bytes rather than hanging the build.
    """
    ups: dict[str, list[str]] = {i: [] for i in cards}
    for a, b in edges:
        if a in ups and b in ups:
            ups[b].append(a)
    out: dict[str, str] = {}
    todo = sorted(ups)
    while todo:
        progressed = False
        for nid in list(todo):
            if any(u not in out for u in ups[nid]):
                continue
            h = hashlib.sha256()
            h.update(_own_bytes(cards[nid]).encode("utf-8"))
            h.update(("\nvalue:" + json.dumps(_value_of(cards[nid]), sort_keys=True, default=str)[:4000]).encode("utf-8"))
            for u in sorted(ups[nid]):
                h.update(f"\n<- {u} {out[u]}".encode("utf-8"))
            out[nid] = h.hexdigest()[:16]
            todo.remove(nid)
            progressed = True
        if not progressed:                      # a cycle: name it by digest of own bytes and move on
            for nid in list(todo):
                out[nid] = hashlib.sha256(_own_bytes(cards[nid]).encode("utf-8")).hexdigest()[:16]
                todo.remove(nid)
    return out


def stamp_values(graph: dict, control: dict) -> dict:
    """Stamp the digest onto every published value, so no figure travels without its lineage.

    This runs LAST, once the exporter has finished decorating the cards: a digest computed
    mid-export would name bytes that were never published, and a gate re-reading the bundle
    would call its own study's figures foreign. Returns the cards it could not stamp, which a
    gate refuses rather than trusting to be empty (D-786).
    """
    cards = {}
    for group in ("inputs", "defs", "jobs", "outputs", "words"):
        for card in control.get(group) or []:
            if card.get("id"):
                cards[str(card["id"])] = card
    digs = digests(cards, [tuple(e) for e in graph.get("edges") or []])
    for n in graph.get("nodes") or []:
        n["digest"] = digs.get(str(n["id"]), "")
    missing = []
    for group in ("inputs", "defs", "jobs", "outputs", "words"):
        for card in control.get(group) or []:
            d = digs.get(str(card.get("id")))
            if d:
                card["digest"] = d
            else:
                missing.append(str(card.get("id")))
    return {"stamped": len(digs), "unstamped": sorted(set(missing))}


def digest_state(root: Path, graph: dict) -> dict:
    """Which cards' lineage moved since the last build — staleness as a published state, never
    a silent re-run. Written beside the study so a reader can diff two builds."""
    where = Path(root) / "data" / "digests.json"
    try:
        before = json.loads(where.read_text(encoding="utf-8"))
    except Exception:                                       # noqa: BLE001 — first build has no history
        before = {}
    now = {n["id"]: n.get("digest") for n in graph.get("nodes") or []}
    changed = sorted(i for i, d in now.items() if i in before and before[i] != d)
    fresh = sorted(i for i in now if i not in before)
    try:
        where.write_text(json.dumps(now, indent=1, sort_keys=True), encoding="utf-8")
    except OSError:
        pass
    return {"since": where.relative_to(root).as_posix(), "changed": changed, "new": fresh}


def build(control: dict, engine_dir: Path, extra: dict | None = None):
    """Return {nodes, edges, problems} plus per-card precedents/dependents for the card modal."""
    groups = (("inputs", control.get("inputs") or []), ("definitions", control.get("defs") or []),
              ("calculations", control.get("jobs") or []), ("outputs", control.get("outputs") or []),
              # the assistant gets its own column: word cards and the browser-code cards are engine
              # parts like any other, and the map says so (owner 2026-12-16)
              ("assistant", control.get("words") or []))
    # published figures draw from the map's machinery but are not part of it: each is a
    # printed page Door A ships, proven by the parity sheet, and a figure is reachable
    # from every section that shows it (owner 2026-12-16)
    groups = tuple((g, [x for x in items if not x.get("figure")]) for g, items in groups)
    cards, stage = {}, {}
    for group, items in groups:
        for x in items:
            cards[x["id"]] = x
            stage[x["id"]] = x.get("lane", "@") if x.get("lane", "@") in STAGE_COLUMN else (
                x.get("stage") if x.get("stage") in STAGE_COLUMN else {
                "inputs": "inputs", "definitions": "definitions",
                "calculations": "calculations", "outputs": "outputs",
                "inference": "inference", "pivots": "pivots", "assistant": "assistant"}[group])
    ids = set(cards)
    by_name = {normalise(x.get("name")): i for i, x in cards.items()}
    by_name.update({normalise(i): i for i in ids})

    declared = _declared_uses(engine_dir)
    bundle_edges = {}
    for key, refs in _from_bundle(control).items():
        k = key if key in ids else by_name.get(normalise(key))
        if k:
            bundle_edges.setdefault(k, []).extend(refs)
    problems, edges = [], set()
    for cid in ids:
        own = list(declared.get(cid) or [])
        refs = list(own)
        for ref in bundle_edges.get(cid) or []:
            if ref not in refs:
                refs.append(ref)
        for ref in (extra or {}).get(cid) or []:
            if ref not in refs:
                refs.append(ref)
        for ref in refs:
            tgt = resolve(ref, ids, by_name)
            if tgt is None:
                # the folder file is an authored statement, so a bad id there is an error;
                # the bundle also names engine helper functions, which are printed on the
                # card rather than drawn as nodes, so those are simply not graph edges
                if ref in own:
                    problems.append(f"{cid}: USES names {ref!r}, which is not a card the engine publishes")
            elif tgt == cid:
                problems.append(f"{cid}: USES names itself")
            else:
                edges.add((tgt, cid))

    nodes = [{"id": i, "name": cards[i].get("name") or i, "stage": stage[i],
              "calculates": cards[i].get("calculates") is not False,
              "figures": _figures(cards[i]),
              "value": _value_of(cards[i])} for i in ids]
    graph = {"nodes": sorted(nodes, key=lambda n: (STAGE_COLUMN.get(n["stage"], 2), n["name"])),
             "edges": sorted(edges)}
    graph["layout"] = layout(graph["nodes"], graph["edges"])
    order = {n["id"]: (STAGE_COLUMN.get(n["stage"], 2), n["name"]) for n in nodes}
    graph["neighbourhood"] = neighbourhood(graph["edges"], ids, order=order)
    return graph, problems


def declared_uses(engine_dir=None) -> dict:
    """Every card's declared edges, read off its own file: {card id: [card ids it names]}.

    With no argument it reads this repo's own `engine/`, so a caller never has to build the path
    and the exporter stays free of arithmetic it is not allowed to do anyway.
    """
    return _declared_uses(Path(engine_dir) if engine_dir else Path(__file__).resolve().parents[1] / "engine")


def execution_order(cards: list, uses: dict) -> list:
    """The order computing cards must run in, read off their declared edges.

    Never off the alphabetical order of their filenames: with one card that made no difference, and
    with a study full of them it would mean a calculation works only if the author happened to pick a
    name that sorts after its inputs. Ties break by id so two runs of the same study agree (D-790).
    """
    by_id = {str(c["id"]): c for c in cards}
    known = set(by_id)
    pending = {cid: [str(u) for u in (uses.get(cid) or []) if str(u) in known] for cid in by_id}
    out: list = []
    while pending:
        ready = sorted(cid for cid, deps in pending.items() if not deps)
        if not ready:
            raise ValueError("computing cards form a cycle: " + ", ".join(sorted(pending)))
        for cid in ready:
            out.append(by_id[cid])
            del pending[cid]
        for deps in pending.values():
            for cid in ready:
                if cid in deps:
                    deps.remove(cid)
    return out


def _figure(v):
    """Print what the engine published, only grouping thousands — no rounding, no invented sign."""
    s = str(v)
    try:
        f = float(s)
    except (TypeError, ValueError):
        return s
    if f == int(f) and abs(f) >= 1000:
        return f"{int(f):,}"
    return s


def _figures(card: dict):
    """Every number this card publishes, each with the label the export gave it.

    Nothing here is computed: each entry copies a figure the run already printed — a computed
    result, a key/value answer, a frame's published row count, or a file's own stats. A card
    that publishes no single number gets an empty list, and the box is left blank rather than
    given a number it never produced."""
    out = []
    if isinstance(card.get("checks"), str):
        out.append({"label": "the run's own audit", "value": card["checks"]})
    data = ((card.get("preview") or {}).get("data") or {})
    cols, rows = data.get("cols") or [], data.get("rows") or []
    if len(cols) >= 2 and rows and str(cols[0]).lower().startswith("key"):
        pairs = [(str(r[0]), _figure(r[1])) for r in rows[:4] if r]
        pairs.sort(key=lambda kv: 0 if "excess" in kv[0].lower() else 1)   # the headline answer first
        out += [{"label": k, "value": v} for k, v in pairs]
    res = card.get("result") or {}
    if res.get("value") not in (None, ""):
        out.append({"label": str(res.get("label") or "computed"), "value": _figure(res["value"])})
    title = str(((card.get("preview") or {}).get("title")) or "")
    m = re.search(r"([\d,]+)\s+rows", title)
    if m:
        out.append({"label": "rows in the frame", "value": m.group(1)})
    for s in (card.get("stats") or [])[:2]:
        if isinstance(s, dict) and s.get("k") and s.get("v"):
            out.append({"label": str(s["k"]), "value": str(s["v"])})
    if not out:
        # a card that states its own tally in words it published ("89/89 checks match"), and, last,
        # how many rows a published table actually carries. Both are counts, not calculations.
        tally = re.match(r"^(\d+/\d+)\s+(\w+)", str(card.get("plain") or ""))
        if tally:
            out.append({"label": tally.group(2), "value": tally.group(1)})
        elif rows:
            out.append({"label": "rows published", "value": f"{len(rows):,}"})
    return out


def _value_of(card: dict):
    """The figure the run produced for this card, if it publishes a single readable one.
    A key/value table is a card that has one answer; its excess row is that answer."""
    figs = _figures(card)
    if figs:
        return f"{figs[0]['label']} {figs[0]['value']}"
    st = card.get("status") or {}
    if st.get("note") and len(str(st["note"])) < 90:
        return str(st["note"])
    return None


def layout(nodes, edges):
    """Positions in python: one column per folder stage, ordered within the column by the mean
    position of a node's parents so lines cross less often. Fixed sizes, deterministic output."""
    import networkx as nx

    G = nx.DiGraph()
    G.add_nodes_from(n["id"] for n in nodes)
    G.add_edges_from(edges)
    stage_of = {n["id"]: STAGE_COLUMN.get(n["stage"], 2) for n in nodes}
    cols = {}
    for nid, s in stage_of.items():
        cols.setdefault(s, []).append(nid)
    order = {nid: i for s in sorted(cols) for i, nid in enumerate(sorted(cols[s]))}
    for _ in range(4):                                    # barycenter sweeps, forward then back
        for s in sorted(cols):
            means = {}
            for nid in cols[s]:
                ups = [order[u] for u, v in G.in_edges(nid) if u in order]
                means[nid] = sum(ups) / len(ups) if ups else order[nid]
            cols[s].sort(key=lambda n: (means[n], n))
            for i, nid in enumerate(cols[s]):
                order[nid] = i
    pos = {}
    max_col_rows = max((len(v) for v in cols.values()), default=1)
    for s, members in cols.items():
        top = Y0 + (max_col_rows - len(members)) * ROW_H / 2.0
        for i, nid in enumerate(members):
            pos[nid] = {"x": X0 + s * COL_W, "y": top + i * ROW_H, "w": NODE_W, "h": NODE_H}
    # the corridor down each column gap: python authors where a wire may run, so the page
    # never invents geometry either — a wire routed diagonally across the columns spends
    # a fifth of its length on top of cards it has nothing to do with.
    col_x = [X0 + s * COL_W for s in sorted(cols)]
    stage_name = {v: k for k, v in STAGE_COLUMN.items()}
    gaps = {stage_name[sorted(cols)[i]]: (col_x[i] + NODE_W + col_x[i + 1]) / 2.0
            for i in range(len(col_x) - 1)}
    # a folded stage is one card standing in for the column, so python publishes that card too:
    # where it sits, how many cards it hides, and how many of the column's own declared
    # dependencies cross its border. Folding is the reader's choice; the arithmetic is not.
    folds = []
    for i, s in enumerate(sorted(cols)):
        members = cols[s]
        ys = [pos[n]["y"] for n in members]
        inside = set(members)
        folds.append({"stage": stage_name[s], "column": i, "x": col_x[i],
                      "y": round((min(ys) + max(ys) + NODE_H) / 2.0 - FOLD_H / 2.0, 1),
                      "w": NODE_W, "h": FOLD_H, "count": len(members),
                      "ins": sum(1 for a, b in edges if b in inside and a not in inside),
                      "outs": sum(1 for a, b in edges if a in inside and b not in inside),
                      "members": sorted(members)})
    return {"width": X0 * 2 + 4 * COL_W - (COL_W - NODE_W),
            "height": Y0 * 2 + max_col_rows * ROW_H, "positions": pos, "gaps": gaps, "folds": folds,
            "columns": [{"stage": s, "column": i} for i, s in enumerate(sorted(cols))],
            "stageNames": [stage_name[s] for s in sorted(cols)]}


def neighbourhood(edges, ids, depth=2, order=None):
    """Precedents and dependents per card, transitive to `depth` — the Prophet view, computed once
    in python so the page only has to draw the columns it is handed. Each neighbour also carries its
    `level` (how far from the card, negative upstream) and its `rank` within that level, so the page
    stacks boxes without ordering or grouping anything itself."""
    ups, downs = {}, {}
    for a, b in edges:
        ups.setdefault(b, set()).add(a)
        downs.setdefault(a, set()).add(b)
    order = order or {}
    key = lambda nid: order.get(nid, (9, str(nid)))
    out = {}
    for cid in ids:
        at = {}
        for table, sign in ((ups, -1), (downs, 1)):
            frontier, seen = {cid}, {cid}
            for d in range(1, depth + 1):
                nxt = set()
                for n in frontier:
                    nxt |= table.get(n, set())
                nxt -= seen
                for rank, nid in enumerate(sorted(nxt, key=key)):
                    at[nid] = {"level": sign * d, "rank": rank}
                seen |= nxt
                frontier = nxt
        out[cid] = {"up": sorted([n for n, v in at.items() if v["level"] < 0], key=key),
                    "down": sorted([n for n, v in at.items() if v["level"] > 0], key=key),
                    "up1": sorted(ups.get(cid, set()), key=key),
                    "down1": sorted(downs.get(cid, set()), key=key),
                    "at": at}
    return out


def attach(payload: dict, root, folder_report: dict | None = None):
    """Build the graph for a published registry and stamp each card with its own precedents and
    dependents, so the page never has to walk edges. `payload` is {jobs, outputs, inputs, defs}."""
    graph, problems = build(payload, Path(root) / "engine")
    for grp in ("jobs", "outputs", "inputs", "defs", "words"):
        for card in payload.get(grp) or []:
            nb = graph["neighbourhood"].get(card["id"])
            if nb:
                card["up"], card["down"] = nb["up"], nb["down"]
                card["up1"], card["down1"] = nb["up1"], nb["down1"]
    if folder_report is not None:
        folder_report["graph"] = {"nodes": len(graph["nodes"]), "edges": len(graph["edges"]),
                                  "problems": problems[:12]}
    return graph, problems


def summary(graph: dict) -> str:
    return (f"{len(graph['nodes'])} cards, {len(graph['edges'])} dependency edges, "
            f"{len(graph['layout']['columns'])} stage columns")
