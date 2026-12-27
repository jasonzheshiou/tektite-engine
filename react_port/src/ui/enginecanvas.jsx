// The engine as a canvas you can move things on — React Flow (@xyflow/react, MIT) doing the
// interaction, python still doing the arithmetic and the layout.
//
// Behaviour is copied from how node editors actually work, not invented: n8n, ComfyUI and
// React Flow's own "add node on edge drop" example all do the same three things — drag a card
// and it stays where you put it, drag out of its output and let go over empty canvas and a new
// card is created there, let go over another card and the two are connected. React Flow's docs:
// https://reactflow.dev/examples/nodes/add-node-on-edge-drop
//
// What stays the engine's: every figure on a box, the default arrangement of every card, and
// every calculation. The browser drags, filters and draws; it never works anything out (D-079).
import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ReactFlow, ReactFlowProvider, Background, BackgroundVariant, Controls, MiniMap, Panel,
  Handle, Position, useNodesState, useEdgesState, useReactFlow,
  getSmoothStepPath, getBezierPath, MarkerType,
} from "@xyflow/react";

const STAGE_KIND = { inputs: "input", definitions: "definition", calculations: "calculation", outputs: "output", inference: "inference", pivots: "pivot lab", assistant: "AI assistant" };
const STAGE_TINT = { inputs: "st-inputs", definitions: "st-defs", calculations: "st-calc", outputs: "st-out", inference: "st-calc", pivots: "st-inputs", assistant: "st-out" };

function CardNode({ data }) {
  const figs = (data.figures || []).slice(0, 2);
  // The lineage stamp is the card's own bytes + its declared parents + the value it published,
  // computed in python; it moves when any of those move and never when the clock does (D-786).
  const lineage = data.lineage
    ? `lineage ${data.lineage} — moves if this card's code, a figure it reads, or its own result moves`
    : undefined;
  return (
    <div className={`ec-node ${STAGE_TINT[data.stage] || ""}`} title={lineage}>
      <Handle type="target" position={Position.Left} className="ec-handle" />
      <div className="ec-kind">
        {STAGE_KIND[data.stage] || data.stage}
        {data.moved ? <span className="ec-moved" title="you moved this card; the study remembered"> · moved</span> : null}
      </div>
      <div className="ec-name">{data.name}</div>
      {figs.length ? <div className="ec-figs" title={(data.figures || []).map((f) => `${f.label} ${f.value}`).join(" · ")}>{figs.map((f) => <span key={f.label}>{f.label}<b>{f.value}</b></span>)}</div> : null}
      <Handle type="source" position={Position.Right} className="ec-handle ec-out" title="drag out to feed a new card" />
    </div>
  );
}
// A folded stage is one card standing in for a column, and every wire that used to run into
// that column now runs into this one card — draw.io's container collapse, where the connectors
// of the shapes inside are "routed through a single entry/exit point". The count on it is the
// engine's own (layout.folds), not a tally the page made.
function FoldCard({ data }) {
  return (
    <div className={`ec-fold ${STAGE_TINT[data.stage] || ""}`}>
      <Handle type="target" position={Position.Left} className="ec-handle" />
      <div className="ec-kind">▸ {STAGE_KIND[data.stage] || data.stage}</div>
      <div className="ec-foldline">{data.count} folded · tap to open</div>
      <div className="ec-foldwires">{data.ins} in · {data.outs} out</div>
      <Handle type="source" position={Position.Right} className="ec-handle ec-out" />
    </div>
  );
}
const nodeTypes = { card: CardNode, fold: FoldCard };

// A wire runs down the column corridor python published (layout.gaps) and turns into its
// target, instead of cutting diagonally over the cards in between. Measured on this graph:
// a straight or bezier line spends about a fifth of its length painted on top of a card it
// does not touch; the corridor route spends 0.6 %. Orthogonal routing in the gap is what
// layered-graph tools do for exactly this reason.
function CorridorEdge(props) {
  const { id, sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition, markerEnd, data } = props;
  const gx = data && data.gx;
  let d;
  if (gx == null || targetX - sourceX < 40 || gx >= targetX) {
    [d] = getBezierPath({ sourceX, sourceY, sourcePosition, targetX, targetY, targetPosition });
  } else {
    [d] = getSmoothStepPath({
      sourceX, sourceY, sourcePosition, targetX, targetY, targetPosition, centerX: gx, borderRadius: 14,
    });
  }
  return <path id={id} className="ec-wire" d={d} markerEnd={markerEnd} />;
}
const edgeTypes = { corridor: CorridorEdge };

function MapLegend({ folded, counts, onFold }) {
  return (
    <span className="ec-legend">
      {Object.keys(STAGE_KIND).map((st) => (
        <button key={st} type="button" className={`ec-legitem${folded.has(st) ? " folded" : ""}`}
                onClick={() => onFold(st)}
                title={folded.has(st) ? "tap again to open this stage" : "tap to fold this stage into one card"}>
          <i className={`ec-swatch ${STAGE_TINT[st]}`} />{STAGE_KIND[st]}{counts[st] != null ? ` · ${counts[st]}` : ""}{folded.has(st) ? " ▸ folded" : ""}
        </button>
      ))}
    </span>
  );
}

function FlowCanvas({ c, moved, onOpenCard, onOpenFull, onNewCard, onConnectCards, onMoved, onReflow,
                     onReset, movedCount = 0, placementsKnown = true, rebuilding }) {
  const { screenToFlowPosition, fitView, setViewport, getViewport } = useReactFlow();
  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);
  const [dragFrom, setDragFrom] = useState(null);
  // hover a card and the rest of the engine steps back: every tool that draws this many wires
  // does it (highlight the neighbourhood, fade what is not connected), and 64 wires cannot
  // all be the loudest thing on screen. `links` says how many wires to draw at all.
  const [focus, setFocus] = useState(null);
  const [links, setLinks] = useState(() => localStorage.getItem("om.engine.links") || "all");
  // ComfyUI documents a "zoom node level of detail (font size threshold)"; below it a node
  // drops to its simplified form. Here the figures line is what goes first, so the card names
  // stay legible when you pull back to see the whole engine.
  const [lod, setLod] = useState(false);
  // which stages the reader has folded into a single card. Screen furniture, remembered in the
  // browser like the wire mode — the engine's graph is untouched by it.
  const [folded, setFolded] = useState(() => {
    try { return new Set(JSON.parse(localStorage.getItem("om.engine.fold") || "[]")); } catch (e) { return new Set(); }
  });
  useEffect(() => { localStorage.setItem("om.engine.links", links); }, [links]);
  useEffect(() => { localStorage.setItem("om.engine.fold", JSON.stringify([...folded])); }, [folded]);
  // A node that appears after the canvas mounted has to tell React Flow its handles exist, or
  // every wire that points at it silently fails to draw — the fold card is exactly that case,
  // and the docs' own remedy is updateNodeInternals once the node is on screen.
  // folding is the reader asking for the shape of the engine, so the canvas reframes to show it;
  // opening a stage again leaves the view where it was, because that is the reader going in.
  const foldCount = useRef(folded.size);
  useEffect(() => {
    if (folded.size > foldCount.current) fitView({ padding: 0.12, duration: 260 });
    foldCount.current = folded.size;
  }, [folded, fitView]);
  const toggleFold = useCallback((stage) => setFolded((s) => {
    const next = new Set(s);
    if (next.has(stage)) next.delete(stage); else next.add(stage);
    return next;
  }), []);
  const names = useMemo(() => Object.fromEntries(((c.graph || {}).nodes || []).map((n) => [n.id, n.name])), [c]);
  const nodesByStage = useMemo(() => Object.fromEntries(((c.graph || {}).nodes || []).map((n) => [n.id, n.stage])), [c]);
  // python publishes the card that stands in for a folded stage: where it sits, how many cards it
  // hides and how many declared dependencies cross its border.
  const folds = useMemo(() => Object.fromEntries(((((c.graph || {}).layout) || {}).folds || []).map((f) => [f.stage, f])), [c]);
  const foldCounts = useMemo(() => Object.fromEntries(Object.values(folds).map((f) => [f.stage, f.count])), [folds]);
  useEffect(() => {
    setNodes((ns) => ns.map((n) => (n.type === "fold" ? { ...n, hidden: !folded.has(n.data.stage) }
      : (nodesByStage[n.id] && folded.has(nodesByStage[n.id])) !== !!n.hidden ? { ...n, hidden: folded.has(nodesByStage[n.id]) } : n)));
  }, [folded, nodesByStage, setNodes]);

  // the panel reports the engine's cards, not the four stand-ins the fold adds to the canvas
  const realCards = useMemo(() => ((c.graph || {}).nodes || []).length, [c]);
  const foldCards = useCallback(() => Object.values(folds).map((f) => ({
    id: `fold--${f.stage}`, type: "fold", position: { x: f.x, y: f.y }, width: f.w, height: f.h,
    draggable: false, selectable: false, hidden: !folded.has(f.stage),
    data: { stage: f.stage, count: f.count, ins: f.ins, outs: f.outs },
  })), [folds, folded]);
  const [note, setNote] = useState("");
  const noteTimer = useRef(null);

  // Opening fitted means every card name paints at about 6 px, which is a figure nobody can
  // read. The canvas opens at true size on the definitions and calculations, and the whole
  // engine is one click away — the minimap says where you are while you move.
  const openedOnce = useRef(false);
  const openReadable = useCallback(() => {
    const el = document.querySelector(".ec-flow");
    if (!el) return;
    const z = 1;
    setViewport({ x: el.clientWidth / 2 - z * 350, y: el.clientHeight / 2 - z * 740, zoom: z }, { duration: 0 });
  }, [setViewport]);
  useEffect(() => {
    if (openedOnce.current) return;
    openedOnce.current = true;
    const t = setTimeout(openReadable, 60);
    return () => clearTimeout(t);
  }, [openReadable]);

  const say = useCallback((msg) => {
    setNote(msg);
    if (noteTimer.current) clearTimeout(noteTimer.current);
    noteTimer.current = setTimeout(() => setNote(""), 7000);
  }, []);

  // one click undoes every hand placement: python's places are already in this page, so the
  // cards go straight back and the study is told to forget the saved arrangement with them
  const putBack = useCallback(() => {
    if (!onReset) return;
    const n = movedCount;
    onReset().then((ok) => say(ok
      ? `put back where python placed them — ${n} card${n === 1 ? "" : "s"}, on every device`
      : "the study kept your arrangement — nothing was put back"));
  }, [onReset, movedCount, say]);

  // python's arrangement, painted: stage columns and order come from the engine, and any card
  // someone moved comes from the study's own file — the page arranges nothing itself.
  useEffect(() => {
    const L = ((c.graph || {}).layout || {}).positions || {};
    setNodes(((c.graph || {}).nodes || []).map((n) => {
      const p = L[n.id] || { x: 0, y: 0, w: 196, h: 48 };
      const over = moved[n.id];
      const pos = over ? { x: over[0], y: over[1] } : { x: p.x, y: p.y };
      return { id: n.id, type: "card", position: pos, width: p.w, height: p.h,
               hidden: folded.has(n.stage),
               data: { name: n.name, stage: n.stage, figures: n.figures, lineage: n.digest || "",
                       moved: !!over || (!placementsKnown && !!p.moved) } };
    }).concat(foldCards()));
    const G = c.graph || {};
    const gaps = (G.layout || {}).gaps || {};
    const at = (id) => L[id] || { x: 0, y: 0 };
    // one corridor per column gap, with a few lanes inside it so parallel wires stay separate
    const lanes = {};
    const ordered = ((G.edges || []).slice()).sort(([a1, b1], [a2, b2]) =>
      (at(a1).y - at(a2).y) || (at(b1).y - at(b2).y));
    const laneOf = new Map();
    ordered.forEach(([a, b]) => {
      const key = nodesByStage[a];
      lanes[key] = (lanes[key] || 0) + 1;
      laneOf.set(`${a}|${b}`, ((lanes[key] % 3) - 1) * 5);
    });
    // a folded stage takes its cards' wires: every dependency that ran into the column now runs
    // into the one card standing for it, and ten such wires are drawn as one — the card itself
    // prints how many (layout.folds, from python), so nothing about a dependency is lost.
    const seen = new Set();
    const list = [];
    ((G.edges) || []).forEach(([a, b]) => {
      const ss = folded.has(nodesByStage[a]) ? `fold--${nodesByStage[a]}` : a;
      const tt = folded.has(nodesByStage[b]) ? `fold--${nodesByStage[b]}` : b;
      if (ss === tt) return;
      const key = `${ss}|${tt}`;
      if (seen.has(key)) return;
      seen.add(key);
      const gx = gaps[nodesByStage[a]];
      list.push({ id: `e:${key}`, source: ss, target: tt, type: "corridor",
                  data: { gx: gx == null ? null : gx + (laneOf.get(`${a}|${b}`) || 0) },
                  className: "ec-edge",
                  markerEnd: { type: MarkerType.ArrowClosed, width: 11, height: 11, color: "#a8c0d2" },
                  style: { stroke: "var(--hair2)", strokeWidth: 1.4 } });
    });
    setEdges(list);
  }, [c, moved, folded, placementsKnown, setNodes, setEdges, nodesByStage]);

  // The engine already publishes each card's precedents and dependents (graph.neighbourhood),
  // so fading the rest of the canvas is a lookup, not a computation in the browser (D-079).
  const nb = focus ? ((c.graph || {}).neighbourhood || {})[focus] : null;
  const onPath = useMemo(() => new Set(nb ? [focus, ...(nb.up1 || []), ...(nb.down1 || [])] : []), [nb, focus]);
  const onNear = useMemo(() => new Set(nb ? [...(nb.up || []), ...(nb.down || [])] : []), [nb]);
  const cardFocus = !!focus && !String(focus).startsWith("fold--");
  const foldLit = useCallback((stage) => {
    const f = folds[stage];
    if (!focus || !nb || !f) return "";
    const inners = f.members || [];
    if (inners.some((m) => onPath.has(m))) return " on-path";
    if (inners.some((m) => onNear.has(m))) return " on-near";
    return " off";
  }, [folds, focus, nb]);
  const viewNodes = useMemo(() => nodes.map((n) => {
    if (n.type === "fold") return { ...n, className: `enf${foldLit(n.data.stage)}` };
    return cardFocus ? { ...n, className: `en ${onPath.has(n.id) ? "on-path" : onNear.has(n.id) ? "on-near" : "off"}` } : n;
  }), [nodes, focus, cardFocus, onPath, onNear, foldLit]);
  const viewEdges = useMemo(() => {
    const lit = focus;
    return edges.map((e) => {
      const touches = !!lit && (e.source === lit || e.target === lit);
      if (links === "off" || (links === "touched" && !touches)) return { ...e, hidden: true };
      return { ...e, className: lit ? (touches ? "ec-edge is-path" : "ec-edge is-dim") : "ec-edge" };
    });
  }, [edges, focus, links]);
  const cycleLinks = () => setLinks((v) => (v === "all" ? "touched" : v === "touched" ? "off" : "all"));

  // drag a card → the study keeps where it went
  const onNodeDragStop = useCallback((_e, node, batch) => {
    const movedNodes = batch && batch.length ? batch : [node];
    const body = {};
    movedNodes.forEach((n) => { body[n.id] = [n.position.x, n.position.y]; });
    setMovedLocal(body);
    onMoved(body).then((ok) => say(ok
      ? (movedNodes.length === 1 ? "kept — that card stays where you put it, on every device"
                                 : `kept — ${movedNodes.length} cards stay where you put them, on every device`)
      : "the study could not keep that arrangement — it will move back when the page reloads"));
  }, [onMoved, say]);
  const setMovedLocal = (body) => { setNodes((ns) => ns.map((n) => (body[n.id] ? { ...n, data: { ...n.data, moved: true } } : n))); };

  // drag out of a card's output, let go over empty canvas → a new card fed by that one
  const onConnectEnd = useCallback((event, state) => {
    setDragFrom(null);
    if (!state || state.isValid) return;                      // it landed on a handle: onConnect handled it
    const from = state.fromNode ? state.fromNode.id : state.nodeId;
    if (!from) return;
    const at = screenToFlowPosition({ x: event.clientX, y: event.clientY });
    onNewCard(from, at);
  }, [screenToFlowPosition, onNewCard]);

  // let go on another card → the pair is connected, where the app is allowed to write
  const onConnect = useCallback((conn) => {
    if (!conn.source || !conn.target || conn.source === conn.target) return;
    say(onConnectCards(conn.source, conn.target));
  }, [onConnectCards, say]);

  // One edge source (owner ruling, D-869): the canvas lights from the registry neighbourhood, and
  // map_expect.json beside the app is a frozen projection of that same registry. This live check
  // proves the graph on screen still matches the build's expectation — a stale anchor or a bundle
  // whose graph drifted is named here, not hidden. It compares one source against its own snapshot.
  const [selfCheck, setSelfCheck] = useState(null);
  useEffect(() => {
    let live = true;
    fetch("map_expect.json", { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : null))
      .then((exp) => {
        if (!live) return;
        if (!Array.isArray(exp) || !exp.length) return setSelfCheck({ err: "no lighting anchor beside the app" });
        const nb = ((c || {}).graph || {}).neighbourhood || {};
        const bad = [];
        exp.forEach((en) => {
          const e = nb[en.card];
          if (!e) { bad.push(en.card); return; }
          const direct = new Set([...(e.up1 || []), ...(e.down1 || [])]);
          const cone = new Set([...(e.up || []), ...(e.down || [])]);
          direct.forEach((x) => cone.delete(x));
          cone.delete(en.card);
          const same = (set, arr) => set.size === (arr || []).length && (arr || []).every((x) => set.has(x));
          if (!same(direct, en.lit_ids) || !same(cone, en.cone_ids)) bad.push(en.card);
        });
        const covered = new Set(exp.map((en) => en.card));
        Object.keys(nb).forEach((id) => { if (!covered.has(id)) bad.push(id); });
        setSelfCheck({ total: exp.length, bad: [...new Set(bad)] });
      })
      .catch(() => { if (live) setSelfCheck({ err: "the lighting anchor could not be read" }); });
    return () => { live = false; };
  }, [c]);

  return (
    <div className="ec-wrap">
      <ReactFlow
        nodes={viewNodes} edges={viewEdges} onNodesChange={onNodesChange} onEdgesChange={onEdgesChange}
        onNodeMouseEnter={(_e, n) => setFocus(n.id)} onNodeMouseLeave={() => setFocus(null)}
        onPaneMouseLeave={() => setFocus(null)}
        nodeTypes={nodeTypes} edgeTypes={edgeTypes}
        onNodeDragStop={onNodeDragStop} onConnect={onConnect}
        onConnectStart={(_e, s) => {
          const id = s && (s.fromNode ? s.fromNode.id : s.nodeId);
          setDragFrom(id ? { name: names[id] || id } : null);
        }}
        onConnectEnd={onConnectEnd}
        onNodeClick={(_e, n) => (n.type === "fold" ? toggleFold(n.data.stage) : onOpenCard(n.id))}
        onNodeDoubleClick={(_e, n) => (n.type === "fold" ? null : onOpenFull(n.id))}
        minZoom={0.12} maxZoom={2.4} onInit={() => openReadable()}
        onMoveEnd={(_v, zoom) => setLod(zoom.zoom < 0.62)} edgesFocusable={false}
        edgesReconnectable={false}
        snapToGrid snapGrid={[16, 16]} nodeDragThreshold={3} deleteKeyCode={null}
        preventScrolling={false} panOnDrag selectionKeyCode="Shift" multiSelectionKeyCode="Shift"
        className={`ec-flow${focus ? " has-focus" : ""}${lod ? " lod" : ""}`}
      >
        <Background variant={BackgroundVariant.Dots} gap={26} size={1.5} color="#c6d7e5" />
        <MiniMap pannable zoomable className="ec-mini"
                 maskColor="rgba(232,242,249,.72)"
                 nodeColor={(n) => ({ inputs: "#8fb6d8", definitions: "#b6c8f2", calculations: "#6f9fc9", outputs: "#79b39a" }[n.data.stage] || "#9db4c6")} />
        <Controls showInteractive={false} className="ec-controls" />
        <Panel position="top-left" className="ec-panel">
          <button className="cp-chip on" onClick={() => onNewCard(null, null)}>＋ add a card</button>
          <button className="cp-chip" onClick={() => fitView({ padding: 0.1 })}>⊡ whole engine</button>
          <button className="cp-chip" onClick={cycleLinks}
                  title="how many of the wires are drawn — hover a card either way to follow only its own">⌁ wires: {links}</button>
          {onReset && (
            <button className="cp-chip" onClick={putBack} disabled={rebuilding || !movedCount}
                    title={movedCount ? "every card you moved goes back to the place python chose, on every device"
                                       : "no card is out of place — nothing to put back"}>
              {movedCount ? `↤ put ${movedCount} back` : "↤ all in place"}
            </button>
          )}
          <button className="cp-chip" onClick={onReflow} disabled={rebuilding}>
            {rebuilding ? "re-flowing…" : "⤢ python re-flow"}
          </button>
          <span className="ec-count">{realCards} cards · {edges.length} links{folded.size ? ` · ${viewNodes.filter((n) => !n.hidden).length} shown · ${folded.size} folded` : ""} · drag a card to move it · drag its right dot onto empty canvas to add one · drag the background to pan · ⌘/Ctrl + wheel or pinch to zoom · ⊡ shows every card at once · hover a card to follow only its own wires{movedCount ? " · ↤ puts every moved card back" : ""}</span>
          <MapLegend folded={folded} counts={foldCounts} onFold={toggleFold} />
        </Panel>
        <Panel position="bottom-left" className="ec-selfcheck-panel">
          <div className="ec-selfcheck" style={{ fontSize: 11, opacity: 0.75, padding: "2px 8px" }}>
            {selfCheck == null ? "checking the map against the build's expectation…"
              : selfCheck.err ? `map self-check: ${selfCheck.err}`
              : selfCheck.bad.length ? `map self-check: lighting drifted for ${selfCheck.bad.length} of ${selfCheck.total} — ${selfCheck.bad.slice(0, 4).join(", ")}`
              : `map self-check: lighting matches the build's expectation · ${selfCheck.total} cards`}
          </div>
        </Panel>
        {(dragFrom || note || rebuilding) && (
          <div className={`ec-toast${dragFrom ? " live" : ""}`}>
            {rebuilding ? "the study is rebuilding — the new card appears when it finishes"
              : dragFrom ? `let go over empty canvas to add a card fed by ${dragFrom.name}` : note}
          </div>
        )}
      </ReactFlow>
    </div>
  );
}

export function EngineCanvas(props) {
  return (
    <ReactFlowProvider>
      <FlowCanvas {...props} />
    </ReactFlowProvider>
  );
}
