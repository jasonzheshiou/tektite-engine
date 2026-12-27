// defs_views.jsx — five alternative ways to present DEFINITIONS (D1–D5).
// Same audited graph from overview.jsx; only the presentation of the ⚖ lane
// changes. The question each room answers, in one line:
//   D1 shelf    — definitions ABOVE the machine, laws the cards reach up to
//   D2 attribute — no def lane at all: meaning lives INSIDE each card as chips
//   D3 colour    — a definition is a colour; cards wear the colours they cite
//   D4 rows     — transpose: one row per definition, its slice of the flow inline
//   D5 folders  — definitions as containers: every card filed under its meaning
import React, { useState } from "react";

export const DEFCOLOR = {
  sdr_weekly: "#d4a853", weekly_factor: "#2f9e8f", excess_deaths: "#3fae66",
  excess_percent: "#4a7bd0", expected_annual_2026: "#a06fd0",
};
const defColor = (id) => DEFCOLOR[id] || "var(--hair2)";
const dot = (s) => s === "fail" ? "var(--red)" : s === "stale" ? "var(--amber)" : "var(--green)";

// which definitions a bundle item cites (edges already include declared defs)
export function defIdsOf(g, node) {
  return (g.up[node.id] || []).filter((u) => u.startsWith("def:"));
}
const cardNodes = (g) => g.nodes.filter((n) => n.kind === "calc" || n.kind === "figure" || n.kind === "out");
const defNodes = (g) => g.nodes.filter((n) => n.kind === "def");

// ── D1 · the shelf: definitions hang above the whole machine ────────────────
export function DShelf({ g }) {
  const [sel, setSel] = useState("def:sdr_weekly");
  const defs = defNodes(g);
  const cols = [0, 2, 3].map((L) => g.nodes.filter((n) => n.lane === L));
  const related = sel && sel.startsWith("def:") ? new Set(g.down[sel]) : sel ? new Set(defIdsOf(g, g.byId[sel])) : new Set();
  return (
    <div className="lab-r1"><div className="lab-r1canvas dv-wrap">
      <div className="dv-shelf">
        <span className="dv-shelflabel">the law ⚖</span>
        {defs.map((d) => (
          <button key={d.id}
            className={"dv-defchip" + (sel === d.id ? " on" : "")}
            style={{ borderColor: defColor(d.id.slice(4)) }}
            onClick={() => setSel(sel === d.id ? null : d.id)}>{d.name} <b>{g.down[d.id].length}</b></button>))}
      </div>
      <div className="dv-3lanes">
        {[["Inputs", 0], ["Calculate", 2], ["Output", 3]].map(([name, L], ci) => (
          <div key={L} className="lab-r1lane">
            <div className="lab-lanehead">{name} · {cols[ci].length}</div>
            {cols[ci].map((n) => (
              <button key={n.id}
                className={"lab-node k" + n.kind + (sel === n.id ? " sel" : "") +
                  (sel && related.has(n.id) ? " lit" : "") + (sel && !related.has(n.id) && sel !== n.id ? " dim" : "")}
                style={{ ["--amber"]: defColor(defIdsOf(g, n)[0] ? defIdsOf(g, n)[0].slice(4) : "") }}
                onClick={() => setSel(sel === n.id ? null : n.id)}>
                {n.status && <span className="lab-dot" style={{ background: dot(n.status) }} />} {n.name}
              </button>))}
          </div>))}
      </div>
    </div>
    <div className="lab-r1side"><div className="lab-detail"><div className="lab-dkind">D1 · shelf</div>
      <p>A definitions <b>column</b> implied inputs flow into them. They don't. Here meaning hangs <b>above</b> the machine as a shelf of laws — cards reach <b>up</b> to cite one, and nothing ever reaches sideways from data into a law. One colour per law; a card's glow takes its law's colour.</p></div></div></div>
  );
}

// ── D2 · attribute: no def lane, meaning lives inside the cards ─────────────
export function DAttr({ g }) {
  const [pick, setPick] = useState(null);
  const defs = defNodes(g);
  const cards = cardNodes(g);
  const cited = (n) => defIdsOf(g, n).map((d) => g.byId[d]);
  const shown = pick ? cards.filter((n) => g.up[n.id].includes(pick)) : cards;
  return (
    <div className="lab-r4body dv-attr">
      <div className="lab-rail">
        <div className="lab-railhead">definitions — click to filter</div>
        <button className={"lab-railitem" + (!pick ? " on" : "")} onClick={() => setPick(null)}>· all cards · {cards.length}</button>
        {defs.map((d) => (
          <button key={d.id} className={"lab-railitem" + (pick === d.id ? " on" : "")}
            onClick={() => setPick(pick === d.id ? null : d.id)}>
            <span className="lab-dot" style={{ background: defColor(d.id.slice(4)) }} /> {d.name} · {g.down[d.id].length}</button>))}
      </div>
      <div className="dv-attrmain">
        {shown.map((n) => (
          <div key={n.id} className="dv-card">
            {n.status && <span className="lab-dot" style={{ background: dot(n.status) }} />}
            <b>{n.name}</b>
            <span className="dv-carddefs">
              {cited(n).length ? cited(n).map((d) => (
                <span key={d.id} className="dv-mini" style={{ borderColor: defColor(d.id.slice(4)), color: defColor(d.id.slice(4)) }}>⚖ {d.name}</span>))
                : <span className="lab-none">cites no definition</span>}
            </span>
          </div>))}
        {!shown.length && <p className="lab-none">nothing cites it — an orphan meaning</p>}
      </div>
      <div className="lab-detail"><div className="lab-dkind">D2 · attribute</div>
        <p>No ⚖ column at all: a definition is a <b>property of a card</b>, printed on the card itself. Filter by law on the left; cards wearing no chip are the honest "no governing meaning" cases (they exist: decks, the pasted memory record).</p></div>
    </div>
  );
}

// ── D3 · colour field: a definition is a hue, cards wear theirs ─────────────
export function DColor({ g }) {
  const [pick, setPick] = useState(null);
  const bars = (n) => {
    const ds = defIdsOf(g, n).map((d) => defColor(d.slice(4)));
    if (!ds.length) return "var(--hair)";
    if (ds.length === 1) return ds[0];
    return `linear-gradient(${ds.join(" 50%, ")} 50%)`;
  };
  const lanes = [0, 2, 3].map((L) => g.nodes.filter((n) => n.lane === L));
  const litBy = (n) => !pick || n.kind === "def" || g.up[n.id].includes(pick);
  return (
    <div className="dv-color">
      <div className="dv-legend">
        {defNodes(g).map((d) => (
          <button key={d.id} className={"dv-key" + (pick === d.id ? " on" : "")}
            style={{ ["--k"]: defColor(d.id.slice(4)) }} onClick={() => setPick(pick === d.id ? null : d.id)}>
            <i style={{ background: defColor(d.id.slice(4)) }} /> {d.name}</button>))}
        <span className="lab-none" style={{ marginLeft: "auto" }}>grey edge = cites no definition</span>
      </div>
      <div className="dv-colorfield">
        {[[lanes[0], "Inputs"], [lanes[1], "Calculate"], [lanes[2], "Output"]].map(([l, name], i) => (
          <div key={i} className="lab-r1lane">
            <div className="lab-lanehead">{name} · {l.length}</div>
            {l.map((n) => (
              <button key={n.id} className={"lab-node k" + n.kind + (litBy(n) ? "" : " dim")}
                style={{ borderImage: `${bars(n)} 1`, borderLeft: `4px solid ${defColor(defIdsOf(g, n)[0] ? defIdsOf(g, n)[0].slice(4) : "")}`,
                  ...(defIdsOf(g, n).length > 1 ? { borderLeft: `4px solid ${defColor(defIdsOf(g, n)[0].slice(4))}`, borderRight: `4px solid ${defColor(defIdsOf(g, n)[1].slice(4))}` } : {}) }}
                onClick={() => { const ds = defIdsOf(g, n); if (ds.length === 1) setPick(pick === ds[0] ? null : ds[0]); }}>
                {n.status && <span className="lab-dot" style={{ background: dot(n.status) }} />} {n.name}</button>))}
          </div>))}
      </div>
      <div className="lab-detail"><div className="lab-dkind">D3 · colour field</div>
        <p>The whole lane becomes a <b>heatmap of meaning</b>: five hues, one per definition, painted on every card that cites it — click a hue to see its whole reach across three lanes instantly, no lines needed. Cards cited by two laws wear both colours, left and right.</p></div>
    </div>
  );
}

// ── D4 · transposed rows: one row per definition ─────────────────────────────
export function DRows({ g }) {
  const rows = [...defNodes(g), null]; // null = the no-definition row
  const [exp, setExp] = useState("def:sdr_weekly");
  const cardsOf = (row) => row ? g.down[row.id].map((i) => g.byId[i]).filter(Boolean)
    : cardNodes(g).filter((n) => !defIdsOf(g, n).length);
  return (
    <div className="lab-r3">
      {rows.map((row, i) => {
        const cards = cardsOf(row);
        const inputs = [...new Set(cards.flatMap((c) => g.up[c.id].filter((u) => u.startsWith("in:"))))];
        const outs = [...new Set(cards.flatMap((c) => g.down[c.id].filter((x) => g.byId[x].lane === 3)))];
        const open = exp === (row ? row.id : "none");
        return (
          <div key={i} className={"lab-row" + (open ? " exp" : "")}>
            <button className="lab-rowhead" onClick={() => setExp(open ? null : (row ? row.id : "none"))}>
              <span className="lab-dot" style={{ background: row ? defColor(row.id.slice(4)) : "var(--hair)" }} />
              <b className="lab-rowname">{row ? "⚖ " + row.name : "— no governing definition"}</b>
              <span className="lab-rowplain">{row ? (row.item.statement || "").slice(0, 90) + "…" : "calculations that answer to no written meaning — audit candidates"}</span>
              <span className="lab-rowchips">{cards.length} cards</span><span className="lab-chev">{open ? "▾" : "▸"}</span>
            </button>
            {open && <div className="lab-rowbody">
              <div className="lab-useslabel">data it speaks about</div>
              <div className="lab-chiprow">{inputs.length ? inputs.map((x) => <span key={x} className="lab-chip kinput">📄 {g.byId[x].name}</span>) : <span className="lab-none">none cited directly</span>}</div>
              <div className="lab-useslabel">the cards carrying it</div>
              <div className="lab-chiprow">{cards.map((c) => <span key={c.id} className={"lab-chip k" + c.kind}>{c.status && "●"} {c.name}</span>)}</div>
              <div className="lab-useslabel">what appears downstream</div>
              <div className="lab-chiprow">{outs.length ? outs.map((x) => <span key={x} className={"lab-chip k" + g.byId[x].kind}>{g.byId[x].name}</span>) : <span className="lab-none">nothing yet</span>}</div>
            </div>}
          </div>);
      })}
    </div>
  );
}

// ── D5 · folders: every card filed under its meaning ────────────────────────
export function DCluster({ g }) {
  const [sel, setSel] = useState(null);
  const orphans = cardNodes(g).filter((n) => !defIdsOf(g, n).length);
  const box = (d, cards) => (
    <div key={d ? d.id : "orphan"} className="dv-cluster" style={{ borderColor: d ? defColor(d.id.slice(4)) : "var(--hair)" }}>
      <div className="dv-clusterhead" style={{ color: d ? defColor(d.id.slice(4)) : "var(--faint)" }}>
        {d ? `⚖ ${d.name}` : "unfiled — no definition"} · {cards.length}
      </div>
      {cards.map((c) => (
        <button key={c.id} className={"lab-railitem" + (sel === c.id ? " on" : "")} onClick={() => setSel(sel === c.id ? null : c.id)}>
          {c.status && <span className="lab-dot" style={{ background: dot(c.status) }} />} {c.name}</button>))}
      {!cards.length && <span className="lab-none">empty</span>}
    </div>);
  const selCard = sel ? g.byId[sel] : null;
  return (
    <div className="dv-clusters-wrap">
      <div className="dv-clusters">
        {defNodes(g).map((d) => box(d, g.down[d.id].map((i) => g.byId[i]).filter(Boolean)))}
        {box(null, orphans)}
      </div>
      <div className="lab-detail">
        <div className="lab-dkind">D5 · folders</div>
        {selCard ? <p><b>{selCard.name}</b> is filed under: {defIdsOf(g, selCard).map((d) => g.byId[d].name).join(", ") || "nothing"} ·
          {" "}cites {g.up[selCard.id].filter((u) => u.startsWith("in:")).length} inputs ·
          {" "}feeds {g.down[selCard.id].filter((x) => g.byId[x].lane === 3).length} outputs.</p>
          : <p>Cards are <b>filed under their governing meaning</b> — a definition is a folder, not a lane. The “unfiled” box is the point: it is the list of calculations that currently answer to no written definition.</p>}
      </div>
    </div>
  );
}
