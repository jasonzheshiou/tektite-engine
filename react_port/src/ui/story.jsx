// story.jsx — the story flow: seven frames, one decision each, on the locked Ocean blue
// skin (docs/redesign/SKY_ACCENTS.md scheme 34).
//
// Shape (ledger D-045, order D-046, owner widened it 2026-12-07): Inputs → Assumptions →
// Run → Findings → Inference → Pivot lab → Output. Findings is the Overview page
// re-skinned, with each figure addable to the report in place. Review stays in the Run frame.
// in — link the pinned ABS release, or load your own file — plus opening a recorded run.
// Desktop gets the numbered stepper with one layer opening beside; a phone gets one
// decision per frame with dots. Same flow at every width: width buys room, not widgets.
//
// Nothing is invented here. Every number comes from the shipped bundle or from a call to
// the local companion; the inference findings are the same Bonferroni family the Inference
// lab computes (imported, not copied), and α and its survivor count move together.
import React, { useEffect, useMemo, useRef, useState } from "react";
import { families } from "../../../engine/inference/inference-code.jsx";
import { PivotLab, recut, urlSpec, specToQS, DASH_HEAD, DASH_EXPLAIN, ROUND_HEAD, ROUND_EXPLAIN, fieldLabel } from "../../../engine/pivots/pivot-lab.jsx";
import { CONTRACTS, probe, shaShort, shaHex, toB64, holdBytes, forgetBytes, heldBytes, readSess, saveSess, seedBaselineRun, saveRunSnapshot, autoRecordLastRun, sharedReportList, openReportBundle, sharedOn, readRuns, unb64run, EB, stampRunSignoff, publishRun, setLocalLatest, RUNS_KEY, RUNREC_KEY, deleteReport, sharedLatest, localLatest, saveReportForReview } from "./pipeline.jsx";
import { fmtInt, prettyPeriod, engineJump } from "./common.jsx";
import { DECK_GAP, ControlPage } from "./control.jsx";   // one wording, two places that must say it; and the frozen engine read
import { fmtAlpha, fmtP } from "./chartkit.jsx";
import { Screen } from "./blocks.jsx";
import { AI } from "./ask.jsx";   // the booted assistant realm — the AI frame runs through the same cards the dock boots (owner 2026-12-19)
import { aeYearSvg, aeFactorSvg } from "./overview3.jsx"; // engine-exported A/E grids, placed by the chart layer

/* Where the engine lives. It used to be hard-coded to http://127.0.0.1:8731, which is the phone
   itself when the page is opened from the tailnet — so a run worked on the study machine and died
   everywhere else. Off loopback the page now calls its own origin under /engine/, which the app
   server bridges to the engine. */
// EB (where the engine answers) is derived once in pipeline.jsx and imported below.

// How many frames a study has, what each is called, what it is routed by and what it wears is the
// study's own arrangement, published in the ask guide from engine/outputs/ask.py — the page keeps no
// copy, so a study that answers in five frames gets five and nothing has to be edited here (D-796).
// A study that publishes no frames gets numbered ones rather than a crash: the absence is shown.
const framesOf = (bundle) => {
  const control = ((bundle || {}).control) || {};
  const frames = (control.askGuide || {}).frames || [];
  // The frame's body is card data too: a study publishes its story content per frame key in
  // control.storyBlocks (its story card's measure(ctx), figures from the compute chain). A frame
  // with blocks and no specialized view renders them generically — the page keeps no study copy.
  const storyBlocks = control.storyBlocks || {};
  return frames.map((f, i) => {
    const key = String((f && f.key) || `frame${i + 1}`);
    return {
      n: i + 1,
      key,
      label: String((f && f.name) || `frame ${i + 1}`),
      icon: String((f && f.icon) || "•"),
      needsRun: !!(f && f.needsRun),   // the card says which frames show a run's results — the empty-until-run gate reads this, not a typed key list (D-856)
      line: String((f && f.line) || ""),   // which nav line the card puts this frame on — "" is the pipeline, any other word is a labelled line under it
      blocks: Array.isArray(storyBlocks[key]) ? storyBlocks[key] : null,
    };
  });
};

const DEV_KEY = "om.story.dev";
const REPORT_KEY = "om.story.report";
const NOTES_KEY = "om.story.notes";
// A reader's α belongs to this tab the way the report and notes do: kept across frames and reloads,
// never leaked into a second tab (D-098).
const ALPHA_KEY = "om.story.alpha";
// The study's default significance line, set by the owner on 2026-12-10: keep a finding at 95%
// confidence, so α = 0.05. The engine's own Bonferroni line across all its tests stays one click
// away on the Inference frame - it is a stricter question, not the default answer.
const DEFAULT_ALPHA = 0.05;
// exported so the ask can answer “what is in my report?” with the frame’s own default
// rather than mistaking an untouched report for an empty one
// A 33-byte file is not "0 KB": a size a reader cannot read is a wrong size, so small uploads
// print their bytes (round 149; same rule as an unreadable figure, D-104).
const sizeLine = (b) => (b < 1024 ? `${b} B` : `${Math.round(b / 1024)} KB`);

// The study's own arrangement of its output, published by python from engine/outputs/report.py and
// handed to this page in `control.deckReport`: which printed page each block answers, in whose hand.
// The frame keeps no rows of its own — it fills these arrays in place when the snapshot decodes — so
// renaming, adding or emptying the report card changes the reader's default report without a line of
// this file changing. Where the app has its own answer for a quantity (`app`), that block is the
// report's; where only python can stand a drawing up (`python`), the block is the engine's own output
// card, which runs the deck's real figures.py function and publishes its SVG. scripts/behaviour_check
// .py refuses a build where a graph named in docs/figure_parity/DECK_VS_APP.md has no row, a row names
// a drawing that never ran, or these rows are typed into this file again.
export const DECK_REPORT = [];
export const DECK_NOT_DRAWN = [];
const THE_FIVE = [];
export const DEFAULT_REPORT = [];
// g: tokens — every graph the app draws can join the report (owner 2026-12-27): the Findings
// card charts, their one-layer-deeper bars, and AI claims sit beside pivot cuts and the
// engine's own figures; each can be added in place and taken out again. The drawing mounts
// the same python-exported numbers the frame drew — the report remounts them, it draws nothing.
// The five card charts are what a fresh report starts with; the rest are opt-in.
const isGraph = (id) => String(id).slice(0, 2) === "g:";
const AEG = (b) => "g:aeyear:" + b;
const AFG = (b, cut) => "g:aefactor:" + b + ":" + cut;
const AIG = (headline) => "g:ai:" + encodeURIComponent(String(headline));
const aeGridTab = (g) => ((g || {}).rows || []).map((r) => { const cols = ((g || {}).cols) || []; const o = {}; cols.forEach((k, i) => { o[k] = r[i]; }); return o; });
function aeLinesFrom(c) {
  const z = (((c || {}).facts || {}).z || {}).families || [];
  const screen = ((z.find((f) => f.key === "screen")) || {}).tests || [];
  const overall = ((z.find((f) => f.key === "Overall")) || {}).tests || [];
  const lines = [];
  overall.forEach((t) => { if (t.b && t.b !== "All" && lines.indexOf(t.b) < 0) lines.push(t.b); });
  screen.forEach((t) => { if (t.b && t.b !== "All" && lines.indexOf(t.b) < 0) lines.push(t.b); });
  return lines;
}
const defaultReportFor = (c) => { const l = aeLinesFrom(c); return l.length ? l.map(AEG) : DEFAULT_REPORT.slice(); };
const graphName = (id) => { const p = String(id).slice(2).split(":");
  if (p[0] === "aeyear") return "A/E by year — " + p[1];
  if (p[0] === "aefactor") return "A/E by " + p[2] + " — " + p[1] + " (one layer deeper)";
  if (p[0] === "ai") { try { return "AI claim — " + decodeURIComponent(p.slice(1).join(":")); } catch { return "AI claim"; } }
  return "a graph"; };
let deckStamp = null;
const BLOCKS = [];
const publishedBlockName = (id) => (BLOCKS.find((b) => b.id === id) || {}).name || String(id);

export function applyDeckReport(bundle) {
  const rep = ((bundle || {}).control || {}).deckReport || {};
  const stamp = JSON.stringify([rep.questions || [], rep.deck || [], rep.notDrawn || [], rep.blocks || []]);
  if (stamp === deckStamp) return DEFAULT_REPORT.length;
  deckStamp = stamp;
  const rows = Array.isArray(rep.deck) ? rep.deck : [];
  const five = Array.isArray(rep.questions) ? rep.questions : [];
  DECK_REPORT.length = 0; DECK_NOT_DRAWN.length = 0; THE_FIVE.length = 0; DEFAULT_REPORT.length = 0;
  BLOCKS.length = 0;
  BLOCKS.push(...(Array.isArray(rep.blocks) ? rep.blocks : []));
  DECK_REPORT.push(...rows);
  DECK_NOT_DRAWN.push(...(Array.isArray(rep.notDrawn) ? rep.notDrawn : []));
  THE_FIVE.push(...five);
  DEFAULT_REPORT.push(...five, ...rows.map((r) => r.block).filter((b) => five.indexOf(b) < 0));
  return DEFAULT_REPORT.length;
}
const isDeckFig = (id) => String(id).slice(0, 4) === "fig-";
const deckPrints = (id) => (DECK_REPORT.find((r) => r.block === id) || {}).prints || String(id);

// The names of the blocks on this report are the study's words, so they arrive from python
// (control.deckReport.blocks, authored on engine/outputs/report.py) and are filled in place when the
// snapshot decodes. The frame keeps none of its own: a block the engine names nothing for prints its
// bare id rather than a caption invented here (D-707). scripts/behaviour_check.py refuses a build that
// types these rows into this file again.
const read = (k, d) => { try { const v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch { return d; } };
const save = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* private mode */ } };
// A verdict that was stored in an earlier visit must never read as if it just happened.
const ago = (t) => {
  const ms = Date.now() - new Date(t).getTime();
  if (!isFinite(ms) || ms < 0) return "time unknown";
  const m = Math.round(ms / 60000);
  if (m < 1) return "just now";
  if (m < 60) return m + " min ago";
  const h = Math.round(m / 60);
  if (h < 24) return h + " h ago";
  return Math.round(h / 24) + " days ago";
};

// ── the floating panel: centred on open, draggable by its header, resizable, scrollable ──
// The glossary used to be a sheet docked to the bottom edge: a reader could not see all of it,
// move it aside, or size it (owner screenshot 2026-12-27). A panel opens centred, goes where it
// is dragged — double-click the header to bring it back to the middle — grows from its resize
// corner, scrolls its own body, and remembers where it left it across reloads.
function FloatPanel({ storeKey, title, onClose, children, initialWidth = 880, initialHeightFrac = 0.82, className = "" }) {
  const KEY = "om.float." + storeKey;
  const [box, setBox] = useState(() => {
    const vw = window.innerWidth, vh = window.innerHeight;
    const centred = (w, h) => ({ x: Math.max(4, Math.round((vw - w) / 2)), y: Math.max(4, Math.round((vh - h) / 2)), w, h });
    const p = read(KEY, null);
    if (p && p.w > 240 && p.h > 140) {
      const w = Math.min(p.w, vw - 12), h = Math.min(p.h, vh - 12);
      const x = Math.min(Math.max(4, p.x), Math.max(4, vw - w - 4));
      const y = Math.min(Math.max(4, p.y), Math.max(4, vh - h - 4));
      return { x, y, w, h };
    }
    return centred(Math.round(Math.min(initialWidth, vw - 24)), Math.round(Math.min(vh * initialHeightFrac, vh - 24)));
  });
  const ref = useRef(null);
  const drag = useRef(null);
  // the native resize corner changes the box without React knowing — observe and remember
  useEffect(() => {
    const el = ref.current;
    if (!el || !window.ResizeObserver) return undefined;
    const ro = new ResizeObserver(() => {
      const r = el.getBoundingClientRect();
      setBox((b) => (Math.abs(r.width - b.w) > 2 || Math.abs(r.height - b.h) > 2)
        ? { ...b, w: Math.round(r.width), h: Math.round(r.height) } : b);
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  useEffect(() => { save(KEY, box); }, [KEY, box]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const k = (e) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);
  return (
    <div className="stx-floatwrap" onPointerDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div ref={ref} className={"stx-float" + (className ? " " + className : "")}
        style={{ left: box.x, top: box.y, width: box.w, height: box.h }}
        role="dialog" aria-modal="true" aria-label={title}>
        <div className="stx-floathead" title="drag me · double-click to re-centre"
          onPointerDown={(e) => {
            if (e.target.closest("button")) return;
            e.preventDefault();
            drag.current = { px: e.clientX, py: e.clientY, x: box.x, y: box.y };
            e.currentTarget.setPointerCapture(e.pointerId);
          }}
          onPointerMove={(e) => {
            if (!drag.current) return;
            const nx = drag.current.x + e.clientX - drag.current.px;
            const ny = drag.current.y + e.clientY - drag.current.py;
            setBox((b) => ({ ...b, x: Math.max(4 - b.w + 120, Math.min(window.innerWidth - 90, nx)),
              y: Math.max(0, Math.min(window.innerHeight - 44, ny)) }));
          }}
          onPointerUp={() => { drag.current = null; }}
          onPointerCancel={() => { drag.current = null; }}
          onDoubleClick={() => setBox((b) => ({ ...b,
            x: Math.max(4, Math.round((window.innerWidth - b.w) / 2)),
            y: Math.max(4, Math.round((window.innerHeight - b.h) / 2)) }))}>
          <b>{title}</b><span className="stx-floatgrow" />
          <button className="stx-ghostbtn" onClick={onClose}>✕ close · esc</button>
        </div>
        <div className="stx-floatbody">{children}</div>
      </div>
    </div>);
}
// A row is named for what it IS, never for the period it covers: the same card reads
// "Monthly Dashboard" whether the release is jan-aug-2026 or a user's jan-2019 file.
const MON = "jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec";
// What a file is called is the study's business: it declares the prefix and extensions it ships
// with, and the page strips what it is told to (D-868). No rule, no stripping.
function fileKind(n, rule) {
  const r = rule || {};
  const esc = (x) => String(x).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const s = String(n || "");
  let bare = r.prefix ? s.replace(new RegExp("^" + esc(r.prefix) + "\\s*", "i"), "") : s;
  (r.extensions || []).forEach((ext) => { bare = bare.replace(new RegExp(esc(ext) + "$", "i"), ""); });
  bare = bare.replace(new RegExp(",?\\s*(?:" + MON + ")[a-z]*\\s*[-\u2013]\\s*(?:" + MON + ")[a-z]*\\s*\\d{4}", "i"), "");
  bare = bare.replace(/,?\s*\d{4}\s*[-\u2013]\s*\d{2,4}/, "").replace(/,?\s*\d{4}\s*$/, "").trim().replace(/,\s*$/, "");
  const gloss = /exposure|register/i.test(s) ? "policy-years by month × age × sex × class"
    : /claims/i.test(s) ? "claims rows — benefit, occurrence and payment dates"
    : /assumption|assump/i.test(s) ? "assumption curves and factors"
    : /parameter|metrics/i.test(s) ? "study parameters — windows, thresholds, α" : "study input file";
  return { title: bare || "Study input", gloss };
}
const useIsPhone = () => {
  const [ph, setPh] = useState(() => window.matchMedia("(max-width: 760px)").matches);
  useEffect(() => {
    const mq = window.matchMedia("(max-width: 760px)");
    const on = (e) => setPh(e.matches);
    mq.addEventListener ? mq.addEventListener("change", on) : mq.addListener(on);
    return () => { mq.removeEventListener ? mq.removeEventListener("change", on) : mq.removeListener(on); };
  }, []);
  return ph;
};

// hash state: #/story?f=4&card=2&alpha=0.0015&dev=1 — every view state is shareable
function useQuery(hash, setHash) {
  const q = useMemo(() => {
    const s = (hash.split("?")[1] || ""); const o = {};
    s.split("&").filter(Boolean).forEach((p) => { const i = p.indexOf("="); o[p.slice(0, i)] = decodeURIComponent(p.slice(i + 1)); });
    return o;
  }, [hash]);
  const set = (patch) => {
    const next = { ...q, ...patch };
    const s = Object.entries(next).filter(([, v]) => v !== "" && v != null)
      .map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join("&");
    setHash("story" + (s ? "?" + s : ""));
  };
  return [q, set];
}

// ── the numbers the story is allowed to show ────────────────────────────────
// The deck's own table prints aggregate rows beside the parts they add up; a question about
// "which cause" may only be answered with parts (D-118). One rule, shared with the ask dock.
// Whether a cause row is a whole total rather than a part, and what its excess actually is, are
// stamped onto the published rows by python from engine/outputs/causes.py. The page keeps no rule of
// its own: a study that labels its totals differently changes its card, not this file (D-796).
export const causeExcess = (r) => (r && typeof r.excessValue === "number" ? r.excessValue : 0);
export const isAggregateRow = (r) => !!(r && r.aggregate);

function useFacts(bundle) {
  // The AE study's fact view of the bundle: the engine's exported grids, cards and
  // battery — nothing else. The mortality-era release reads (weekly counts, cause
  // tables, age×sex cubes, SDR gaps) left with the 2026-12-20 scoping sweep; this
  // app answers from its own engine only (owner ruling).
  return useMemo(() => {
    const ctrl = bundle.control || {};
    const fams = (ctrl.facts && families(ctrl.facts)) || [];
    const tests = fams.flatMap((f) => f.tests.map((t) => ({ ...t, fam: f.key, famTitle: f.title })));
    const bonf = 0.05 / Math.max(1, tests.length);
    return {
      fams, tests, nTests: tests.length, bonf,
      // what the engine says it tested, exported whole — and guarded like every other facts read:
      // a thin bundle used to blank the whole story on these two lines (live-caught 2026-12-15).
      engTests: ((ctrl.facts || {}).inference || {}).n_tests || null, engAlpha: ((ctrl.facts || {}).inference || {}).alpha || null,
      // The engine exports the α it used. Use it, whole: re-deriving 0.05/n in JS and rounding
      // it before the comparison can flip a keep/drop on a near-tie, and would be a second calculator.
      studyAlpha: ((ctrl.facts || {}).inference || {}).alpha || bonf,
      askGuide: ctrl.askGuide || null,
      jobs: ctrl.jobs || [], inputs: ctrl.inputs || [], abs: ctrl.abs_inputs || null,
      meta: bundle.meta || {}, cmeta: ctrl.meta || {}, outputs: ctrl.outputs || [],
    };
  }, [bundle]);
}

// ── frame 1 · Inputs ────────────────────────────────────────────────────────
// Nothing happens on arrival. No companion ping, no linking, no checking — every row
// waits for a click. One card, four rows, two choices per row: use the published
// release, or load your own file in its place.
const STAGED_KEY = "om.pipeline.staged";
const StagedKey = () => STAGED_KEY;

function FrameInputs({ d, bundle, set, src, setSrc, runApi, runView }) {
  const [staged, setStaged] = useState(() => readSess(STAGED_KEY, {}));
  const held = heldBytes();   // a record is only true while this tab still holds the file
  const [busy, setBusy] = useState({});
  const [verdict, setVerdict] = useState({});
  const fileRef = useRef({});

  const persist = (next) => { const v = typeof next === "function" ? next(readSess(STAGED_KEY, {})) : next; setStaged(v); saveSess(STAGED_KEY, v); };

  // This study has no external release to fetch and no pin to keep current (owner 2026-12-19):
  // its inputs are the files this build shipped, hashed as they sit. What a reader supplies is
  // audited against those bytes below, per file.

  const take = async (id, file) => {
    if (!file) return;
    setBusy((b) => ({ ...b, [id]: "reading…" })); setVerdict((v) => ({ ...v, [id]: null }));
    let buf;
    try { buf = await file.arrayBuffer(); }
    catch (e) { setBusy((b) => ({ ...b, [id]: null })); setVerdict((v) => ({ ...v, [id]: { ok: false, t: `could not read «${file.name}» — this page could not get any bytes out of it, so nothing was sent to the engine and the shipped file stays in place. Pick it again; if it has moved or been renamed, save a fresh copy first.` } })); return; }
    const sha = await shaShort(buf);
    const sha64 = await shaHex(buf);
    holdBytes(id, file.name, buf);   // the engine can only be handed what this tab still holds in memory
    const ext = file.name.split(".").pop().toLowerCase();
    let note = "hashed in this browser", state = "info";
    if (["csv", "tsv", "txt", "json"].includes(ext)) { const pr = probe(CONTRACTS[id], file.name, new TextDecoder().decode(buf.slice(0, 64 * 1024))); note = pr.note; state = pr.state; }
    else if (/xlsx?$/i.test(ext)) { state = "held"; note = "workbook — hashed here and held in this tab; the engine reads its sheets when you run"; }
    persist((st) => ({ ...st, [id]: { name: file.name, size: file.size, sha, sha64, state, note: state, detail: note, at: new Date().toLocaleTimeString() } }));
    setBusy((b) => ({ ...b, [id]: null }));
  };
  const drop = (id) => { forgetBytes(id); persist((st) => { const n = { ...st }; delete n[id]; return n; }); setVerdict((v) => ({ ...v, [id]: null })); };

  // assumption-side files (the curves) live on the Assumptions frame; the card marks which
  // rows are assumptions — this frame lists the evidence that goes into the engine (owner 2026-12-19)
  const rows = (((d.abs || {}).files) || []).filter((f) => f.home !== "assumption");
  const heldIds = heldBytes();
  // Bytes this tab still holds are handed to the run whatever the engine said about them, so the head
  // counts them: a refused file is still in force and must not vanish from the tally (D-113).
  const swapped = Object.entries(staged).filter(([id, r]) => r && heldIds.has(id)).length;
  const refused = Object.entries(staged).filter(([id, r]) => r && r.state === "bad" && heldIds.has(id)).length;

  // Viewing a saved run: show what THAT run read, read-only, not this tab's staging (owner 2026-12-14).
  if (runView) return <RecordedInputs bundle={bundle} runView={runView} />;

  return (
    <div className="stx-frame stx-frame-plain">
      <h2 className="stx-h">{frameTitle(bundle, "inputs")}</h2>

      <div className="stx-card stx-inputs">
        <div className="stx-cardhead">
          <h3>Study inputs — the files of record</h3>
          <span className="stx-chip ok">✓ {rows.length} files · hashed by sha256 this build{swapped ? ` · ${swapped} yours` : ""}{refused ? ` · ${refused} refused by the engine` : ""}</span>
        </div>
        <p className="stx-help">What a file you supply does here: the engine hashes it, runs every check against those bytes, and names anything your edit moved. The figures on Findings and Output come from the export this build already shipped, so your file is audited rather than silently re-published - whether a supplied file should republish figures is the study owner&rsquo;s call, not something this page decides.</p>
        {rows.map((f) => {
          const st = staged[f.id];
          return (
            <div key={f.id} className={"stx-row" + (st ? " on" : "")}>
              <div className="stx-rowmain">
                <h3>{fileKind(f.name, ((d.askGuide || {}).name_rule)).title}</h3>
                <p>{st ? <>your file <b>{st.name}</b> · {sizeLine(st.size)} · sha <code>{st.sha}</code> · {st.detail}</>
                       : <><b>{f.name}</b> · {f.kb} KB · sha <code>{f.sha10}</code> · {fileKind(f.name, ((d.askGuide || {}).name_rule)).gloss} · shipped with this build</>}</p>
                {verdict[f.id] && <p className={"stx-verdict " + (verdict[f.id].ok ? "ok" : "err")}>{verdict[f.id].ok ? <>engine: {verdict[f.id].t.verdict}</> : verdict[f.id].t}</p>}
              </div>
              <div className="stx-rowact">
                {st && st.state === "bad" ? <span className="stx-linktag no">your file needs a fix</span>
                    : st && !held.has(f.id) ? <span className="stx-linktag hold">picked in an earlier visit — load it again</span>
                    : st && st.state !== "ok" ? <span className="stx-linktag">your file in force ✓ — read when you run</span>
                    : st ? <span className="stx-linktag you">your file ✓</span>
                         : <span className="stx-state wait">shipped file in force ✓</span>}
                {st && <button className="stx-ghostbtn" onClick={() => drop(f.id)}>put the shipped file back</button>}
                <span className="stx-or">or</span>
                <button className="stx-ghostbtn" disabled={!!busy[f.id]} onClick={() => fileRef.current[f.id] && fileRef.current[f.id].click()}>
                  {busy[f.id] || "load your own file"}</button>
                <input ref={(el) => { fileRef.current[f.id] = el; }} type="file" hidden aria-label={`choose your own file for ${fileKind(f.name, ((d.askGuide || {}).name_rule)).title}`} onChange={(e) => take(f.id, e.target.files[0])} />
              </div>
            </div>);
        })}
        {swapped > 0 && <p className="stx-note">The engine reads all {rows.length} tables as <b>one</b> book. If a file you supply has years that disagree with this build, the run refuses to mix them and names the years that disagree — older data staged here cannot produce this build&rsquo;s answer.</p>}
      </div>

    </div>
  );
}

// ── frame 2 · Assumptions ───────────────────────────────────────────────────
// One judgement call, made visible: the IBNR factors. The shipped values are handed
// over as a plain CSV (generated from the build, not written by hand) so a reader can
// open it, edit it and load their own back. Until they do, the baseline CSV is what the
// study uses, and its name and sha are on the row.
const slug = (n) => String(n || "").split(/[—(]/)[0].trim().toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "") || "input";
function assumptionCsv(i) {
  const p = (i.preview && i.preview.data) || { cols: [], rows: [] };
  const head = (p.cols || []).join(",");
  const body = (p.rows || []).map((r) => r.map((c) => (typeof c === "number" ? String(c) : JSON.stringify(c))).join(",")).join("\n");
  return { csv: head + "\n" + body + "\n", cols: (p.cols || []).length, rows: (p.rows || []).length };
}

const SIGNOFF_KEY = "om.story.signoff";
// ── frame 7 · Sign off — one approval per section ─────────────────────────────────
// The study divides approval into four: Inputs, Assumptions, Calculation, Output (owner
// 2026-12-28, superseding the earlier Run approval — what ran is proved by the record’s own
// checks, not a signature), and the study's own card publishes that split
// (askGuide.signoffSections).
// Each approval travels on the record itself (D-877 unchanged): open ANY saved record from
// any browser, sign a section, change it, or withdraw it — edits save themselves after a
// beat, withdrawal is instant, and with the last approval gone the record honestly reads
// unsigned again. Nothing counts in this browser's memory; the store is the one place a
// sign-off lives, and it is the same store every other browser reads.
const DEFAULT_SECS = [
  { key: "inputs", name: "Inputs", asks: "the files that went in — hashed and counted — are the right inputs for this study" },
  { key: "assumptions", name: "Assumptions", asks: "the curves and definitions the figures were priced with are the ones this study should stand on" },
  { key: "calculation", name: "Calculation", asks: "the calculation itself — each definition approved as the study's own implementation" },
  { key: "output", name: "Output", asks: "everything this output carries — each block traces to the frame that drew it — is the report a reader should receive" },
];
function signoffSections(bundle) {
  const g = ((bundle || {}).control || {}).askGuide || {};
  if (Array.isArray(g.signoffSections) && g.signoffSections.length) return g.signoffSections;
  // a record saved before the ask card carried the split: the four keys are fixed (the store
  // accepts only these four), the names come from the record's own frame cards
  const fr = framesOf(bundle) || [];
  const name = (k, alt) => { const f = fr.find((x) => x.key === k); return (f && (f.label || f.name)) || alt; };
  return DEFAULT_SECS.map((s) => ({ ...s, name: name(s.key === "calculation" ? "engine" : s.key, s.name) }));
}
// one approval taken before approvals were split answers for the whole record; it shows on
// the Run card, honestly labelled — withdrawing it there withdraws it for the record
const legacyToSections = (so) => {
  if (!so) return {};
  if (so.sections) return so.sections;
  if (so.by) return { run: { by: so.by, at: so.at, note: "whole-record approval — recorded before approvals were split per section" } };
  return {};
};
function SignoffCard({ sec, val, extra, jump, stampable, whyNot, busy, savedFlash, onSign, onEdit, onRemove, setHash }) {
  // simplified 2026-12-27 (owner): sections rest collapsed — one row each, expand to review,
  // sign, or track the section to the calculation that backs it in the Engine
  const [open, setOpen] = useState(false);
  const [by, setBy] = useState((val && val.by && val.by !== "unnamed" ? val.by : "") || "");
  const [note, setNote] = useState((val && val.note) || "");
  useEffect(() => {
    setBy((val && val.by && val.by !== "unnamed" ? val.by : "") || "");
    setNote((val && val.note) || "");
  }, [val && val.at]);   // eslint-disable-line react-hooks/exhaustive-deps
  const timer = useRef(null);
  // typing IS the approval edit (owner 2026-12-27: "just automatically record and saved when
  // changes were made") — but only for a section already signed; signing itself stays a press
  const touch = (nby, nnote) => {
    if (!val || !stampable) return;
    clearTimeout(timer.current);
    timer.current = setTimeout(() => onEdit(sec.key, { by: String(nby).trim() || "unnamed", at: val.at, note: nnote }), 800);
  };
  return (
    <div className={"stx-card stx-soc" + (val ? " on" : "") + (open ? " open" : "")}>
      <button type="button" className="stx-soc-head" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        <span className="stx-soc-chev" aria-hidden="true">{open ? "▾" : "▸"}</span>
        <span className="stx-soc-name">{sec.name}</span>
        {!open && <span className="stx-soc-asks">{sec.asks}</span>}
        <span className={"stx-chip " + (val ? "ok" : "quiet")}>{val ? "✓ signed" : "○ not signed"}</span>
      </button>
      {val && <p className="stx-verdict ok"><b>{val.by}</b> signed off {sec.name.toLowerCase()}{savedFlash ? " · saved ✓" : ""} · {whenRead(val.at)}</p>}
      {open && (<>
        {sec.asks ? <p className="stx-help">Signing this section says: {sec.asks}.</p> : null}
        {val && val.note && !stampable && <p className="stx-note">“{val.note}”</p>}
        {extra}
        {jump && <p className="stx-engrow"><button className="stx-englink"
          onClick={() => engineJump(jump, setHash)}
          title="open this section’s place in the Engine">⚙ track this to the calculation in the Engine</button></p>}
        {!stampable && <p className="stx-verdict load">{whyNot || "there is nothing here for a person to sign off yet."}</p>}
        {stampable && (
          <div className="stx-sosign">
            <label>your name for the record
              <input className="stx-input" value={by} maxLength={80} placeholder="unnamed"
                onChange={(e) => { setBy(e.target.value); touch(e.target.value, note); }} /></label>
            <label>why you are signing — a note on the record (optional)
              <textarea className="stx-input" rows={2} value={note} maxLength={400} placeholder="what you checked"
                onChange={(e) => { setNote(e.target.value); touch(by, e.target.value); }} /></label>
            {val
              ? <div className="stx-actions">
                  <span className="stx-help">{busy ? "saving your edit…" : savedFlash ? "saved ✓" : "edits save themselves."}</span>
                  <button className="stx-ghostbtn" disabled={busy} onClick={() => onRemove(sec.key)}>withdraw this sign-off</button>
                </div>
              : <div className="stx-actions">
                  <button className="stx-btn" disabled={busy} onClick={() => { clearTimeout(timer.current); onSign(sec.key, { by: by.trim() || "unnamed", at: new Date().toISOString(), note }); }}>✍️ sign off {sec.name}</button>
                </div>}
          </div>)}
      </>)}
    </div>);
}
function SignoffSections({ secs, sections, setSections, recId, stampable, whyNot, extras = {}, jumps = {}, setHash }) {
  const [busy, setBusy] = useState(null);
  const [flash, setFlash] = useState(null);
  const [err, setErr] = useState(null);
  const stamp = async (next, key) => {
    if (!recId) { setErr("there is no saved record to stamp yet — run and save first."); return; }
    setBusy(key || "all"); setErr(null);
    const r = await stampRunSignoff(recId, { sections: next });
    setBusy(null);
    if (r.ok) {
      setSections(next);
      setFlash(Object.keys(next).length ? key : "all");
      setTimeout(() => setFlash(null), 2400);
    } else setErr(r.error);
  };
  return (<>
    {secs.map((sec) => (
      <SignoffCard key={sec.key} sec={sec} val={sections[sec.key] || null} extra={extras[sec.key] || null}
        jump={jumps[sec.key]} setHash={setHash}
        stampable={stampable} whyNot={whyNot} busy={busy === sec.key} savedFlash={flash === sec.key}
        onSign={(k, v) => stamp({ ...sections, [k]: v }, k)}
        onEdit={(k, v) => stamp({ ...sections, [k]: { ...sections[k], ...v } }, k)}
        onRemove={(k) => { const n = { ...sections }; delete n[k]; stamp(n, k); }} />))}
    {Object.keys(sections).filter((k) => !secs.some((s) => s.key === k)).map((k) => (
      <p key={k} className="stx-help">the retired <b>{k}</b> approval on this record — {sections[k].by || "unnamed"}
        {sections[k].at ? ` · ${whenRead(sections[k].at)}` : ""} · kept on the record as history; the study retired that section on 2026-12-28.</p>))}
    {flash === "all" && <p className="stx-verdict load">the last approval was withdrawn — this record now reads unsigned, and publish is gated again.</p>}
    {err && <p className="stx-verdict err">the store refused: {err}</p>}
  </>);
}
// each sign-off section can be tracked to the calculation behind it: the Engine node where
// that section's story is actually computed (owner 2026-12-27: "expand and click it to track
// to the static calculation") — inputs land on the windowing calculation that reads them,
// assumptions on the Layer-B curves, calculation on the A/E ratio. The Output section earns
// no single Engine jump: its evidence is its block list, and every block jumps for itself.
const SIGN_JUMPS = { inputs: "fp-claims_window", assumptions: "assumptions", calculation: "a_e_ratio" };
// The Output section's evidence (owner 2026-12-28): every block the output carries, each
// named the way the Output frame names it, each jumping to the frame that made it. Frame
// targets are looked up by KEY — the study's own card orders the frames, so the numbers move.
function OutList({ report = [], pivots = [], d = {}, bundle, set, setHash }) {
  if (!report.length) return <p className="stx-help">this output carries no blocks yet — add graphs from Findings, the Pivot bench, Inference or the AI reading, and they will all be listed here.</p>;
  const fkey = (k) => { const i = (framesOf(bundle) || []).findIndex((f) => f.key === k); return i >= 0 ? i + 1 : 1; };
  const figs = ((bundle || {}).control || {}).outputs || [];
  const nm = (id) => (isPivot(id) ? ((cutFrom(id.slice(2), pivots) || {}).name || "a pivot cut")
    : isDeckFig(id) ? ((figs.find((o) => o && o.id === id) || {}).name || "an engine figure")
      : isGraph(id) ? graphName(id)
        : isFinding(id) ? ((((d || {}).tests) || []).find((x) => FKEY(x.id) === id) || {}).words || "a finding" : "a block");
  const w = (id) => (isDeckFig(id) ? "the Engine" : isGraph(id) ? (id.indexOf("g:ai") === 0 ? "the AI reading" : "Findings") : isFinding(id) ? "Inference" : isPivot(id) ? "Pivot bench" : "this app");
  const open = (id) => { if (!set) return;
    if (isDeckFig(id)) engineJump(id, setHash);
    else if (isGraph(id)) { if (id.indexOf("g:ai") === 0) set({ f: fkey("recommend"), k: "recommend" }); else set({ f: fkey("findings"), k: "findings", ae: id.split(":")[2] }); }
    else if (isFinding(id)) set({ f: fkey("inference"), k: "inference" });
    else if (isPivot(id)) set({ f: fkey("graphs"), k: "graphs" }); };
  return (<div className="stx-sorows">{report.map((tok) => (
    <div key={tok} className="stx-row on"><div className="stx-rowmain"><h3>{nm(tok)}</h3>
      <p className="stx-help">made in {w(tok)} — every figure on it is bytes the engine exported</p></div>
      <div className="stx-rowact">{set && <button className="stx-ghostbtn" onClick={() => open(tok)}>↗ open where it was made</button>}</div></div>))}
    <p className="stx-help">these are the blocks this output carries right now. Signing Output says: this is the report a reader should receive.</p></div>);
}
function FrameSignoff({ d, bundle, runView, liveBundle, setHash, report = [], pivots = [], set }) {
  if (runView) return <RecordedSignoff bundle={bundle} liveBundle={liveBundle} runView={runView} setHash={setHash} report={report} pivots={pivots} d={d} set={set} />;
  const c = (bundle && bundle.control) || {};
  const secs = signoffSections(bundle);
  const so = c.signoff || null;
  const ver = (so && so.verification) || {};
  const inv = (so && so.invariants) || {};
  const conf = (so && so.conformance) || {};
  const defs = (so && so.definitions) || [];
  const asum = ((d && d.inputs) || []).filter((i) => i.kind === "assumption");
  const [approved, setApproved] = useState(() => readSess(SIGNOFF_KEY, {}));
  const title = frameTitle(bundle, "signoff", "Sign off");
  // the record this tab's own run became (D-877 law unchanged: the stamp rides on the record)
  const recId = readSess(RUNREC_KEY, null) || "lastrun";
  const rec = readRuns().find((x) => x.id === recId) || null;
  const [sections, setSections] = useState(() => legacyToSections(rec && rec.run && rec.run.signoff));
  const liveRun = readSess(RUN_KEY, null);
  const failedHere = liveRun && typeof liveRun.checksPassed === "number" && liveRun.checksTotal > liveRun.checksPassed ? liveRun.checksTotal - liveRun.checksPassed : 0;
  const stampable = !!rec && !failedHere;
  const whyNot = !rec
    ? "nothing is saved to sign off from this tab yet — run the study and save, and each approval lands on the record your run became."
    : `your last run failed ${failedHere} of ${liveRun.checksTotal} checks — a run with failed checks cannot be signed off.`;
  // definition approvals stay this tab's working state (they gate publish), as before (D-875)
  const toggleDef = (id, version) => {
    setApproved((prev) => {
      const cur = prev[id]; const next = { ...prev };
      if (cur && cur.version === version) delete next[id];
      else next[id] = { version, at: new Date().toISOString() };
      saveSess(SIGNOFF_KEY, next);
      return next;
    });
  };
  const allApproved = defs.length > 0 && defs.every((x) => approved[x.id] && approved[x.id].version === x.version);
  const stateColor = (s) => (s === "pass" ? "var(--st-up)" : s === "fail" ? "var(--st-down)" : s === "declared" ? "var(--st-accent)" : "var(--st-muted)");
  const stateWord = (s) => (s === "pass" ? "pass" : s === "fail" ? "FAIL" : s === "declared" ? "declared" : "no data");
  const extras = {
    inputs: (() => { const fs = ((d && d.inputs) || []).filter((i) => i.kind !== "assumption");
      return fs.length ? (
        <div className="stx-sorows">{fs.map((i) => (
          <div key={i.id} className="stx-row"><div className="stx-rowmain"><h3>{i.name}</h3><p>{i.plain}</p></div>
            <div className="stx-rowact"><span className="stx-linktag">{typeof i.badge === "string" && i.badge ? i.badge : "hashed & counted"}</span></div></div>))}
          <p className="stx-help">the Inputs tab carries each file&rsquo;s hashes, counts and checks — reading that full list is what this approval vouches for.</p></div>)
        : <p className="stx-help">this build publishes no input catalog.</p>; })(),
    output: <OutList report={report} pivots={pivots} d={d} bundle={bundle} set={set} setHash={setHash} />,
    assumptions: asum.length ? (
      <div className="stx-sorows">{asum.map((i) => (
        <div key={i.id} className="stx-row"><div className="stx-rowmain"><h3>{i.name}</h3><p>{i.plain}</p></div>
          <div className="stx-rowact"><span className="stx-linktag">declared · reviewed in Assumptions</span></div></div>))}</div>
    ) : <p className="stx-help">no replaceable assumptions are declared for this study.</p>,
    run: (
      <div className="stx-so-stats">
        <div className="stx-so-stat"><span className="stx-so-k">engine verified vs the source workbook</span><b className="stx-so-v" style={{ color: ver.checks_passed === ver.checks_total ? "var(--st-up)" : "var(--st-down)" }}>{ver.checks_passed}/{ver.checks_total}</b><span className="stx-so-d">a property of THIS build’s baseline — python proved the shipped figures against the workbook</span></div>
        {liveRun && typeof liveRun.checksPassed === "number" && (
          <div className="stx-so-stat"><span className="stx-so-k">your last run</span><b className="stx-so-v" style={{ color: liveRun.checksPassed >= liveRun.checksTotal ? "var(--st-up)" : "var(--st-down)" }}>{liveRun.checksPassed}/{liveRun.checksTotal}</b><span className="stx-so-d">the checks THIS tab’s own run passed — publishing is gated by these</span></div>)}
        <div className="stx-so-stat"><span className="stx-so-k">definition invariants</span><b className="stx-so-v" style={{ color: inv.failed ? "var(--st-down)" : "var(--st-up)" }}>{inv.passed} pass · {inv.declared} declared{inv.failed ? ` · ${inv.failed} FAIL` : ""}</b><span className="stx-so-d">relationships a wrong number must break</span></div>
        <div className="stx-so-stat"><span className="stx-so-k">same definition, physically</span><b className="stx-so-v" style={{ color: conf.state === "pass" ? "var(--st-up)" : conf.state ? "var(--st-down)" : "var(--st-muted)" }}>{conf.state === "pass" ? "enforced" : conf.state ? "BROKEN" : "no data"}</b><span className="stx-so-d">every use is the definition’s own implementation</span></div>
        {(conf.issues || []).map((x, i) => <p key={i} className="stx-verdict err">{x}</p>)}
      </div>),
    calculation: defs.length ? (
      <div className="stx-sorows">{defs.map((x) => {
        const ap = approved[x.id] && approved[x.id].version === x.version;
        return (
          <div key={x.id} className={"stx-row" + (ap ? " on" : "")}>
            <div className="stx-rowmain">
              <h3>{x.name} <span className="stx-so-ver">v{x.version}</span></h3>
              <p>{x.statement}</p>
              <p className="stx-so-bind">{x.source_fn
                ? <>physically bound: every use runs <code>{x.source_fn}</code> — the definition’s own function</>
                : x.computed_by
                  ? <>physically bound: computed by <code>{x.computed_by}</code> — only that card implements it; others consume its value</>
                  : <>stated once; checked by its invariants</>}
                {x.used_by && x.used_by.length ? <> · used by {x.used_by.length}</> : null}</p>
              {(x.invariant_results || []).map((r) => (
                <p key={r.id} className="stx-so-inv"><b style={{ color: stateColor(r.state) }}>{stateWord(r.state)}</b> · {r.statement} <span className="stx-so-wit">{r.detail}</span></p>))}
            </div>
            <div className="stx-rowact">
              {ap ? <span className="stx-linktag">approved ✓ v{x.version}</span> : <span className="stx-linktag no">not approved</span>}
              <button className="stx-ghostbtn" onClick={() => engineJump(x.id, setHash)}>⚙ see it calculated</button>
              <button className="stx-ghostbtn" onClick={() => toggleDef(x.id, x.version)}>{ap ? "withdraw" : "approve this definition"}</button>
            </div>
          </div>);
      })}
      <p className="stx-help">{allApproved ? "every definition approved — that is what a Calculation sign-off vouches for." : `approve every definition above so the Calculation sign-off means something (${defs.filter((x) => approved[x.id] && approved[x.id].version === x.version).length}/${defs.length} approved here).`}</p></div>
    ) : <p className="stx-help">this build publishes no definition catalog — there is nothing here for a person to approve.</p>,
  };
  // Publish (M2): the only action that changes what Door A opens. Both the button and the
  // store refuse an unstamped or failed run — a refusal that exists where nobody can click past it.
  const checksGreen = ver.checks_total > 0 && ver.checks_passed === ver.checks_total && !(inv.failed);
  const runGreen = !liveRun || typeof liveRun.checksPassed !== "number" || liveRun.checksPassed >= (liveRun.checksTotal || 0);
  const secsSigned = secs.every((s) => sections[s.key] && sections[s.key].by);
  const publishReason = (!allApproved || !secsSigned) ? "sign off all four sections — Inputs, Assumptions, Calculation, Output — and approve every definition first"
    : !checksGreen ? "this study’s checks are not all green"
    : !runGreen ? "your last run failed checks — fix the study and run again before publishing" : null;
  const [pubMsg, setPubMsg] = useState(null);
  const publish = async () => {
    const r = sharedOn() ? await publishRun(recId) : (setLocalLatest(recId), { ok: true });
    setPubMsg(r.ok ? { ok: true, t: "published — opening this app now lands on this run." } : { ok: false, t: `publish refused: ${r.error}` });
    if (r.ok) setTimeout(() => { location.hash = "/report"; }, 1200);
  };
  return (
    <div className="stx-frame stx-frame-plain">
      <h2 className="stx-h">{title}</h2>
      <p className="stx-help">Four approvals — one for each section of this study. Every approval travels on the record itself: any browser that opens the record reads the same ✓, and from any open record a person may change or withdraw one. Edits save themselves; nothing here lives in this browser’s memory. Each section rests closed — expand it to read its evidence, track it to the calculation in the Engine, and sign it.</p>
      <SignoffSections secs={secs} sections={sections} setSections={setSections} recId={rec ? recId : null} stampable={stampable} whyNot={whyNot} extras={extras} jumps={SIGN_JUMPS} setHash={setHash} />
      <div className="stx-card">
        <div className="stx-cardhead"><h3>what the study proved about itself</h3><span className="stx-chip quiet">engine-side evidence — nobody signs a proof</span></div>
        {extras.run}
      </div>
      <div className="stx-card stx-so-final">
        <div className="stx-so-signrow">
          <button className="stx-btn" disabled={!!publishReason} onClick={publish}>publish ▸ the published report opens on this run</button>
          {publishReason && <span className="stx-help">{publishReason}</span>}
        </div>
        {pubMsg && <p className={"stx-verdict " + (pubMsg.ok ? "ok" : "err")}>{pubMsg.t}</p>}
        <p className="stx-help stx-footnote">The human role is irreducible: the system guarantees every use is the same definition and obeys its rules; a person owns whether the concept and its rules are the right ones — section by section.</p>
      </div>
    </div>);
}

function FrameAssumptions({ d, set, phone, bundle, runView }) {
  const asum = d.inputs.filter((i) => i.kind === "assumption");
  const [base, setBase] = useState({});
  const [staged, setStaged] = useState(() => readSess(StagedKey(), {}));
  const held = heldBytes();   // "your file" is only true while this tab holds the bytes
  // The frame promises an assumption "moves the engine's own add-back figures". If a run in THIS tab
  // already measured that move, point at the measurement instead of leaving it a promise (D-143).
  const lastRun = useState(() => readSess(RUN_KEY, null))[0];
  // The measurement belongs to the bytes that were in force when it ran. Once this tab has put the
  // baseline back, saying "your last run measured it" would credit the baseline with a move it never
  // made, so the sentence names the file that was actually measured (D-586, D-114).
  const asmInForce = asum.some((i) => held.has(i.id));
  const ranNames = lastRun && Array.isArray(lastRun.inputs)
    ? lastRun.inputs.filter((f) => f && f.name && f.source && !/pinned release/i.test(f.source)).map((f) => f.name) : [];
  const proof = lastRun && lastRun.staged && Array.isArray(lastRun.moved) && lastRun.moved.length
    ? (asmInForce ? " Your last run in this tab measured it: "
       : ` Your last run in this tab measured ${ranNames.join(" + ") || "a curve you supplied"}, which this tab has since put back to the study's baseline \u2014 the figures below are from that earlier run, not from the baseline now in force: `)
      + lastRun.moved.map((m) => `${m.k} ${fmtFig(m.pinned)} \u2192 ${fmtFig(m.staged)}`).join("; ") + ". The Run frame names both. Only the figures that actually changed are listed — a row of your curve that moves nothing here is a row no figure in this build reads. "
    : "";
  const [note, setNote] = useState({});
  const fileRef = useRef({});

  useEffect(() => {
    let live = true;
    asum.forEach(async (i) => {
      const a = assumptionCsv(i);
      const sha = await shaShort(new TextEncoder().encode(a.csv).buffer);
      if (live) setBase((b) => ({ ...b, [i.id]: { ...a, sha, name: slug(i.name) + "_baseline.csv" } }));
    });
    return () => { live = false; };
  }, []);

  const persist = (next) => { setStaged(next); saveSess(StagedKey(), next); };
  const take = async (id, file) => {
    if (!file) return;
    setNote((n) => ({ ...n, [id]: { t: "reading…", s: "load" } }));
    try {
      const buf = await file.arrayBuffer();
      const sha = await shaShort(buf);
      const sha64 = await shaHex(buf);
      holdBytes(id, file.name, buf);   // held here so Run can hand the engine the bytes themselves
      const pr = probe(CONTRACTS[id], file.name, new TextDecoder().decode(buf.slice(0, 64 * 1024)));
      persist({ ...staged, [id]: { name: file.name, size: file.size, sha, sha64, note: pr.note, detail: pr.note, state: pr.state, at: new Date().toLocaleTimeString() } });
      setNote((n) => ({ ...n, [id]: { t: pr.note, s: pr.state } }));
    } catch (e) { setNote((n) => ({ ...n, [id]: { t: `could not read «${file.name}» — this browser would not hand the file over (it may have moved or been renamed since you picked it). Nothing was sent to the engine; the study&rsquo;s own file stays in place.`, s: "err" } })); }
  };
  const drop = (id) => { forgetBytes(id); const next = { ...staged }; delete next[id]; persist(next); setNote((n) => ({ ...n, [id]: null })); };
  const swapped = Object.entries(staged).filter(([id, r]) => r && r.state !== "bad" && r.state !== "warn" && heldBytes().has(id)).length;
  const asmEntries = Object.entries(staged).filter(([id, r]) => asum.some((i) => i.id === id) && r);
  const asmBad = asmEntries.filter(([id, r]) => r.state === "bad" && held.has(id)).length;
  // The engine's verdict on this exact file, from the last run that read it: the frame that holds the
  // file must say when the engine rejected it, not leave the reader to find out three frames away (D-143).
  const runFaultFor = (name) => { if (!name) return null; const r = readSess(RUN_KEY, null); if (!r || !Array.isArray(r.checks)) return null;
    const bad = r.checks.filter((c) => !c.ok && c.t && String(c.t).indexOf("\u00ab" + name + "\u00bb") >= 0); return bad.length ? String(bad[0].t) : null; };

  // Viewing a saved run: show the curve THAT run used, read-only (owner 2026-12-14).
  if (runView) return <RecordedAssumptions bundle={bundle} runView={runView} />;

  return (
    <div className="stx-frame stx-frame-plain">
      <h2 className="stx-h">{frameTitle(bundle, "assumptions")}</h2>

      <div className="stx-card stx-inputs">
        {asum.map((i) => {
          // every assumption input is swappable (owner 2026-12-20): the baseline is the stored
          // bytes, your file rides to Run, and the engine reprices the book through its own cards
          const b = base[i.id]; const st = staged[i.id];
          return (
            <div key={i.id} className={"stx-row" + (st ? " on" : "")}>
              <div className="stx-rowmain">
                <h3>{i.name}</h3>
                <p>{i.plain}</p>
                <p>{st
                  ? <>your file <b>{st.name}</b> · {sizeLine(st.size)} · sha <code>{st.sha}</code>{note[i.id] && note[i.id].t === st.detail ? null : <> · {st.detail}</>}</>
                  : b ? <><b>{b.name}</b> · {b.rows} rows · {b.cols} columns · sha <code>{b.sha}</code></>
                      : <>preparing the baseline CSV…</>}</p>
                {note[i.id] && <p className={"stx-verdict " + (note[i.id].s === "ok" ? "ok" : note[i.id].s === "err" ? "err" : "load")}>{note[i.id].t}</p>}
                {st && st.state === "ok" && runFaultFor(st.name) && <p className="stx-verdict err"><b>the engine rejected this file on your last run</b> — {runFaultFor(st.name)}</p>}
              </div>
              <div className="stx-rowact">
                {st && (st.state === "bad" || st.state === "warn")
                  ? <span className="stx-linktag no">your file needs a fix</span>
                  : st && !held.has(i.id) ? <span className="stx-linktag hold">picked in an earlier visit — load it again</span>
                  : st && st.state !== "ok" ? <span className="stx-linktag">your file in force ✓ — read when you run</span>
                    : st ? <span className="stx-linktag">the engine reads it when you press run</span>
                      : <span className="stx-linktag">baseline ✓</span>}
                {st && <button className="stx-ghostbtn" onClick={() => drop(i.id)}>use the baseline instead</button>}
                {b && <a className="stx-ghostbtn" href={`data:text/csv;charset=utf-8,${encodeURIComponent(b.csv)}`} download={b.name}>download the baseline</a>}
                <span className="stx-or">or</span>
                <button className="stx-ghostbtn" onClick={() => fileRef.current[i.id] && fileRef.current[i.id].click()}>load your own file</button>
                <input ref={(el) => { fileRef.current[i.id] = el; }} type="file" hidden aria-label={`choose your own file for ${i.name}`} onChange={(e) => take(i.id, e.target.files[0])} />
              </div>
            </div>);
        })}
        <p className="stx-help stx-footnote">The baseline is what the study used. Nothing is recalculated
  in the browser, and this shipped copy reads only the published bytes. Each definition below binds
  exactly one python function — the gate refuses a second implementation anywhere in the study.
  To change an assumption (the assumption curves, the person-year rules, the benefit vocabulary) you replace
  the input file or the definition on the machine that serves the engine and re-run: every check,
  figure and page re-derives from there, and the published-frames tie decides whether the new answer
  still ties. {proof}</p>
      </div>
    </div>
  );
}

// ── frame 3 · Run ───────────────────────────────────────────────────────────
// Nothing runs until the reader presses Run. Pressing it hands the job to the local
// engine, which reads the pinned release, runs its own checks and writes a workbook of
// everything it used. The same card carries the answers, so the frame looks the same
// before and after — only the chips change.
const RUN_KEY = "om.story.engine";


// One engine figure, as a reader reads it — the same rounding the replication grid uses.
// Three inference families estimate a SIZE, and the engine already exported the 95%
// interval for every one of them — 29 tests, never drawn anywhere. The unit differs by
// family, so each gets its own words rather than one generic label that would be wrong
// two thirds of the time (D-031). Reading the exported numbers, not computing new ones.
const ciLine = (t) => {
  const ci = t && t.ci;
  if (!Array.isArray(ci) || ci.length !== 2 || !Number.isFinite(ci[0]) || !Number.isFinite(ci[1])) return null;
  const fam = String((t && t.id) || "").slice(0, 2);
  // deaths a year are printed whole, exactly as the engine's own sentence prints the slope
  // ("drift up 718/yr"); a reader cannot read 616.72189 and it implies a precision the
  // interval does not have (D-104). Rounding for display only, no new arithmetic.
  const deaths = (x) => `${Math.round(x).toLocaleString()}`;
  const txt = fam === "F1" ? `${deaths(ci[0])} to ${deaths(ci[1])} deaths a year of trend`
    : fam === "F2" ? `${deaths(ci[0])} to ${deaths(ci[1])} deaths a year of shift`
    : fam === "F3" ? `${(ci[0] * 100).toFixed(1)}% to ${(ci[1] * 100).toFixed(1)}% of its deaths land in winter` : null;
  const straddle = fam !== "F3" && ci[0] < 0 && ci[1] > 0;   // a sign test on exported numbers, not a new statistic
  return txt && <p className="stx-ci">the same run’s 95% interval — <b>{txt}</b>{straddle
    ? " — it passes through zero, so this says nothing about direction" : ""}</p>;
};

// A frame's words belong to its card, not to the page: read what the build published (D-856).
const frameWords = (bundle, key) => ((((bundle || {}).control || {}).askGuide || {}).frames || [])
  .find((f) => f.key === key) || {};
// Published card prose carries ** emphasis and {placeholder} holes for this build's own numbers.
const richText = (t, holes) => String(t || "").replace(/\{(\w+)\}/g, (whole, k) => (holes && holes[k] != null ? holes[k] : whole))
  .split("**").map((part, i) => (i % 2 ? <b key={i}>{part}</b> : part));
const frameTitle = (bundle, key, alt) => frameWords(bundle, key).name || alt || (key ? key[0].toUpperCase() + key.slice(1) : "");
const fmtFig = (v) => (typeof v === "number" ? v.toLocaleString(undefined, { maximumFractionDigits: 5 }) : String(v));
const RANK = { failed: 0, waiting: 1, queued: 1, passed: 2 };

function FrameRun({ d, set, dev, bundle, report, notes, replaced, linked }) {
  const [eng, setEng] = useState(() => readSess(RUN_KEY, null));
  const [open, setOpen] = useState({});
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  const [staged] = useState(() => readSess(STAGED_KEY, {}));
  const swapped = Object.entries(staged).filter(([id, r]) => r && r.state !== "bad" && r.state !== "warn" && heldBytes().has(id)).length;
  const files = (d.abs && d.abs.files) || [];

  const mine = files.filter((f) => staged[f.id]);
  const onDisk = files.filter((f) => !staged[f.id]);
  const badIn = mine.filter((f) => (staged[f.id] || {}).state === "bad");
  const head = ((d.cmeta || {}).headline) || {};
  const asmIds = d.inputs.filter((i) => i.kind === "assumption").map((i) => i.id);
  const asmStaged = Object.entries(staged).filter(([k]) => asmIds.includes(k));
  const badAsm = asmStaged.filter(([, s]) => s && s.state === "bad");
  const held = heldBytes();
  const asmHeld = asmStaged.filter(([k]) => held.has(k));   // only bytes this tab still holds can be in force
  const handed = Object.keys(staged).filter((id) => held.has(id));
  const stranded = Object.keys(staged).filter((id) => !held.has(id));
  const swapNote = !mine.length ? ""
    : ` · ${handed.filter((id) => files.some((f) => f.id === id)).length} replaced in this browser, held in this tab and handed to the engine when you press run`
      + (stranded.length ? ` · ${stranded.length} picked in an earlier visit — this tab no longer holds the bytes, load the file again to run on it` : "");
  const browser = [
    // no external release, no pin to keep current: the build hashes its own files (owner 2026-12-19)
    { k: "Input files pinned", ok: files.length > 0 && badIn.length === 0, hard: badIn.length > 0,
      t: `${files.length} input files are hashed and pinned by sha256 in this build (${onDisk.map((f) => f.sha10.slice(0, 6)).join(", ") || "none"})${swapNote}${badIn.length ? ` — ${badIn.length} of them failed their table contract` : ""}` },
    { k: "Claims window", ok: !!head.window && head.claims > 0,
      t: `claims window ${head.window || "—"}: ${fmtInt(head.claims || 0)} claims against ${fmtFig(head.expected)} expected, every claim month counted by the engine's own rows${head.benefits && head.benefits.length ? ` across ${head.benefits.length} benefit lines` : ""}` },
    { k: "Assumption file", ok: asmHeld.length ? badAsm.length === 0 : asmStaged.length === 0, hard: asmHeld.length > 0 && badAsm.length > 0,
      t: asmHeld.length && badAsm.length ? `${badAsm.length} replaced file did not behave like an IBNR curve: ${badAsm[0][1].note}`
        : asmHeld.length ? `${asmHeld.length} replaced file hashed and probed against the factor contract — held in this tab, and handed to the engine when you press run`
        : asmStaged.length ? `the study's own factor curve is in force — the file you picked earlier is no longer held by this tab, so nothing can read it; load it again to run on it`
                           : "the study's own factor curve is in force — the engine reads it row by row and fails it if a row is not a factor" },
    { k: "Multiple-comparison preflight",
      ok: !!d.engTests && d.engTests === d.nTests,
      hard: !!d.engTests && d.engTests !== d.nTests,
      t: !d.engTests
        ? "no engine battery in this bundle — the findings on the Inference frame were tested in the browser, so no family-wise correction is claimed here"
        : d.engTests !== d.nTests
          ? `the engine declared ${d.engTests} tests but this page is holding ${d.nTests} — the α on screen is not the engine's`
          : `${d.nTests} tests counted by the engine before any result was seen → α = ${fmtAlpha(d.studyAlpha)}${d.engAlpha ? " (the α the engine exported)" : " (Bonferroni across the whole family; this bundle ships no α)"}` },
  ];
  const passed = browser.filter((b) => b.ok).length;
  const preFailed = browser.filter((b) => !b.ok && b.hard).length;
  const waiting = browser.length - passed - preFailed;
  const checks = (eng && eng.checks) || [];
  const engPassed = checks.filter((c) => c.ok).length;
  const allGood = !!eng && engPassed === checks.length && !waiting;
  const repl = eng && eng.replication;

  // What this tab can actually hand the engine: only files whose bytes it still holds.
  const stagedPayload = () => {
    const out = {};
    Object.keys(staged).forEach((id) => {
      const h = held.get(id);
      if (!h) return;
      out[id] = { name: h.name || staged[id].name || id, sha256: staged[id].sha64 || "", data_b64: toB64(h.buf) };
    });
    return out;
  };

  const running = useRef(false);   // three fast clicks must not start three engine runs
  const go = async () => {
    if (running.current) return;
    running.current = true;
    setBusy(true); setErr(null);
    const payload = stagedPayload();
    const useStaged = Object.keys(payload).length > 0;
    try {
      const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 180000);
      const r = useStaged
        ? await fetch(`${EB}/api/run_pipeline`, {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ files: payload }), signal: ctl.signal })
        : await fetch(`${EB}/api/run_pipeline`, { signal: ctl.signal });
      clearTimeout(t);
      const j = await r.json();
      if (!j.checks) throw new Error(r.ok ? (j.error || "the engine returned no checks")
                                          : `refused this run: ${j.error || "HTTP " + r.status}`);
      setEng(j); saveSess(RUN_KEY, j);
      // finished = saved, with this tab's assembly inside the bytes (owner 2026-12-14); the tab
      // remembers its own record id so Sign off and Publish stamp THIS run, not a fixed slot.
      autoRecordLastRun(bundle, j, { report, notes })
        .then((rec) => { if (rec) saveSess(RUNREC_KEY, rec.id); });
      window.dispatchEvent(new Event("om-ran"));          // un-gates the result frames in place
    } catch (e) {
      setErr(String((e && e.message) || e).slice(0, 240));
      setEng(null); saveSess(RUN_KEY, null);   // a refused run must not keep the last run's passes on screen
      window.dispatchEvent(new Event("om-ran"));  // and a refused run must close the result frames again
    }
    setBusy(false);
    running.current = false;
  };

  const STAGE_ORDER = ["input", "assumption", "calculation", "output"];
  const groups = [{ stage: "preflight", items: browser.map((c) => ({ k: c.k, t: c.t,
    state: /^not applicable/.test(c.t) ? "na" : (c.ok ? "passed" : (c.hard ? "failed" : "waiting")) })) }];
  if (eng) STAGE_ORDER.forEach((st) => {
    const its = checks.filter((c) => c.stage === st);
    if (its.length) groups.push({ stage: st, items: its.map((c) => ({ k: c.k, t: c.t, state: c.ok ? "passed" : "failed" })) });
  });
  else STAGE_ORDER.forEach((st) => groups.push({ stage: st, items: [{ k: `${st[0].toUpperCase()}${st.slice(1)} checks`, t: ((((bundle || {}).control || {}).askGuide || {}).stage_blurbs || {})[st] || "", state: "queued" }] }));

  const ranOn = eng && eng.staged ? (eng.inputs || []).filter((i) => String(i.source).indexOf("staged") === 0) : [];
  const chip = busy ? (handed.length ? "running the engine on your files…" : "running the engine…")
    : err ? "engine did not answer — nothing checked"
    : eng ? `${allGood ? (eng.staged ? "your files checked — " : "run complete — ") : ""}${engPassed}/${checks.length} engine checks passed${allGood ? "" : ` · ${checks.length - engPassed} failed — read it below`} · checked ${ago(eng.runAt)}${preFailed ? ` · ${preFailed} of the ${browser.length} checks this tab makes failed` : waiting ? ` · ${waiting} of the ${browser.length} checks this tab makes are still waiting` : ""}`
    : `${passed} preflight passed${preFailed ? ` · ${preFailed} failed` : ""}${waiting ? ` · ${waiting} waiting` : preFailed ? "" : " · nothing blocking"}`;

  return (
    <div className="stx-frame stx-frame-plain">
      <h2 className="stx-h">{frameTitle(bundle, "run")}</h2>
      {/* one button, one bar (owner 2026-12-27): the frame's job is to run everything and to make
          it unmistakable whether THIS tab has run. The bar sweeps while the engine works and
          lands full green with the check tally when it answers — nothing is faked: the engine
          answers once, so the bar shows work-then-done, not invented step counts. */}
      <div className={"stx-card stx-runbar" + (busy ? " busy" : (eng && !err) ? " done" : "")}>
        <div className="stx-runbar-row">
          <button className="stx-btn" disabled={busy} onClick={go}>{busy ? "running the engine…" : replaced ? (eng ? `run everything again — on your ${replaced} file${replaced > 1 ? "s" : ""}` : `run everything on your ${replaced} file${replaced > 1 ? "s" : ""}`) : eng ? "run everything again" : "▶  run everything"}</button>
          <span className="stx-runbar-note">{busy ? (handed.length ? "the engine is checking your files, start to finish…" : "the engine is re-reading the release, start to finish…")
            : err ? "the engine did not answer — nothing was checked"
            : eng ? <>✓ this tab has run · {engPassed}/{checks.length} checks passed{engPassed === checks.length ? "" : ` · ${checks.length - engPassed} FAILED`} · checked {ago(eng.runAt)} · saved as its own record{swapped ? " on your replaced files" : ""}</>
            : "not run yet — one press runs every input, assumption, calculation and output check, start to finish"}</span>
        </div>
        <div className="stx-runbar-track" role="progressbar" aria-valuenow={eng && !busy && !err ? 100 : 0} aria-valuemin={0} aria-valuemax={100}>
          <span className="stx-runbar-fill" />
        </div>
        {d.hint ? <p className="stx-help">{d.hint}</p> : null}
      </div>
      {swapped ? <p className="stx-verdict ok"><b>{swapped} file{swapped > 1 ? "s" : ""} replaced:</b>{handed.length ? ` held in this tab — pressing run hands the engine those bytes and it re-runs every check on them.` : " hashed in an earlier visit — this tab no longer holds their bytes, so load the file again before running."}{stranded.length ? ` ${stranded.length} of them were picked before this reload and cannot be re-read from disk.` : ""}</p> : null}
      <div className="stx-card stx-inputs">
        <div className="stx-cardhead">
          <h3>Checks</h3>
          <span className={"stx-chip" + (allGood && !err ? " ok" : "")}>{chip}</span>
        </div>
        {eng && eng.staged ? (
          <p className="stx-verdict ok">
            {ranOn.map((i, n) => <span key={i.name}>{n ? ", " : ""}ran on YOUR <b>{i.name}</b> · sha <code>{String(i.sha256).slice(0, 8)}</code></span>)}
            {" — "}<b>{eng.against}</b>. The engine hashed each file as it arrived.
          </p>) : null}
        {groups.map((g) => {
          const worst = g.items.slice().sort((a, b) => RANK[a.state] - RANK[b.state])[0];
          const row = (c) => (
            <div key={c.k} className="stx-row stx-sub">
              <div className="stx-rowmain"><h3>{c.k}</h3><p>{c.t}</p></div>
              <div className="stx-rowact">{c.state === "passed" ? <span className="stx-linktag">passed ✓</span>
                : c.state === "failed" ? <span className="stx-state fail">failed</span> : <span className="stx-state">{c.state}</span>}</div>
            </div>);
          if (g.items.length === 1) {
            const c = g.items[0];
            return (
              <div key={g.stage} className={"stx-row" + (c.state === "queued" ? " quiet" : "")}>
                <div className="stx-rowmain"><h3><span className="stx-stage">{g.stage}</span> {c.k}</h3><p>{c.t}</p></div>
                <div className="stx-rowact">{c.state === "na" ? <span className="stx-linktag">not applicable</span>
                  : c.state === "passed" ? <span className="stx-linktag">passed ✓</span>
                  : c.state === "failed" ? <span className="stx-state fail">failed</span> : <span className="stx-state">{c.state}</span>}</div>
              </div>);
          }
          return (
            <div key={g.stage} className={"stx-group" + (open[g.stage] ? " open" : "")}>
              <button className="stx-grouph" onClick={() => setOpen((o) => ({ ...o, [g.stage]: !o[g.stage] }))}
                      aria-expanded={!!open[g.stage]}>
                <span className="stx-caret">{open[g.stage] ? "▾" : "▸"}</span>
                <span className="stx-stage">{g.stage}</span>
                <span className="stx-gsum">{g.items.length} checks · {worst.state !== "passed"
                  ? `${worst.state} on ${worst.k}: ${worst.t}`
                  : (g.stage === "output" && repl) ? `Python ↔ Excel: ${repl.passed}/${repl.count} figures replicated`
                  : "all passed"}</span>
                <span className={"stx-chip" + (worst.state === "passed" ? " ok" : "")}>{worst.state}</span>
              </button>
              {open[g.stage] && g.items.map(row)}
            </div>);
        })}
        {repl && (
          <div className="stx-repl">
            <div className="stx-replh"><b>Python ↔ Excel replication</b>
              <span>{repl.passed} of {repl.count} figures the workbook calculated with its own formulas equal the numbers Python computed from the same landed cells</span></div>
            <div className="stx-replgrid">
              {repl.pairs.map(([k, ex, py]) => (
                <div key={k} className="stx-replrow"><span>{k}</span><code>{typeof ex === "number" ? ex.toLocaleString(undefined, { maximumFractionDigits: 5 }) : ex}</code><code>{typeof py === "number" ? py.toLocaleString(undefined, { maximumFractionDigits: 5 }) : py}</code></div>))}
            </div>
          </div>)}
        {eng && eng.staged && (eng.moved || []).length ? (
          <div className="stx-repl">
            <div className="stx-replh"><b>Moved against the pinned release</b>
              <span>{eng.moved.length} headline figure{eng.moved.length > 1 ? "s" : ""} changed because the engine read your files, not the ones shipped with this build</span></div>
            <div className="stx-replgrid">
              {eng.moved.map((m) => (
                <div key={m.k} className="stx-replrow"><span>{m.k}</span><code>pinned {fmtFig(m.pinned)}</code><code>yours {fmtFig(m.staged)}</code></div>))}
            </div>
          </div>) : null}
        {eng && eng.staged ? <p className="stx-help stx-runline">A staged run re-checks the engine on your own bytes. The figures on the frames around this one still come from the build this page ships with — they only move when a run is recorded and opened from Inputs.</p> : null}
        {eng && (eng.unknownRoles || []).length ? (
          <p className="stx-help stx-runline"><b>{eng.unknownRoles.length} thing{eng.unknownRoles.length > 1 ? "s were" : " was"} handed over that this build has no table for</b> — {eng.unknownRoles.join(" · ")}. The engine took the bytes and read nothing out of them, so no figure on this page depends on {"them"}.
        </p>) : null}
        {eng && (eng.bytesFrom || []).length ? (
          <p className="stx-help stx-runline"><b>What this run is filed under, and what it actually read</b> — the record is
            stamped <b>{prettyPeriod(eng.period)}</b> (the pinned manifest the checks were run against), but the bytes came from the files
            you supplied{eng.bytesPeriod ? <> — <b>{eng.bytesPeriod}</b> —</> : null} <span className="mono">{eng.bytesFrom.join(", ")}</span>.
            Where the two differ, what that run measured came from <b>your files</b>, not the {prettyPeriod(eng.period)} release.</p>
        ) : null}
        {eng && eng.workbook && <p className="stx-help stx-runline">run workbook <code>{eng.workbook.path}</code>{eng.workbook.stageChecks ? ` · ${eng.workbook.stageChecks} stage verdicts written into that file${eng.workbook.stageChecksSheet ? ` (sheet “${eng.workbook.stageChecksSheet}” — the recalculated copy holds values only)` : ""}` : ""} · {eng.workbook.kb} KB · sha <code>{eng.workbook.sha10}</code> — {eng.workbook.formulas || 0} live formulas, recalculated by a spreadsheet engine in <b>{eng.seconds}s</b>. Inputs, assumptions, calculations, checks and output in one file. Release <b>{prettyPeriod(eng.period)}</b>, run {new Date(eng.runAt).toLocaleString()}. {d.outputs && d.outputs.length ? <>What this run writes is that one file — {repl ? <b>{repl.count} output figures</b> : <>its output figures</>} recalculated by live formulas and read back against Python, plus the {eng.checksTotal} checks above. The <b>{d.outputs.length}</b> figures, pivots and decks this page reads are the shipped snapshot of <b>{prettyPeriod(eng.period)}</b>: a run re-checks them, it cannot rebuild them.</> : ""}</p>}
        {err && <p className="stx-verdict err">{/fetch|network|could not connect/i.test(err)
          ? <>the engine did not answer ({err}) — start it with <code>scripts/pipeline_serve.py</code>. Nothing was checked.</>
          : <>nothing was checked — the engine would not take these files ({err}). Fix what it names and run again.</>}</p>}
      </div>
      {/* the engine's own step record — what the retired Pipeline tab's timeline showed, now in the
          run frame (owner 2026-12-15: the tabs go, every ability stays in the story). The steps are
          read from the bytes in view: a saved record shows the steps its run recorded. */}
      {((((bundle || {}).control) || {}).jobs || []).length > 0 && (
        <div className="stx-card">
          <div className="stx-cardhead">
            <h3>the steps this run’s record lists</h3>
            <span className="stx-chip">{(((bundle || {}).control) || {}).jobs.length} steps</span>
          </div>
          <p className="stx-help">what the engine card declares it does, in its declared order — names, states and plain-English findings, straight from the bytes in view.</p>
          {((((bundle || {}).control) || {}).jobs || []).map((j, i) => (
            <div key={j.id || i} className="stx-row">
              <div className="stx-rowmain">
                <h3>{i + 1} · {j.name}</h3>
                {(j.plain || j.note) && <p>{j.plain || j.note}{j.status && j.status.note ? <> <em>· {j.status.note}</em></> : null}</p>}
              </div>
              <span className="stx-state">{(j.status && j.status.state) || "fresh"}</span>
            </div>))}
        </div>)}
    </div>
  );
}

// ── frame 5 · Inference ───────────────────────────────────────────────────
// A report item is either a figure block ("weekly") or one single finding
// ("f:F1-Cancer"), so a result can go into the report without dragging its whole
// family in. Desktop reads the list and opens the pop-up on the right; a phone has
// no pop-up, so every card carries its own insight, evidence graph and add button.
const FKEY = (id) => "f:" + id;
// "this run read" is only true of a run on the pinned release: after a staged run the
// figures on these frames still come from the build's own export, and saying otherwise
// credits the reader's file with numbers it never produced.
// Three honest states, not two: a tab that has never run has no "this run" to credit,
// a staged run moved nothing here, and only a run on the pinned release really read it.
const runMode = () => { const r = readSess(RUN_KEY, null); return !r ? "none" : (r.staged ? "staged" : "pinned"); };
const provenance = (job, dev, mode) => (job && <p className="stx-help">computed by the engine{mode === "pinned"
  ? ", from the release this run read"
  : mode === "staged"
    ? ", from the release this build was made from — your last run re-checked the engine on your own bytes, which cannot move these figures"
    : ", in the run that built this page — from the release this build was made from; nothing has been run in this tab"}{dev && <> · <code>{job}</code></>}</p>);
// A run that failed its own checks cannot present its figures as verified: the checks are
// the gate between the calculation and the output, so wherever the figures appear, the
// failures appear with them (audit M3). Three provenance states stay honest (D-113): with
// no run in this tab there is nothing to qualify, and a passing run says nothing.
const runFaults = () => {
  const r = readSess(RUN_KEY, null); if (!r) return null;
  const cs = r.checks || []; const bad = cs.filter((c) => !c.ok);
  return cs.length && bad.length
    ? { bad, total: cs.length, at: r.runAt, period: r.period, staged: !!r.staged, on: r.staged ? "your own staged files" : "the release this run read" }
    : null;
};
const faultSuffix = () => { const f = runFaults(); return f
  ? ` — WITH ${f.bad.length} OF THE ENGINE'S ${f.total} CHECKS FAILING (${f.bad.map((c) => c.t || c.k).slice(0, 3).join("; ")}${f.bad.length > 3 ? ", and more" : ""})` : ""; };
// The engine stamps its runs in UTC to the second; a reader needs their own clock, not a machine
// format (D-035, D-104). An unparseable stamp is still printed rather than hidden.
const whenRead = (s) => { const d = new Date(s); return isNaN(d.getTime()) ? String(s)
  : d.toLocaleString(undefined, { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" }); };
// A record's own state, in words the reader can act on (owner 2026-12-17): the shipped run and
// incomplete runs are shown, never hidden — read the report must show every run the store holds.
export const runStateWord = (r) => {
  if (r.id === "baseline") return "the shipped run — built from the pinned release, not run in a tab";
  if (!r.run || typeof r.run.passed !== "number" || !(r.run.total > 0)) return "no run attached — shipped figures, nothing checked in that tab";
  const done = r.run.passed >= r.run.total;
  return done
    ? `complete · ${r.run.passed}/${r.run.total} engine checks${r.run.staged ? " · on its own files, not this release" : ""}`
    : `incomplete — ${r.run.total - r.run.passed} of ${r.run.total} engine checks failed`;
};
// RunPicker — the saved-run chooser (owner 2026-12-14): every saved process, its date and whether a
// person signed it off, opened from the front door, the empty frames, or anywhere else that offers
// "open a saved run". The list is read fresh from the shared store each time it opens. Since
// 2026-12-17 it shows EVERY record — shipped baseline included, complete or incomplete — and each
// record carries a two-step remove (owner 2026-12-28: EVERY record removes, the shipped baseline
// included — superseding the old store refusals; removing the published run unpublishes the store,
// and the app then honestly reads "nothing has been published yet").
export function RunPicker({ bundle, heading, onOpen, onClose }) {
  const [runs, setRuns] = useState(null);
  const [confirmId, setConfirmId] = useState(null);
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(null);
  useEffect(() => {
    let live = true;
    (async () => {
      const j = await sharedReportList(bundle);
      if (!live) return;
      setRuns((j || readRuns()) || []);
    })();
    return () => { live = false; };
  }, [bundle]);
  const remove = async (r) => {
    setBusy(r.id); setMsg(null);
    const res = await deleteReport(r);
    setBusy(null); setConfirmId(null);
    if (res.ok) { setRuns(res.reports); setMsg({ ok: true, t: `«${r.name}» removed — its figures and its pin folder are gone from the store.` }); }
    else setMsg({ ok: false, t: res.error });
  };
  return (
    <div className="stx-zoom om-pick" role="dialog" aria-modal="true" aria-label={heading} onClick={onClose}>
      <div className="stx-zoomcard om-pick-card" onClick={(e) => e.stopPropagation()}>
        <div className="stx-cardhead"><h3>{heading}</h3><button className="stx-ghostbtn" onClick={onClose}>close ✕</button></div>
        <p className="stx-help">a finished run is saved the moment it completes — opening one loads it exactly as saved, in this browser, without changing what is published.</p>
        {runs === null && <p className="stx-help">reading the saved runs…</p>}
        {runs && runs.length === 0 && <p className="stx-help">nothing has been saved yet — a run is saved automatically the moment it finishes.</p>}
        {runs && runs.map((r) => {
          const so = r.run && r.run.signoff;
          return (
            <div key={r.id} className="stx-row om-pick-row"><div className="stx-rowmain">
              <h3>{r.name}</h3>
              <p>{r.run ? `ran ${whenRead(r.run.at || r.run.runAt || r.saved_at)} · ` : ""}{runStateWord(r)}</p>
              <p className={"om-pick-so" + (so ? " ok" : "")}>{so ? `✓ signed off · ${so.by} · ${whenRead(so.at)}` : "○ not signed off yet"}</p>
              <p className="stx-help">saved {r.saved_at} · {r.kb} KB</p>
              {confirmId === r.id && (
                <p className="stx-help om-pick-confirm">remove «{r.name}»? its figures, its inputs and its sign-off go with it — if it is the published run, the store goes unpublished with it.
                  {" "}<button className="stx-btn sm" onClick={() => remove(r)} disabled={busy === r.id}>{busy === r.id ? "removing…" : "remove it"}</button>{" "}
                  <button className="stx-ghostbtn" onClick={() => setConfirmId(null)}>keep</button>
                </p>)}
            </div>
            <span className="om-pick-acts">
              {confirmId !== r.id && <button className="stx-ghostbtn sm" onClick={() => setConfirmId(r.id)} title="remove this record from the store">remove</button>}
              <button className="stx-btn sm" onClick={() => onOpen(r)}>open →</button>
            </span></div>
          );
        })}
        {msg && <p className={"stx-verdict " + (msg.ok ? "ok" : "err")}>{msg.t}</p>}
      </div>
    </div>
  );
}
// "run fresh numbers" means COMPLETELY new (owner 2026-12-17): the tab forgets staged files, the
// staged curve, its last run and sign-off, its assembled report, notes and pivot cuts — every frame
// starts empty and the next run becomes its own new record. Keys are the story's own session keys;
// shared records are never touched.
// Entering through Inputs resets this tab's run picture (owner 2026-12-20): every pass starts at
// the funnel mouth, and until the run happens again the post-run frames are empty — the run has
// not been done yet in this pass. Staged files, the bench and the pivot cuts stay: they are the
// reader's working material, not run output.
export function clearRunArtifacts() {
  [RUN_KEY, SIGNOFF_KEY, RUNREC_KEY, REPORT_KEY, NOTES_KEY, ALPHA_KEY]
    .forEach((k) => { try { sessionStorage.removeItem(k); } catch { /* storage refused */ } });
}
// Entering fresh also drops the OPEN record (owner 2026-12-21): a pass that starts at the
// funnel mouth must not carry a saved run's figures in its post-run frames — the run has
// not happened in this pass, whether the record was open this session or remembered across
// refreshes. om.recordView is App's binding key; the event lets App drop its side too.
export function resetFreshTab() {
  ["om.pipeline.staged", RUN_KEY, SIGNOFF_KEY, "om.story.report", "om.story.notes",
   "om.story.alpha", "om.story.pivots", "om.story.bench", RUNREC_KEY, "om.recordView"]
    .forEach((k) => { try { sessionStorage.removeItem(k); } catch { /* storage refused */ } });
  try { for (const [id] of heldBytes()) forgetBytes(id); } catch { /* a dead file handle must not stop the reset */ }
  try { window.dispatchEvent(new Event("om-clear-record")); } catch { /* a tab without events has nothing showing */ }
}
// FrameEmptyRun — the story keeps results to the tab that made them (owner 2026-12-14): once the
// run-gated frames are opened with nothing run in this tab, they say so and offer the two honest
// ways in — run fresh, or open a saved run as it was saved. Nothing is shown from the shipped
// build pretending to be this tab's result.
function FrameEmptyRun({ bundle, set, loadSaved, title }) {
  const [pick, setPick] = useState(false);
  const [err, setErr] = useState(null);
  // A fresh run enters at Inputs (owner 2026-12-14) — read from the card's own frame list, never a
  // typed position: Inputs first, then the run happens in frame 3 and un-gates this one.
  const cardFrames = (((bundle || {}).control || {}).askGuide || {}).frames || [];
  const startF = cardFrames.find((x) => x.key === "inputs") || cardFrames.find((x) => x.key === "run");
  return (
    <div className="stx-frame">
      <h2 className="stx-h">{title}</h2>
      <div className="stx-card stx-emptyrun">
        <span className="stx-empty-ico" aria-hidden="true">▤</span>
        <h3>nothing has been run in this tab yet</h3>
        <p className="stx-help">This story keeps its results to the tab that made them. Run the engine and its figures appear here the moment it finishes — a finished run is <b>saved automatically</b> — or open a saved run and it loads exactly as it was saved, sign-off and all.</p>
        {err && <p className="stx-verdict err">{err}</p>}
        <div className="stx-actions">
          <button className="stx-btn" title="clears this tab’s staged files, curve, last run, sign-off and notes — a completely new run"
            onClick={() => { resetFreshTab(); startF ? set({ f: startF.frame, k: startF.key }) : set({ f: 3 }); }}>▶ run fresh numbers</button>
          <button className="stx-ghostbtn" onClick={() => setPick(true)}>▤ open a saved run</button>
        </div>
      </div>
      {pick && <RunPicker bundle={bundle} heading="open a saved run"
        onOpen={(r) => loadSaved(r).then((ok) => { if (!ok) setErr("that record could not be opened from the store — it is still saved; try again."); else setPick(false); })}
        onClose={() => setPick(false)} />}
    </div>
  );
}

// Viewing a saved run, Inputs and Assumptions show what THAT run read — not this tab's current
// selection (owner 2026-12-14). The detail rides inside the record (bundle.runUsed); a record saved
// before runs carried their inputs says so honestly instead of borrowing this tab's state (D-113).
function RecordedInputs({ bundle, runView }) {
  const u = (bundle && bundle.runUsed) || null;
  const rv = runView || {};
  // A record's own bytes name its inputs even when it predates runUsed: the release it
  // pinned (abs_inputs) and what every input digested to at run time (control.inputs).
  // Old records show THAT — static, frozen, never this tab's staging. (owner 2026-12-15:
  // "the static info should be showing" — and it always was in the bytes; only the frame skipped it.)
  const c0 = (bundle && bundle.control) || {};
  const ai = c0.abs_inputs || {};
  const cards = Array.isArray(c0.inputs) ? c0.inputs : [];
  const inputs = u && Array.isArray(u.inputs) && u.inputs.length ? u.inputs
    : (u && Array.isArray(u.files) ? u.files.map((f) => ({ name: f.name, sha256: f.sha10, source: "the release this build pins", cells: f.cells })) : []);
  // The bytes this run read are kept in their own folder beside the record. This frame lists
  // what that folder holds, and every "open these bytes" re-hashes before the browser offers
  // the file — a stored file that no longer matches its pin is refused, not handed over.
  const [kept, setKept] = useState(null);
  const [note, setNote] = useState(null);
  useEffect(() => {
    if (!rv.id) return undefined;
    let live = true;
    fetch("/api/inputs?run=" + encodeURIComponent(rv.id), { cache: "no-store" })
      .then((r) => r.json().then((j) => ({ ok: r.ok, j })))
      .then(({ ok, j }) => { if (live) setKept(ok && Array.isArray(j.files) ? j.files : []); })
      .catch(() => { if (live) setKept([]); });   // no store reachable: the frame says nothing extra
    return () => { live = false; };
  }, [rv.id]);
  const keptFor = (f) => (kept || []).find((e) => f && (e.sha256 === f.sha256
    || (f.sha256 && String(e.sha256).startsWith(String(f.sha256)))));
  const openBytes = async (e) => {
    setNote({ t: `checking «${e.name}» against its pin…` });
    try {
      const r = await fetch(`/api/input?run=${encodeURIComponent(rv.id)}&name=${encodeURIComponent(e.name)}`);
      if (!r.ok) {
        const j = await r.json().catch(() => ({}));
        setNote({ t: j.error || "the store refused to hand that file over." });
        return;
      }
      const blob = await r.blob();
      const got = await shaHex(await blob.arrayBuffer());
      if (got !== e.sha256) { setNote({ t: "refused — these are not the bytes this record named." }); return; }
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob); a.download = e.name; a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 4000);
      setNote({ t: `«${e.name}» verified against its sha and opened — the bytes this run read, from its own folder.` });
    } catch { setNote({ t: "the byte store on the study machine could not be reached." }); }
  };
  const extras = (kept || []).filter((e) => !inputs.some((f) => keptFor(f) === e));
  const kbFmt = (n) => (n < 1024 ? `${n} B` : `${Math.max(1, Math.round(n / 1024)).toLocaleString()} KB`);
  return (
    <div className="stx-frame stx-frame-plain">
      <h2 className="stx-h">{frameTitle(bundle, "inputs")}</h2>
      <div className="stx-card stx-inputs">
        <div className="stx-cardhead">
          <h3>what this run read</h3>
          <span className={"stx-chip " + (u && u.staged ? "ok" : "quiet")}>{u ? (u.staged ? "ran on your own files" : "ran on the files shipped with the build") : "recorded run"}</span>
        </div>
        {!u && <p className="stx-help">This is the recorded run <b>{rv.name || "saved run"}</b>. It was saved before runs carried byte-exact hashes of their inputs — so this shows what the record itself names: the input bundle it read, and what each input digested to when it ran. Frozen as exported, not this tab’s current selection.</p>}
        {!u && ai.period && (
          <div className="stx-row on">
            <div className="stx-rowmain">
              <h3>{prettyPeriod(ai.period)}</h3>
              <p>{ai.release ? (String(ai.release).startsWith("http")
                ? <>bundle <a href={String(ai.release)} target="_blank" rel="noreferrer">source</a></>
                : <>input bundle: {String(ai.release)}</>) : null}{ai.fetched ? <> · assembled {whenRead(ai.fetched)}</> : null}</p>
            </div>
            <div className="stx-rowact"><span className="stx-linktag">pinned by this record ✓</span></div>
          </div>)}
        {!u && (ai.files || []).map((f, i) => (
          <div key={"ai" + i} className="stx-row">
            <div className="stx-rowmain">
              <h3>{f.name}</h3>
              <p>sha <code>{f.sha10}</code> · {typeof f.kb === "number" ? f.kb.toLocaleString() : f.kb} KB{f.feeds ? <> · feeds {f.feeds}</> : null}</p>
            </div>
            <div className="stx-rowact"><span className="stx-linktag">from the release ✓</span></div>
          </div>))}
        {!u && cards.map((ci, i) => (
          <div key={"ci" + i} className="stx-row">
            <div className="stx-rowmain">
              <h3>{ci.name}</h3>
              <p>{(ci.stats || []).map((s) => `${s.k} ${s.v}`).join(" · ")}{ci.digest ? <> · digest <code>{String(ci.digest).slice(0, 12)}</code></> : null}</p>
            </div>
            <div className="stx-rowact"><span className={"stx-linktag" + (ci.kind === "assumption" ? " you" : "")}>{ci.kind === "assumption" ? "the assumption ✓" : "checked in ✓"}</span></div>
          </div>))}
        {u && <p className="stx-help">This is the recorded run <b>{rv.name || "saved run"}</b>{rv.stamp && rv.stamp.at ? <> · ran {whenRead(rv.stamp.at)}</> : null}. These are the exact files it read, frozen as saved — not this tab’s current selection.{u.against ? <> {u.against}.</> : null}</p>}
        {inputs.map((f, i) => {
          const e = keptFor(f);
          return (
            <div key={i} className="stx-row">
              <div className="stx-rowmain">
                <h3>{f.name}</h3>
                <p>{f.sha256 ? <>sha <code>{String(f.sha256).slice(0, 12)}</code> · </> : null}{f.source || "read by the engine"}{f.replaces ? <> · replaces {f.replaces}</> : null}{typeof f.cells === "number" ? <> · {f.cells.toLocaleString()} cells</> : null}{e ? <> · <b>bytes kept ✓</b> ({kbFmt(e.bytes)}, {e.kept_from})</> : null}</p>
              </div>
              <div className="stx-rowact">
                {e ? <button className="stx-ghostbtn" onClick={() => openBytes(e)}
                  title="re-checked against the recorded sha before the browser offers it">⭳ open these bytes</button>
                  : <span className={"stx-linktag" + (String(f.source || "").indexOf("staged") === 0 ? " you" : "")}>{String(f.source || "").indexOf("staged") === 0 ? "your file ✓" : "from the release ✓"}</span>}
              </div>
            </div>
          );
        })}
        {extras.length > 0 && <p className="stx-help">also kept in this run’s folder: {extras.map((e) => (
          <button key={e.sha256} className="stx-ghostbtn" onClick={() => openBytes(e)}
            title="re-checked against the recorded sha before the browser offers it">⭳ {e.name} ({kbFmt(e.bytes)})</button>
        ))}.</p>}
        {note && <p className="stx-verdict load">{note.t}</p>}
        {kept && kept.length > 0 && <p className="stx-help">the bytes this run read live beside the record, in <code>data/inputs/{rv.id}</code> on the study machine — read-only, and every open re-verifies the hash.</p>}
        {u && <p className="stx-help stx-footnote">release {prettyPeriod(u.period)}{rv.stamp ? <> · {rv.stamp.passed}/{rv.stamp.total} engine checks</> : null}. Nothing here is editable — it is the record as saved. Use “back to current” above to return to this tab’s own inputs.</p>}
      </div>
    </div>
  );
}

function RecordedAssumptions({ bundle, runView }) {
  const u = (bundle && bundle.runUsed) || null;
  const a = u && u.assumption;
  const rv = runView || {};
  // Like Inputs: an old record still says what it declared — its own exported assumption
  // card carries the stats and digest the engine saw at run time, even without runUsed.
  const acards = Array.isArray(((bundle || {}).control || {}).inputs) ? bundle.control.inputs : [];
  const acard = !u ? (acards.find((x) => x && x.kind === "assumption") || null) : null;
  const csv = a && Array.isArray(a.rows) && a.rows.length
    ? (a.cols || []).join(",") + "\n" + a.rows.map((r) => r.map((c) => (typeof c === "number" ? String(c) : JSON.stringify(c))).join(",")).join("\n") + "\n"
    : null;
  const moved = (u && Array.isArray(u.moved)) ? u.moved : [];
  return (
    <div className="stx-frame stx-frame-plain">
      <h2 className="stx-h">{frameTitle(bundle, "assumptions")}</h2>
      <div className="stx-card stx-inputs">
        <div className="stx-cardhead">
          <h3>the assumption this run used</h3>
          <span className={"stx-chip " + (a && String(a.source || "").indexOf("staged") === 0 ? "ok" : "quiet")}>{a ? (String(a.source || "").indexOf("staged") === 0 ? "your own curve" : "the baseline") : "recorded run"}</span>
        </div>
        {!u && acard && (
          <div className="stx-row on">
            <div className="stx-rowmain">
              <h3>{acard.name}</h3>
              <p>{(acard.stats || []).map((s) => `${s.k} ${s.v}`).join(" · ")}{acard.digest ? <> · digest <code>{String(acard.digest).slice(0, 12)}</code></> : null}</p>
              <p className="stx-help">This is what the record itself declares the run used — frozen as exported, not this tab’s current selection. The exact curve row-by-row was not stored inside records saved before runs carried their assumption; the digest above is its identity as the engine saw it.</p>
            </div>
            <div className="stx-rowact"><span className="stx-linktag you">as declared ✓</span></div>
          </div>)}
        {!u && !acard && <p className="stx-verdict load">this record was saved before runs carried their assumption — and its own bytes do not name a curve either. Run fresh, or open a newer run, to see the exact curve a run read.</p>}
        {u && !a && <p className="stx-verdict load">this run did not record an assumption curve.</p>}
        {a && (
          <div className="stx-row on">
            <div className="stx-rowmain">
              <h3>{a.name}</h3>
              <p>{a.sha256 ? <>sha <code>{String(a.sha256).slice(0, 12)}</code> · </> : null}{(a.rows || []).length} rows · {(a.cols || []).length} columns · {a.source}</p>
              <p className="stx-help">the exact curve this run read{a.readAs && a.readAs !== a.name ? <> (stored as {a.readAs})</> : null} — frozen as saved, not this tab’s current selection.</p>
            </div>
            <div className="stx-rowact">
              {csv && <a className="stx-ghostbtn" href={`data:text/csv;charset=utf-8,${encodeURIComponent(csv)}`} download={(a.name || "assumption").replace(/[^\w.-]+/g, "_") + "_used.csv"}>download the curve used</a>}
            </div>
          </div>)}
        {u && (moved.length
          ? <p className="stx-note">figures this curve moved against the pinned release: {moved.map((m) => `${m.k} ${fmtFig(m.pinned)} → ${fmtFig(m.staged)}`).join("; ")}. Only figures that actually changed are listed.</p>
          : <p className="stx-help stx-footnote">this curve moved no headline figure against the pinned release — the figures this run published are the baseline’s own.</p>)}
        {u && <p className="stx-help stx-footnote">Nothing here is editable — it is the record as saved. Use “back to current” above to return to this tab’s own assumption.</p>}
      </div>
    </div>
  );
}

// Viewing a saved run, the Sign off frame shows THAT record's stamp — who signed, what they
// approved, and what was done underneath it — never this browser's approvals (D-877, D-889).
// The recorded Run frame shows the process that made the record — the engine's own exported
// verification blocks, frozen in the record's bytes — not this tab's run state. (owner
// 2026-12-15: opening a saved report should show what ran, on what, and what it proved.)
function RecordedRun({ bundle, runView }) {
  const rv = runView || {};
  const c = (bundle && bundle.control) || {};
  const m = c.meta || {};
  const h = m.headline || null;
  const blocks = (((bundle || {}).verification) || {}).blocks || [];
  const metrics = blocks.find((b) => b.k === "metrics");
  const table = blocks.find((b) => b.k === "table");
  const notes = blocks.filter((b) => b.k === "h2" || b.k === "caption").map((b) => b.text);
  const vs = rv.stamp || {};
  // The record's own bytes outrank the index tally: the frame states what the saved export
  // proves (meta checks + verification), and says so when the index tallied differently.
  const own = (typeof m.checks_passed === "number" && typeof m.checks_total === "number")
    ? { passed: m.checks_passed, total: m.checks_total } : null;
  const shown = own || vs;
  const disagree = own && vs.total && (vs.passed !== own.passed || vs.total !== own.total);
  return (
    <div className="stx-frame stx-frame-plain">
      <h2 className="stx-h">{frameTitle(bundle, "run")}</h2>
      <div className="stx-card">
        <div className="stx-cardhead">
          <h3>the process that made this record</h3>
          <span className={"stx-chip " + (shown.total && shown.passed < shown.total ? "bad" : "ok")}>{shown.total ? `${shown.passed}/${shown.total} engine checks` : "recorded run"}</span>
        </div>
        <p className="stx-help">This is the recorded run <b>{rv.name || "saved run"}</b>{vs.at ? <> · ran {whenRead(vs.at)}</> : null} — exactly what the engine reported when it ran, frozen inside the record. Nothing here is re-run or recomputed by the browser.{disagree ? <> When it ran, the engine reported <b>{vs.passed}/{vs.total}</b> core checks; this record’s export carries the full <b>{own.total}</b>-check verification suite, shown below.</> : null}{rv.savedAt ? <> · saved {rv.savedAt}</> : null}</p>
        {h && typeof h.claims === "number" && typeof h.expected === "number" && <p className="stx-verdict"><b>{Number(h.claims).toLocaleString()}</b> claims against <b>{Number(h.expected).toLocaleString()}</b> expected — A/E <b>{h.ae}</b> over <b>{h.window}</b>{metrics ? <> · {(metrics.items || []).map((i) => `${i.label} ${i.value}${i.delta ? ` — ${i.delta}` : ""}`).join(" · ")}</> : null}.</p>}
        {notes.map((t, i) => <p className="stx-help" key={i}>{t}</p>)}
        {table && (
          <div style={{ overflowX: "auto" }}>
            <p className="stx-help">{table.caption}</p>
            <table className="stx-table">
              <thead><tr><th>check</th><th className="r">python</th><th className="r">workbook</th><th className="r">result</th></tr></thead>
              <tbody>
                {(table.rows || []).map((r, i) => (
                  <tr key={i}>
                    <td>{r.check}</td>
                    <td className="r">{typeof r.python === "number" ? r.python.toLocaleString(undefined, { maximumFractionDigits: 4 }) : String(r.python ?? "")}</td>
                    <td className="r">{typeof r.workbook === "number" ? r.workbook.toLocaleString(undefined, { maximumFractionDigits: 4 }) : String(r.workbook ?? "")}</td>
                    <td className="r" style={{ color: String(r.result).indexOf("PASS") === 0 ? "var(--good, #1a7f4b)" : "var(--bad, #b3261e)", fontWeight: 600 }}>{r.result}</td>
                  </tr>))}
              </tbody>
            </table>
          </div>)}
        {!table && !h && <p className="stx-verdict load">this record carries no verification export — the engine’s checks from that run were not saved inside it. Run fresh to see a full verification.</p>}
        <p className="stx-help stx-footnote">Use “back to current” above to return to this tab’s own run state.</p>
      </div>
    </div>
  );
}

function RecordedSignoff({ bundle, runView, liveBundle, setHash, report = [], pivots = [], d = {}, set }) {
  const rv = runView || {};
  const stamp = rv.stamp || {};
  // section names follow the live card when it has words (same display rule the frame-8
  // "Calculation" label follows, D-130); the record keeps its bytes and its stamp
  const secs = signoffSections(liveBundle && ((liveBundle.control || {}).askGuide || {}).signoffSections ? liveBundle : bundle);
  const so = stamp.signoff || null;
  // Opening a saved record is not a one-way glance (owner 2026-12-17, widened 2026-12-27):
  // every section can be signed, changed or withdrawn right here, and the change is written
  // back onto the record — same law as a live run (D-877).
  const [sections, setSections] = useState(() => legacyToSections(so));
  const used = (bundle && bundle.runUsed) || null;
  const hasRun = typeof stamp.passed === "number" && typeof stamp.total === "number" && stamp.total > 0;
  const failed = hasRun && stamp.total > stamp.passed ? stamp.total - stamp.passed : 0;
  const stampable = !!rv.id && hasRun && !failed;
  const whyNot = !rv.id ? "this record was saved inside a single browser before the shared store existed — it has no store row to stamp."
    : !hasRun ? "this record carries no engine run — there is nothing here for a person to sign off."
    : `this run failed ${failed} of ${stamp.total} checks — a run with failed checks cannot be signed off.`;
  const defs = (((bundle || {}).control || {}).signoff || {}).definitions || [];
  const list = so && Array.isArray(so.definitions) && so.definitions.length ? so.definitions : null;
  const runInfo = (
      <div>
        {stamp.period || typeof stamp.passed === "number"
          ? <p className="stx-help">the engine ran on <b>{prettyPeriod(stamp.period)}</b> — <b>{stamp.passed}/{stamp.total} engine checks</b>{typeof stamp.passed === "number" && stamp.total > stamp.passed ? <> · <b>{stamp.total - stamp.passed} failed</b></> : null}{stamp.staged ? ", checking your own files" : ", on the pinned release"}{typeof stamp.files === "number" ? ` · ${stamp.files} file${stamp.files === 1 ? "" : "s"}` : ""}.</p>
          : <p className="stx-verdict load">this record stores no run stamp — nothing here claims what ran.</p>}
        {used && used.assumption && <p className="stx-help">the assumption its figures were computed with: <b>{used.assumption.name}</b> · {used.assumption.source}{used.assumption.sha256 ? <> · sha <code>{String(used.assumption.sha256).slice(0, 12)}</code></> : null}. Inputs and Assumptions show it all, read-only.</p>}
        {used && Array.isArray(used.moved) && used.moved.length
          ? <p className="stx-note">figures that assumption moved against the pinned release: {used.moved.map((m) => `${m.k} ${fmtFig(m.pinned)} → ${fmtFig(m.staged)}`).join("; ")}.</p>
          : null}
        {!used && <p className="stx-verdict load">this record predates input-trails — it certifies its check tally, not its exact files or curve.</p>}
      </div>);
  const extras = {
    inputs: (() => { const fs = (((d || {}).inputs) || []).filter((i) => i.kind !== "assumption");
      return fs.length ? (
        <div className="stx-sorows">{fs.map((i) => (
          <div key={i.id} className="stx-row"><div className="stx-rowmain"><h3>{i.name}</h3><p>{i.plain}</p></div>
            <div className="stx-rowact"><span className="stx-linktag">{typeof i.badge === "string" && i.badge ? i.badge : "hashed & counted"}</span></div></div>))}
          <p className="stx-help">the Inputs tab shows this record&rsquo;s hashes, counts and checks — reading that full list is what this approval vouches for.</p></div>)
        : <p className="stx-help">this record carries no input catalog.</p>; })(),
    assumptions: (() => { const fs = (((d || {}).inputs) || []).filter((i) => i.kind === "assumption");
      return fs.length ? (
        <div className="stx-sorows">{fs.map((i) => (
          <div key={i.id} className="stx-row"><div className="stx-rowmain"><h3>{i.name}</h3><p>{i.plain}</p></div>
            <div className="stx-rowact"><span className="stx-linktag">declared · reviewed in Assumptions</span></div></div>))}</div>)
        : <p className="stx-help">no replaceable assumptions are declared for this study.</p>; })(),
    output: <OutList report={report} pivots={pivots} d={d} bundle={bundle} set={set} setHash={setHash} />,
    calculation: list ? (
      <details className="stx-savedlist">
        <summary>what was approved at stamping time — {list.length} definition{list.length === 1 ? "" : "s"}</summary>
        <div className="stx-savedbody">{defs.map((x) => {
          const a = list.find((e) => e.name === x.name);
          const ok = !!a && a.version === x.version;
          return (
            <div key={x.id} className={"stx-row" + (ok ? " on" : "")}>
              <div className="stx-rowmain">
                <h3>{x.name} <span className="stx-so-ver">v{x.version}</span></h3>
                <p>{x.statement}</p>
              </div>
              <div className="stx-rowact">
                {ok ? <span className="stx-linktag">approved ✓ v{x.version}</span>
                     : a ? <span className="stx-linktag no">approved as v{a.version} — later bytes than this record</span>
                         : <span className="stx-linktag no">not in this sign-off</span>}
              </div>
            </div>);
        })}</div>
      </details>) : null,
  };
  return (
    <div className="stx-frame stx-frame-plain">
      <h2 className="stx-h">{frameTitle(bundle, "signoff", "Sign off")}</h2>
      <p className="stx-help">This record’s own approvals, read from the record itself — never from this browser’s memory. Any of the four may be signed, changed or withdrawn from here; the change is written back onto the record, beside the checks it vouches for.</p>
      <SignoffSections secs={secs} sections={sections} setSections={setSections} recId={rv.id} stampable={stampable} whyNot={whyNot} extras={extras} jumps={SIGN_JUMPS} setHash={setHash} />
      <div className="stx-card">
        <div className="stx-cardhead"><h3>what this record ran</h3><span className="stx-chip quiet">read from its own stamp — nobody signs a proof</span></div>
        {runInfo}
      </div>
      <p className="stx-help stx-footnote">A sign-off counts only when it travels on the run record — what this frame shows and stamps is that record’s own stamp, so every browser reading it sees the same approval.</p>
    </div>);
}

// FrameCalc — "the calculations actually used" (owner 2026-12-15; engine-independence law 2026-12-17):
// the frame IS the Engine surface, so it shows the LIVE engine ALWAYS — even while a saved record
// is open. The engine is independent of runs: no previous run moves it, and it is what moves every
// run that follows (owner: "the engine is the engine"). A record's own engine stays sealed inside
// its own bytes, byte-checked by the store — the evidence is kept; the frozen display is gone.
// This embed still cannot navigate out; authoring lives on the Engine page itself.
function FrameCalc({ bundle, liveBundle, setHash, fwKey }) {
  const live = liveBundle || bundle || {};
  // the law is the study's, so it rides the study's own frame card as card data: the frame is
  // looked up under the key the story actually routed, "engine" here, "calc" on older study pages.
  const fw = frameWords(live, fwKey || "engine");
  const defs = ((live.control || {}).defs) || [];
  return (
    <div className="stx-frame stx-frame-plain">
      <h2 className="stx-h">{fw.tagline || "the calculations actually used"}</h2>
      <div className="stx-card">
        <div className="stx-cardhead">
          <h3>the engine as this build ships it</h3>
          <span className="stx-chip">live</span>
        </div>
        {fw.lead && <p className="stx-help">{richText(fw.lead)}</p>}
        {defs.length === 0 && <p className="stx-verdict">this study publishes no definition catalog — there is nothing here to claim.</p>}
      </div>
      <div className="om-cp-embed">
        <ControlPage bundle={live} hash="" setHash={setHash} frozen />
      </div>
    </div>
  );
}
const FaultNote = () => { const f = runFaults(); if (!f) return null;
  const names = f.bad.map((c) => c.t || c.k).slice(0, 3).join("; ");
  // A run on the reader's own files checks those files; it does not redraw these figures, which are the
  // build's own from the release it pins. Saying they "come from that run" credited the wrong source (D-113).
  const tail = f.staged
    ? <>These frames are this build’s own figures, worked from <b>{prettyPeriod(f.period) || "the release it pins"}</b> — your files were checked by the engine, not recalculated into them.</>
    : <>The figures on this page come from that run, so treat them as <b>provisional</b> until the checks pass — fix the inputs on the Run frame and run again.</>;
  return <p className="stx-fault"><span>⚠</span><span><b>{f.bad.length} of the engine’s {f.total} checks failed</b> on {f.on}{f.at ? `, run ${whenRead(f.at)}` : ""}: {names}{f.bad.length > 3 ? " and more" : ""}. {tail}</span></p>; };

const isFinding = (id) => String(id).slice(0, 2) === "f:";
const blockName = (id, d, pivots = []) => isFinding(id)
  ? ((d.tests.find((t) => FKEY(t.id) === id) || {}).words || "a finding")
  : isPivot(id)
    ? ((cutFrom(id.slice(2), pivots) || {}).name || "a pivot cut")
    : isGraph(id)
      ? graphName(id)
      : isDeckFig(id)
        ? deckPrints(id)
        : publishedBlockName(id);

function FrameInference({ d, set, q, report, setReport }) {
  const runAt = runMode();
  // α travels in the URL so a link can carry it, but a reader's own α must also survive walking to
  // another frame and back — an edit that vanishes on navigation was never "saved for this session"
  // (area 7). Link wins, then this tab's remembered value, then the study's 5% line (DEFAULT_ALPHA).
  const [alpha, setAlpha] = useState(() => Number(q.alpha) || Number(readSess(ALPHA_KEY, "")) || DEFAULT_ALPHA);
  useEffect(() => { const a = Number(q.alpha); if (a) { setAlpha(a); saveSess(ALPHA_KEY, a); } else { setAlpha(Number(readSess(ALPHA_KEY, "")) || DEFAULT_ALPHA); } }, [q.alpha]);
  // α has to live in the URL, not just in this component: the footer "next →" is the main
  // route forward and a finding kept at 95% must not print "exploratory" two frames later.
  const pick = (a) => { setAlpha(a); saveSess(ALPHA_KEY, a); set({ alpha: String(a) }); };
  const [zoom, setZoom] = useState(null);
  const list = useMemo(() => d.tests.slice().sort((a, b) => a.p - b.p), [d.tests]);
  // The engine exports the verdict; the frame only counts the words it was given.
  const word = (t) => t.verdict || (t.p < alpha ? "survives" : "exploratory");
  const keep = list.filter((t) => word(t) !== "exploratory" && word(t) !== "consistent");
  const sure = keep.filter((t) => word(t) === "survives").length;
  // Two different lines, and a reader must never be told one number is the other. `keep` is the
  // engine's own verdict (exported, never recomputed here); `beatHere` only compares each exported
  // p against the line this page is showing, which is a filter, not a calculation (D-079, D-137).
  const beatHere = list.filter((t) => t.p < alpha).length;
  const openId = q.card || (keep[0] && keep[0].id);
  const open = list.find((t) => t.id === openId) || keep[0] || list[0];
  const zoomT = list.find((t) => t.id === zoom);
  const inn = (t) => report.includes(FKEY(t.id));
  const toggle = (t) => { const k = FKEY(t.id); setReport(inn(t) ? report.filter((x) => x !== k) : report.concat(k)); };
  const conf = (1 - alpha) * 100;
  const pct = (v) => v.toFixed(v >= 99.9 ? 3 : 2) + "%";
  // alpha arrives rounded from the hash, so the preset buttons compare with a tolerance
  const near = (a, b) => Math.abs(a - b) <= Math.max(1e-12, Math.abs(b) * 1e-3);
  // Escape closes the enlarged evidence the same way it closes a finding card in the lab
  useEffect(() => {
    if (!zoomT) return;
    const k = (e) => { if (e.key === "Escape") setZoom(null); };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [zoomT]);
  const words = (t) => (
    <>
      <span className="stx-fam">{t.fam}</span>
      <span className="stx-fwords">{t.words}</span>
      <span className="stx-fnum">{t.stat}<small>{fmtP(t.p)}{(t.verdict || (t.p < alpha ? "survives" : "exploratory")) === "survives" ? " · holds" : t.verdict === "borderline" ? " · borderline" : " · exploratory"}</small></span>
    </>);
  const evidence = (t, big) => (
    <button type="button" className={"stx-evi stx-evi-" + (big ? "big" : "card") + (t.graph ? " zoomable" : "")}
      onClick={() => t.graph && setZoom(big ? null : t.id)}
      aria-label={t.graph ? "see the evidence for " + t.words + " larger" : "no evidence graph for " + t.words}
      dangerouslySetInnerHTML={{ __html: (t.graph ? t.graph(big) : "") || "<svg/>" }} />);
  return (
    <div className="stx-frame">
      {/* one line, in confidence, not α (owner 2026-12-27): the counts travel with the line the
          page is showing — a filter over the exported p's, never a re-decision (D-079) */}
      <h2 className="stx-h">{beatHere} of {d.nTests} findings at {pct(conf)} confidence or more</h2>
      <FaultNote />
      <div className="stx-alpha">
        <label>keep a finding at <b>{pct(conf)} confidence</b><span className="stx-help" title={`exactly α = ${alpha}`}> · α = {fmtAlpha(alpha)}{near(alpha, d.studyAlpha) ? " — the α the engine exported" : " — set in this tab: the highlight follows it, while every verdict below stays the engine\u2019s own"}</span></label>
        <input type="range" aria-label={`significance level, currently α = ${fmtAlpha(alpha)}`} min="4" max="50" value={Math.round(-Math.log10(alpha) * 10)}
          onChange={(e) => pick(10 ** (-Number(e.target.value) / 10))} />
        <div className="stx-confbtns">
          <button className={"stx-ghostbtn" + (near(alpha, 0.05) ? " on" : "")} onClick={() => pick(0.05)}>95% · one question on its own</button>
          <button className={"stx-ghostbtn" + (near(alpha, d.studyAlpha) ? " on" : "")} onClick={() => pick(d.studyAlpha)}>{pct((1 - d.studyAlpha) * 100)} · corrected for {d.nTests} questions</button>
        </div>
      </div>
      <div className="stx-infer stacked">
        {open && (() => {
        const idx = list.findIndex((t) => t.id === open.id);
        const go = (k) => { const t = list[idx + k]; if (t) set({ card: t.id, alpha: String(alpha) }); };
        // One finding at a time, arrows on each side of the graph: the reader walks the findings
        // without a wall of small blocks above them, and the position line stays under the graph.
        return (
        <div className="stx-inferrow">
          <button className="stx-sidebtn left" onClick={() => go(-1)} disabled={idx <= 0} aria-label="previous finding">‹</button>
          <div className="stx-card stx-onefind">
            {/* ONE voice per claim (owner 2026-12-28, C-004, in the sibling study’s format):
                the claim says itself ONCE — subject, figure, verdict, period — and every
                number rides the chips. The old card printed the same claim twice, once in
                plain words and once in statistics words; that second voice is gone. */}
            <div className="stx-cardhead">
              <h3>{open.title || open.words}</h3>
              <span className={"stx-chip " + (open.p < alpha ? "ok" : "")}>{word(open)}</span>
            </div>
            {evidence(open)}
            <p className="stx-meas">{[open.stat, fmtP(open.p), open.lv, open.cut && open.cut !== "Overall" ? open.cut : null].filter(Boolean).join(" · ")}</p>
            {(open.insight || open.assume) && <p className="stx-insight"><b>how to read it</b> — {open.insight || open.assume || open.famTitle}</p>}
            {ciLine(open)}
            {provenance(open.job, !!q.dev, runAt)}
            <div className="stx-pager">
              <span className="stx-help">finding {idx + 1} of {list.length} sorted by p · {keep.length} kept at {pct(conf)} confidence</span>
              <button className={"stx-btn sm ghost"} onClick={() => toggle(open)} aria-pressed={inn(open)}>{inn(open) ? "in the report ✓" : "add to report"}</button>
            </div>
            {/* Same rule as the Output frame (owner 2026-12-15, twice now): on a phone nothing walks a
                block from the sides — one pill sits under it, where the thumb already is. */}
            <div className="stx-benchpill">
              <span className="stx-blockpill">
                <button onClick={() => go(-1)} disabled={idx <= 0} aria-label="previous finding">‹</button>
                <span className="stx-blockpos">finding {idx + 1} of {list.length}</span>
                <button onClick={() => go(1)} disabled={idx >= list.length - 1} aria-label="next finding">›</button>
              </span>
            </div>
          </div>
          <button className="stx-sidebtn right" onClick={() => go(1)} disabled={idx >= list.length - 1} aria-label="next finding">›</button>
        </div>);
      })()}
      </div>
      {zoomT && (
        <div className="stx-zoom" role="dialog" aria-modal="true" aria-label={zoomT.words} onClick={() => setZoom(null)}>
          <div className="stx-zoomcard" onClick={(e) => e.stopPropagation()}>
            <div className="stx-cardhead"><h3>{zoomT.title || zoomT.words}</h3>
              <span className={"stx-chip " + (zoomT.p < alpha ? "ok" : "")}>{word(zoomT)}</span></div>
            {evidence(zoomT, true)}
            <p className="stx-meas">{[zoomT.stat, fmtP(zoomT.p), zoomT.lv, zoomT.cut && zoomT.cut !== "Overall" ? zoomT.cut : null].filter(Boolean).join(" · ")}</p>
            {(zoomT.insight || zoomT.assume) && <p className="stx-insight"><b>how to read it</b> — {zoomT.insight || zoomT.assume || zoomT.famTitle}</p>}
            {ciLine(zoomT)}
            <div className="stx-actions">
              <button className={"stx-btn sm" + (inn(zoomT) ? " ghost" : "")} onClick={() => toggle(zoomT)}>{inn(zoomT) ? "in the report ✓" : "add to report"}</button>
              <button className="stx-ghostbtn" onClick={() => setZoom(null)}>close · esc</button>
            </div>
          </div>
        </div>)}
      <div className="stx-actions">
        <button className="stx-btn" onClick={() => set({ f: 6, alpha: String(alpha) })}>choose what goes in the report</button>
      </div>
    </div>);
}

// ── frame 4 · Findings ──────────────────────────────────────────────────────
// Five lines, five cards — restored from the pre-scoping frame (D-049): pick a line,
// draw its A/E by year from the engine-exported grids, then walk the factor cuts one
// layer deeper. Every value is placed engine bytes; this frame calculates nothing.
function FrameFindings({ bundle, setHash, q, set, report = [], setReport }) {
  const c = ((bundle || {}).control) || {};
  const grids = c.grids || {};
  const tab = (g) => ((g || {}).rows || []).map((r) => {
    const cols = ((g || {}).cols) || []; const o = {};
    cols.forEach((k, i) => { o[k] = r[i]; }); return o;
  });
  const byYear = tab(grids["card/by_year"]);
  const termYear = tab(grids["card/term_year"]);
  const pooled = tab(grids["card/pooled"]);
  const termFactor = tab(grids["card/term_factor"]);
  const cutLabels = (c.facts || {}).cutLabels || {};
  const z = (((c.facts || {}).z) || {}).families || [];
  const screen = ((z.find((f) => f.key === "screen")) || {}).tests || [];
  const overall = ((z.find((f) => f.key === "Overall")) || {}).tests || [];
  const head = (c.meta || {}).headline || {};
  const figs = (c.outputs || []).filter((o) => o && o.figure && o.view === "findings");
  const [pop, setPop] = useState(false);
  const [rix, setRix] = useState(0);
  // The lines in the engine's own order: the four benefits as its cards list them, then
  // the termination line the screen carries. No label is invented in the component.
  const lines = [];
  overall.forEach((t) => { if (t.b && t.b !== "All" && lines.indexOf(t.b) < 0) lines.push(t.b); });
  screen.forEach((t) => { if (t.b && t.b !== "All" && lines.indexOf(t.b) < 0) lines.push(t.b); });
  if (!lines.length) {
    return <div className="stx-frame"><h2 className="stx-h">{frameTitle(bundle, "findings")}</h2>
      <p className="stx-help">the engine exported no battery this build — nothing here to draw.</p></div>;
  }
  const lv = (name) => screen.find((t) => t.lv === "level" && t.b === name);
  const isTerm = (name) => !!termYear.length && termYear[0].benefit === name;
  const sel = q && q.ae && lines.indexOf(q.ae) >= 0 ? q.ae : lines[0];
  const rowLv = lv(sel);
  const yearRows = (isTerm(sel) ? termYear : byYear).filter((r) => r.benefit === sel);
  const pts = yearRows.map((r) => ({ year: r.year, ae: Number(r.ae), txt: r.ae }));
  const src = grids[isTerm(sel) ? "card/term_year" : "card/by_year"] || {};
  const fSource = isTerm(sel) ? termFactor : pooled.filter((r) => r.benefit === sel);
  const cuts = [];
  fSource.forEach((r) => { if (r.cut !== "CalendarYear" && cuts.indexOf(r.cut) < 0) cuts.push(r.cut); });
  const deep = cuts.map((cu) => ({ cut: cu, rows: fSource.filter((r) => r.cut === cu) }));
  const go = (k) => { if (!deep.length) return; setRix((r) => ((((r + k) % deep.length) + deep.length) % deep.length)); };
  useEffect(() => { setPop(false); setRix(0); }, [sel]);
  useEffect(() => {
    if (!pop) return;
    document.body.classList.add("stx-sheet-open");
    const k = (e) => {
      if (e.key === "Escape") setPop(false);
      if (e.key === "ArrowRight") go(1);
      if (e.key === "ArrowLeft") go(-1);
    };
    window.addEventListener("keydown", k);
    return () => { document.body.classList.remove("stx-sheet-open"); window.removeEventListener("keydown", k); };
  }, [pop, deep.length]);
  const chip = (v) => (v === "survives" ? "stx-chip ok" : v === "borderline" ? "stx-chip" : "stx-chip quiet");
  const pTxt = (pv) => (pv == null || isNaN(pv) ? null : (pv < 0.001 ? "p < 0.001" : "p = " + pv.toFixed(3)));
  const last = yearRows[yearRows.length - 1] || {};
  const cur = deep[Math.min(rix, deep.length - 1)];
  return (
    <div className="stx-frame stx-frame-plain">
      <h2 className="stx-h">{frameTitle(bundle, "findings")}</h2>
      <div className="stx-five" role="tablist" aria-label="the study's lines">
        {lines.map((nm) => {
          const r = lv(nm), on = nm === sel;
          return (
            <button key={nm} type="button" role="tab" aria-selected={on}
                    className={"stx-fivecard" + (on ? " on" : "")} onClick={() => set({ ae: nm })}>
              <span className="stx-ic sm">{(r && r.icon) || "•"}</span>
              <span className="stx-q">{nm}</span>
              <span className="stx-v">{r && typeof r.ae === "number" ? String(r.ae) : "—"}</span>
            </button>);
        })}
      </div>
      <div className="stx-card stx-figcard">
        <div className="stx-cardhead">
          <h3>A/E by year — {sel}</h3>
          {rowLv && rowLv.verdict && <span className={chip(rowLv.verdict)}>{rowLv.verdict}</span>}
          {rowLv && pTxt(rowLv.p) && <code>{pTxt(rowLv.p)}</code>}
        </div>
        {rowLv && rowLv.words && <p className="stx-meas">{rowLv.words}</p>}
        <p className="stx-help stx-fignote">drawn here: claim year · {src.short || "the yearly A/E the engine computed"}</p>
        <div className="stx-v3chart" role="img" aria-label={`A/E by year for ${sel}`}
             dangerouslySetInnerHTML={{ __html: aeYearSvg(pts, sel) }} />
        <div className="stx-figfoot">
          <span className="up">▲ {yearRows.filter((r) => Number(r.ae) > 1).length} years above parity</span>
          <span className="dn">▼ {yearRows.filter((r) => Number(r.ae) < 1).length} below</span>
          <span>latest {last.year} · A/E {last.ae}</span>
        </div>
        <p className="stx-engrow"><button className="stx-englink"
          onClick={() => engineJump(isTerm(sel) ? "fp-screen" : "fp-by_year", setHash)}
          title="open the Engine job that computed this data">⚙ see what computed this in the Engine</button>
          {setReport && (<button className="stx-englink"
            onClick={() => { const k = AEG(sel); setReport(report.includes(k) ? report.filter((x) => x !== k) : report.concat(k)); }}>
            {report.includes(AEG(sel)) ? "✓ in the report — take it out" : "＋ add this graph to the report"}</button>)}</p>
      </div>
      {deep.length > 0 && (
        <button className="stx-deeptrigger" onClick={() => setPop(true)}
                aria-haspopup="dialog">one layer deeper into this card&rsquo;s graph <b>{deep.length} rows</b></button>)}
      {pop && cur && (
        <div className="stx-deeppop" role="dialog" aria-modal="true" aria-label={`A/E by factor under ${sel}`}
             onClick={() => setPop(false)}>
          <button className="stx-deeppop-nav left" onClick={(e) => { e.stopPropagation(); go(-1); }} aria-label="previous row">‹</button>
          <div className="stx-deeppopcard" onClick={(e) => e.stopPropagation()}>
            <div className="stx-sheetbar">
              <span className="stx-sheetq">{sel} — one layer deeper</span>
              <button className="stx-sheetx" onClick={() => setPop(false)} aria-label="close">×</button>
            </div>
            <div className="stx-deeppop-row">
              <p className="stx-deephead">one layer deeper <b>into this card&rsquo;s graph</b></p>
              <h4 className="stx-deeppop-q"><span className="stx-deeprank">{rix + 1}</span>A/E by {cutLabels[cur.cut] || cur.cut}</h4>
              <div className="stx-v3chart" role="img" aria-label={`A/E by ${cutLabels[cur.cut] || cur.cut} for ${sel}`}
                   dangerouslySetInnerHTML={{ __html: aeFactorSvg(cur.rows.map((r) => ({ level: r.level, ae: Number(r.ae), txt: r.ae })), cutLabels[cur.cut] || cur.cut) }} />
              <p className="stx-deepfig"><b>{cur.rows.length} levels</b> <span>pooled across the study window — the bars reach for the same parity the graph above draws</span></p>
              <button className="stx-deepeng" onClick={() => engineJump(isTerm(sel) ? "fp-screen" : "fp-pooled", setHash)}>⚙ see what computed this in the Engine</button>
              {setReport && (() => { const k = AFG(sel, cur.cut); const inn = report.includes(k); return (
                <p className="stx-engrow" style={{ margin: "6px 0 0" }}><button className="stx-englink"
                  onClick={() => setReport(inn ? report.filter((x) => x !== k) : report.concat(k))}>
                  {inn ? "✓ in the report — take it out" : "＋ add this deeper graph to the report"}</button></p>); })()}
            </div>
            <p className="stx-sheetpos">row {Math.min(rix, deep.length - 1) + 1} of {deep.length} · ‹ › walk the rows, esc or a click outside closes</p>
          </div>
          <button className="stx-deeppop-nav right" onClick={(e) => { e.stopPropagation(); go(1); }} aria-label="next row">›</button>
        </div>)}
      {/* owner 2026-12-27 (goal item 7): the whole-book card and the drawings section were
          removed from Findings. This frame is the five benefit cards, the A/E-by-year drawing
          for the selected card, and the one-layer-deeper popup — nothing below them. */}
    </div>);
}

// ── the AI frame's run ──────────────────────────────────────────────────────
// The reading the card builds, run live from this browser: the shipped prompt is
// forwarded untouched, every sampling is parsed and guarded by the study's own run
// card (engine/outputs/ai-rec.js), and the result is stamped here. The page places;
// it composes no prompt, calculates no figure (owner 2026-12-19).
function FrameAI({ bundle, blocks, d, report = [], setReport }) {
  const kit = ((bundle || {}).control || {}).recKit || null;
  const boot = (k) => { try { return typeof AI[k] === "function" ? AI[k] : null; } catch { return null; } };
  // the reader's model settings (owner 2026-12-27, like the dashboard's LLM panel): demo mode
  // replays the reading this build recorded — no request is sent; live calls stay one deliberate
  // switch on, with the endpoint, key, effort, ceiling and temperature set in the popup
  const [cfg, setCfg] = useState(() => {
    const base = { url: "", model: "", key: "", reasoning: "xhigh", maxTokens: 65536, temperature: 0.2, enabled: false, demo: true };
    try { return { ...base, ...(AI.loadCfg() || {}) }; } catch { return base; }
  });
  const [state, setState] = useState(() => { try { return AI.recLoad(); } catch { return { runs: [], meta: null }; } });
  const [n, setN] = useState(1);
  const [busy, setBusy] = useState(null);
  const [err, setErr] = useState("");
  const [cfgOpen, setCfgOpen] = useState(false);
  const [th, setTh] = useState(() => Number(read("om.story.aith", 50)) || 50);
  const [ci, setCi] = useState(0);
  let liveReady = false; try { liveReady = !!cfg.enabled && !!AI.llmOn(cfg); } catch { liveReady = false; }
  const demoReady = !!(kit && Array.isArray(kit.pinnedRecs) && kit.pinnedRecs.length);
  const mode = cfg.demo ? (demoReady ? "demo" : "off") : (liveReady ? "live" : "off");
  let stale = false; try { stale = !!(kit && AI.recStale(state, kit)); } catch { stale = false; }
  const hm = boot("recHm") || ((s) => String(s));
  const saveCfg = (next) => { setCfg(next); try { localStorage.setItem(AI.LLM_KEY, JSON.stringify(next)); } catch { /* private mode */ } };
  const run = async () => {
    if (!kit || mode === "off" || busy) return;
    setErr("");
    if (mode === "demo") {
      try { setState(AI.recDemo(kit)); } catch (e) { setErr(String((e && e.message) || e).slice(0, 240)); }
      return;
    }
    setBusy({ i: 0, n });
    // the study server relays the call when it answers (browsers cannot POST past a
    // gateway that ignores the CORS preflight); a standalone build runs direct (owner 2026-12-19)
    const base = /^https?:/.test(location.origin) ? location.origin : "";
    try { setState(await AI.recRun(cfg, kit, n, (i, nn) => setBusy({ i, n: nn }), base)); }
    catch (e) { setErr(String((e && e.message) || e).slice(0, 240)); }
    finally { setBusy(null); }
  };
  const runs = state.runs || [];
  const oks = runs.filter((r) => r.ok);
  const M = oks.length;
  // One card per claim, counted across EVERY recorded sampling (owner 2026-12-27, like the
  // dashboard's LLM frame): how many of all samplings made it is a filter over the bytes in the
  // ledger — the same law as Inference counting exported p-values (D-079). Newest wording wins.
  const claims = useMemo(() => {
    const m = {};
    oks.forEach((r, i) => (r.recommendations || []).forEach((rec) => {
      const k = rec.id || String(rec.headline || "").slice(0, 80);
      const cur = m[k] || { n: 0 };
      Object.assign(cur, rec);
      cur.n += 1; cur.sampling = i + 1; cur.demo = !!r.demo;
      m[k] = cur;
    }));
    return Object.values(m)
      .map((c) => ({ ...c, share: M ? Math.round((c.n / M) * 100) : 0 }))
      .sort((a, b) => b.share - a.share || (a.priority || 3) - (b.priority || 3) || b.n - a.n);
  }, [runs]);   // eslint-disable-line react-hooks/exhaustive-deps
  const shown = claims.filter((cc) => cc.share >= th);
  const nearestHidden = claims.filter((cc) => cc.share < th).map((cc) => cc.share).sort((a, b) => b - a)[0] || null;
  const cur = shown.length ? shown[Math.min(ci, shown.length - 1)] : null;
  const pickTh = (v) => { setTh(v); save("om.story.aith", v); };
  // The graph beside each insight is an engine-exported yearly A/E grid. The browser only
  // names and slices those rows; it never calculates or invents a fallback series.
  const ac = ((bundle || {}).control) || {};
  const agrids = ac.grids || {};
  const atab = (g) => ((g || {}).rows || []).map((r) => {
    const cols = ((g || {}).cols) || []; const o = {};
    cols.forEach((k, i) => { o[k] = r[i]; }); return o;
  });
  const allYear = atab(agrids["card/by_year"]).concat(atab(agrids["card/term_year"]));
  const benefits = [];
  allYear.forEach((r) => { if (r.benefit && benefits.indexOf(r.benefit) < 0) benefits.push(r.benefit); });
  const longestFirst = benefits.slice().sort((a, b) => a.length < b.length ? 1 : a.length > b.length ? -1 : 0);
  const lineFor = (r) => {
    const text = [r.subject, r.headline, ...(r.citations || [])].join(" ").toLowerCase();
    return longestFirst.find((name) => text.indexOf(name.toLowerCase()) >= 0) || null;
  };
  const ptsFor = (name) => allYear.filter((r) => r.benefit === name)
    .map((r) => ({ year: r.year, ae: Number(r.ae), txt: r.ae }));
  // A claim names the screen lines it reads ("level||IP · shape||IP"). When that line is in
  // the engine's exported battery, the claim card wears the same house title and draws the
  // same evidence chart the Inference frame draws — one insight format on both frames
  // (owner 2026-12-27). Matching is a lookup of exported ids; nothing is computed here (D-079).
  const testFor = (r) => {
    const toks = (r.citations || []).flatMap((c) => String(c).split("·"));
    for (const tk of toks) {
      const m = tk.trim().match(/^([a-z0-9_]+)\|{1,2}(.+)$/);
      if (!m) continue;
      const det = m[1], ln = m[2].trim();
      const hit = (d.tests || []).find((t) => t.id === `${det}|${ln}` && (t.plot || t.spark))
        || (d.tests || []).find((t) => t.lv === det && t.b === ln && (t.plot || t.spark));
      if (hit) return hit;
    }
    const name = lineFor(r);
    return name ? ((d.tests || []).find((t) => t.b === name && t.plot) || null) : null;
  };
  const cT = cur ? testFor(cur) : null;
  return (<>
    <h2 className="stx-h">{frameTitle(bundle, "recommend")}</h2>
    {/* C-005 (owner 2026-12-28): the insight leads. Run and configuration rest hidden behind
        one click — the popup holds the generate button, the sampling count and every endpoint
        setting; the page shows only what the samplings have agreed on. */}
    <div className="stx-actions stx-aibar">
      <span className={mode === "off" ? "stx-chip quiet" : "stx-chip ok"}>{mode === "demo" ? "demo — recorded reading" : mode === "live" ? "endpoint ready" : "model switched off"}</span>
      <span className="stx-help">{M} sampling{M === 1 ? "" : "s"} recorded · {claims.length} claim{claims.length === 1 ? "" : "s"} behind them{state.meta && state.meta.at ? <> · last {new Date(state.meta.at).toLocaleString()}</> : null}</span>
      <button className="stx-ghostbtn" onClick={() => setCfgOpen(true)}>▶ run the reading · ⚙ settings</button>
    </div>
    {mode === "off" && <div className="stx-verdict err">🔌 the model is switched off (switch it on under ▶ run the reading · ⚙ settings). The Statistical screen still gives you every number behind these recommendations.</div>}
    {mode === "demo" && <p className="stx-help"><i>Demo mode replays the reading this build recorded — no request is sent, the sampling lands on the ledger marked replayed. Switch demo off under ▶ run the reading · ⚙ settings to call a live model.</i></p>}
    {stale && <p className="stx-verdict err">the study&rsquo;s facts moved since the last generation — what is below is the old reading; press again to match this build.</p>}
    {err && <p className="stx-verdict err">{err}</p>}
    {blocks && blocks.length && !oks.length ? <div className="stx-frameblocks"><Screen data={{ blocks }} /></div> : null}
    {!!M && (<div className="stx-card">
      <div className="stx-cardhead"><h3>what the samplings agree on</h3>
        <span className="stx-chip quiet">{M} of {runs.length} samplings answered</span></div>
      <div className="stx-alpha">
        <label>list a claim when at least <b>{th}%</b> of the samplings made it</label>
        <input type="range" aria-label={`support line, currently ${th}%`} min="10" max="100" step="5" value={th}
          onChange={(e) => pickTh(Number(e.target.value))} />
        <p className="stx-help">At {th}% this view lists <b>{shown.length} of {claims.length}</b> recorded claims{nearestHidden ? <> — the nearest hidden claim sits at {nearestHidden}%: lower the line to {nearestHidden}% to list it</> : null}. Every generation or replay adds to {M}; a claim is counted once per sampling that named it.</p>
      </div>
      {!shown.length ? <p className="stx-verdict load">no claim is backed by {th}% of the {M} recorded samplings yet — lower the line, or add samplings.</p> : (
        <div className="stx-infer stacked"><div className="stx-inferrow">
          <button className="stx-sidebtn left" onClick={() => setCi((x) => Math.max(0, x - 1))} disabled={ci <= 0} aria-label="previous claim">‹</button>
          <div className="stx-card stx-onefind">
            <div className="stx-cardhead"><h3>{(cT && cT.title) || cur.headline}</h3>
              <span className="stx-aechip" title={`${cur.n} of ${M} recorded samplings made this claim`}>
                <i className="bar"><i style={{ width: cur.share + "%" }} /></i>
                <b>{cur.n} / {M} · {cur.share}%</b></span></div>
            <p><span className="stx-chip">Insight · priority {cur.priority} · {cur.confidence} confidence</span>{cur.demo ? <> <span className="stx-chip quiet">replayed — no request was sent</span></> : null}</p>
            {cur.subject && <p className="stx-insight"><b>about</b> — {cur.subject}</p>}
            {cur.rationale && <p className="stx-help">{cur.rationale}</p>}
            {(cur.actions || []).length ? <ul className="stx-help">{(cur.actions || []).map((a, i) => <li key={i}>{a}</li>)}</ul> : null}
            {(cur.citations || []).length ? <p className="stx-help">cites: {(cur.citations || []).join(" · ")}</p> : null}
            {(cur.unsourced || []).length ? <p className="stx-verdict err">figures this reply wrote that are not on the fact sheet: {(cur.unsourced || []).join(", ")} — printed, never hidden</p> : null}
            {(() => {
              if (cT && (cT.plot || cT.spark)) {
                return (
                  <div style={{ marginTop: "8px" }}>
                    <div className="stx-v3chart" role="img"
                         aria-label={`the evidence behind this claim${cT.b ? " — " + cT.b : ""}`}
                         dangerouslySetInnerHTML={{ __html: cT.graph(false) || "<svg/>" }} />
                    <p className="stx-help">the engine&rsquo;s own evidence for {cT.title || cT.words}</p>
                  </div>);
              }
              const name = lineFor(cur);
              const pts = name ? ptsFor(name) : [];
              return name && pts.length > 1 ? (
                <div style={{ marginTop: "8px" }}>
                  <h4 style={{ margin: "4px 0" }}>A/E by year — {name}</h4>
                  <div className="stx-v3chart" role="img" aria-label={`A/E by year for ${name}`}
                       dangerouslySetInnerHTML={{ __html: aeYearSvg(pts, name) }} />
                  <p className="stx-help">engine grid · {name} · claim year · parity 1.000</p>
                </div>
              ) : <p className="stx-help">no yearly A/E grid names this subject — no graph is invented.</p>;
            })()}
            {setReport && (() => { const k = AIG(cur.headline); const inn = report.includes(k); return (
              <p className="stx-engrow" style={{ margin: "8px 0 0" }}><button className="stx-englink"
                onClick={() => setReport(inn ? report.filter((x) => x !== k) : report.concat(k))}>
                {inn ? "✓ in the report — take it out" : "＋ add this claim to the report"}</button></p>); })()}
            <div className="stx-pager">
              <span className="stx-help">claim {Math.min(ci, shown.length - 1) + 1} of {shown.length} sorted by support · {M} sampling{M === 1 ? "" : "s"} recorded · prompt {kit ? String(kit.promptSha).slice(0, 8) : ""}</span>
            </div>
            <div className="stx-benchpill">
              <span className="stx-blockpill">
                <button onClick={() => setCi((x) => Math.max(0, x - 1))} disabled={ci <= 0} aria-label="previous claim">‹</button>
                <span className="stx-blockpos">claim {Math.min(ci, shown.length - 1) + 1} of {shown.length}</span>
                <button onClick={() => setCi((x) => Math.min(shown.length - 1, x + 1))} disabled={ci >= shown.length - 1} aria-label="next claim">›</button>
              </span>
            </div>
          </div>
          <button className="stx-sidebtn right" onClick={() => setCi((x) => Math.min(shown.length - 1, x + 1))} disabled={ci >= shown.length - 1} aria-label="next claim">›</button>
        </div></div>)}
    </div>)}
    {!!runs.length && (<details className="stx-savedlist">
      <summary>prompt and raw replies — {runs.length} sampling{runs.length === 1 ? "" : "s"} kept in this browser</summary>
      <div className="stx-savedbody">{runs.slice().reverse().map((r, i) => (
        <details key={i} style={{ margin: "4px 0" }}>
          <summary>sampling {runs.length - i} — {r.ok ? `${r.demo ? "replayed" : `answered in ${hm(r.seconds)}`} · ${r.model || "model"}` : `failed: ${r.error || "no answer"}`}</summary>
          <p className="stx-help"><b>prompt sent</b> — the card&rsquo;s bytes, untouched</p>
          <pre className="stx-help" style={{ whiteSpace: "pre-wrap" }}>{kit ? kit.system + "\n=== USER ===\n" + kit.user : ""}</pre>
          <p className="stx-help"><b>raw reply</b></p>
          <pre className="stx-help" style={{ whiteSpace: "pre-wrap" }}>{r.rawText || ""}</pre>
        </details>))}</div>
    </details>)}
    {cfgOpen && <FloatPanel storeKey="ai" title="Run the reading · model endpoint (OpenAI-compatible)" initialWidth={760} initialHeightFrac={0.8} className="stx-aicfgpanel" onClose={() => setCfgOpen(false)}>
      <div className="stx-aicfg">
        {kit && (<div className="stx-actions">
          <button className="stx-btn" disabled={mode === "off" || !!busy} onClick={run}>
            {busy ? `generating… ${busy.i}/${busy.n}` : mode === "demo" ? "▷ replay the recorded reading" : "generate the reading"}</button>
          {mode === "live" && (<label className="stx-help">samplings
            <select value={n} onChange={(e) => setN(parseInt(e.target.value, 10))} style={{ marginLeft: "6px" }}>
              {[1, 2, 3, 5].map((x) => <option key={x} value={x}>{x}</option>)}</select></label>)}
        </div>)}
        {kit && <p className="stx-help">{kit.analyst}: up to {kit.maxItems} entries read from the screen&rsquo;s findings — every figure it may quote was printed by the engine ({kit.nFacts} fact lines, {kit.nFindings} findings). The key and the endpoint live in this browser and are never stored by the study.</p>}
        {cfg.demo && !demoReady && mode === "off" && <p className="stx-verdict err">this build ships no recorded reading to replay — name an endpoint and switch demo on.</p>}
        <div className="stx-aicfg2">
          <label>base url
            <input className="stx-input" placeholder="http://192.168.1.59:8080/v1" value={cfg.url} onChange={(e) => saveCfg({ ...cfg, url: e.target.value })} /></label>
          <label>model
            <input className="stx-input" placeholder="model name" value={cfg.model} onChange={(e) => saveCfg({ ...cfg, model: e.target.value })} /></label>
          <label>api key (optional)
            <input className="stx-input" type="password" value={cfg.key} onChange={(e) => saveCfg({ ...cfg, key: e.target.value })} /></label>
          <label>thinking effort
            <select className="stx-input" value={cfg.reasoning || "xhigh"} onChange={(e) => saveCfg({ ...cfg, reasoning: e.target.value })}>
              <option value="xhigh">xhigh (session default)</option><option value="high">high</option>
              <option value="medium">medium</option><option value="low">low</option>
            </select></label>
          <label>max completion tokens
            <input className="stx-input" type="number" min={1024} step={1024} value={cfg.maxTokens} onChange={(e) => saveCfg({ ...cfg, maxTokens: parseInt(e.target.value, 10) || 65536 })} /></label>
          <label>temperature: {Number(cfg.temperature).toFixed(2)}
            <input className="stx-range" type="range" min="0" max="2" step="0.05" value={cfg.temperature} onChange={(e) => saveCfg({ ...cfg, temperature: Number(e.target.value) })} /></label>
        </div>
        <label className="stx-checkrow"><input type="checkbox" checked={!!cfg.enabled} onChange={(e) => saveCfg({ ...cfg, enabled: e.target.checked })} /> enable model calls from this page</label>
        <label className="stx-checkrow"><input type="checkbox" checked={!!cfg.demo} onChange={(e) => saveCfg({ ...cfg, demo: e.target.checked })} /> <b>Demo mode</b> — model actions replay the recorded reading; no request is sent</label>
        <p className="stx-help"><i>Calls leave this browser for the address you name — through this study&rsquo;s own server relay when it runs, direct when the page stands alone. Nothing is proxied or stored here; the key lives in this browser only.</i></p>
        {mode === "off" && <div className="stx-verdict err">🔌 the model is switched off (enable it above). The Statistical screen still gives you every number behind these recommendations.</div>}
      </div>
    </FloatPanel>}
  </>);
}


// ── frame 6 · Pivot lab ───────────────────────────────────────────────────
// The real Pivot lab, embedded: it keeps no URL of its own, it hands its cut back to
// this frame. A cut joins the report as `p:<id>` and Output re-mounts the same bench from
// that stored spec, so a report figure is the live pivot, not a picture of one.
const PIV_KEY = "om.story.pivots";
const BENCH_KEY = "om.story.bench";
// The cut you are building belongs to this tab, like the report draft and the run record: a second
// tab must never open on a cut somebody else was building (D-098). A shared copy left behind by an
// earlier build is retired on load.
try { localStorage.removeItem(BENCH_KEY); } catch { /* private mode */ }
const PKEY = (id) => "p:" + id;
const isPivot = (id) => String(id).slice(0, 2) === "p:";
// Which report a tab is carrying, in one place: a link that names one wins, then this tab's own
// draft, then the default five. The ask reads through this too, so it can never contradict the screen.
export const reportList = (qObj, stored) => { const h = qObj && qObj.report ? String(qObj.report).split(",").filter(Boolean) : null; return h && h.length ? h : (Array.isArray(stored) ? stored : DEFAULT_REPORT); };
export const cutName = (sp) => !sp ? "waiting for a measure"
  : `${(sp.rows || []).map(fieldLabel).join(" × ") || "no rows"}${(sp.cols || []).length ? " by " + sp.cols.map(fieldLabel).join(" ×") : ""} · ${String(sp.meas || "").split("+").map(fieldLabel).join(" + ")}${sp.mode === "ae" ? " \u00f7 expected (A/E)" : ""} · ${sp.chart || "table"}`;
// A cut joins the report carrying its own definition, encoded into the report entry, so a link you
// send someone rebuilds the same table instead of silently dropping a block the report names.
// base64url keeps it address-bar safe; this browser's saved list stays a fallback for older reports.
const cutId = (e) => { try { return btoa(unescape(encodeURIComponent(JSON.stringify(e)))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); } catch { return ""; } };
export const cutFrom = (tok, local = []) => {
  try { const e = JSON.parse(decodeURIComponent(escape(atob(tok.replace(/-/g, "+").replace(/_/g, "/")))));
    if (e && e.s && e.s.cube) return { id: tok, name: e.n || cutName(e.s), spec: e.s }; } catch { /* an older saved id */ }
  return local.find((p) => p.id === tok) || null;
};

function FramePivot({ bundle, set, setHash, report, setReport, pivots, setPivots, d }) {
  const [spec, setSpec] = useState(() => urlSpec() || readSess(BENCH_KEY, null));
  const [name, setName] = useState("");
  const [copied, setCopied] = useState(false);
  // The cut on the screen is the cut the link carries: same serialiser the dev bench writes.
  const copyCut = () => {
    if (!spec) return;
    const base = location.href.split("#")[0];
    navigator.clipboard?.writeText(`${base}#/story?f=6&${specToQS(spec, { filterKey: "pf" })}`);
    setCopied(true); setTimeout(() => setCopied(false), 2400);
  };
  const inReport = report.filter(isPivot).map((k) => ({ tok: k.slice(2), e: cutFrom(k.slice(2), pivots) })).filter((x) => x.e);
  const chosen = inReport.map((x) => x.e);
  // A cut joins the report as TWO independently addable blocks (owner 2026-12-28): its TABLE
  // (the same spec pinned to the table view) and its GRAPH (the spec with the chart shape the
  // bench is showing — bars, lines, heat…). Each is one encoded spec, so each toggles in and
  // out on its own, an older report's single block still renders, and Output re-mounts every
  // block as the same live bench — never a picture of one.
  const viewTok = (kind) => {
    if (!spec) return { s: null, dupe: [], tok: "" };
    const s = kind === "table" ? { ...spec, chart: "table" } : spec;
    const dupe = inReport.filter((x) => JSON.stringify(x.e.spec) === JSON.stringify(s)).map((x) => x.tok);
    return { s, dupe, tok: cutId({ n: name.trim() || cutName(s), s }) };
  };
  const canGraph = !!(spec && spec.chart && spec.chart !== "table");
  const toggleView = (kind) => {
    if (!spec) return;
    const { s, dupe, tok } = viewTok(kind);
    if (dupe.length) { setReport(report.filter((x) => !dupe.includes(x.slice(2)))); return; }
    if (tok) setReport(report.concat(PKEY(tok)));
    setName("");
  };
  const tT = viewTok("table"); const gT = viewTok("graph");
  const drop = (tok) => {
    const r = report.filter((x) => x !== PKEY(tok)); setReport(r);
    const keep = r.filter(isPivot).map((k) => k.slice(2));
    const next = pivots.filter((x) => keep.includes(x.id));
    if (next.length !== pivots.length) { setPivots(next); save(PIV_KEY, next); }
  };
  // The frame's words are its card's: published, not typed here (D-856).
  const fw = ((((bundle || {}).control || {}).askGuide || {}).frames || []).find((x) => x.key === "graphs") || {};
  return (
    <div className="stx-frame stx-frame-plain">
      <h2 className="stx-h">{fw.name || "this frame"}</h2>
      <p className="stx-lead">{(fw.lead || "").split("**").map((part, i) => (i % 2 ? <b key={i}>{part}</b> : part))}</p>
      <div className="stx-pivwrap">
        <PivotLab bundle={bundle} setHash={setHash} embed={{ init: spec, onSpec: (sp, vn) => { setSpec(sp); if (vn) setName(vn); saveSess(BENCH_KEY, sp); } }} />
      </div>
      <div className="stx-card stx-cutbar">
        <div className="stx-cardhead"><h3>this cut</h3><span className="stx-chip quiet">{cutName(spec)}</span></div>
        <div className="stx-cutrow">
          <input className="stx-cutname" placeholder={cutName(spec)} value={name} onChange={(e) => setName(e.target.value)} aria-label="name this cut" />
          <button className={"stx-btn sm" + (tT.dupe.length ? " ghost" : "")}
            disabled={!spec} onClick={() => toggleView("table")}>{tT.dupe.length ? "the table is in the report ✓ — click to take it out" : "put the TABLE in the report"}</button>
          <button className={"stx-btn sm" + (gT.dupe.length ? " ghost" : "")}
            disabled={!canGraph} onClick={() => toggleView("graph")}
            title={canGraph ? "the graph shape this bench is showing joins as its own block" : "pick a graph shape (bars, lines, heat…) on the bench first — this cut is showing its table"}
            >{gT.dupe.length ? "the graph is in the report ✓ — click to take it out" : canGraph ? "put the GRAPH in the report" : "the GRAPH joins after you pick a graph shape"}</button>
          <button className="stx-ghostbtn" disabled={!spec} onClick={copyCut}
                  title="a link that opens this exact cut">{copied ? "link copied ✓" : "⧉ copy link to this cut"}</button>
        </div>
        {chosen.length > 0 && <div className="stx-cutlist">{chosen.map((p) => (
          <div key={p.id} className="stx-row on"><div className="stx-rowmain"><h3>{p.name}</h3><p>{cutName(p.spec)}</p></div>
            <div className="stx-rowact"><span className="stx-linktag">in the report ✓</span>
              <button className="stx-ghostbtn" onClick={() => drop(p.id)}>take it out</button></div></div>))}</div>}
        {report.filter(isPivot).some((k) => !cutFrom(k.slice(2), pivots)) &&
          <p className="stx-help">a cut named in this report could not be rebuilt from the link: {report.filter(isPivot).filter((k) => !cutFrom(k.slice(2), pivots)).map(() => "its definition was saved only in the browser that made it").slice(0, 1)} take it out and add the cut again to make the link carry it.</p>}
      </div>
      {report.some(isFinding) && (
        <div className="stx-card">
          <div className="stx-cardhead"><h3>Findings you added in Inference</h3>
            <span className="stx-chip quiet">{report.filter(isFinding).length} picked</span></div>
          {report.filter(isFinding).map((k) => {
            const t = d.tests.find((x) => FKEY(x.id) === k);
            return <div key={k} className="stx-row on"><div className="stx-rowmain">
                <h3>{t ? t.stat : k}</h3><p>{t ? t.words : "a finding"} · {t ? fmtP(t.p) : ""}</p></div>
              <div className="stx-rowact"><button className="stx-ghostbtn" onClick={() => setReport(report.filter((x) => x !== k))}>take it out</button></div></div>;
          })}
        </div>)}
      <p className="stx-help">in the report: {report.length ? report.map((r) => blockName(r, d, pivots)).join(" → ") : "nothing yet"}</p>
      <div className="stx-actions">
        <button className="stx-btn" disabled={!report.length} onClick={() => set({ f: 7 })}>build the output</button>
      </div>
    </div>);
}

// ── frame 7 · Output ──────────────────────────────────────────────────────
function FrameOutput({ d, report, notes, setNote, set, setReport, alpha, dev, pivots = [], bundle, setHash, runView, defReport = DEFAULT_REPORT }) {
  // graph tokens mount the engine's exported grids — the same lookups the Findings frame uses,
  // so a report re-draws exactly what the frame drew (owner 2026-12-27: any graph addable)
  const gc = ((bundle || {}).control || {});
  const byYearG = aeGridTab((gc.grids || {})["card/by_year"]);
  const termYearG = aeGridTab((gc.grids || {})["card/term_year"]);
  const pooledG = aeGridTab((gc.grids || {})["card/pooled"]);
  const termFacG = aeGridTab((gc.grids || {})["card/term_factor"]);
  const cutLabG = ((gc.facts || {}).cutLabels) || {};
  const aeYearFor = (name) => { const isT = !!termYearG.length && termYearG[0].benefit === name; const rows = (isT ? termYearG : byYearG).filter((r) => r.benefit === name); return rows.length ? { pts: rows.map((r) => ({ year: r.year, ae: Number(r.ae), txt: r.ae })), src: isT ? "card/term_year" : "card/by_year" } : null; };
  const aeFactorFor = (name, cut) => { const isT = !!termYearG.length && termYearG[0].benefit === name; const src = isT ? termFacG : pooledG.filter((r) => r.benefit === name); const rows = src.filter((r) => r.cut === cut); return rows.length ? { rows: rows.map((r) => ({ level: r.level, ae: Number(r.ae), txt: r.ae })), label: cutLabG[cut] || cut } : null; };
  const aiClaimFor = (headline) => { try { const st = AI.recLoad(); const runs = (st && st.runs) || []; for (const run of runs) { const recs = (run && run.recommendations) || []; const hit = recs.find((r) => String(r.headline) === String(headline)); if (hit) return hit; } } catch { /* this browser holds no recorded reading */ } return null; };
  const claimTestFor = (cl) => { const toks = ((cl && cl.citations) || []).flatMap((x) => String(x).split("·")); for (const tk of toks) { const m = tk.trim().match(/^([a-z0-9_]+)\|{1,2}(.+)$/); if (!m) continue; const det = m[1], ln = m[2].trim(); const hit = (d.tests || []).find((t2) => t2.id === `${det}|${ln}` && (t2.plot || t2.spark)) || (d.tests || []).find((t2) => t2.lv === det && t2.b === ln && (t2.plot || t2.spark)); if (hit) return hit; } return null; };
  // the deck's graphs are the engine's output cards: python ran figures.py and published the SVG,
  // so a block here mounts those bytes and names the code that made them — it draws nothing itself
  const figCards = ((bundle && bundle.control && bundle.control.outputs) || []);
  const figCard = (id) => figCards.find((o) => o && o.id === id) || null;
  // The printed figures this frame mounts are the A/E engine's own output cards; the sibling
  // study's deck had one figure this app could never reproduce, and this note explained it.
  // There is no such gap in this build — the seam text left with the 2026-12-20 sweep.
  const figGap = () => "";
  const figCode = (id) => { const src = bundle && bundle.control && bundle.control.sources;
    return (src && src[id] && src[id].targets && src[id].targets[0]) || null; };
  const [drill, setDrill] = useState(null);
  // one block on screen at a time (owner 2026-12-14): the report is walked with the same side
  // arrows Inference uses, and the comment box belongs to the block in view
  const [idx, setIdx] = useState(0);
  // One block fills the screen on a phone, the way a Findings figure does (owner 2026-12-15, the
  // F2 mock): the pager becomes two narrow rails the plot stops at, instead of the 34 px circles
  // that were spending the card's width on chrome. Same keys as the Findings sheet.
  const [zoom, setZoom] = useState(false);
  const at = report.length ? Math.min(idx, report.length - 1) : 0;
  const cur = report[at];
  const mv = (k) => setIdx(Math.max(0, Math.min(at + k, report.length - 1)));
  useEffect(() => {
    if (!zoom) return undefined;
    const k = (e) => { if (e.key === "Escape") setZoom(false); if (e.key === "ArrowRight") mv(1); if (e.key === "ArrowLeft") mv(-1); };
    window.addEventListener("keydown", k);
    document.body.classList.add("stx-sheet-open");
    return () => { window.removeEventListener("keydown", k); document.body.classList.remove("stx-sheet-open"); };
  }, [zoom, at, report.length]);
  useEffect(() => {
    // Over 700 px the block is already laid out wide and the sheet is hidden: an open zoom there
    // would be a dialog you cannot see, so it closes itself.
    const mq = window.matchMedia("(max-width: 700px)");
    const off = () => { if (!mq.matches) setZoom(false); };
    mq.addEventListener("change", off);
    return () => mq.removeEventListener("change", off);
  }, []);
  // where the SAVED copy of this output stands: not saved / saved for review / signed off /
  // published. The state is read from the saved run record itself — the same bytes a reviewer
  // sees — never from what this tab did (D-877: the record is the truth, absence is published).
  const [rs, setRs] = useState({ loaded: false, rec: null, pub: false, latestId: null });
  const [reviewSave, setReviewSave] = useState({ saving: false, msg: null });
  useEffect(() => {
    let live = true;
    const recId = readSess(RUNREC_KEY, null) || "lastrun";
    (async () => {
      const j = await sharedLatest();
      if (!live) return;
      if (j) { setRs({ loaded: true, rec: j.reports.find((x) => x.id === recId) || null, pub: j.latest === recId, latestId: j.latest || null }); return; }
      setRs({ loaded: true, rec: readRuns().find((x) => x.id === recId) || null, pub: localLatest() === recId, latestId: localLatest() || null });
    })();
    return () => { live = false; };
  }, []);
  const saveReview = async () => {
    const raw = readSess(RUN_KEY, null);
    if (!raw || runView) return;
    const id = `review-${new Date().toISOString().slice(0, 19).replace(/[-:T]/g, "")}`;
    setReviewSave({ saving: true, msg: null });
    const made = await saveReportForReview(bundle, raw, { report, notes }, id);
    if (made.ok) {
      saveSess(RUNREC_KEY, made.id);
      setRs({ loaded: true, rec: made.run, pub: localLatest() === made.id, latestId: localLatest() });
      setReviewSave({ saving: false, msg: { ok: true, t: `saved a new review record «${made.id}» with these blocks and comments — the original run record is unchanged.` } });
    } else {
      setReviewSave({ saving: false, msg: { ok: false, t: `the review record could not be saved: ${made.t || made.error || "unknown store refusal"}` } });
    }
  };
  const savedRun = rs.rec && rs.rec.run;
  // A reviewer may have opened a DIFFERENT saved record than the last run. The state line then
  // describes the record in view, from its own stamp — lastrun's approval is another record's news.
  const viewedOther = runView && runView.id !== (rs.rec && rs.rec.id);
  const vStamp = runView && runView.stamp;
  const vSign = vStamp && vStamp.signoff;
  const runAt = runMode();
  const word = (t) => t.verdict || (t.p < alpha ? "survives" : "exploratory"); // the engine's verdict, not a second calculator (D-298)
  const keep = d.tests.filter((t) => word(t) !== "exploratory" && word(t) !== "consistent").sort((a, b) => a.p - b.p);
  const sure = keep.filter((t) => word(t) === "survives").length;
  // The exported report carries a cut's actual rows, produced by the same recut code the bench
  // renders with — one implementation, so the file can never disagree with the page (D-107).
  const pivotText = (p) => {
    const BASIS = { "row%": "% of row", "col%": "% of column", "baseΔ%": "% difference vs the first column", ae: "actual over expected" };
    const pctMode = !!(p.spec && p.spec.mode && p.spec.mode !== "raw");
    const firstMeas = String((p.spec && p.spec.meas) || "").split("+")[0];
    const isAE = !!(p.spec && (p.spec.mode === "ae" || firstMeas === "ae"));
    const basis = pctMode ? (BASIS[p.spec.mode] || p.spec.mode) : null;
    const head = `pivot cut: ${p.name}${cutName(p.spec) && cutName(p.spec) !== p.name ? ` — ${cutName(p.spec)}` : ""}${basis ? ` (shown as ${basis})` : ""}`;
    const r = recut(bundle?.control?.facts, p.spec);
    if (r && Array.isArray(r.misses) && r.misses.length) return `${head} — this cut filtered on ${r.misses.join(", ")}, which is not a value this release carries, so no figure from it is quoted here`;
    if (!r || !r.rowKeys.length) return `${head} — this cut could not be recalculated from the release in this app, so no figure from it is quoted here; open the cut in the app before using any number from it`;
    const label = (k) => String(k).split("\u00a6").join(" / ");
    // A cut saved under a percentage basis must say so and print like one: the cell carries the
    // transformed figure, so exporting it at five decimals as a bare number reads as a count
    // (D-104). Totals stay the raw underlying counts and say that, because percentages never sum to them.
    const num = (v) => (v == null ? "—" : isAE ? v.toFixed(2) : fmtFig(v));
    const cellTxt = (v) => (v == null ? "—" : isAE ? v.toFixed(2) : basis ? v.toFixed(1) + "%" : fmtFig(v));
    const line = (a) => r.colKeys.map((b) => `${label(b)}=${cellTxt(r.cell(a, b))}`).join(" · ");
    const totWord = isAE ? "A over E total" : basis ? "total on the raw counts" : "total";
    const rows = r.rowKeys.map((a) => `${label(a)}: ${line(a)}${r.colKeys.length > 1 ? ` · ${totWord}=${num(r.rowTotal(a))}` : ""}`);
    const grand = `Grand total: ${r.colKeys.map((b) => `${label(b)}=${num(r.colTotal(b))}`).join(" · ")}${r.colKeys.length > 1 ? ` · overall=${num(r.grand)}` : num(r.grand)}`;
    const gap = Math.round((r.allCauseLine || 0) - (r.grand || 0));
    const blanks = r.rowKeys.some((a) => r.colKeys.some((b) => r.cell(a, b) == null)) || r.colKeys.some((b) => r.colTotal(b) == null);
    const dashNote = blanks ? `Note: ${DASH_HEAD.charAt(0).toLowerCase() + DASH_HEAD.slice(1)} — ${DASH_EXPLAIN}.` : "";
    // counts and excess print as whole numbers; a rate never does, and a rate is not a sum
    // Only say it when the printed figures genuinely fail to add: the export prints at one decimal,
    // so a seam appears only where rounding at that precision moves a total. Never claimed otherwise.
    const asPrinted = (v) => { const x = Number(String(fmtFig(v)).replace(/[^0-9.\-]/g, "")); return Number.isFinite(x) ? x : null; };
    const sums = (parts, total) => { const ps = parts.filter((v) => v != null); const t = asPrinted(total); return ps.length > 1 && t != null && Math.abs(ps.reduce((x, y) => x + y, 0) - t) > 1e-9; };
    const seamInPrint = r.rowKeys.some((a) => sums(r.colKeys.map((b) => asPrinted(r.cell(a, b))), r.rowTotal(a)))
      || (r.colKeys.length > 1 && r.colKeys.some((b) => sums(r.rowKeys.map((a) => asPrinted(r.cell(a, b))), r.colTotal(b))));
    const basisNote = isAE ? `Note: the cells above are A over E ratios — each divides the released actual claims by the released expected claims of exactly the rows shown; ratios never add up, so check the cells against the release, not against each other.` : basis ? `Note: the cells above are ${basis.toLowerCase()}, while the totals are raw counts from the release — percentages never add up to them, so check the cells against the release, not against each other.` : "";
    // Under a percentage basis the printed cells are percentages, so a part-vs-total comparison of the
    // printed figures would always "fail" and say nothing true; the seam note below still uses raw counts.
    const roundNote = (basis || isAE || !seamInPrint) ? "" : `Note: ${ROUND_HEAD.charAt(0).toLowerCase() + ROUND_HEAD.slice(1)} — ${ROUND_EXPLAIN}.`;
    const seam = "";   // the old release-seam note belonged to the sibling study's totals table — gone with the 2026-12-20 sweep
    return [`${head} — recalculated here from the release by the report’s own recut (${r.rowKeys.length} rows × ${r.colKeys.length} columns, across ${r.n.toLocaleString()} release rows)`,
      ...rows, grand, seam, basisNote, dashNote, roundNote].filter(Boolean).join("\n");
  };
  const headP = ((d.cmeta || {}).headline) || {};
  const plain = () => [
    // the header names both moments: a reader sharing this file later must not read the data
    // stamp as the moment it was written. A staged run that failed its checks says so here too
    // — the export is the report, not a summary of it (D-107, D-143).
    `${(d.meta.study || {}).name || "this study"} — figures generated ${d.meta.generated}; this file written ${new Date().toLocaleString("en-AU", { hour12: false, timeZoneName: "short"})}`,
    runAt === "staged" ? `the verdict this build was made from — your last run re-checked the engine on files you staged, and those bytes cannot move these figures${faultSuffix()}:`
      : runAt === "none" ? "the verdict this build was made from — nothing has been run in this tab, so these are the published figures as shipped:"
        : `the verdict this run produced, from the release it read${faultSuffix()}:`, "",
    "what this run found:",
    headP.ae != null ? `the answer: A/E ${headP.ae} across the ${headP.window || "book"} claims window` : "",
    ...report.filter(isDeckFig).map((id) => { const cd = figCard(id), code = figCode(id);
      return `figure: ${cd && cd.name ? cd.name : deckPrints(id)} — `
        + (cd && cd.figure ? `drawn by python${code ? ` (${code})` : ""}` : "no drawing published for it in this build")
        + (figGap(id) ? ` — ${figGap(id)}` : ""); }).concat(""),
    ...report.filter((id) => (notes[id] || "").trim()).map((id) => `note on ${publishedBlockName(id)}: ${notes[id].trim()}`),
    ...report.filter(isFinding).map((k) => {
      const t = d.tests.find((x) => FKEY(x.id) === k);
      return t ? (String(t.words).indexOf(String(t.stat)) >= 0 ? `finding: ${t.words}, ${fmtP(t.p)}` : `finding: ${t.words} (${t.stat}, ${fmtP(t.p)})`) : "";
    }).filter(Boolean).concat(""),
    ...report.filter(isPivot).map((k) => {
      const p = cutFrom(k.slice(2), pivots);
      // A cut the link cannot rebuild is STATED in the export too, never left out quietly (D-126).
      return p ? pivotText(p) : "pivot cut: this report names a cut whose definition could not be read from the link, so none of its figures are in this export — re-add it from the Pivot lab.";
    }).filter(Boolean),
    ...report.filter(isGraph).map((k) => { const p = k.slice(2).split(":");
      if (p[0] === "aeyear") { const g = aeYearFor(p[1]); return g ? `chart: A/E by year — ${p[1]}, drawn from the engine’s yearly grid (${g.src}): ${g.pts.map((x) => `${x.year} ${x.txt}`).join("; ")}` : ""; }
      if (p[0] === "aefactor") { const g = aeFactorFor(p[1], p[2]); return g ? `chart: A/E by ${g.label} — ${p[1]}, one layer deeper: ${g.rows.map((r) => `${r.level} ${r.txt}`).join("; ")}` : ""; }
      if (p[0] === "ai") { let h = ""; try { h = decodeURIComponent(p.slice(1).join(":")); } catch { h = p.slice(1).join(":"); } const cl = aiClaimFor(h); return cl ? `AI claim: ${cl.headline}${cl.rationale ? ` — ${cl.rationale}` : ""}` : `AI claim: ${h} — no recorded reading in this browser holds it`; }
      return ""; }).filter(Boolean).concat(""),
    `${keep.length} of ${d.nTests} findings beat the correction line at α=${fmtAlpha(alpha)}: `
      + `${sure} survive it, ${keep.length - sure} borderline.`,
  ].join("\n");
  // A silent no-op is a lie by omission: the export used to throw on an undefined name and the
  // button just sat there. Now it names the outcome and hands over selectable text (D-057, D-100).
  const block = (id) => {
    const note = notes[id] ? <p className="stx-note">{notes[id]}</p> : null;
    if (isPivot(id)) {
      const p = cutFrom(id.slice(2), pivots);
      if (!p) return <div key={id} className="stx-out"><h3>a cut that could not be rebuilt</h3>
        <p className="stx-help">this report names a pivot cut whose definition could not be read from the link, so none of its figures are shown here or in the export — <b>re-add it from the Pivot lab</b> if it is still wanted.</p></div>;
      return <div key={id} className="stx-out"><h3>{p.name}</h3>
        {/* The link a reader copies here has to rebuild THIS report, not the default one: the bench
            chip used to paste whatever was in the address bar, which named none of the blocks. */}
        <div className="stx-pivblock"><PivotLab bundle={bundle} embed={{ init: p.spec }} viewHref={() => `${location.href.split("#")[0]}#/story?f=7&report=${encodeURIComponent(report.join(","))}`} /></div>
        <p className="stx-help">live pivot · {cutName(p.spec)} — recalculated from the release every time this report opens, not a saved picture of it.</p>{note}</div>;
    }
    if (isFinding(id)) {
      const t = d.tests.find((x) => FKEY(x.id) === id);
      if (!t) return null;
      return <div key={id} className="stx-out"><h3>{t.words}</h3>
        <p className="stx-big">{t.stat} <small>{fmtP(t.p)}{t.p < alpha ? ` · survives α=${fmtAlpha(alpha)}` : " · exploratory"}</small></p>
        <div className="stx-evi" dangerouslySetInnerHTML={{ __html: (t.graph ? t.graph() : "") || "<svg/>" }} />
        <p className="stx-insight">{t.assume || t.famTitle}</p>
        {provenance(t.job, dev, runAt)}{note}</div>;
    }
    if (isGraph(id)) {
      const p = id.slice(2).split(":");
      if (p[0] === "aeyear") {
        const g = aeYearFor(p[1]);
        if (!g) return <div key={id} className="stx-out"><h3>{graphName(id)}</h3><p className="stx-fault">no engine yearly grid names {p[1]} in this build — nothing is invented.</p>{note}</div>;
        return <div key={id} className="stx-out"><h3>A/E by year — {p[1]}</h3>
          <div className="stx-v3chart" role="img" aria-label={`A/E by year for ${p[1]}`} dangerouslySetInnerHTML={{ __html: aeYearSvg(g.pts, p[1]) }} />
          <p className="stx-figsrc">from the engine&rsquo;s yearly A/E grid ({g.src}) — the same bytes the Findings frame draws</p>{note}</div>;
      }
      if (p[0] === "aefactor") {
        const g = aeFactorFor(p[1], p[2]);
        if (!g) return <div key={id} className="stx-out"><h3>{graphName(id)}</h3><p className="stx-fault">the engine published no such factor cut in this build.</p>{note}</div>;
        return <div key={id} className="stx-out"><h3>A/E by {g.label} — {p[1]}</h3>
          <div className="stx-v3chart" role="img" aria-label={`A/E by ${g.label} for ${p[1]}`} dangerouslySetInnerHTML={{ __html: aeFactorSvg(g.rows, g.label) }} />
          <p className="stx-figsrc">one layer deeper, pooled across the study window — engine bytes, the same the Findings popup draws</p>{note}</div>;
      }
      if (p[0] === "ai") {
        let headline = ""; try { headline = decodeURIComponent(p.slice(1).join(":")); } catch { headline = p.slice(1).join(":"); }
        const cl = aiClaimFor(headline);
        if (!cl) return <div key={id} className="stx-out"><h3>AI claim</h3><p className="stx-fault">this browser holds no recorded reading with that claim — open the AI frame and add it again.</p>{note}</div>;
        const t = claimTestFor(cl);
        return <div key={id} className="stx-out"><h3>{(t && t.title) || cl.headline}</h3>
          {cl.subject ? <p className="stx-insight"><b>about</b> — {cl.subject}</p> : null}
          {cl.rationale ? <p className="stx-help">{cl.rationale}</p> : null}
          {(cl.citations || []).length ? <p className="stx-help">cites: {cl.citations.join(" · ")}</p> : null}
          {t && (t.plot || t.spark) ? <><div className="stx-v3chart" role="img" aria-label={`the evidence behind this claim${t.b ? " — " + t.b : ""}`} dangerouslySetInnerHTML={{ __html: t.graph(false) || "<svg/>" }} /><p className="stx-figsrc">the engine&rsquo;s own evidence for {t.title || t.words}</p></> : null}
          {note}</div>;
      }
      return null;
    }
    if (isDeckFig(id)) {
      const cd = figCard(id), code = figCode(id);
      return <div key={id} className="stx-out"><h3>{cd ? cd.name : deckPrints(id)}</h3>
        {cd && cd.figure ? <div className="stx-pyfig" dangerouslySetInnerHTML={{ __html: cd.figure }} />
          : <p className="stx-fault">this build's engine published no drawing for the deck's {deckPrints(id)}, so nothing is shown here — the block stays named rather than quietly dropped.</p>}
        <p className="stx-figsrc">{cd && cd.figure ? `drawn by python, not by this page — ${code || "the engine's figures module"}` : `what the deck shows here: ${deckPrints(id)}`}</p>
        {figGap(id) ? <p className="stx-figgap">{figGap(id)}</p> : null}{note}</div>;
    }
    if (id === "verdict") return <div key={id} className="stx-out"><h3>{publishedBlockName("verdict")}</h3><p className="stx-verdict">{d.info}</p>{note}</div>;
    if (id === "findings") return <div key={id} className="stx-out"><h3>findings that survive α={fmtAlpha(alpha)}</h3>
      <ol className="stx-findlist">{keep.slice(0, 12).map((t) => <li key={t.id}><b>{t.stat}</b> {t.words} <small>{fmtP(t.p)}</small></li>)}</ol>{note}</div>;
    return null;
  };
  const fkey = (k) => { const i = (framesOf(bundle) || []).findIndex((f) => f.key === k); return i >= 0 ? i + 1 : 1; };
  // Where a block was made is a frame KEY, never a fixed number — the study’s own card
  // orders the frames and the numbers move when it changes (owner 2026-12-28: every graph
  // must jump to where it was produced, from Output and from Sign-off alike).
  const fromFrame = (id) => (isFinding(id) ? fkey("inference") : isPivot(id) ? fkey("graphs") : fkey("findings"));
  const where = (id) => (isDeckFig(id) ? "the Engine" : isGraph(id) ? (id.indexOf("g:ai") === 0 ? "the AI reading" : "Findings") : isFinding(id) ? "Inference" : isPivot(id) ? "Pivot bench" : "Findings");
  const openWhere = (id) => (isDeckFig(id) ? engineJump(id, setHash)
    : isGraph(id) ? (id.indexOf("g:ai") === 0 ? set({ f: fkey("recommend"), k: "recommend" }) : set({ f: fkey("findings"), k: "findings", ae: id.split(":")[2] }))
    : set({ f: fromFrame(id) }));
  // The name a block carries, read from the same bytes block() renders — the full-screen title
  // cannot invent one (D-031). A deck figure is named by its output card, falling back to what the
  // deck says it prints, exactly as the inline block does.
  const blockName = (id) => (isPivot(id)
    ? ((cutFrom(id.slice(2), pivots) || {}).name || "a cut that could not be rebuilt")
    : isDeckFig(id) ? ((figCard(id) || {}).name || deckPrints(id))
      : isFinding(id) ? ((d.tests.find((x) => FKEY(x.id) === id) || {}).words || "a finding")
        : isGraph(id) ? graphName(id)
          : publishedBlockName(id));
  const untouched = report.length === defReport.length && defReport.every((x) => report.indexOf(x) >= 0);
  return (
    <div className="stx-frame">
      <h2 className="stx-h">{frameWords(bundle, "output").name || "this frame"}</h2>
      <FaultNote />
      {!runView && <p className="stx-help">Any graph this app draws can join this report — the five Findings card charts (in from the start), their one-layer-deeper bars, Pivot cuts, Inference and AI evidence charts, and the engine&rsquo;s own figures — and any of them can be taken out again here.</p>}
      {bundle && bundle.review && <p className="stx-help">these blocks and comments came from the report as it was <b>saved for review</b> — not from this tab.</p>}
      {viewedOther ? (
        <p className="stx-help stx-savestate">
          viewing this record{runView.savedAt ? <> · saved {runView.savedAt}</> : null} · {vStamp
            ? <>ran {whenRead(vStamp.at || vStamp.runAt)} · {vStamp.passed}/{vStamp.total} engine checks{vStamp.staged ? " · on your own files" : ""} · {vSign
                ? <>✓ signed off · <b>{vSign.by}</b> · {whenRead(vSign.at)}</>
                : <b>○ not signed off yet</b>}</>
            : <b>no run attached — these are the shipped figures, nothing was checked when it was saved</b>}
          {rs.latestId && runView.id === rs.latestId ? " · ★ published — the report door opens this record" : ""}
        </p>
      ) : rs.loaded && (
        <p className="stx-help stx-savestate">
          {!rs.rec
            ? <>nothing saved yet — a finished run is <b>saved automatically</b>, with its blocks and comments, for someone who will review later</>
            : <>saved {rs.rec.saved_at} · {savedRun && savedRun.signoff
                ? <>✓ signed off · <b>{savedRun.signoff.by}</b> · {new Date(savedRun.signoff.at).toLocaleString()}</>
                : <b>○ saved for review — no one has signed it off yet</b>}
                {rs.pub ? " · ★ published — the report door opens this run" : ""}</>}
        </p>
      )}
      {!runView && report.length > 0 && (
        <div className="stx-card stx-reviewsave">
          <p className="stx-help">Save a NEW immutable review record with these blocks and comments. The original run record is not changed, and no sign-off or publish happens here.</p>
          <button className="stx-btn sm" onClick={saveReview} disabled={reviewSave.saving}>{reviewSave.saving ? "saving…" : "save this report and comments for review"}</button>
          {reviewSave.msg && <p className={"stx-verdict " + (reviewSave.msg.ok ? "ok" : "err")}>{reviewSave.msg.t}</p>}
        </div>
      )}
      {report.length === 0 && <p className="stx-lead">Nothing here yet — even the five card charts were taken out. Every graph this app draws can join this report: the Findings card charts and their one-layer-deeper bars, Pivot cuts, Inference and AI evidence charts, and the engine&rsquo;s own figures — add one wherever you see it, and it lands here with the bytes it was computed from.</p>}
      {/* One block on screen, walked with the same side arrows Inference uses (owner 2026-12-14):
          the graph, where it came from, take-it-out and its comment box — one at a time. Every
          entry named in the report still renders somewhere: an unreadable cut states itself (D-126). */}
      {report.length > 0 && (() => { return (
          <div className="stx-inferrow stx-outrow">
            <button className="stx-sidebtn left" onClick={() => mv(-1)} disabled={at <= 0} aria-label="previous block">‹</button>
            <div className="stx-card stx-onefind" id={`stx-sec-${cur}`}>
              <div className="stx-cardclick" role="button" tabIndex={0} title={`open this in ${where(cur)}`}
                onClick={() => openWhere(cur)}
                onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openWhere(cur); } }}>
                {block(cur)}
              </div>
              <div className="stx-sectools">
                <span className="stx-sechint">tap to open where it came from — {where(cur)}</span>
                <button className="stx-ghostbtn stx-zoombtn" onClick={() => setZoom(true)}
                  title="fill the screen with this block">⤢ full screen</button>
                <button className="stx-ghostbtn" onClick={() => setReport(report.filter((x) => x !== cur))}>take it out</button>
              </div>
              <textarea className="stx-comment" placeholder="add a comment…" value={notes[cur] || ""}
                onChange={(e) => setNote(cur, e.target.value)} />
              <div className="stx-pager"><span className="stx-help">block {at + 1} of {report.length}</span></div>
              {/* On a phone the block is walked from below, not from the sides (owner 2026-12-15):
                  the card keeps its full width and the pill matches the full-screen one. */}
              <div className="stx-benchpill">
                <span className="stx-blockpill">
                  <button onClick={() => mv(-1)} disabled={at <= 0} aria-label="previous block">‹</button>
                  <span className="stx-blockpos">block {at + 1} of {report.length} · ⤢ for the full screen</span>
                  <button onClick={() => mv(1)} disabled={at >= report.length - 1} aria-label="next block">›</button>
                </span>
              </div>
            </div>
            <button className="stx-sidebtn right" onClick={() => mv(1)} disabled={at >= report.length - 1} aria-label="next block">›</button>
          </div>
        );
      })()}
      {/* The block on its own, full screen, walked from the bottom of the screen (owner 2026-12-15,
          F3 after F2): the plate takes the whole width — nothing of it is spent on side chrome —
          and one pill sits in the thumb zone, sticky so it stays reachable while the block scrolls. */}
      {zoom && report.length > 0 && (
        <div className="stx-sheet stx-blocksheet" role="dialog" aria-modal="true"
             aria-label={`${blockName(cur)} — full screen`} onClick={() => setZoom(false)}>
          <div className="stx-sheetcard" onClick={(e) => e.stopPropagation()}>
            <div className="stx-sheetbar">
              <span className="stx-sheetq">{blockName(cur)}</span>
              <button className="stx-sheetx" onClick={() => setZoom(false)} aria-label="close">×</button>
            </div>
            {block(cur)}
            <div className="stx-sheetfoot stx-blocknav">
              <span className="stx-blockpill">
                <button onClick={() => mv(-1)} disabled={at <= 0} aria-label="previous block">‹</button>
                <span className="stx-blockpos">block {at + 1} of {report.length} · esc closes</span>
                <button onClick={() => mv(1)} disabled={at >= report.length - 1} aria-label="next block">›</button>
              </span>
            </div>
          </div>
        </div>)}
      {/* The rooms that hold more (owner 2026-12-14): the study's own addable frames, named and
          described by its card — open one, and anything in it can be added to this report. */}
      <div className="stx-card om-outmore">
        <h3 className="stx-subh">more info and graphs</h3>
        <p className="stx-help">these rooms hold the study’s own figures and its live charts — open one and add anything you want to this report.</p>
        {((((bundle || {}).control || {}).askGuide || {}).frames || []).filter((f) => f.addable && f.key !== "output").map((f) => (
          <a key={f.key} className="stx-row om-report-path" href={`#/story?f=${f.frame}&k=${f.key}`}>
            <div className="stx-rowmain"><h3>{f.icon || "•"} {f.name}</h3><p>{f.describes || f.tagline || ""}</p></div>
            <span className="stx-rowact stx-linktag">open →</span></a>))}
      </div>
    </div>
  );
}

// A frame whose body is card data: the study published its blocks (control.storyBlocks, from its
// story card's measure(ctx)), and the page draws them with the same generic renderer the overview
// uses. No study vocabulary is typed here — adding or renaming a frame edits a card, not this file.
function FrameBlocks({ blocks }) {
  return <div className="stx-frameblocks"><Screen data={{ blocks }} /></div>;
}

// ── the shell ─────────────────────────────────────────────────────────────
export function Story({ bundle, hash, setHash, runView, setRunView, liveBundle }) {
  const [q, set] = useQuery(hash, setHash);
  // Entering through Inputs means a new pass starts here: a leftover run from an earlier pass is
  // forgotten now, so every frame after Run reads empty (owner 2026-12-20). A link that lands
  // deeper — or carries its own report or record — keeps its own bytes untouched.
  const passEntry = useRef(true);
  if (passEntry.current) {
    passEntry.current = false;
    const onInputs = q.k ? q.k === "inputs" : !(Number(q.f) > 1);
    if (onInputs && runMode() !== "none") clearRunArtifacts();
  }
  // A record saved before frame routing existed in bundle bytes would otherwise open on an empty
  // rail — a dead end with no way between frames. The frames belong to the shipped page; the
  // record's own bytes still supply every figure (owner check: opening an old record found this).
  // The engine frame's display name follows the live card (owner 2026-12-21): an old record
  // keeps its bytes and routing, but the requested "Calculation" label is not frozen in it.
  const FRAMES = (framesOf(bundle).length ? framesOf(bundle) : framesOf(liveBundle || bundle)).map((f) => {
    if (f.key !== "engine" || !liveBundle) return f;
    const words = frameWords(liveBundle, "engine");
    return words && words.name ? { ...f, label: words.name } : f;
  });
  const d = useFacts(bundle);
  const phone = useIsPhone();
  const [dev, setDev] = useState(() => read(DEV_KEY, false) || q.dev === "1");
  // Inputs never auto-link: every visit starts with nothing loaded, and only the fetch
  // button in frame 1 changes this. It is session state on purpose, not stored.
  const [src, setSrc] = useState({ kind: "none", label: "" });
  // When a SAVED run is opened (reviewer path), its report and comments travel inside the saved
  // bytes (bundle.review) — the reviewer sees what the writer saved, not this tab's session.
  // What a fresh report starts with (owner 2026-12-27): the five Findings card charts — the A/E
  // by year the study is read by. Everything else joins on request and leaves on request.
  const defReport = defaultReportFor((bundle || {}).control);
  const [report, setReportState] = useState(() => (bundle && bundle.review && Array.isArray(bundle.review.report) && bundle.review.report.length)
    ? bundle.review.report
    : reportList({ report: q.report }, readSess(REPORT_KEY, defReport)));
  const [notes, setNotes] = useState(() => (bundle && bundle.review && bundle.review.notes) || readSess(NOTES_KEY, {}));
  // Pivot cuts the reader built, with the definition each one was added under
  const [pivots, setPivots] = useState(() => read(PIV_KEY, []));
  const frame = q.k ? Math.max(1, FRAMES.findIndex((f) => f.key === q.k) + 1 || 1)
    : Math.max(1, Math.min(FRAMES.length, Number.isFinite(Number(q.f)) ? Number(q.f) : 1));
  // A mistyped frame key used to land on Inputs with no word about it: say what was asked for and
  // where the address actually landed, so a wrong shared link never quietly shows the wrong frame.
  const unknownK = !!q.k && !FRAMES.some((f) => f.key === q.k);
  const alpha = Number(q.alpha) || Number(readSess(ALPHA_KEY, "")) || DEFAULT_ALPHA;
  const setReport = (r) => {
    setReportState(r); saveSess(REPORT_KEY, r);
    // whose figures are in the report is shareable: the link carries it, and stays clean when
    // the report is the default set the run puts forward
    const same = r.length === defReport.length && r.every((x) => defReport.includes(x));
    set({ report: same ? null : r.join(",") });
  };
  // A link that names its own report is the reader's own evidence: when the address changes to a
  // different report list, this tab shows THAT list (D-126). The tab's stored list is only the
  // fallback for an address that says nothing — mounted tabs used to ignore the address entirely.
  useEffect(() => {
    if (!q.report) return;
    const fromLink = reportList({ report: q.report }, null);
    if (!fromLink.length || fromLink.join(",") === report.join(",")) return;
    setReportState(fromLink); saveSess(REPORT_KEY, fromLink);
  }, [q.report]);
  const setNote = (id, v) => { const n = { ...notes, [id]: v }; setNotes(n); saveSess(NOTES_KEY, n); };
  // toggleDev retired with the ⌗ dev button (2026-12-17); ?dev=1 in the address still turns internals on
  const go = (n) => set({ f: n, k: (FRAMES[n - 1] || {}).key });

  // Each frame's view is bound to the key the study's card gives it, not to its position: a study
  // that drops a frame keeps its remaining views instead of shifting them one to the left, and a
  // frame the shipped page has no view for says so instead of showing the wrong figures (D-796).
  const VIEWS = {
    inputs: () => (<FrameInputs d={d} bundle={bundle} set={set} q={q} src={src} setSrc={setSrc} runApi={{ setRunView }} phone={phone} runView={runView} />),
    assumptions: () => (<FrameAssumptions d={d} set={set} q={q} phone={phone} bundle={bundle} runView={runView} />),
    run: () => (runView ? <RecordedRun bundle={bundle} runView={runView} />
      : <FrameRun d={d} set={set} dev={dev} bundle={bundle} report={report} notes={notes} replaced={Object.keys(readSess(STAGED_KEY, {})).filter((id) => heldBytes().has(id)).length} />),
    findings: () => (<FrameFindings bundle={bundle} setHash={setHash} q={q} set={set} report={report} setReport={setReport} />),
    inference: () => (<FrameInference d={d} set={set} q={{ ...q, dev: dev ? "1" : "" }} report={report} setReport={setReport} />),
    recommend: () => (<FrameAI bundle={bundle} blocks={viewOf.blocks} d={d} report={report} setReport={setReport} />),
    graphs: () => (<FramePivot d={d} bundle={bundle} setHash={setHash} report={report} setReport={setReport} set={set} pivots={pivots} setPivots={setPivots} />),
    output: () => (<FrameOutput d={d} report={report} notes={notes} setNote={setNote} set={set} setReport={setReport} alpha={alpha} dev={dev} pivots={pivots} bundle={bundle} setHash={setHash} runView={runView} defReport={defReport} />),
    signoff: () => (<FrameSignoff d={d} bundle={bundle} runView={runView} liveBundle={liveBundle} setHash={setHash} report={report} pivots={pivots} set={set} />),
    calc: () => (<FrameCalc fwKey="calc" bundle={bundle} liveBundle={liveBundle} setHash={setHash} />),
    // this study's card keys the registry frame "engine" (mortality-era pages used "calc");
    // same view, now bound to the key the study actually uses — the D-796 rule (owner 2026-12-19)
    engine: () => (<FrameCalc fwKey="engine" bundle={bundle} liveBundle={liveBundle} setHash={setHash} />),
  };
  const viewOf = FRAMES[frame - 1] || {};
  const view = VIEWS[viewOf.key];
  // Empty until run (owner 2026-12-14): the card flags which frames show a run's results; opening
  // one with nothing run in this tab — and no saved run loaded — shows the empty state with two
  // honest ways in. A finished run un-gates these frames in place via the om-ran event.
  const [, setRanTick] = useState(0);
  useEffect(() => {
    const f = () => setRanTick((x) => x + 1);
    window.addEventListener("om-ran", f);
    return () => window.removeEventListener("om-ran", f);
  }, []);
  const ranHere = runMode() !== "none";
  const passFrom = useRef(viewOf.key);
  useEffect(() => {
    if (passFrom.current === "inputs" && viewOf.key !== "inputs" && runMode() !== "none") {
      clearRunArtifacts(); setReportState(DEFAULT_REPORT); setNotes({}); setRanTick((x) => (x === 0 ? 1 : 0));
    }
    passFrom.current = viewOf.key;
  }, [viewOf.key]);
  const loadSaved = (r) => openReportBundle(r)
    .then((b) => { setRunView({ id: r.id, name: r.name, stamp: r.run || null, savedAt: r.saved_at || null, bundle: b }); return true; })
    .catch(() => false);
  // A shared link carries its own content (D-126): an address that names a cut (`cube=`) or a
  // report (`report=`) is the reader's own evidence, so those two frames show it instead of the
  // empty bench. Each frame's own provenance line still says nothing has been run in this tab
  // (D-113) — the link rebuilds the cut, it does not pretend a run happened here.
  const sharesOwn = !!(q.report || q.cube);
  const gated = viewOf.needsRun && !runView && !ranHere
    && !(sharesOwn && (viewOf.key === "graphs" || viewOf.key === "output"));

  return (
    <div className={"stx" + (viewOf.key === "recommend" ? " stx-wide" : "")
      + (viewOf.key === "engine" || viewOf.key === "calc" ? " stx-wide stx-full" : "")} data-dev={dev ? "1" : "0"}>
      <header className="stx-top">
        <div className="stx-brand"><span className="stx-mark" />{(d.meta.study || {}).name || "this study"}</div>
        {!phone && <nav className="stx-steps">
          {/* two lines when the cards say so: the pipeline row, and beneath it the study's own
              insights row as a flush-left strip — the grouping word is on each frame card, and
              only the pipeline carries numbers, because only the pipeline has an order
              (ask.py #frames, owner 2026-12-19) */}
          {(() => {
            const seen = [];
            FRAMES.forEach((f) => { const k = f.line || ""; if (seen.indexOf(k) < 0) seen.push(k); });
            return seen.map((ln) => {
              const fs = FRAMES.filter((f) => (f.line || "") === ln);
              return (<div key={ln || "pipeline"} className={`stx-stepline${ln ? " stx-stepline-adv" : ""}`}>
                {ln && <span className="stx-stepline-label">{ln}</span>}
                {fs.map((f, i) => (
                  <React.Fragment key={f.n}>
                    <button className={"stx-step" + (f.n === frame ? " on" : "") + (f.n < frame ? " past" : "")} onClick={() => go(f.n)}>
                      {!ln && <i>{f.n}</i>}{f.label}</button>
                    {i < fs.length - 1 && <span className="stx-sep" />}</React.Fragment>))}
              </div>);
            });
          })()}
        </nav>}
        <div className="stx-tools">
          <button className={"stx-toolbtn" + (q.terms === "1" ? " on" : "")} onClick={() => set({ terms: q.terms === "1" ? "0" : "1" })} title="the words this study uses">terms</button>
          <button className="stx-toolbtn" onClick={() => window.dispatchEvent(new CustomEvent("om:ask"))} title="ask about a figure">AI Assistant</button>
          <button className="stx-toolbtn" onClick={() => { if (setRunView) setRunView(null); location.hash = "/control"; }} title="the live engine — no run changes it">⚙ Engine</button>
          {/* #2 a quick way back to the front page (owner 2026-12-17; renamed and enlarged
              2026-12-28: "Front" was small and cryptic — the universal name for this control
              is Home, and it now reads at a size a person finds without hunting) */}
          <button className="stx-toolbtn stx-home" onClick={() => { if (setRunView) setRunView(null); location.hash = "/"; }} title="back to the front page — start a new process or open a saved report">🏠 Home</button>
          {/* the glossary opens centred, and goes where the reader drags it, resizes from its
              corner and scrolls its own body — the bottom sheet could do none of that
              (owner screenshot 2026-12-27) */}
          {q.terms === "1" && <FloatPanel storeKey="terms" title="the words this study uses — searchable glossary" initialWidth={1040} onClose={() => set({ terms: "0" })}>
            <Screen data={bundle?.terminology} />
          </FloatPanel>}
        </div>
      </header>

      {/* Owner 2026-12-28 phone review: the dots gave no names and sat below the frame where the
          header overlapped them, so tab control on a phone was guesswork. The switcher is now a
          single scrolling strip of labelled chips, directly under the header — the thumb's row. */}
      {phone && <nav className="stx-frame-tabs" aria-label="frames">{FRAMES.map((f) => (
        <button key={f.n} className={"stx-dottab" + (f.n === frame ? " on" : "")} onClick={() => go(f.n)}
          ref={f.n === frame ? (el) => el && el.scrollIntoView({ inline: "center", block: "nearest" }) : null}>{f.label}</button>))}</nav>}

      {/* the dev-mode workspace strip is gone (2026-12-17): it only held the Engine jump,
          which now sits in the tools row as ⚙ Engine. */}
      {/* the viewing-recorded-run band was removed here (owner 2026-12-17): the App bar above
          already names the record, and the Engine no longer wears one at all — a run does not change the engine. */}
      {unknownK && <p className="stx-help stx-runline">the address asked for a frame keyed <b>“{q.k}”</b>, which this study has no frame under that key — showing <b>{(FRAMES[frame - 1] || {}).label}</b> instead.</p>}
      {gated ? <FrameEmptyRun bundle={bundle} set={set} loadSaved={loadSaved} title={viewOf.label || "this frame"} />
        : view ? view() : viewOf.blocks ? <FrameBlocks blocks={viewOf.blocks} /> : <p className="stx-help">this study routes frame {frame} to “{viewOf.key}”, and this
        shipped page has no view for it — the frame is on the study’s card, not in the page it was built for.</p>}
      {/* the phone frame switcher moved up under the header (owner 2026-12-28 phone review). */}

      {/* Both counts must follow the bytes this tab still holds, not the metadata left in sessionStorage:
          after a reload the list survives but the bytes are gone, and "held in this tab" was still printed. */}

      <nav className="stx-foot">
        {/* the three evidence paths are one hop from the report that cites them, and say so (D-878) */}
        {viewOf && ["findings", "inference", "graphs"].includes(viewOf.key) &&
          <a className="stx-ghostbtn" href="#/report">↩ published report</a>}
        <button className="stx-ghostbtn" disabled={frame === 1} onClick={() => go(frame - 1)}>← back</button>
        <span className="stx-build" title="the commit this page was built from; * means the build carries uncommitted work">{typeof __BUILD__ === "undefined" ? "" : __BUILD__}</span>
        <button className="stx-btn sm" disabled={frame === FRAMES.length} onClick={() => go(frame + 1)}>next →</button>
      </nav>
    </div>
  );
}
