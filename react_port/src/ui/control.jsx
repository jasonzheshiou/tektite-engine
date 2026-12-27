// control.jsx — the Control Page: the study as three bands you can click.
// INPUTS (view + check), CALCULATE (ego-view: what flows in, what it does,
// what flows out), ANSWERS (pivot-style re-cuts that save back as views).
// Every string, count and preview row here comes from control.json, exported
// by scripts/export_control.py from the same py_mortality functions the
// Streamlit app calls — the page is a skin over the verified pipeline, never
// a second calculation of it.
import React, { useEffect, useMemo, useRef, useState } from "react";
import { EngineCanvas } from "./enginecanvas.jsx";
import { Glyph } from "./glyphs.jsx";
import { fmtInt, fmt1, fmt2 } from "./common.jsx";

const fmtNum = (v) => v == null ? "—" : (Number.isInteger(v) ? fmtInt(v) : fmt1(v));

// ── tiny pieces ───────────────────────────────────────────────────────
function Dot({ state }) {
  // A folder card that computed is as good as a job that ran; one that refused is amber,
  // because the refusal is printed on the card and someone needs to fix the file.
  const cls = ["ok", "fresh", "computed"].includes(state) ? "ok"
    : ["warn", "user", "refused"].includes(state) ? "warn"
    : ["fail", "error"].includes(state) ? "err" : "idle";
  return <span className={`cp-dot ${cls}`} />;
}

function PreviewTable({ data }) {
  if (!data || !data.rows || !data.rows.length) return null;
  const cell = (v) => v == null ? "—"
    : typeof v === "number" ? (Number.isInteger(v) ? String(v) : fmt2(v))
    : String(v);
  return (
    <div className="cp-tablewrap">
      <table className="om-table cp-table">
        <thead><tr>{data.cols.map((c) => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>{data.rows.map((r, i) => (
          <tr key={i}>{r.map((v, j) => <td key={j} className={typeof v === "number" ? "num" : ""}>
            {cell(v)}
          </td>)}</tr>
        ))}</tbody>
      </table>
    </div>
  );
}

function Modal({ title, kicker, onClose, children, wide, back }) {
  // A reader who opened this with the keyboard has to be able to leave with it too -
  // the ask dock already closes on Escape, so the dialogs have to match.
  useEffect(() => {
    const on = (e) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", on);
    return () => window.removeEventListener("keydown", on);
  }, [onClose]);
  return (
    <div className="cp-backdrop" onClick={onClose}>
      <div role="dialog" aria-modal="true" aria-label={typeof title === "string" ? title : "details"} className={`cp-modal${wide ? " wide" : ""}`} onClick={(e) => e.stopPropagation()}>
        <div className="cp-modalhead">
          <div>
            {back ? <button className="cp-back cp-modalback" onClick={back.onClick}>◂ {back.label}</button> : null}
            <div className="cp-kicker">{kicker}</div>
            <h3>{title}</h3>
          </div>
          <button className="cp-close" onClick={onClose} aria-label="close">✕</button>
        </div>
        <div className="cp-modalbody">{children}</div>
      </div>
    </div>
  );
}

// ── input / job cards ─────────────────────────────────────────────────
function OriginBlock({ origin, compact }) {
  if (!origin) return null;
  return (
    <div className={`cp-origin${compact ? " compact" : ""}`}>
      <span className="cp-ofile" title={origin.file}>▤ {origin.file}</span>
      <span className="cp-otab">⧉ {origin.tab}</span>
      {!compact && origin.via ? <div className="cp-ovia">via {origin.via}</div> : null}
    </div>
  );
}

const normNote = (x) => (typeof x === "string" ? { t: "", b: x } : (x || { t: "", b: "" }));

function InputCard({ item, onOpen, note }) {
  const n = normNote(note);
  return (
    <button className="cp-card" onClick={() => onOpen({ type: "input", item })}><Glyph g="input" className="cp-glyph" />
      <div className="cp-cardtop"><Dot state={item.badge} /><span className="cp-ref">{item.source}</span></div>
      <div className="cp-name">{item.name}</div>
      <OriginBlock origin={item.origin} compact />
      <div className="cp-plain">{item.plain}</div>
      {(n.b || n.t) ? <div className="cp-note">✎ <b>{n.t || "note"}</b>{n.b ? ` — ${n.b.split("\n")[0]}` : ""}</div> : null}
      <div className="cp-stats">
        {(item.stats || []).map((s) => <span key={s.k} className="cp-stat">{s.k} <b>{s.v}</b></span>)}
      </div>
      <span className="cp-cta">view ▸</span>
    </button>
  );
}

// A library card: the study declares every Python library it stands on, with its version, in the
// Libraries band before the inputs: ONE card for the whole stage. Click it to see every library
// inside, with its version. The badge warns if any recorded version drifts from installed.
function LibrariesCard({ items, onOpen }) {
  const drift = items.filter((l) => l.installed && l.version && l.installed !== l.version).length;
  return (
    <div className="cp-card cp-lib" role="button" tabIndex={0} onClick={onOpen}
         onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onOpen(); } }}><Glyph g="lib" className="cp-glyph" />
      <div className="cp-cardtop"><Dot state={drift ? "warn" : "ok"} /><span className="cp-ref">libraries</span></div>
      <div className="cp-name">Libraries</div>
      <div className="cp-plain">every Python library this engine uses, declared in one place — open to see them all</div>
      <div className="cp-stats">
        <span className="cp-stat"><b>{items.length}</b> libraries</span>
        {drift ? <span className="cp-stat"><b>{drift}</b> version drift</span> : <span className="cp-stat">versions match</span>}
      </div>
      <span className="cp-cta">see all ▸</span>
    </div>
  );
}

// One library inside the Libraries modal: its record, the installed version, and what uses it.
// The row is editable in the live engine (owner 2026-12-17, plan D): purpose and used_by are
// the study's own words and land on the card file; a VERSION can only be RECORDED from what
// this machine actually runs — nobody types a version.
const LIB_STAGES = ["inputs", "definitions", "calculations", "inference", "pivots", "outputs"];
function LibraryRow({ item, editable }) {
  const drift = item.installed && item.version && item.installed !== item.version;
  const [edit, setEdit] = useState(false);
  const [purpose, setPurpose] = useState(item.purpose || "");
  const [usedBy, setUsedBy] = useState(item.used_by || []);
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const toggle = (s) => setUsedBy((u) => (u.includes(s) ? u.filter((x) => x !== s) : [...u, s]));
  const post = (body) => {
    setBusy(true); setMsg("saving…");
    fetch("/api/libraries", { method: "POST", headers: { "content-type": "application/json" },
                              body: JSON.stringify(Object.assign({ id: item.id }, body)) })
      .then(async (r) => { const j = await r.json(); if (!r.ok) throw new Error(j.error || "refused"); return j; })
      .then(() => {
        setMsg("saved on the card — the engine is re-exporting; this page reloads when it lands");
        const poll = setInterval(() => {
          fetch("/api/job").then((r) => r.json())
            .then((j) => { if (j.state !== "running") { clearInterval(poll); location.reload(); } })
            .catch(() => {});
        }, 3000);
      })
      .catch((e) => { setBusy(false); setMsg(String((e && e.message) || e)); });
  };
  return (
    <div className="cp-librow">
      <div className="cp-librowhead">
        <Dot state={drift ? "warn" : "ok"} /><b>{item.name}</b>
        <span className="cp-libver">{item.installed || item.version}{drift ? ` · recorded ${item.version}` : ""}</span>
        {editable && <span className="cp-libacts">
          <button className="stx-ghostbtn sm" onClick={() => { setEdit(!edit); setMsg(""); }}>{edit ? "cancel" : "edit"}</button>
          {(drift || !item.version) && (
            <button className="stx-ghostbtn sm" disabled={busy}
                    title="record the version this machine actually runs — nothing else can set a version"
                    onClick={() => post({ record_version: true })}>record installed version</button>)}
          {/* (owner 2026-12-28, C-016) the band may also REMOVE a declaration — refused by the
              server while any engine file still imports it, which names the files back. */}
          <button className="stx-ghostbtn sm" disabled={busy} title="remove this library's card — refused while engine code still imports it"
                  onClick={() => { if (window.confirm(`Remove the ${item.name} card? The engine refuses if any of its own files still import ${item.name}.`)) post({ remove: true }); }}>remove</button>
        </span>}
      </div>
      {edit ? (
        <div className="cp-libedit">
          <textarea className="cp-libpurpose" rows={2} maxLength={300} value={purpose}
                    placeholder="what this library is for in this study"
                    onChange={(e) => setPurpose(e.target.value)} />
          <div className="cp-libused">used by {LIB_STAGES.map((s) => (
            <label key={s} className="cp-libstage">
              <input type="checkbox" checked={usedBy.includes(s)} onChange={() => toggle(s)} /> {s}
            </label>))}
          </div>
          <div><button className="stx-btn sm" disabled={busy || !purpose.trim() || !usedBy.length}
                      onClick={() => post({ purpose: purpose.trim(), used_by: usedBy })}>save</button></div>
        </div>
      ) : (
        <>
          <div className="cp-plain">{item.purpose}</div>
          <div className="cp-stats"><span className="cp-stat">used by <b>{(item.used_by || []).join(", ")}</b></span></div>
        </>
      )}
      {msg && <p className="stx-help">{msg}</p>}
    </div>
  );
}

// (owner 2026-12-28, C-016): the Libraries band declares what the study stands on, so the
// band itself is where a library joins or leaves. The server keeps the physics — a library
// must be installed in the engine's own environment to be declared (the version is read
// from the machine, never typed), and removal is refused while engine code imports it.
function LibAddForm() {
  const [open, setOpen] = useState(false);
  const [lib, setLib] = useState("");
  const [purpose, setPurpose] = useState("");
  const [usedBy, setUsedBy] = useState([]);
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const toggle = (s) => setUsedBy((u) => (u.includes(s) ? u.filter((x) => x !== s) : [...u, s]));
  const submit = () => {
    const id = lib.toLowerCase().replace(/[^a-z0-9_-]+/g, "-").slice(0, 30);
    if (!id || !purpose.trim() || !usedBy.length) { setMsg("name, purpose and at least one stage are needed"); return; }
    setBusy(true); setMsg("declaring…");
    fetch("/api/libraries", { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ id, library: lib.trim(), purpose: purpose.trim(), used_by: usedBy, add: true }) })
      .then(async (r) => { const j = await r.json(); if (!r.ok) throw new Error(j.error || "refused"); return j; })
      .then(() => {
        setMsg("declared — the engine is re-exporting with the new card; this page reloads when it lands");
        const poll = setInterval(() => {
          fetch("/api/job").then((r) => r.json())
            .then((j) => { if (j.state !== "running") { clearInterval(poll); location.reload(); } })
            .catch(() => {});
        }, 3000);
      })
      .catch((e) => { setBusy(false); setMsg(String((e && e.message) || e)); });
  };
  if (!open) {
    return <div className="cp-libadd"><button className="stx-btn sm" onClick={() => setOpen(true)}>＋ add a library</button>
      <span className="cp-help" style={{ marginLeft: 10 }}>the engine will only declare a library it can actually run — install it in the engine's environment first</span></div>;
  }
  return (
    <div className="cp-libadd cp-libedit">
      <div><input className="cp-libpurpose" style={{ width: 260 }} value={lib} maxLength={40} placeholder="library name, as installed (e.g. xlsxwriter)"
                  onChange={(e) => { setLib(e.target.value); setMsg(""); }} /></div>
      <textarea className="cp-libpurpose" rows={2} maxLength={300} value={purpose} placeholder="what this library is for in this study"
                onChange={(e) => setPurpose(e.target.value)} />
      <div className="cp-libused">used by {LIB_STAGES.map((s) => (
        <label key={s} className="cp-libstage"><input type="checkbox" checked={usedBy.includes(s)} onChange={() => toggle(s)} /> {s}</label>))}
      </div>
      <div>
        <button className="stx-btn sm" disabled={busy} onClick={submit}>declare it</button>{" "}
        <button className="stx-ghostbtn sm" onClick={() => { setOpen(false); setMsg(""); }}>cancel</button>
      </div>
      {msg && <p className="stx-help">{msg}</p>}
    </div>);
}

function NoteEditor({ note, onSave }) {
  const nn = normNote(note);
  const [t, setT] = useState(nn.t);
  const [b, setB] = useState(nn.b);
  const [state, setState] = useState("");
  useEffect(() => { setT(nn.t); setB(nn.b); }, [note]);
  const dirty = t !== nn.t || b !== nn.b;
  const save = async () => {
    const ok = await onSave({ t: t.trim(), b });
    setState(ok ? "saved ✓" : "save failed");
    setTimeout(() => setState(""), 2200);
  };
  return (
    <div className="cp-notewrap">
      <input className="cp-notetitle" value={t} placeholder="title this note (e.g. review by actuary, drop provenance)…"
             onChange={(e) => setT(e.target.value)} />
      <textarea className="cp-noteedit" rows={3} value={b}
                onChange={(e) => setB(e.target.value)}
                placeholder="add a comment or description for this input — it stays saved on the server, next to the file…"/>
      <div className="cp-noterow">
        <button className="cp-btn ghost" onClick={save} disabled={!dirty}>save note</button>
        {state ? <span className={`cp-uploadstatus ${state === "saved ✓" ? "ok" : "err"}`}>{state}</span> : null}
      </div>
    </div>
  );
}

// ── the run's own state on the page ───────────────────────────────────
// A rebuild that stops partway used to be visible only inside whatever dialog started it,
// so a run the folder watcher fired could fail with nothing on screen to say so. This banner
// says what stopped it, and says plainly that the figures on screen are the previous ones.
function RunState() {
  const [job, setJob] = useState(null);
  useEffect(() => {
    let live = true, t;
    const pull = async () => {
      try {
        const s = await (await fetch("/api/job")).json();
        if (!live) return;
        setJob(s);
        clearTimeout(t);
        if (s.state === "running") t = setTimeout(pull, 8000);
      } catch (e) { /* nothing to ask: the page already says where its figures come from */ }
    };
    pull();
    return () => { live = false; clearTimeout(t); };
  }, []);
  if (!job || !job.message || job.state === "done") return null;
  const stopped = job.state === "error";
  const lines = String(job.message).split("\n");
  const text = ((lines.find((l) => l.includes("✗")) || lines[0] || "").replace(/\s+/g, " ").trim());
  return (
    <div className={`cp-runstate${stopped ? " err" : ""}`}>
      <b>{stopped ? "the last rebuild stopped before it published anything." : "a rebuild is running."}</b>{" "}
      {text}
      {stopped ? <span> What is on this page is the snapshot from the run before, unchanged.</span> : null}
    </div>
  );
}

// Index every published card by id, with the modal kind each one opens as.
function indexCards(c) {
  const byId = {}, kind = {};
  const has = (arr, id) => (arr || []).some((x) => x.id === id);
  (c.jobs || []).concat(c.outputs || []).concat(c.inputs || []).concat(c.defs || []).forEach((x) => {
    byId[x.id] = x;
    kind[x.id] = has(c.outputs, x.id) ? "output" : has(c.inputs, x.id) ? "input"
      : has(c.defs, x.id) ? "def" : "job";
  });
  // word and AI mechanism cards are openable everywhere a card is openable — same click, same modal
  (c.words || []).forEach((x) => { byId[x.id] = x; kind[x.id] = "word"; });
  return { byId, kind };
}

// The whole study as one graph. The engine already did the thinking: it read each card's own
// USES list, checked it, worked out which stage column each card sits in and where in that column,
// and published the coordinates. This component only paints those boxes and their links.
// Prophet's Schedule view, our version: one row per card, what registers it, what it runs.
function ScheduleGrid({ c }) {
  const rows = (c.inputs || []).map((x) => ["input", x])
    .concat((c.defs || []).map((x) => ["definition", x]))
    .concat((c.jobs || []).map((x) => ["calculation", x]))
    .concat((c.outputs || []).map((x) => ["output", x]));
  return (
    <div className="sg-wrap">
      <table className="sg-table">
        <thead><tr><th>card</th><th>stage</th><th>registered by</th><th>what runs</th><th>state</th></tr></thead>
        <tbody>
          {rows.map(([stage, x]) => (
            <tr key={stage + x.id}>
              <td className="sg-name">{x.name || x.id}</td>
              <td>{stage}</td>
              <td className="sg-mono">{x.folderFile || (x.stage ? `${x.stage}/${x.id}.py` : "—")}</td>
              <td className="sg-mono">{x.calculates === false ? "declared inert — " + String(x.exemptReason || "").slice(0, 46)
                  : x.src || x.code || (x.origin ? `${x.origin.file || ""} · ${x.origin.tab || ""}` : "—")}</td>
              <td className="sg-mono">{(x.status && x.status.state) || (x.calculates === false ? "inert" : "published")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// ── the diagram: what feeds this, and what this feeds ─────────────────
// The engine publishes the edges (each card's own USES list, checked for unknown ids and
// cycles) and the values the run produced for each node. This component only arranges three
// columns of boxes and draws the connectors: no statistic, no re-derivation, no layout library.
function GraphView({ item, c, onOpen, stamp }) {
  // Prophet's Diagram View, copied: columns of boxes laid out by how far each one sits from the
  // quantity you opened, every box carrying the numbers its own card publishes, the three trace
  // filters beside it, and a stamp saying which run the numbers came from. The level of each box,
  // its order inside that level and its numbers all arrive from python — the page places nothing.
  const g = c.graph;
  const [trace, setTrace] = useState("both");      // precedents | both | dependents
  const [deep, setDeep] = useState(false);
  const [showVals, setShowVals] = useState(true);
  const wrap = useRef(null);
  useEffect(() => {
    const w = wrap.current;
    if (w && w.scrollWidth > w.clientWidth) w.scrollLeft = (w.scrollWidth - w.clientWidth) / 2;
  }, [item.id, deep, trace, showVals, g]);
  if (!g) return null;
  const nodes = {};
  (g.nodes || []).forEach((n) => { nodes[n.id] = n; });
  const { byId: cards } = indexCards(c);
  // an isolated card (a word card, a pasted input) still earns its own box on the diagram
  const nb = (g.neighbourhood || {})[item.id] || { at: { [item.id]: { level: 0, rank: 0 } }, up: [], down: [] };
  const at = nb.at || {};
  const depth = deep ? 2 : 1;
  const buckets = {};
  const add = (id) => {
    const a = at[id];
    if (a && Math.abs(a.level) <= depth) buckets[a.level] = (buckets[a.level] || []).concat([[a.rank, id]]);
  };
  if (trace !== "dependents") (nb.up || []).forEach(add);
  if (trace !== "precedents") (nb.down || []).forEach(add);
  const cols = Object.keys(buckets).map(Number).sort((x, y) => x - y)
    .map((lv) => ({ level: lv, members: buckets[lv].sort((x, y) => x[0] - y[0]).map((x) => x[1]) }));
  const here = { level: 0, members: [item.id], here: true };
  const drawn = cols.filter((col) => col.level < 0).concat([here], cols.filter((col) => col.level > 0));
  const presentIds = new Set([item.id]);
  drawn.forEach((col) => col.members.forEach((id) => presentIds.add(id)));
  // a name the box cuts off is the wrong name, so it wraps to three lines before anything is dropped
  const wrapName = (s) => {
    const words = String(s).split(/\s+/).filter(Boolean);
    const lines = [""];
    for (const w of words) {
      const cur = lines[lines.length - 1];
      if (cur && (cur + " " + w).length > 24) {
        if (lines.length === 3) { lines[2] = cur + " \u2026"; return lines; }
        lines.push(w);
      } else lines[lines.length - 1] = (cur ? cur + " " : "") + w;
    }
    return lines;
  };

  const NW = 196, GAPX = 44, GAPY = 14;
  // A published value can be a long compound string ("week 52, ending 2025-12-28 · 3,364
  // deaths"); one right-aligned line overflowed the box and collided with its neighbour.
  // Values now wrap inside the box: label line, then up to two value lines at the budget.
  const VAL_CHARS = Math.max(16, Math.floor((NW - 24) / 7.6));
  const wrapVal = (v) => {
    const words = String(v).split(/\s+/); const out = [];
    for (const w of words) {
      if (!out.length || (out[out.length - 1] + " " + w).length > VAL_CHARS) {
        if (out.length === 2) { out[1] = out[1] + " \u2026"; return out; }
        out.push(w.length > VAL_CHARS ? w.slice(0, VAL_CHARS - 1) + "\u2026" : w);
      } else out[out.length - 1] += " " + w;
    }
    return out;
  };
  const lineCounts = [item.id].concat(drawn.reduce((a, col) => a.concat(col.members), []))
    .map((id) => (nodes[id] || {}).name || (cards[id] || {}).name || id);
  const maxLines = Math.max(1, ...lineCounts.map((nm) => wrapName(nm).length));
  const figBlock = (id) => (showVals ? (nodes[id] || {}).figures || [] : [])
    .reduce((h, f) => h + 14 + Math.min(2, wrapVal(f.value).length) * 12, 0);
  const maxFigH = drawn.reduce((m, col) => Math.max(m, ...col.members.map(figBlock)), 0);
  const NH = 34 + maxLines * 15 + Math.max(showVals ? 18 : 0, maxFigH);
  const W = Math.max(560, drawn.length * (NW + GAPX) - GAPX + 16);
  const maxRows = Math.max(1, ...drawn.map((col) => col.members.length));
  const H = maxRows * (NH + GAPY) - GAPY + 26;
  const xOf = (i) => 8 + i * (NW + GAPX);
  const yOf = (k, len) => (H - len * (NH + GAPY) + GAPY) / 2 + k * (NH + GAPY);
  const box = (id, x, y, onHere) => {
    const n = nodes[id] || {};
    const card = cards[id] || {};
    const lines = wrapName(n.name || card.name || id);
    const figs = showVals ? (n.figures || []).slice(0, 2) : [];
    const top = y + 29;
    const numY = top + lines.length * 15 + 7;
    return (
      <g key={id} className={`gv-node st-${n.stage || "other"}${onHere ? " here" : ""}`}
         onClick={() => { const cd = cards[id]; if (cd && !onHere) onOpen(cd); }}>
        <rect x={x} y={y} width={NW} height={NH} rx="5" />
        <rect className="gv-strip" x={x + 1} y={y + 1} width="4" height={NH - 2} />
        <text x={x + 12} y={y + 15} className="gv-kind">{(n.stage || "card").toUpperCase()}</text>
        {lines.map((ln, i) => <text key={i} x={x + 12} y={top + i * 15} className="gv-name">{ln}</text>)}
        {figs.map((f, i) => {
          const vl = wrapVal(f.value);
          const y0 = numY + figs.slice(0, i).reduce((h, g2) => h + 14 + Math.min(2, wrapVal(g2.value).length) * 12, 0);
          return (
            <g key={i}>
              <text x={x + 12} y={y0} className="gv-flabel">{f.label}</text>
              {vl.slice(0, 2).map((ln, j) => <text key={j} x={x + 12} y={y0 + 12 + j * 12} className="gv-fnum">{ln}</text>)}
            </g>
          );
        })}
      </g>
    );
  };
  const posOf = (id) => {
    for (let i = 0; i < drawn.length; i++) {
      const k = drawn[i].members.indexOf(id);
      if (k >= 0) return { x: xOf(i), y: yOf(k, drawn[i].members.length) };
    }
    return null;
  };
  const edgeEls = (g.edges || [])
    .filter(([a, b]) => presentIds.has(a) && presentIds.has(b) && a !== b)
    .map(([a, b], i) => {
      const pa = posOf(a), pb = posOf(b);
      if (!pa || !pb) return null;
      const x1 = pa.x + NW, y1 = pa.y + NH / 2, x2 = pb.x, y2 = pb.y + NH / 2;
      const bend = Math.max(20, (x2 - x1) / 2);
      return <path key={i} className="gv-edge"
                   d={`M${x1},${y1} C${x1 + bend},${y1} ${x2 - bend},${y2} ${x2},${y2}`} />;
    }).filter(Boolean);
  const upN = trace === "dependents" ? 0 : (deep ? (nb.up || []).length : (nb.up1 || []).length);
  const downN = trace === "precedents" ? 0 : (deep ? (nb.down || []).length : (nb.down1 || []).length);
  // an isolated card still gets its own box on the diagram — the empty sentence sits
  // under the drawing, it does not replace it (owner 2026-12-16: every card shows the diagram)
  const lonely = !upN && !downN;
  return (
    <div className="gv-diag">
      <div className="gv-bar">
        <span className="gv-lab">trace</span>
        {[["precedents", "precedents"], ["both", "both"], ["dependents", "dependents"]].map(([v, lab]) => (
          <button key={v} className={`cp-chip${trace === v ? " on" : ""}`} onClick={() => setTrace(v)}>{lab}</button>
        ))}
        <button className={`cp-chip${deep ? " on" : ""}`} onClick={() => setDeep(!deep)}>
          {deep ? "whole chain" : "immediate"}</button>
        <button className={`cp-chip${showVals ? " on" : ""}`} onClick={() => setShowVals(!showVals)}>values</button>
        <span className="gv-count">{upN} precedent{upN === 1 ? "" : "s"} · {downN} dependent{downN === 1 ? "" : "s"}</span>
      </div>
      {lonely && <div className="gv-empty">Nothing upstream or downstream of this card is declared: it reads an
        input directly, or it is a surface that arranges figures other cards computed. A card that
        consumes something must name it in its own file, and the build refuses one that does not.</div>}
      <div className="gv-wrap" ref={wrap}>
        <svg viewBox={`0 0 ${W} ${H}`} className="gv-svg" role="img"
             aria-label={`Precedents and dependents of ${item.name}`}>
          {edgeEls}
          {drawn.map((col, i) => col.members.map((id, k) => box(id, xOf(i), yOf(k, col.members.length), !!col.here)))}
        </svg>
      </div>
      <div className="gv-foot">
        <span>{showVals ? "the numbers on each box are the ones that card publishes" : "numbers hidden"}
          {stamp ? ` · generated ${stamp}` : ""}</span>
        <span className="gv-hint">levels, order and numbers come from python · click a box to open that card</span>
      </div>
    </div>
  );
}

function JobCard({ item, onOpen }) {
  return (
    <button className="cp-card" onClick={() => onOpen({ type: "job", item })}><Glyph g="calc" className="cp-glyph" />
      <div className="cp-cardtop"><Dot state={item.status.state} /><span className="cp-ref">{item.status.note}</span></div>
      <div className="cp-name">{item.name}</div>
      {item.stage && <div className="cp-folder" title="the file that registers this card">📁 engine/{item.folderFile || `${item.stage}/${item.id}.py`}</div>}
      <OriginBlock origin={item.origin} compact />
      <div className="cp-plain">{item.plain}</div>
      <span className="cp-cta">what flows in ▸</span>
    </button>
  );
}

// ── uses: every name this code touches, one hop back to its card ──
function UsesLine({ item, c, defsById, onOpen }) {
  const uses = item.uses || [];
  if (!uses.length) return null;
  const findCalc = (id) => (c.jobs || []).find((j) => j.id === id || j.id === "fp-" + id)
    || (c.outputs || []).find((o) => o.id === id);
  const group = (cls, label, note, kids) => kids.length ? (
    <div className="cp-usegrp">
      <div className={"cp-uselabel " + cls}>{label}<span> — {note}</span></div>
      <div className="cp-usesrow">{kids}</div>
    </div>) : null;
  return (
    <div className="cp-uses">
      {group("input", "📄 data it reads", "files that flow in, one hop upstream",
        uses.filter((u) => u.kind === "input").map((u) => {
          const inp = (c.inputs || []).find((i) => i.id === u.ref);
          return inp
            ? <button key={u.ref} className="cp-usechip input" onClick={() => onOpen({ type: "input", item: inp })}>📄 {u.label || u.ref}</button>
            : <span key={u.ref} className="cp-usechip">📄 {u.label || u.ref}</span>;
        }))}
      {group("def", "⚖ laws it follows", "definitions it cites — meaning, not flow",
        uses.filter((u) => u.kind === "def").map((u) => {
          const d = (defsById || {})[u.ref];
          return d ? <button key={u.ref} className="cp-usechip def" onClick={() => onOpen({ type: "def", item: d })}>⚖ {d.name}</button>
            : <span key={u.ref} className="cp-usechip def">⚖ {u.label || u.ref}</span>;
        }))}
      {group("calc", "⚙ other cards it leans on", "results of other calculations",
        uses.filter((u) => u.kind === "calc").map((u) => {
          const t = findCalc(u.ref);
          return t
            ? <button key={u.ref} className="cp-usechip calc"
                onClick={() => onOpen(t.figure ? { type: "figure", item: t } : { type: "job", item: t })}>⚙ {u.label || u.ref}</button>
            : <span key={u.ref} className="cp-usechip">⚙ {u.label || u.ref}</span>;
        }))}
      {uses.some((u) => u.kind === "lib") && (
        <div className="cp-uselib">plus library code it imports: {[...new Set(uses.filter((u) => u.kind === "lib").map((u) => u.ref))].join(", ")}</div>)}
    </div>
  );
}

// Two of the deck's figures cannot be reproduced row for row from what the release carries.
// Saying so on the figure is the difference between a caveat and a wrong number.
export const DECK_GAP = `Every figure on this page was recomputed by the study's own engine — py_ae — from the pinned input files at build time, and the battery on the Verification frame ties each printed figure back to them. Nothing here is copied from the printed deck: this app and the deck are two views of one export.`;

// Deck-basis sentences quoted figures the old printed deck measured against ABS totals.
// This build publishes no such deck and the notes map is empty, so nothing renders from
// here — the mortality-era token machinery left with the 2026-12-20 scoping sweep (the
// app answers from its own engine only, owner ruling).
const deckCopy = () => null;

export const DECK_NOTE = {};

/* The function itself, not its name.

   A card used to print `return ctx["load"].weekly_actual_counts()`, which names a
   calculation without showing it. The engine now walks that pointer to the function
   that does the arithmetic — through thin wrappers and same-module helpers — and this
   prints that source with the file, the line span and the hash it was read at.
   Editing here writes the same bytes back to that span of the repo the run executes,
   then rebuilds every published figure from it. The engine refuses a save whose text
   does not compile, drops the function name, or was opened against a file that has
   moved since; the bytes it replaces are kept on disk. */
function EngineSource({ src, live }) {
  const [open, setOpen] = useState(null);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState(null);
  const save = async (hop) => {
    setBusy("saving…"); setMsg(null);
    try {
      const r = await fetch("/engine/api/source/save", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ module: hop.module, fn: hop.fn, code: text, sha: hop.sha }) });
      const j = await r.json();
      if (!r.ok || !j.ok) { setMsg({ ok: false, text: j.error || "the engine refused the change" }); setBusy(""); return; }
      setBusy("rebuilding every published figure from it…");
      await fetch("/api/rebuild", { method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ reason: `edited ${j.file} ▸ ${hop.fn}()` }) });
      for (let i = 0; i < 300; i++) {
        await new Promise((res) => setTimeout(res, 2000));
        const s = await (await fetch("/api/job")).json();
        if (s.state === "done") {
          setMsg({ ok: true, text: `saved · ${j.file} ▸ ${hop.fn}() is now sha ${j.sha}\n`
            + `the bytes it replaced are kept as ${j.keptAs}\nreloading with the new figures…` });
          setTimeout(() => location.reload(), 1400); return;
        }
        if (s.state === "error") {
          setMsg({ ok: false, text: `the rebuild failed: ${s.message || "no reason given"}\n`
            + `your edit is in ${j.file}; put back the kept copy (${j.keptAs}) to undo it.` });
          setBusy(""); return;
        }
      }
      setMsg({ ok: true, text: "saved · the rebuild is still running in the background" });
    } catch (e) { setMsg({ ok: false, text: String(e.message || e) }); }
    setBusy("");
  };
  return (
    <div className="cp-src">
      {src.hops.map((h, i) => (
        <div key={h.file + "::" + h.fn} className="cp-srchop">
          <div className="cp-srcwhere">
            <b>{h.fn}()</b> · {h.file} · lines {h.line}–{h.line + h.nlines - 1} · {h.nlines} lines · sha {h.sha}
            {src.hops.length > 1 && <em>{i === src.hops.length - 1 ? "the arithmetic itself" : "passes on to the next step"}</em>}
          </div>
          {open === i && h.module
            ? <textarea className="cp-code cp-codeedit" spellCheck={false}
                        rows={Math.max(6, Math.min(26, h.nlines + 2))} value={text}
                        onChange={(e) => setText(e.target.value)} />
            : <pre className="cp-code">{h.code}</pre>}
          <div className="cp-srcacts">
            {open === i && h.module ? <>
              <button className="cp-btn primary" disabled={!!busy} onClick={() => save(h)}>
                {busy || `save to ${h.file} and rebuild ▸`}</button>
              <button className="cp-btn ghost" disabled={!!busy} onClick={() => { setOpen(null); setMsg(null); }}>cancel</button>
            </> : h.module ? <button className="cp-btn ghost" disabled={!live || !!busy}
                          onClick={() => { setOpen(i); setText(h.code); setMsg(null); }}>✎ edit this function</button>
              // a card's own file has no `module` — it is not a py_mortality function, and the
              // write path for it is the card file itself, not this endpoint
              : <span className="cp-srcnote">this is the card’s own file — edit it where you edit cards, and the run re-reads it on the next rebuild</span>}
            {!live && open !== i && h.module && <span className="cp-srcnote">editing needs the engine on this machine</span>}
          </div>
          {msg && <pre className={"cp-code " + (msg.ok ? "cp-codesaved" : "cp-codeerr")}>{msg.text}</pre>}
        </div>
      ))}
    </div>);
}

function OutputCard({ item, onOpen }) {
  const retired = !item.figure && !item.custom && (RETIRED_DECK_VIEWS.has(item.view) || DEAD_VIEWS.has(item.view));
  if (item.figure) {
    return (
      <button className="cp-card out fig" onClick={() => onOpen({ type: "figure", item })}><Glyph g="chart" className="cp-glyph" />
        <div className="cp-name">{item.name}</div>
        <div className="cp-figthumb" aria-hidden="true"
             dangerouslySetInnerHTML={{ __html: item.figure }} />
        <span className="cp-cta">present ▸</span>
      </button>
    );
  }
  return (
    <button className={`cp-card out${item.tone === "green" ? " green" : ""}${item.custom ? " custom" : ""}`}
            onClick={() => onOpen({ type: "output", item })}><Glyph g="chart" className="cp-glyph" />
      <div className="cp-name">{item.custom && <span className="lab-dot" style={{ background: item.status && item.status.state === "fresh" ? "var(--green)" : "var(--amber)" }} />} {item.name}</div>
      <div className="cp-plain">{item.plain}</div>
      {retired && <div className="cp-plain">{item.view === "verification" ? deadWhere(item.view) : "retired from this build on 2026-12-06 — " + deadWhere(item.view)}</div>}
      <span className="cp-cta">{item.view === "pivot" ? "re-cut ▸" : item.custom ? "open · edit ▸" : retired ? "where is it now? ▸" : "open ▸"}</span>
    </button>
  );
}

// ── upload a new input (deterministic: openpyxl/csv + exporter, no model) ──
function UploadDialog({ onClose }) {
  const [name, setName] = useState("");
  const [file, setFile] = useState(null);
  const [phase, setPhase] = useState("pick"); // pick | run | done | err
  const [msg, setMsg] = useState("");
  async function submit() {
    if (!file) return;
    setPhase("run"); setMsg("uploading…");
    try {
      const fd = new FormData();
      // copy bytes into memory: guarantees correct multipart bytes AND a
      // Content-Length header (streamed file bodies get dropped by proxies)
      fd.append("file", new Blob([await file.arrayBuffer()]), file.name);
      fd.append("name", name || file.name.replace(/\.[^.]+$/, ""));
      const r = await fetch("/api/upload", { method: "POST", body: fd });
      const j = await r.json().catch(() => ({}));
      if (!r.ok || j.error) throw new Error(j.error || `server said ${r.status}`);
      setMsg(`validated (${j.validated}) — rebuilding snapshot, ~40s…`);
      for (let i = 0; i < 240; i++) {
        await new Promise((res) => setTimeout(res, 2000));
        const s = await (await fetch("/api/job")).json();
        if (s.state === "done") { setPhase("done"); setMsg("new snapshot live — reloading…"); setTimeout(() => location.reload(), 1200); return; }
        if (s.state === "error") { setPhase("err"); setMsg(s.message || "rebuild failed"); return; }
        setMsg(`rebuilding — ${s.message || "working…"}`);
      }
      throw new Error("timed out waiting for the rebuild");
    } catch (e) { setPhase("err"); setMsg(String(e.message || e)); }
  }
  return (
    <div className="cp-backdrop" onClick={phase === "run" ? undefined : onClose}>
      <div className="cp-modal" onClick={(e) => e.stopPropagation()}>
        <div className="cp-modalhead">
          <div><div className="cp-kicker">INPUTS · ADD NEW</div><h3>add an input — upload a file</h3></div>
          {phase !== "run" && <button className="cp-close" onClick={onClose} aria-label="close">✕</button>}
        </div>
        <div className="cp-modalbody">
          <p className="cp-plain">xlsx / xlsm / csv, up to 120 MB. No model anywhere — the file is parsed by the
            same deterministic exporter, and appears as a new input card once the snapshot rebuilds
            (~40 s; the app reloads itself).</p>
          {phase === "pick" && (<>
            <h4>file</h4>
            <input type="file" accept=".xlsx,.xlsm,.csv" onChange={(e) => setFile(e.target.files[0] || null)} />
            <h4>name it (optional)</h4>
            <input className="cp-input" style={{ width: "min(340px, 90%)" }} placeholder="e.g. Jan26 drop — flu slice"
                   value={name} onChange={(e) => setName(e.target.value)} />
            <div className="cp-modalfoot">
              <button className="cp-btn ghost" onClick={onClose}>cancel</button>
              <button className="cp-btn primary" disabled={!file} onClick={submit}>upload &amp; add ▸</button>
            </div>
          </>)}
          {phase === "run" && <div className="cp-uploadstatus">⏳ {msg}</div>}
          {phase === "done" && <div className="cp-uploadstatus ok">✓ {msg}</div>}
          {phase === "err" && (<>
            <div className="cp-uploadstatus err">✕ {msg}</div>
            <div className="cp-modalfoot"><button className="cp-btn ghost" onClick={onClose}>close</button></div>
          </>)}
        </div>
      </div>
    </div>
  );
}

// ── add / edit a card — draft → validate → approve & run once → promote ───────
const CODE_HINT = `def run(ctx):
    # ctx["load"]   py_mortality.load — weekly_sdr(), summary_monthly(), ...
    # ctx["cards"]  {card id: result} for every calculation card you listed
    # ctx["defs"]   the definitions registry — read the ONE formula, never restate it
    # return a DataFrame, a list of rows, or a small dict — shown on the card
    df = ctx["load"].summary_monthly()
    return df
`;

const CODE_HINT_JS = `// the engine runs this in a node realm under a wall clock — never in your browser
function run(ctx) {
  // ctx.cards  {card id: result} for every calculation card you listed
  // ctx.defs   the definitions registry — read the ONE formula, never restate it
  // return a plain object or an array of rows (no promises, no side effects)
  return { cards_in: Object.keys(ctx.cards).length };
}
`;

function CalcDialog({ card, fork, out, draft, c, defs, onClose }) {
  const isOut = out || (card && card.role === "output");
  const [name, setName] = useState(card ? card.name : (draft ? "assistant draft — name this step" : ""));
  const [note, setNote] = useState(card ? (card.note || "") : (draft ? "drafted by the AI assistant — reviewed and saved by a human" : ""));
  const [lang, setLang] = useState((card && card.language) || "python");
  const [code, setCode] = useState(card ? card.code : (draft && draft.code ? draft.code : CODE_HINT));
  const [inputs, setInputs] = useState(card ? (card.inputs || []) : []);
  const [defsSel, setDefsSel] = useState(card ? (card.defs || []) : []);
  const [phase, setPhase] = useState("edit");  // edit | run | done | err
  const [runOut, setRunOut] = useState(null);
  const [ranFp, setRanFp] = useState(null);    // fingerprint whose approved output is shown NOW
  const [msg, setMsg] = useState("");
  const regId = (j) => (j.card && String(j.card).includes("▸")
    ? String(j.card).split("▸").pop().trim() : String(j.id).replace(/^fp-/, ""));
  const pool = [
    ...c.inputs.map((i) => ({ v: `input:${i.id}`, label: `input · ${i.name}` })),
    ...(c.jobs || []).filter((j) => !card || j.id !== card.id)
      .map((j) => ({ v: `calc:${regId(j)}`, label: `calc · ${j.name}` })),
  ];
  // any byte the fingerprint binds changes the candidate — shown output and old approval retire
  const editCode = (v) => { setCode(v); setRanFp(null); };
  const editLang = (v) => {
    setLang(v);
    setCode((old) => (old === CODE_HINT || old === CODE_HINT_JS)
      ? (v === "javascript" ? CODE_HINT_JS : CODE_HINT) : old);
    setRanFp(null);
  };
  const toggle = (v) => {
    setInputs((s) => (s.includes(v) ? s.filter((x) => x !== v) : [...s, v]));
    setRanFp(null);
  };
  const toggleDef = (v) => {
    setDefsSel((s) => (s.includes(v) ? s.filter((x) => x !== v) : [...s, v]));
    setRanFp(null);
  };
  const approveRun = async () => {
    setPhase("run");
    setMsg(lang === "javascript"
      ? "validating these bytes — then one bounded run inside the node realm…"
      : "validating these bytes — then one bounded run inside the jail…");
    let j;
    try {
      const r = await fetch("/api/calcs", { method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ op: "approve_run", language: lang, code,
                               ctx: inputs.filter((x) => x.startsWith("calc:")).map((x) => x.slice(5)),
                               inputs, defs: defsSel }) });
      j = await r.json();
    } catch (e) {
      j = { ok: false, error: "could not confirm the outcome — the answer never came back and nothing was saved. Press again for one fresh bounded run." };
    }
    setRunOut(j);
    setRanFp(j.ok ? j.fingerprint : null);
    setPhase("edit");
  };
  const save = async () => {
    setPhase("run"); setMsg("sandbox-running the card once more, then saving…");
    try {
      const r = await fetch("/api/calcs", { method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ op: "save", language: lang, fingerprint: ranFp || "",
                               card: { id: card ? card.id : "", name, note, code, inputs, defs: defsSel, role: isOut ? "output" : "calc",
                                                    drafted_by: draft ? "AI assistant draft — saved by a human after review" : "" } }) });
      const j = await r.json();
      if (!r.ok) throw new Error(j.error || "server refused the card");
      setMsg("card saved — rebuilding snapshot…");
      for (let i = 0; i < 240; i++) {
        await new Promise((res) => setTimeout(res, 2000));
        const s = await (await fetch("/api/job")).json();
        if (s.state === "done") { setPhase("done"); setMsg("card live — reloading…"); setTimeout(() => location.reload(), 1200); return; }
        if (s.state === "error") { setPhase("err"); setMsg(s.message || "rebuild failed"); return; }
      }
      throw new Error("rebuild timed out");
    } catch (e) { setPhase("err"); setMsg(String(e.message || e)); }
  };
  const rv = runOut && runOut.ok ? runOut.result : null;
  return (
    <div className="cp-backdrop" onClick={phase === "run" ? undefined : onClose}>
      <div className="cp-modal wide" onClick={(e) => e.stopPropagation()}>
        <div className="cp-modalhead">
          <div><div className="cp-kicker">{isOut ? "OUTPUT" : "CALCULATE"} · {card ? (fork ? "FORK — new card from a mirror" : `EDIT ${card.id}`) : draft ? "AI ASSISTANT DRAFT — a human reviews and saves" : "ADD NEW"}</div>
            <h3>{card ? (fork ? "fork & edit card" : `edit ${isOut ? "output" : "calculation"} card`) : `add ${isOut ? "an output" : "a calculation"} card`}</h3></div>
          {phase !== "run" && <button className="cp-close" onClick={onClose} aria-label="close">✕</button>}
        </div>
        {!!draft && <div className="cp-help" style={{ marginTop: 0 }}>drafted by the AI assistant —
          the human drives the same chain anything written by hand must drive: <b>validate → approve &amp;
          run once → see the output → save</b>. Nothing is saved until you press save, and the saved
          card says who drafted it and who saved it.</div>}
        <div className="cp-modalbody">
          {phase === "run" ? <div className="cp-uploadstatus">⏳ {msg}</div> : <>
          {fork && <div className="cp-help">This card <b>mirrors analysis.py in git</b> — the mirror itself never changes, so your edit is saved as a <b>new calculation card</b>. Run it once; the <b>uses checker</b> and sandbox gate the save; on save the whole pipeline rebuilds.</div>}
          <p className="cp-plain">Small modular pieces: one card = one step. A card may take input files
            or the <b>result of another card</b> — break big calculations into a chain. Nothing runs on a
            keystroke: press <b>approve &amp; run once</b> and the engine validates the exact bytes, grants
            one approval, runs ONCE inside its sandbox, and <b>consumes</b> that approval — the output you
            see is bound to those bytes, and editing anything retires both. Only after a successful run
            can the card be <b>saved</b>; the uses checker refuses undeclared uses at every step.</p>
          <h4>name</h4>
          <input className="cp-input" style={{ width: "min(420px, 92%)" }} value={name}
                 placeholder="e.g. mean expected SDR by year" onChange={(e) => setName(e.target.value)} />
          <h4>what it does — my understanding (editable note)</h4>
          <textarea className="cp-noteedit" rows={2} value={note} placeholder="plain-words gloss for the card…"
                    onChange={(e) => setNote(e.target.value)} />
          <h4>uses — declare everything your code touches (inputs, other cards)</h4>
          <div className="cp-dimgroup">
            {pool.map((p) => (
              <button key={p.v} className={`cp-chip${inputs.includes(p.v) ? " on" : ""}`}
                      onClick={() => toggle(p.v)}>{p.label}</button>
            ))}
            {!pool.length && <span className="cp-ovia">none available</span>}
          </div>
          <h4>definitions this card implements (ctx.defs)</h4>
          <div className="cp-dimgroup">
            {(defs || []).map((p) => (
              <button key={p.id} className={`cp-chip${defsSel.includes(p.id) ? " on" : ""}`}
                      onClick={() => toggleDef(p.id)}>
                ⚖ {p.name}
              </button>
            ))}
            {!(defs || []).length && <span className="cp-ovia">none in the registry yet — add one first</span>}
          </div>
          <h4>card language — it runs on the engine, never in this browser</h4>
          <div className="cp-dimgroup">
            <button className={`cp-chip${lang === "python" ? " on" : ""}`} onClick={() => editLang("python")}>python · confined jail</button>
            <button className={`cp-chip${lang === "javascript" ? " on" : ""}`} onClick={() => editLang("javascript")}>javascript · node realm under a wall clock</button>
          </div>
          <h4>{lang === "javascript" ? "javascript" : "python"} — define run(ctx)</h4>
          <textarea className="cp-code cp-codeedit" rows={12} spellCheck={false} value={code}
                    onChange={(e) => editCode(e.target.value)} />
          {runOut && ranFp ? (
            <><h4>sandbox result — one bounded run, approval consumed</h4>
              <p className="cp-ovia">{(runOut.stages || []).join("  →  ")}</p>
              {rv && rv.cols ? <PreviewTable data={{ cols: rv.cols.map(String), rows: rv.rows.slice(0, 8) }} />
                              : rv && rv.svg != null ? <EngineFigure svg={rv.svg} />
                              : <pre className="cp-code">{JSON.stringify(rv, null, 1).slice(0, 800)}</pre>}
              <p className="cp-ovia">figures above belong to bytes <b>{runOut.fingerprint_short}</b> —
                this approval cannot be replayed; edit anything and both the approval and this output retire.</p></>
          ) : runOut && runOut.ok ? (
            <p className="cp-help">these bytes changed since the run you saw — the output retired with its approval. Approve &amp; run once again for one fresh bounded run.</p>
          ) : runOut ? (
            <><h4>nothing ran</h4><pre className="cp-code cp-codeerr">{runOut.error}</pre>
              {runOut.check && runOut.check.length ? (
                <pre className="cp-code cp-codeerr">{runOut.check.join("\n")}</pre>) : null}
              {(runOut.stages || []).length ? <p className="cp-ovia">{(runOut.stages || []).join("  →  ")}</p> : null}</>
          ) : <p className="cp-help">draft — nothing has run yet. Saving opens only after one approved run shows you the output.</p>}
          <div className="cp-modalfoot">
            <button className="cp-btn ghost" onClick={onClose}>discard</button>
            <button className="cp-btn ghost" disabled={!code || !!ranFp} onClick={approveRun}>
              {ranFp ? "✓ ran once" : "▶ approve & run once"}</button>
            <button className="cp-btn primary" disabled={!name || !code || !ranFp} onClick={save}>save card ▸</button>
          </div>
          </>}
          {phase === "done" && <div className="cp-uploadstatus ok">✓ {msg}</div>}
          {phase === "err" && (<><div className="cp-uploadstatus err">✕ {msg}</div>
            <div className="cp-modalfoot"><button className="cp-btn ghost" onClick={onClose}>close</button></div></>)}
        </div>
      </div>
    </div>
  );
}

// ── definitions: the central registry, one entry per concept ──────────
function DefCard({ d, onOpen }) {
  return (
    <button className="cp-card" onClick={() => onOpen({ type: "def", item: d })}><Glyph g="law" className="cp-glyph" />
      <div className="cp-cardtop"><span className="cp-defmark">⚖</span><span className="cp-ref">{d.id} · v{d.version}</span></div>
      <div className="cp-name">{d.name}</div>
      <div className="cp-plain">{d.statement.split(".")[0]}.</div>
      <div className="cp-defrow">
        {(d.used_by || []).length ? <span className="cp-otab">used by {d.used_by.length} card{(d.used_by.length > 1 ? "s" : "")}</span>
                                  : <span className="cp-ovia">nothing references it yet</span>}
      </div>
      <span className="cp-cta">the definition ▸</span>
    </button>
  );
}

function DefChips({ ids, defsById, onOpen }) {
  const list = (ids || []).map((id) => defsById[id]).filter(Boolean);
  if (!list.length) return null;
  return (
    <div className="cp-defs">
      <span className="cp-defslabel">⚖ laws it follows</span>
      {list.map((d) => <button key={d.id} className="cp-defchip" onClick={() => onOpen(d)}>⚖ {d.name}</button>)}
    </div>
  );
}

function DefEditor({ d, onSave, ro }) {
  const [name, setName] = useState(d.name);
  const [statement, setStatement] = useState(d.statement);
  const [formula, setFormula] = useState(d.formula);
  const [where, setWhere] = useState(d.where);
  const [state, setState] = useState("");
  const dirty = name !== d.name || statement !== d.statement || formula !== d.formula || where !== d.where;
  const save = async () => {
    const id = d.id || name.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "").slice(0, 24);
    const saved = await onSave({ id, name, statement, formula, where, version: d.version || 0 });
    setState(saved ? "saved ✓" : "save failed");
    setTimeout(() => setState(""), 2200);
  };
  if (ro) {
    // the frozen engine read: the same card, the same words, no cursor anywhere (owner 2026-12-15)
    return (
      <div className="cp-notewrap">
        <div className="cp-defstatic"><b>{d.name}</b></div>
        <p className="cp-plain">{d.statement}</p>
        <h4>the formula — the one authoritative form</h4>
        <pre className="cp-code">{d.formula || "— no formula printed —"}</pre>
        {d.where ? <><h4>where this was measured / established</h4><p className="cp-plain">{d.where}</p></> : null}
        <div className="cp-help">this is a read of the <b>live engine</b> — nothing here can be edited. Editing happens on the Engine page’s own cards.</div>
      </div>
    );
  }
  return (
    <div className="cp-notewrap">
      <input className="cp-notetitle" value={name} placeholder="name the concept…"
             onChange={(e) => setName(e.target.value)} />
      <textarea className="cp-noteedit" rows={4} value={statement} placeholder="plain-words statement of what it means…"
                onChange={(e) => setStatement(e.target.value)} />
      <h4>the formula — the one authoritative form</h4>
      <textarea className="cp-code cp-codeedit" rows={3} spellCheck={false} value={formula}
                placeholder="excess = observed − expected" onChange={(e) => setFormula(e.target.value)} />
      <h4>where this was measured / established</h4>
      <input className="cp-input" style={{ width: "100%", boxSizing: "border-box" }} value={where}
             placeholder="e.g. Analysis ▸ Analysis row 23; verify.py identity check"
             onChange={(e) => setWhere(e.target.value)} />
      <div className="cp-noterow">
        <button className="cp-btn ghost" onClick={save} disabled={!dirty || !name}>save definition</button>
        {state ? <span className={`cp-uploadstatus ${state === "saved ✓" ? "ok" : "err"}`}>{state}</span> : null}
      </div>
    </div>
  );
}

// ── the rows a card reads, and the frame it publishes ───────────────────
// Every row here is bytes the engine exported at the last rebuild. The page slices rows for
// reading and adds nothing: a card that publishes no frame gets no frame (D-079, D-031).
function findCard(c, id) {
  return (c.jobs || []).find((x) => x.id === id) || (c.outputs || []).find((x) => x.id === id)
    || (c.inputs || []).find((x) => x.id === id) || (c.defs || []).find((x) => x.id === id) || null;
}

function frameOf(c, card, depth = 0) {
  if (!card) return null;
  const grids = c.grids || {};
  const g = card.gridKey && grids[card.gridKey];
  if (g) return { kind: "grid", cols: g.cols || [], rows: g.rows || [], total: g.total || `${(g.rows || []).length}`,
    where: `${g.tab} — published by the run`, keys: [card.gridKey] };
  const sheet = (card.sheets || []).find((k) => grids[k]);
  if (sheet) {
    const sg = grids[sheet]; const head = (sg.rows || [])[0] || [];
    return { kind: "grid", cols: head.map((v) => String(v == null ? "" : v)), rows: (sg.rows || []).slice(1),
      total: `${((sg.rows || []).length - 1).toLocaleString()}`, where: `${sg.file} ▸ ${sg.tab}`, keys: card.sheets };
  }
  const pv = (card.preview || {}).data;
  if ((card.preview || {}).figure) {
    return { kind: "figure", figure: card.preview.figure, cols: [], rows: [], total: "1",
      shown: null, where: "drawn by this card at this build", keys: null };
  }
  if (card.figure) {
    return { kind: "figure", figure: card.figure, cols: [], rows: [], total: "1",
      shown: null, where: "drawn by this card at this build", keys: null };
  }
  if (pv && (pv.rows || []).length) {
    const whole = /([\d,]+) rows/.exec((card.preview || {}).title || "");
    return { kind: "peek", cols: pv.cols || [], rows: pv.rows, total: whole ? whole[1] : `${pv.rows.length}`,
      shown: `${pv.rows.length}`, where: "a peek this build publishes", keys: null };
  }
  // a thin output pointer (e.g. "A/E by benefit") holds no bytes itself — the bytes sit on the
  // card that computed it. Follow its own up-list one hop at a time; still only engine bytes.
  if (depth < 3) {
    for (const id of (card.up1 && card.up1.length ? card.up1 : card.up || [])) {
      const anc = findCard(c, id);
      const f = anc && anc.id !== card.id ? frameOf(c, anc, depth + 1) : null;
      if (f) return { ...f, via: card.name };
    }
  }
  return null;
}

// An engine-drawn picture. A card may return {"svg": "<svg …</svg>"} — every coordinate
// inside it was computed engine-side (python jail or node realm); this page only places the
// bytes. Anything that is not plain static SVG is refused before it is placed: no script or
// interactive elements, no event handlers, no javascript:/data navigation, bounded size.
const SVG_MAX = 204800;
export function svgPlain(s) {
  return typeof s === "string" && s.length > 0 && s.length <= SVG_MAX
    && /^\s*<svg[\s>]/i.test(s)
    && !/<\s*\/?\s*(script|iframe|object|embed|link|foreignObject|animate|set)\b/i.test(s)
    && !/\son[a-z]+\s*=/i.test(s)
    && !/(?:xlink:)?href\s*=\s*["']?\s*(?:javascript|data):/i.test(s);
}
export function EngineFigure({ svg, caption }) {
  if (!svgPlain(svg)) {
    return <pre className="cp-code cp-codeerr">this card offered a picture that is not plain static SVG — it is refused and not placed on the page</pre>;
  }
  return (
    <figure className="cp-fig" style={{ margin: "0 0 .7rem" }}>
      <span style={{ display: "block", maxWidth: 460 }} dangerouslySetInnerHTML={{ __html: svg }} />
      <figcaption className="cp-figcap cp-ovia">{caption
        || "drawn by the engine — every coordinate here was computed engine-side; this page only placed it"}</figcaption>
    </figure>
  );
}

function FramePeek({ f, name, onOpen, openLabel }) {
  const shown = f.rows.slice(0, 4);
  const count = f.shown && f.shown !== f.total ? `first ${f.shown} of ${f.total} rows` : `${f.total} rows`;
  return (
    <figure className="fp-peek">
      <figcaption>
        <b>{name}</b>
        <span className="fp-count">{count} · {f.cols.length} columns · {f.where}</span>
        <button className="cp-chip" onClick={onOpen}>{openLabel}</button>
      </figcaption>
      <div className="fp-scroll">
        <table className="fp-mini">
          <thead><tr>{f.cols.map((cn, i) => <th key={i}>{String(cn)}</th>)}</tr></thead>
          <tbody>
            {shown.map((r, ri) => (
              <tr key={ri}>{f.cols.map((_, ci) => {
                const v = r[ci];
                return <td key={ci} className={typeof v === "number" ? "num" : ""}>{v == null ? "" : String(v)}</td>;
              })}</tr>
            ))}
          </tbody>
        </table>
      </div>
    </figure>
  );
}

function FramePeeks({ c, item, onFrame, onOpen }) {
  const nb = ((c.graph || {}).neighbourhood || {})[item.id] || {};
  const ins = (nb.up1 || []).map((id) => findCard(c, id)).filter(Boolean)
    .map((card) => ({ card, f: frameOf(c, card) })).filter((x) => x.f);
  const own = frameOf(c, item);
  if (!ins.length && !own) return null;
  return (
    <section className="fp-section">
      {ins.length > 0 && (<>
        <h4>The rows going in — every column, the first four rows</h4>
        {ins.map(({ card, f }) => (
          <FramePeek key={card.id} f={f} name={card.name}
            openLabel={f.keys ? "open the whole frame" : "open that card"}
            onOpen={() => (f.keys ? onFrame(card) : onOpen(card))} />
        ))}
      </>)}
      {own && (<>
        <h4>The frame this card publishes</h4>
        <FramePeek f={own} name={item.name}
          openLabel={own.keys ? "open the whole frame" : "see every row this build publishes"}
          onOpen={() => onFrame(item)} />
      </>)}
      <div className="fp-note">every row above is a value the engine exported at this build — the page slices rows to read, it never computes one.</div>
    </section>
  );
}

// ── Excel-style sheet viewer (full grid of a source tab) ──────────────
function colName(i) { let s = ""; i += 1; while (i > 0) { const m = (i - 1) % 26; s = String.fromCharCode(65 + m) + s; i = Math.floor((i - 1) / 26); } return s; }

function SheetViewer({ grids, keys, full }) {
  const [k, setK] = useState(keys[0]);
  const g = grids[k];
  const named = g.cols && g.cols.length ? g.cols : null;      // a frame the run published, not a workbook tab
  const maxCols = useMemo(() => Math.max(0, ...g.rows.map((r) => r.length)), [g]);
  const cell = (v) => v == null ? "" : String(v);
  return (
    <div className="cp-sheetwrap">
      {keys.length > 1 && (
        <div className="cp-dimgroup" style={{ marginBottom: ".4rem" }}>
          {keys.map((kk) => (
            <button key={kk} className={`cp-chip${kk === k ? " on" : ""}`} onClick={() => setK(kk)}>
              {kk.split("/")[1]}
            </button>
          ))}
        </div>
      )}
      <div className={`cp-sheet${full ? " full" : ""}`}>
        <table className="cp-xl">
          <thead><tr>
            <th className="rowh">▫</th>
            {named
              ? named.map((n, i) => <th key={i}>{String(n)}</th>)
              : Array.from({ length: maxCols }, (_, c) => <th key={c}>{colName(c)}</th>)}
          </tr></thead>
          <tbody>
            {g.rows.map((r, i) => (
              <tr key={i}>
                <th className="rowh">{i + 1}</th>
                {Array.from({ length: maxCols }, (_, c) => {
                  const v = r[c];
                  return <td key={c} className={typeof v === "number" ? "num" : ""}>{cell(v)}</td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="cp-help">
        {named
          ? `${g.rows.length.toLocaleString()} rows × ${named.length} columns — ${g.tab}, every value as the run produced it${g.total && g.total !== String(g.rows.length) ? ` · ${g.shown} of ${g.total} rows published in this build` : ""}`
          : `${g.rows.length} rows × ${maxCols} cols — ${g.file} ▸ ${g.tab}, every value exactly as Excel last calculated it`}
      </div>
    </div>
  );
}

// ── pivot engine (client-side, over the bundled fact tables) ──────────
function weeklySource(fact) {
  return {
    dims: [
      { id: "year", label: "year", get: (r) => String(r[0]), filterable: true },
      { id: "quarter", label: "quarter", get: (r) => "Q" + Math.min(4, Math.ceil(r[1] / 13)), filterable: true },
      { id: "cause", label: "cause", get: (r) => fact.causes[r[2]], filterable: true },
      { id: "week", label: "week", get: (r) => `${r[0]}-W${String(r[1]).padStart(2, "0")}`, filterable: false },
    ],
    measures: [
      { id: "claims", label: "claims", get: (r) => r[3] },
    ],
    rows: fact.rows,
  };
}
function agesexSource(fact) {
  return {
    dims: [
      { id: "sex", label: "sex", get: (r) => fact.sexes[r[0]], filterable: true },
      { id: "age", label: "age", get: (r) => fact.ages[r[1]], filterable: true },
      { id: "month", label: "month", get: (r) => String(fact.weeks[r[2]]).slice(0, 7), filterable: true },
      { id: "week", label: "week", get: (r) => String(fact.weeks[r[2]]), filterable: false },
    ],
    measures: [{ id: "count", label: "claims", get: (r) => r[3] }],
    rows: fact.rows,
  };
}
function monthlySource(fact) {
  return {
    dims: [
      { id: "year", label: "year", get: (r) => String(r[1]).slice(0, 4), filterable: true },
      { id: "cause", label: "cause", get: (r) => r[0], filterable: true },
      { id: "month", label: "month", get: (r) => String(r[1]), filterable: true },
    ],
    measures: [
      { id: "actual", label: "actual", get: (r) => r[2] },
      { id: "predicted", label: "predicted", get: (r) => r[3] },
      { id: "excess", label: "excess", get: (r) => r[4] },
    ],
    rows: fact.rows,
  };
}

function Pivot({ facts, dataset, meta }) {
  const src = dataset === "agesex" ? agesexSource(facts.agesex)
            : dataset === "monthly" ? monthlySource(facts.monthly)
            : weeklySource(facts.weekly);
  const [dims, setDims] = useState(() => dataset === "monthly" ? ["cause"]
                                        : dataset === "agesex" ? ["sex", "age"]
                                        : ["year", "cause"]);
  const [filters, setFilters] = useState({});
  const [saved, setSaved] = useState(() => {
    try { return JSON.parse(localStorage.getItem("cp.saved") || "[]").filter((v) => v.dataset === dataset); }
    catch { return []; }
  });
  const [viewName, setViewName] = useState("");

  const optionsFor = (dim) => {
    const s = new Set();
    for (const r of src.rows) s.add(dim.get(r));
    return [...s].sort();
  };

  const result = useMemo(() => {
    const active = dims.map((id) => src.dims.find((d) => d.id === id)).filter(Boolean);
    const filt = Object.entries(filters).filter(([, v]) => v && v !== "All")
      .map(([id, v]) => [src.dims.find((d) => d.id === id), v]).filter(([d]) => d);
    const map = new Map();
    let kept = 0, total = 0;
    for (const r of src.rows) {
      total++;
      if (filt.some(([d, v]) => d.get(r) !== v)) continue;
      kept++;
      const key = active.map((d) => d.get(r)).join("│") || "Σ";
      let acc = map.get(key);
      if (!acc) { acc = { key, n: 0, vals: src.measures.map(() => null) }; map.set(key, acc); }
      acc.n++;
      src.measures.forEach((m, mi) => {
        const v = m.get(r);
        if (v != null) acc.vals[mi] = (acc.vals[mi] ?? 0) + v;
      });
    }
    const rows = [...map.values()]
      .sort((a, b) => (b.vals[0] ?? -1) - (a.vals[0] ?? -1))
      .map((a) => ({ key: a.key, vals: a.vals.map((v) => v == null ? null : Math.round(v * 100) / 100) }));
    return { active, rows, kept, total };
  }, [dims, filters, dataset]);

  const toggleDim = (id) => setDims((d) => d.includes(id) ? d.filter((x) => x !== id) : [...d, id]);
  const saveView = () => {
    const v = { name: viewName || `${dims.join("+")}`, dataset, dims, filters };
    const list = [...saved, v].slice(-12);
    setSaved(list);
    try { localStorage.setItem("cp.saved", JSON.stringify(JSON.parse(localStorage.getItem("cp.saved") || "[]").concat([v]).slice(-24))); } catch { /* full */ }
    setViewName("");
  };
  const loadView = (v) => { setDims(v.dims); setFilters(v.filters || {}); };

  const shown = result.rows.slice(0, 150);
  const totals = src.measures.map((_, mi) => result.rows.reduce((s, r) => s + (r.vals[mi] ?? 0), 0));
  const note = dataset === "monthly"
    ? "note: cause list includes the AllCauses and RespSub subtotal rows — filter a cause for clean per-cause sums"
    : null;

  return (
    <div className="cp-pivot">
      <div className="cp-pivotbar">
        <div className="cp-dimgroup">
          <label>group by</label>
          {src.dims.map((d) => (
            <button key={d.id} className={`cp-chip${dims.includes(d.id) ? " on" : ""}`}
                    onClick={() => toggleDim(d.id)}>{d.label}</button>
          ))}
        </div>
        <div className="cp-dimgroup">
          <label>filter</label>
          {src.dims.filter((d) => d.filterable).map((d) => {
            const opts = ["All", ...optionsFor(d)];
            return (
              <select key={d.id} className="cp-select" value={filters[d.id] || "All"}
                      onChange={(e) => setFilters((f) => ({ ...f, [d.id]: e.target.value }))}>
                {opts.map((o) => <option key={o} value={o}>{d.label}: {o}</option>)}
              </select>
            );
          })}
        </div>
      </div>

      <div className="cp-tablewrap">
        <table className="om-table cp-table">
          <thead><tr>
            {result.active.map((d) => <th key={d.id}>{d.label}</th>)}
            {src.measures.map((m) => <th key={m.id} className="num">{m.label}</th>)}
          </tr></thead>
          <tbody>
            {shown.map((r) => {
              const parts = r.key.split("│");
              return <tr key={r.key}>
                {result.active.map((d, i) => <td key={d.id}>{parts[i]}</td>)}
                {r.vals.map((v, i) => <td key={i} className="num">{fmtNum(v)}</td>)}
              </tr>;
            })}
          </tbody>
          <tfoot><tr>
            <td colSpan={result.active.length || 1}><b>Σ {result.kept.toLocaleString()} of {result.total.toLocaleString()} rows</b></td>
            {totals.map((v, i) => <td key={i} className="num"><b>{fmtNum(Math.round(v))}</b></td>)}
          </tr></tfoot>
        </table>
        {result.rows.length > 150 ? <div className="cp-help">showing top 150 groups</div> : null}
        {note ? <div className="cp-help">{note}</div> : null}
      </div>

      <div className="cp-savebar">
        <input className="cp-input" placeholder="name this view…" value={viewName}
               onChange={(e) => setViewName(e.target.value)} />
        <button className="cp-btn" onClick={saveView}>+ keep it</button>
        {saved.map((v, i) => (
          <button key={i} className="cp-chip saved" onClick={() => loadView(v)} title="reload view">🗂 {v.name}</button>
        ))}
      </div>
    </div>
  );
}

// ── the page ──────────────────────────────────────────────────────────
// ── Overview map, its own tab ───────────────────────────────────────────────
// Decks retired from the React app on 2026-12-06 (owner call; Streamlit keeps
// its full set). Their answer routes no longer exist, so a double-click on one
// of their nodes must NOT change the hash — App would silently fall back to
// this map and the gesture would look broken. The node says so instead.
const RETIRED_DECK_VIEWS = new Set(["cuts", "cases", "lab", "mid", "proof", "mirror"]);
// Views this React build does not render at all. A card may still name one; routing there is a
// 404, so the card answers in place: verification's result is the status dots on every card.
const DEAD_VIEWS = new Set(["verification"]);
const deadWhere = (v) => DEAD_VIEWS.has(v)
  ? "its results show as the green status dot on every card here, and on the story’s Run frame"
  : "its content is on the Story flow and in the Pivot lab";

// prefill a CalcDialog as a FORK of a mirror card (mirrors stay untouched in git)
const forkPrefill = (it, notes) => {
  if (!it) return null;
  const fig = it.origin && String(it.origin.file || "").includes("figures.py");
  const fn = ((it.origin && it.origin.tab) || "").replace(/\(\).*$/, "").trim();
  const wrapped = fig || /\brun\s*\(/.test(it.code || "");
  const code = fig ? `def run(ctx):\n    # your own version of this output — starts clean, edit freely\n    # ctx["load"] audited loaders · ctx["cards"] declared card results · ctx["defs"] registry\n    return { "edit me": "then hit run & check" }\n`
    : wrapped ? it.code
    : `def run(ctx):\n    # fork of the mirror card — calls the audited function; edit freely\n    return ctx["load"].${fn || "weekly_sdr"}()\n`;
  return {
    id: "", name: it.name + " (edited)", role: fig ? "output" : it.role,
    note: normNote(notes[it.id]).t || (it.ego && it.ego.does) || "",
    code, defs: it.defs || [],
    inputs: [
      ...(it.uses || []).filter((u) => u.kind === "input").map((u) => "input:" + u.ref),
      ...(it.uses || []).filter((u) => u.kind === "calc" && /^c[a-z0-9]+$/.test(u.ref)).map((u) => "calc:" + u.ref),
      // re-running the mirror function means declaring that card (one-hop rule).
      // declare it by its REGISTRY id — the checker matches the function name,
      // not the story job id (weekly-baseline vs weekly_sdr alias split)
      ...(!wrapped && (fn || it.id) ? [`calc:${fn || String(it.id).replace(/^fp-/, "")}`] : []),
    ],
  };
};

export function ControlPage({ bundle, hash, setHash, frozen }) {
  // frozen (the story's Calculations frame): render the engine exactly as these bytes
  // saved it — no writes, no route jumps. Nothing here can change what it shows.
  // The frozen read now carries BOTH views (owner 2026-12-17): the map is the record's own
  // graph bytes — the Calculations tab is an exact copy of the engine as it ran, map included.
  const go = frozen ? () => {} : setHash;
  const [fview, setFview] = useState("cards");   // frozen reads have no hash; the view is local
  // the one stamp every surface here repeats: what the published run says (D-677)
  const stamp = (bundle && bundle.meta && bundle.meta.generated) || null;
  const c = bundle.control;
  const [modal, setModal] = useState(null);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [calcDlg, setCalcDlg] = useState(null);
  const [defEdits, setDefEdits] = useState({});
  const { byId: cardsById } = useMemo(() => indexCards(c), [c]);
  const defsById = useMemo(() => {
    const m = {};
    (c.defs || []).forEach((d) => { m[d.id] = d; });
    Object.assign(m, defEdits);
    return m;
  }, [c.defs, defEdits]);
  const saveDef = async (d) => {
    try {
      const r = await fetch("/api/defs", { method: "POST", headers: { "content-type": "application/json" },
                                          body: JSON.stringify({ def: d }) });
      if (!r.ok) return null;
      const j = await r.json();
      setDefEdits((m) => ({ ...m, [j.def.id]: j.def }));
      return j.def;
    } catch (e) { return null; }
  };
  const [apiUp, setApiUp] = useState(false);
  useEffect(() => {
    if (frozen) return;                 // a read of saved bytes has no write end to find
    let live = true;
    fetch("/api/job").then((r) => live && setApiUp(r.ok)).catch(() => live && setApiUp(false));
    return () => { live = false; };
  }, [frozen]);
  // Deep-link entry (redesign lab, or the Engine map): openNode(id) opens
  // exactly the detail a click on this page would open.
  const openNode = (id) => {
    if (!id) return;
    const i = id.indexOf(":");
    if (i < 0) {
      // a bare id from a story section's "generated by" jump: resolve it against every band
      const o = (c.outputs || []).find((x) => x.id === id);
      if (o) { openNode(`out:${id}`); return; }
      const j = (c.jobs || []).find((x) => x.id === id);
      if (j) { setModal({ type: "job", item: j }); return; }
      const ins = (c.inputs || []).find((x) => x.id === id);
      if (ins) { setModal({ type: "input", item: ins }); return; }
      // code and word cards print through the same modal as any other card (lane sections,
      // the assistant band) — a deep link must reach them too, or the figure's provenance
      // chip silently goes nowhere
      const wd = (c.words || []).find((x) => x.id === id);
      if (wd) { setModal({ type: "word", item: wd }); return; }
      if (defsById[id]) { setModal({ type: "def", item: defsById[id] }); return; }
      return;
    }
    const kind = id.slice(0, i), ref = id.slice(i + 1);
    if (kind === "job") { const it = (c.jobs || []).find((j) => j.id === ref); if (it) setModal({ type: "job", item: it }); }
    else if (kind === "out") {
      const it = (c.outputs || []).find((o) => o.id === ref);
      if (it && it.custom) setModal({ type: "job", item: it });
      else if (it && it.figure) setModal({ type: "figure", item: it });
      else if (it) (frozen || DEAD_VIEWS.has(it.view) || RETIRED_DECK_VIEWS.has(it.view))
        ? setStaticOut(it) : setHash(it.view === "pivot" ? `control/pivot/${it.dataset || "weekly"}` : it.view);
    }
    else if (kind === "in") { const it = (c.inputs || []).find((x) => x.id === ref); if (it) setModal({ type: "input", item: it }); }
    else if (kind === "def") { const it = defsById[ref]; if (it) setModal({ type: "def", item: it }); }
    else if (kind === "new" && !frozen && (ref === "calc" || ref === "output")) {
      // the assistant's draft arrives through sessionStorage: one reading, then it is gone
      let draft = null;
      try {
        const raw = sessionStorage.getItem("om.draft");
        if (raw) { sessionStorage.removeItem("om.draft"); const d = JSON.parse(raw); if (d && d.code) draft = { code: String(d.code), role: ref }; }
      } catch (e) { /* fresh tab */ }
      setCalcDlg({ out: ref === "output", draft });
    }
  };
  useEffect(() => {
    const open = () => {
      const id = window.__LAB_OPEN;
      if (!id) return;
      window.__LAB_OPEN = null;
      openNode(id);
    };
    open();
    window.addEventListener("lab-open", open);
    return () => window.removeEventListener("lab-open", open);
  }, [c, defsById]);
  const [notes, setNotes] = useState(() => {
    const base = {};
    [...c.inputs, ...(c.jobs || [])].forEach((i) => {
      const t = i.noteTitle && i.noteTitle !== "comments & description" ? i.noteTitle : "";
      if (i.note || t) base[i.id] = { t, b: i.note || "" };
    });
    try { Object.assign(base, JSON.parse(localStorage.getItem("cpnotes") || "{}")); } catch (e) { /* fresh */ }
    return base;
  });
  useEffect(() => {
    if (!apiUp) return;
    fetch("/api/notes").then((r) => (r.ok ? r.json() : {}))
      .then((j) => setNotes((n) => ({ ...n, ...j })))
      .catch(() => {});
  }, [apiUp]);
  useEffect(() => {
    if (!apiUp) return;
    fetch("/api/defs").then((r) => (r.ok ? r.json() : {}))
      .then((j) => setDefEdits((m) => ({ ...j, ...m })))
      .catch(() => {});
  }, [apiUp]);
  const saveNote = async (id, val) => {
    const next = { ...notes, [id]: val };
    setNotes(next);
    try { localStorage.setItem("cpnotes", JSON.stringify(next)); } catch (e) { /* private mode */ }
    if (!apiUp) return true;  // kept in this browser only
    try {
      const r = await fetch("/api/notes", {
        method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(next),
      });
      return r.ok;
    } catch (e) { return false; }
  };
  const uploadBtn = apiUp ? (
    <button className="cp-btn ghost" onClick={() => setUploadOpen(true)}>⇪ upload new file</button>
  ) : null;
  const [staticOut, setStaticOut] = useState(null);     // frozen engine: a card that would otherwise navigate
  // A card opened from inside another card used to replace it, so the reader had to hunt for
  // the way back. The trail remembers the route, and ◂ puts it back in one click.
  const [trail, setTrail] = useState([]);
  const topTrail = trail.length ? trail[trail.length - 1] : null;
  const pushTrail = () => { if (modal) setTrail((t) => [...t, modal]); };
  const leaveModal = () => { setModal(topTrail); setTrail((t) => t.slice(0, -1)); };
  const backFromRoute = () => { setHash("control"); if (topTrail) { setModal(topTrail); setTrail(trail.slice(0, -1)); } };
  const backLabel = topTrail ? `back to ${topTrail.item.name}` : "control";
  const route = (hash || "").split("/").slice(1);
  // these hooks sit above every early return on purpose (React #300): a route switch that
  // skipped them unmounted the whole page — the blank page a card click used to cause.
  const view = frozen ? fview : (route[0] === "map" || hash === "map" ? "map" : "cards");
  const [savedPos, setSavedPos] = useState({});
  const [rebuilding, setRebuilding] = useState(false);
  useEffect(() => {
    if (view !== "map" || !apiUp) return;
    fetch("/api/layout").then((r) => (r.ok ? r.json() : { positions: {} }))
      .then((j) => setSavedPos(j.positions || {})).catch(() => {});
  }, [view, apiUp]);
  if (route[0] === "sheet") {
    const input = c.inputs.find((i) => i.id === route[1] && i.sheets?.length);
    if (input) {
      const file = c.grids[input.sheets[0]].file;
      return (
        <div className="cp-root">
          <div className="cp-head">
            <div style={{ display: "flex", gap: ".5rem", alignItems: "center" }}>
              <button className="cp-back" onClick={backFromRoute}>◂ {backLabel}</button>
              {uploadBtn}
            </div>
            <h2>{input.name} — the file itself</h2>
            <div className="cp-filelink">📄 <b>{file}</b> — every row, every column, exactly as Excel last calculated it.
              A browser can't launch Excel, so the workbook's own contents open right here.</div>
          </div>
          <SheetViewer grids={c.grids} keys={input.sheets} full />
          {uploadOpen && <UploadDialog onClose={() => setUploadOpen(false)} />}
        </div>
      );
    }
  }
  if (route[0] === "frame") {
    const card = findCard(c, route[1]);
    const f = card && frameOf(c, card);
    return (
      <div className="cp-root">
        <div className="cp-head">
          <button className="cp-back" onClick={backFromRoute}>◂ {backLabel}</button>
          <h2>{card ? card.name : route[1]} — the frame itself</h2>
          <div className="cp-filelink">📄 {f
            ? (f.kind === "figure" ? f.where
              : `${f.where} · ${f.total} rows × ${f.cols.length} columns${f.shown && f.shown !== f.total ? `, the first ${f.shown} published by this build` : ", every row as the run produced it"}`)
            : "this card publishes no frame — it computes a value or a picture, not a table."}</div>
        </div>
        {f && f.kind === "figure" ? <EngineFigure svg={f.figure} />
          : f && f.keys ? <SheetViewer grids={c.grids} keys={f.keys} full />
          : f && f.rows && f.rows.length ? <PreviewTable data={{ cols: f.cols, rows: f.rows }} />
            : <div className="cp-help">Nothing to list. Open the card to see what it did publish.</div>}
      </div>
    );
  }
  if (route[0] === "pivot") {
    return (
      <div className="cp-root">
        <div className="cp-head">
          <button className="cp-back" onClick={() => setHash("control")}>◂ control</button>
          <h2>Re-cut — {(route[1] === "byYear" || route[1] === "byyear") ? "answers by claim year" : route[1] === "pooled" ? "answers pooled · benefit × cut × level" : "claims under your cut"} </h2>
          <div className="cp-help">PivotTable grammar: group by chips, filter dropdowns, every change redraws instantly. Save the cuts you care about.</div>
        </div>
        <Pivot facts={c.facts} dataset={route[1] || "pooled"} meta={c.meta} />
      </div>
    );
  }

  const m = c.meta || {};
  // A box in a diagram is a card, so it opens the way that card opens everywhere else in this
  // page: modals for definitions, inputs and calculations; the figure modal for a chart; the
  // reader's own route for a surface like the pivot bench or the verification page (D-057).
  const openFromGraph = (item) => {
    if (!item) return;
    if (modal && modal.item.id !== item.id) pushTrail();
    setModal(null);
    if ((c.defs || []).some((d) => d.id === item.id)) setModal({ type: "def", item });
    else if ((c.inputs || []).some((i) => i.id === item.id)) setModal({ type: "input", item });
    else if ((c.jobs || []).some((j) => j.id === item.id)) setModal({ type: "job", item });
    else if (item.custom) setModal({ type: "job", item });
    else if (item.figure) setModal({ type: "figure", item });
    else if ((c.words || []).some((w) => w.id === item.id)) setModal({ type: "word", item: (c.words || []).find((w) => w.id === item.id) });
    else openOutput({ item });
  };
  // ── the engine as a canvas: drag cards, drag out a new one ────────────

  // where a card was dragged is kept on the study machine, so the arrangement is the
  // same on the phone as on the desk; python still authors every card nobody moved
  const savePositions = (body) => {
    const next = { ...savedPos };
    Object.keys(body).forEach((k) => { next[k] = body[k]; });
    setSavedPos(next);
    return fetch("/api/layout", { method: "POST", headers: { "content-type": "application/json" },
                                  body: JSON.stringify(next) }).then((r) => r.ok).catch(() => false);
  };
  // python's own places are already in this page, so putting the cards back needs no rebuild:
  // clear them here and tell the study to forget them, and the arrangement is undone on every
  // device at once. `⤢ python re-flow` stays for when the layout itself should be recomputed.
  const resetPositions = () => {
    const keep = savedPos;
    setSavedPos({});
    return fetch("/api/layout", { method: "POST", headers: { "content-type": "application/json" }, body: "{}" })
      .then((r) => { if (!r.ok) throw new Error("refused"); return true; })
      .catch(() => { setSavedPos(keep); return false; });
  };
  const reflow = () => {
    setRebuilding(true);
    const post = (url, body) => fetch(url, { method: "POST", headers: { "content-type": "application/json" },
                                             body: JSON.stringify(body) });
    const wait = () => new Promise((done) => {
      const poll = setInterval(() => {
        fetch("/api/job").then((r) => r.json())
          .then((j) => { if (j.state !== "running") { clearInterval(poll); done(); } })
          .catch(() => {});
      }, 3000);
    });
    post("/api/layout", {})
      .then((r) => { if (!r.ok) throw new Error("the study refused to clear the arrangement");
        return post("/api/rebuild", { reason: "engine map re-flowed to the python layout" }); })
      .then(wait)
      .then(() => location.reload())
      .catch(() => setRebuilding(false));
  };
  // letting go over empty canvas is how the study grows: a new card, already fed by the
  // one you dragged from, opened straight into its definition dialog
  const regOf = (card) => (card && card.card && String(card.card).includes("▸")
    ? String(card.card).split("▸").pop().trim() : String(card ? card.id : "").replace(/^fp-/, ""));
  const newCardFrom = (srcId) => {
    setModal(null);                     // letting go of a wire can also register as a click on the card it
    setRetiredOut(null);                // started from — one dialog at a time, never two stacked
    const src = srcId ? cardsById[srcId] : null;
    if (!src) { setCalcDlg({ card: null }); return; }
    const fedByFile = (c.inputs || []).some((x) => x.id === srcId);
    setCalcDlg({ card: {
      id: "", name: `${src.name} — new step`, role: "calc",
      note: `a step fed by ${src.name} — edit it, run it, save it, and the study rebuilds with the new card`,
      code: fedByFile
        ? `def run(ctx):\n    # the input file is read through the study's audited loaders\n    # ctx["load"] · ctx["cards"] · ctx["defs"] · ctx["pd"]\n    return ctx["load"].weekly_sdr()\n`
        : `def run(ctx):\n    # ctx["cards"]["${regOf(src)}"] is the frame ${src.name} just published\n    frame = ctx["cards"]["${regOf(src)}"]\n    return frame\n`,
      defs: src.defs || [],
      inputs: fedByFile ? [`input:${srcId}`] : [`calc:${regOf(src)}`],
    } });
  };
  const connectByDrag = (srcId, targetId) => {
    const t = cardsById[targetId];
    return `${(t && t.name) || targetId} declares its inputs in its own engine file — open it to see the`
      + ` USES line, or drag from ${(cardsById[srcId] || {}).name || srcId}'s dot to empty canvas to add a new card fed by it`;
  };
  const openFromCanvas = (id) => {
    if (calcDlg) return;                // a definition dialog is open; the click belongs to it
    const item = cardsById[id];
    if (item) openFromGraph(item);
  };
  const openFullFromCanvas = (id) => {
    const item = cardsById[id];
    if (!item) return;
    if (item.figure || item.custom) { openFromGraph(item); return; }   // their modal reads fine from any view
    if (item.view) {
      if (frozen || RETIRED_DECK_VIEWS.has(item.view) || DEAD_VIEWS.has(item.view))
        setStaticOut(item);   // a modal reads from any view; the old inline note hid behind the map
      else if (item.view === "pivot") setHash(`control/pivot/${item.dataset || "weekly"}`);
      else setHash(`control/frame/${item.id}`);   // same rule as openOutput (owner 2026-12-28): open what the card exported, in place
      return;
    }
    openFromGraph(item);      // a definition, input or step opens its own card
  };

  const openFrame = (card) => { if (frozen) return; pushTrail(); setModal(null); setHash(`control/frame/${card.id}`); };
  const openOutput = (arg) => {
    if (arg && arg.type === "figure") { setModal({ type: "figure", item: arg.item }); return; }
    const item = (arg && arg.item) || arg;
    if (item.custom) { setModal({ type: "job", item }); return; }
    // A frozen read of the engine has no routes to jump to — every card explains itself in place.
    if (frozen && (item.view === "pivot" || DEAD_VIEWS.has(item.view))) { setStaticOut(item); return; }
    if (frozen) { openFromGraph(item); return; }
    if (item.view === "pivot") { setHash(`control/pivot/${item.dataset || "weekly"}`); return; }
    // Output cards naming a view this build no longer has must never route the reader to a 404 —
    // say the fact in place instead (D-057).
    if (RETIRED_DECK_VIEWS.has(item.view) || DEAD_VIEWS.has(item.view)) { setStaticOut(item); return; }
    // (owner 2026-12-28, C-006: “there are still cards I cannot open such as the A/E by benefit
    // in output”): an output card that used to jump out to a story frame now opens the table
    // the engine exported FOR THAT CARD, in place — the frame page shows the real rows, and
    // the story frame it feeds is named on that page. Nothing on the shelf leaves the reader
    // somewhere they did not click.
    setHash(`control/frame/${item.id}`);
  };

  return (
    <div className="cp-root">
      <div className="cp-head cp-head-views">
        <h2>{(bundle.meta.study || {}).engineHeading || "the study’s engine"}</h2>
        <div className="cp-views" role="group" aria-label="engine view">
          <button className={`cp-chip${view === "cards" ? " on" : ""}`} onClick={() => frozen ? setFview("cards") : setHash("control")}>▤ cards</button>
          <button className={`cp-chip${view === "map" ? " on" : ""}`} onClick={() => frozen ? setFview("map") : setHash("control/map")}>⤬ map</button>
        </div>
        {frozen && <span className="stx-chip" title="the live engine shown as a read — nothing changes from this view">read-only view</span>}
      </div>
      {!frozen && <RunState />}
      {view === "map" && (
        <EngineCanvas c={c} moved={frozen ? {} : savedPos} rebuilding={!frozen && rebuilding}
                      onOpenCard={openFromCanvas} onOpenFull={openFullFromCanvas}
                      onNewCard={frozen ? () => {} : ((id) => newCardFrom(id))} onConnectCards={frozen ? () => {} : connectByDrag}
                      onMoved={frozen ? () => {} : savePositions} onReflow={frozen ? () => {} : reflow} onReset={frozen ? () => {} : resetPositions}
                      movedCount={frozen ? 0 : Object.keys(savedPos).length} placementsKnown={frozen ? true : apiUp} />
      )}
      {view === "cards" && (<>
      {(c.libraries || []).length > 0 && (
      <section className="cp-band">
        <div className="cp-bandhead" title="every Python library the engine uses is declared here, with its version — the one place libraries are declared, nowhere else"><span className="n"><Glyph g="lib" /></span><h3>Libraries</h3></div>
        <div className="cp-row">
          <LibrariesCard items={c.libraries} onOpen={() => setModal({ type: "libraries", item: { libraries: c.libraries } })} />
        </div>
      </section>
      )}
      <section className="cp-band">
        <div className="cp-bandhead" title="click any card to view the rows and run its checks"><span className="n"><Glyph g="input" /></span><h3>Inputs</h3></div>
        <div className="cp-row">
          {c.inputs.map((i) => <InputCard key={i.id} item={i} note={notes[i.id]} onOpen={setModal} />)}
          {apiUp && (
            <button className="cp-card cp-add" onClick={() => setUploadOpen(true)}>
              <div className="cp-name">＋ add new input</div>
              <div className="cp-plain">upload an xlsx / xlsm / csv — parsed by the same exporter, no model involved</div>
              <span className="cp-cta">upload ▸</span>
            </button>
          )}
        </div>
      </section>

      <section className="cp-band">
        <div className="cp-bandhead" title="every calculation card names the definitions it implements — a concept is defined exactly once, in defs/definitions.json"><span className="n"><Glyph g="law" /></span><h3>Definitions</h3></div>
        <div className="cp-row">
          {(c.defs || []).map((d) => <DefCard key={d.id} d={d} onOpen={setModal} />)}
          {apiUp && (
            <button className="cp-card cp-add" onClick={() => setModal({ type: "def", item: { id: "", name: "", statement: "", formula: "", where: "", version: 0, used_by: [] } })}>
              <div className="cp-name">＋ add definition</div>
              <div className="cp-plain">one concept, one entry — name it, state it, give the formula</div>
            </button>
          )}
        </div>
      </section>

      <section className="cp-band">
        <div className="cp-bandhead" title="every step between the inputs and the answers"><span className="n"><Glyph g="calc" /></span><h3>Calculate</h3></div>
        <div className="cp-row">
          {c.jobs.filter((j) => j.role !== "output").map((j) => <JobCard key={j.id} item={j} onOpen={setModal} />)}
          {apiUp && (
            <button className="cp-card cp-add" onClick={() => setCalcDlg({ card: null })}>
              <div className="cp-name">＋ add calculation</div>
              <div className="cp-plain">one step per card — sandboxed python or javascript, chainable off other cards</div>
            </button>
          )}
        </div>
      </section>

      <section className="cp-band">
        <div className="cp-bandhead" title="read, re-cut, and keep adding cuts"><span className="n"><Glyph g="chart" /></span><h3>Output</h3></div>
        <div className="cp-filelink">{DECK_GAP}</div>
        <div className="cp-row">
          {c.outputs.filter((o) => !o.stage || o.stage === "outputs").map((o) => <OutputCard key={o.id} item={o} onOpen={openOutput} />)}
          {c.jobs.filter((j) => j.custom && j.role === "output").map((j) => <JobCard key={j.id} item={j} onOpen={setModal} />)}
          {apiUp && (
            <button className="cp-card cp-add" onClick={() => setCalcDlg({ out: true })}>
              <div className="cp-name">＋ add an output</div>
              <div className="cp-plain">your own number or table, computed by a sandboxed card — editable like any calculation</div>
              <span className="cp-cta">create ▸</span>
            </button>
          )}
        </div>
      </section>

      {(c.inference || []).length > 0 && (
      <section className="cp-band" id="cp-inference">
        <div className="cp-bandhead" title="the method's rulings — which tests ran on these bytes, at what threshold, and what survived; every figure here was judged in python and carries its verdict"><span className="n"><Glyph g="word" /></span><h3>Inference</h3></div>
        <div className="cp-row">
          {(c.inference || []).filter((o) => !o.figure).map((o) => <OutputCard key={o.id} item={o} onOpen={openOutput} />)}
          {(c.words || []).filter((w) => w.lane === "inference").map((w) => (
            <button className="cp-card" key={w.id} onClick={() => setModal({ type: "word", item: w })}>
              <div className="cp-name">{w.name}</div>
              <div className="cp-plain">{w.plain}</div>
              <div className="cp-folder" title="the file that registers this card">📁 {w.file}</div>
              <span className="cp-cta">read the code ▸</span>
            </button>))}
        </div>
      </section>)}

      {(c.pivots || []).length > 0 && (
      <section className="cp-band" id="cp-pivots">
        <div className="cp-bandhead" title="the reader's own recuts — the one sanctioned browser lens: same exported facts, re-shaped never re-computed"><span className="n"><Glyph g="chart" /></span><h3>Pivot lab</h3></div>
        <div className="cp-row">
          {(c.pivots || []).filter((o) => !o.figure).map((o) => <OutputCard key={o.id} item={o} onOpen={openOutput} />)}
          {(c.words || []).filter((w) => w.lane === "pivots").map((w) => (
            <button className="cp-card" key={w.id} onClick={() => setModal({ type: "word", item: w })}>
              <div className="cp-name">{w.name}</div>
              <div className="cp-plain">{w.plain}</div>
              <div className="cp-folder" title="the file that registers this card">📁 {w.file}</div>
              <span className="cp-cta">read the code ▸</span>
            </button>))}
        </div>
      </section>)}

      {(c.words || []).length > 0 && (
      <section className="cp-band" id="cp-words">
        <div className="cp-bandhead" title="the cards the assistant's words are made of — its question table, its voice, the report and naming it speaks with; nothing here runs, click one to read its code"><span className="n"><Glyph g="word" /></span><h3>AI assistance</h3></div>
        <div className="cp-row">
          {(c.words || []).filter((w) => !w.lane || w.lane === "assistant").map((w) => (
            <button className="cp-card" key={w.id} onClick={() => setModal({ type: "word", item: w })}>
              <div className="cp-name">{w.name}</div>
              <div className="cp-plain">{w.plain}</div>
              <div className="cp-plain">{(w.declares || []).map((k) => `#${k}`).join("  ")}</div>
              <div className="cp-folder" title="the file that registers this card">📁 {w.file}</div>
              <span className="cp-cta">open the card ▸</span>
            </button>
          ))}
        </div>
      </section>)}

      <section className="cp-band" id="cp-schedule">
        <details className="sg-details">
          <summary>the schedule — every card, what registers it and what runs</summary>
          <ScheduleGrid c={c} />
        </details>
      </section>

      </>)}

      {staticOut && (
        <Modal wide kicker={frozen ? "ENGINE · read-only view — this view cannot change anything"
                                   : staticOut.view === "verification" ? "THE CHECKS · where they live now" : "RETIRED SURFACE · where its content lives now"}
               title={staticOut.name} onClose={() => setStaticOut(null)}>
          <p className="cp-plain">{staticOut.plain}</p>
          <h4>what feeds this, and what it feeds</h4>
          <GraphView item={staticOut} c={c} onOpen={openFromGraph} stamp={stamp} />
          <div className="cp-help">{staticOut.view === "pivot"
            ? <>Re-cutting happens on the story’s <b>Pivot lab</b> frame — same rows, same engine.{frozen
                ? " This frozen read shows the engine as the record saved it; the cut itself, with its rows, belongs to the frames above."
                : ""}</>
            : DEAD_VIEWS.has(staticOut.view)
            ? <>This build has no separate page for it — {deadWhere(staticOut.view)}. That is where the
                answer lives; nothing here can redraw it.</>
            : <>This surface was retired from this build on 2026-12-06 — it still runs in the Streamlit
                study app. Its figures and tables are reachable on the <b>Story</b> flow and in the
                <b> Pivot lab</b>, from the same engine and the same pinned files.</>}</div>
        </Modal>
      )}
      {modal?.type === "libraries" && (
        <Modal wide kicker="LIBRARIES · the one place libraries are declared" title="Libraries — what this study stands on"
               onClose={leaveModal}
               back={topTrail && { label: `back to ${topTrail.item.name}`, onClick: leaveModal }}>
          <p className="cp-plain">Every Python library this engine uses, with the version it records and the version
            actually installed. A drift between the two is shown, not hidden. This is the import allowlist — nothing
            outside it may be imported.</p>
          <div className="cp-liblist">
            {(modal.item.libraries || []).map((l) => <LibraryRow key={l.id} item={l} editable={apiUp && !frozen} />)}
          </div>
          {apiUp && !frozen && <LibAddForm />}
        </Modal>
      )}

      {modal?.type === "input" && (
        <Modal wide kicker={`INPUT · ${modal.item.source}`} title={modal.item.name} onClose={leaveModal}
                  back={topTrail && { label: `back to ${topTrail.item.name}`, onClick: leaveModal }}>
          <OriginBlock origin={modal.item.origin} />
          <p className="cp-plain">{modal.item.plain}</p>
          <div className="cp-stats">
            {(modal.item.stats || []).map((s) => <span key={s.k} className="cp-stat">{s.k} <b>{s.v}</b></span>)}
          </div>
          <h4>{normNote(notes[modal.item.id]).t || "comments & description"}</h4>
          <NoteEditor note={notes[modal.item.id]} onSave={(v) => saveNote(modal.item.id, v)}/>
          <h4>checks</h4>
          <ul className="cp-checks">
            {modal.item.checks.map((ck) => (
              <li key={ck.label}><Dot state={ck.state} /> {ck.label}</li>
            ))}
          </ul>
          {modal.item.sheets?.length || apiUp ? (
            <div className="cp-modalfoot">
              {uploadBtn}
              {modal.item.sheets?.length && (<>
                <button className="cp-btn ghost"
                        onClick={() => window.open(`${location.pathname}#/control/sheet/${modal.item.id}`, "_blank")}>
                  open in new browser tab ↗
                </button>
                <button className="cp-btn primary"
                        onClick={() => { pushTrail(); setHash(`control/sheet/${modal.item.id}`); setModal(null); }}>
                  open the file ▸ full window
                </button>
              </>)}
            </div>
          ) : null}
          <div className="cp-help">Loading or replacing a drop happens in the source system; this page always shows the snapshot the checks passed against — <b>{bundle.meta.generated}</b>.</div>
          <h4>what is computed from this</h4>
          <GraphView item={modal.item} c={c} onOpen={openFromGraph} stamp={stamp} />
          {!frozen && <FramePeeks c={c} item={modal.item} onFrame={openFrame} onOpen={openFromGraph} />}
        </Modal>
      )}

      {modal?.type === "job" && (
        <Modal wide kicker={`CALCULATE · ${modal.item.origin ? modal.item.origin.tab : "mirror"}`}
               title={modal.item.name} onClose={leaveModal}
                  back={topTrail && { label: `back to ${topTrail.item.name}`, onClick: leaveModal }}>
          <OriginBlock origin={modal.item.origin} />
          <DefChips ids={modal.item.defs} defsById={defsById} onOpen={(d) => setModal({ type: "def", item: d })}/>
          <h4>{normNote(notes[modal.item.id]).t || modal.item.noteTitle || "what this calculation does — my understanding"}</h4>
          <NoteEditor note={notes[modal.item.id]} onSave={(v) => saveNote(modal.item.id, v)}/>
          <h4>what feeds this, and what it feeds</h4>
          <GraphView item={modal.item} c={c} onOpen={openFromGraph} stamp={stamp} />
          {!frozen && <FramePeeks c={c} item={modal.item} onFrame={openFrame} onOpen={openFromGraph} /> }
          {(modal.item.code || (c.sources || {})[modal.item.srcId]) ? (
            <>
              {modal.item.uses ? <UsesLine item={modal.item} c={c} defsById={defsById} onOpen={setModal}/> : null}
              {(c.sources || {})[modal.item.srcId] ? <>
                <h4>the function that computes this — edit it here and the run changes</h4>
                <EngineSource src={(c.sources || {})[modal.item.srcId]} live={apiUp} />
                {modal.item.code ? <details className="cp-srcpointer">
                  <summary>the card&apos;s own line (it points at the function above)</summary>
                  <pre className="cp-code">{modal.item.code}</pre>
                </details> : null}
              </> : <>
                <h4>the python code that runs this</h4>
                <pre className="cp-code">{modal.item.code}</pre>
              </>}
            </>
          ) : null}
          <div className="cp-modalfoot">
            {apiUp && modal.item.code ? (modal.item.custom ? (
              <button className="cp-btn primary" onClick={() => { setCalcDlg({ card: modal.item }); setModal(null); }}>
                ✎ edit · test · save ▸
              </button>
            ) : (
              <button className="cp-btn primary" onClick={() => { setCalcDlg({ fork: modal.item }); setModal(null); }}>
                ✎ fork &amp; edit ▸
              </button>
            )) : null}
            <button className="cp-btn ghost" onClick={() => { setHash(modal.item.custom ? `frame/${modal.item.id}` : modal.item.view); setModal(null); }}>
              open the answer ▸
            </button>
          </div>
        </Modal>
      )}

      {modal?.type === "word" && (
        <Modal wide kicker={`WORD CARD · ${modal.item.file}`} title={modal.item.name} onClose={() => setModal(null)}>
          <h4>what this card publishes</h4>
          <p className="cp-plain">{modal.item.plain}</p>
          <p className="cp-plain">{(modal.item.declares || []).map((k) => `#${k}`).join("  ")}</p>
          <h4>what feeds this, and what it feeds</h4>
          <GraphView item={modal.item} c={c} onOpen={openFromGraph} stamp={stamp} />
          <p className="cp-plain">Nothing computes <i>into</i> a word card — it is a source, not a step:
            it publishes words, never figures. What it feeds: this build’s exported copy — the engine
            publishes the card’s words with every run, and the AI assistant dock and the reader’s
            report read that copy, never the file itself.</p>
          {String(modal.item.lang || "").startsWith("js") ? <>
            <h4>the javascript of this card — these exact bytes ship in the app to assist; this study could ship different ones</h4>
            <pre className="cp-code">{modal.item.js}</pre>
          </> : <>
            <h4>the python of this card</h4>
            <pre className="cp-code">{modal.item.code}</pre>
          </>}
        </Modal>
      )}

      {modal?.type === "figure" && (
        <Modal wide kicker={`FIGURE · figures.py ▸ ${modal.item.origin?.tab || modal.item.id}`}
               title={modal.item.name} onClose={leaveModal}
                  back={topTrail && { label: `back to ${topTrail.item.name}`, onClick: leaveModal }}>
          <div className="cp-figcp" dangerouslySetInnerHTML={{ __html: modal.item.figure }} />
          <h4>what feeds this, and what it feeds</h4>
          <GraphView item={modal.item} c={c} onOpen={openFromGraph} stamp={stamp} />
          {!frozen && <FramePeeks c={c} item={modal.item} onFrame={openFrame} onOpen={openFromGraph} /> }
          {deckCopy(modal.item.id, c.facts, c.meta) ? <p className="cp-plain">{deckCopy(modal.item.id, c.facts, c.meta)}</p> : null}
          <DefChips ids={modal.item.defs} defsById={defsById} onOpen={(d) => setModal({ type: "def", item: d })}/>
          {modal.item.origin ? <OriginBlock origin={modal.item.origin}/> : null}
          <UsesLine item={modal.item} c={c} defsById={defsById} onOpen={setModal}/>
          {(c.sources || {})[modal.item.srcId] ? <>
            <h4>the function that drew it — edit it here and the run changes</h4>
            <EngineSource src={(c.sources || {})[modal.item.srcId]} live={apiUp} />
            <details className="cp-srcpointer">
              <summary>the card&apos;s own line (it points at the function above)</summary>
              <pre className="cp-code">{modal.item.code}</pre>
            </details>
          </> : <>
            <h4>the code that drew it — ran at this build</h4>
            <pre className="cp-code">{modal.item.code}</pre>
          </>}
          <div className="cp-modalfoot">
            {apiUp && modal.item.code ? (
              <button className="cp-btn primary" onClick={() => { setCalcDlg({ fork: modal.item }); setModal(null); }}>
                ✎ fork &amp; edit ▸
              </button>
            ) : null}
            <button className="cp-btn ghost" onClick={() => { setHash(modal.item.view); setModal(null); }}>
              see it in the deck ▸
            </button>
          </div>
        </Modal>
      )}

      {modal?.type === "def" && (
        <Modal wide kicker={(modal.item.id && defsById[modal.item.id])
              ? `DEFINITION · ${modal.item.id} · v${defsById[modal.item.id].version}` : "DEFINITION · NEW"}
               title={(modal.item.id && defsById[modal.item.id] ? defsById[modal.item.id].name : null) || modal.item.name || "new definition"}
               onClose={leaveModal}
                  back={topTrail && { label: `back to ${topTrail.item.name}`, onClick: leaveModal }}>
          <DefEditor d={(modal.item.id && defsById[modal.item.id]) || modal.item} onSave={saveDef} ro={frozen}/>
          {(defsById[modal.item.id]?.used_by || modal.item.used_by)?.length ? (<>
            <h4>used by</h4>
            <div className="cp-dimgroup">
              {(defsById[modal.item.id]?.used_by || modal.item.used_by).map((n) => <span key={n} className="cp-chip on" style={{ cursor: "default" }}>{n}</span>)}
            </div>
            <div className="cp-help">The registry file lives in git at <b>defs/definitions.json</b> — agents edit the file, people edit here; it is the same file either way, so there is only ever one way to compute each concept.</div>
          </>) : null}
          <h4>what feeds this, and what it feeds</h4>
          <GraphView item={modal.item} c={c} onOpen={openFromGraph} stamp={stamp} />
          {!frozen && <FramePeeks c={c} item={modal.item} onFrame={openFrame} onOpen={openFromGraph} />}
        </Modal>
      )}

      {uploadOpen && <UploadDialog onClose={() => setUploadOpen(false)} />}
      {calcDlg && <CalcDialog card={calcDlg.card || forkPrefill(calcDlg.fork, notes)} fork={!!calcDlg.fork} out={calcDlg.out} draft={calcDlg.draft || null} c={c} defs={Object.values(defsById)} onClose={() => setCalcDlg(null)} />}
    </div>
  );
}
