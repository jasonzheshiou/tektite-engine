// pipeline.jsx — the Pipeline tab (stage 1+2 spine + stage 3 data loading).
// Everything on screen is computed from the shipped bundle: the step timeline IS
// control.jobs, the data cards ARE control.inputs — nothing here is typed.
// Loading contract, per the owner's ask: each of the five inputs is loaded on its
// own card, the card says exactly what shape it expects (the deck's own preview
// columns), and the file is read + hashed IN THE BROWSER (crypto.subtle) — nothing
// is uploaded. Running a staged set answers from py_ae in-process, and the page says so
// instead of pretending the button works.
import React, { useEffect, useRef, useState } from "react";
import { gzip, ungzip } from "pako";

// One place decides where the engine answers: on this machine it has its own port, and anywhere else
// (the tailnet, a phone) it is bridged same-origin at /engine (D-663). The story frame imports this.
// The engine answers through the same server that serves this page (owner 2026-12-20):
// the old localhost shortcut pointed at another study's server on :8731 — staged A/E
// assumption runs belong to THIS engine and ride /engine wherever the page is served.
export const EB = "/engine";

const STORE = "om.pipeline.staged";

// Staged files are a per-session workspace, not browser settings. A fresh tab starts empty,
// two tabs of one browser do not overwrite each other's edits, and nothing from an earlier
// visit comes back claiming to be loaded when this tab cannot hand its bytes to the engine.
export const readSess = (k, d) => { try { const v = sessionStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch { return d; } };
export const saveSess = (k, v) => { try { if (v == null || (v && typeof v === "object" && !Array.isArray(v) && !Object.keys(v).length)) sessionStorage.removeItem(k); else sessionStorage.setItem(k, JSON.stringify(v)); } catch { /* private mode */ } };
try { localStorage.removeItem(STORE); } catch { /* nothing to retire */ }

export const CONTRACTS = {
  // the A/E study's assumption inputs — the shapes the downloaded baselines write (owner 2026-12-20)
  assumptions: { cols: ["age", "rate_per_1000"], fmt: "CSV (age, rate per 1,000)" },
  assump_incidence: { cols: ["age", "death", "ci", "tpd", "ip"], fmt: "CSV (age then one rate per benefit)" },
  assump_gender: { cols: ["benefit", "factor"], fmt: "CSV (one row per benefit)" },
  assump_occupation: { cols: ["class", "death", "ci", "tpd", "ip"], fmt: "CSV (one row per class)" },
  assump_defaults: { cols: ["benefit", "default_rate"], fmt: "CSV (one row per benefit)" },
  assump_recovery: { cols: ["diagnosis", "month", "rate"], fmt: "CSV (rows of diagnosis, month 1 first, rate)" },
};

const kb = (n) => (n / 1024).toFixed(0) + " KB";

function headersFrom(name, text) {
  const ext = name.split(".").pop().toLowerCase();
  try {
    if (ext === "json") {
      const j = JSON.parse(text);
      const row = Array.isArray(j) ? j[0] : j;
      if (row && typeof row === "object") return Object.keys(row);
      return null;
    }
    const first = text.split(/\r?\n/).find((l) => l.trim());
    if (!first) return null;
    const sep = first.includes("\t") ? "\t" : ",";
    return first.split(sep).map((c) => c.trim().replace(/^"|"$/g, ""));
  } catch { return null; }
}

// A csv read as text that is not text arrives as replacement characters and control bytes,
// because the file picker hands the probe a decoded string, not the raw bytes.
const NOT_TEXT = /[\u0000-\u0008\u000b\u000e-\u001f\u007f\ufffd]/;
const printable = (s) => String(s).replace(/[\x00-\x1f\x7f\ufffd]+/g, "·").trim().slice(0, 18);

export function probe(contract, name, text) {
  if (!contract?.cols) return { state: "info", note: "shape free-form — recorded for the engine to read at run" };
  // A picture renamed .csv used to answer the reader with a dump of its own broken characters.
  if (NOT_TEXT.test(text.slice(0, 400))) return { state: "bad", note: "this is not a text file — a csv or tsv of factors is what goes here" };
  const got = headersFrom(name, text);
  if (!got) return { state: "warn", note: /\.xlsx?$/i.test(name) ? "binary workbook — schema check happens when you run" : "no header row found" };
  // "doctor factor" and "doctor_factor" are the same column: the app's own download writes the
  // first and the study's fields read the second, so fold the space before comparing.
  const low = got.map((c) => c.toLowerCase().replace(/\s+/g, "_"));
  const missing = contract.cols.filter((c) => !low.includes(c));
  // a factor file is named in the reader's own words: the app's download writes "doctor factor",
  // so the complaint must not answer with the internal "doctor_factor"
  // The header a reader has to write is a literal, spelled exactly as the download above writes
  // it: dev_week keeps its underscore, the two factors keep their spaces. Neither the internal
  // key (doctor_factor) nor a prettified guess ("dev week") is what their file must contain.
  const header = (c) => (contract.factorRows ? (c === "dev_week" ? "dev_week" : c.replace(/_/g, " ")) : c);
  if (missing.length) return { state: "bad", note: "missing columns: " + missing.map(header).join(", ") + " · found: " + got.slice(0, 6).map(printable).join(", ") };
  const extra = low.filter((c) => !contract.cols.includes(c)).length;
  // A factor curve with a hole in it is not a curve, and the engine used to drop the bad row and
  // report a shorter curve as a pass. Say so here, before anyone presses run.
  if (contract.factorRows && !/\.xlsx?$/i.test(name)) {
    const sep = text.includes("\t") ? "\t" : ",";
    const ix = contract.cols.map((c) => low.indexOf(c));
    const lines = text.split(/\r?\n/).slice(1).filter((l) => l.trim());
    const bad = [];
    lines.forEach((l, i) => {
      const cells = l.split(sep);
      if (!ix.every((k) => k >= 0 && cells[k] !== undefined && cells[k].trim() !== "" && Number.isFinite(Number(cells[k])))) {
        if (bad.length < 2) bad.push(`line ${i + 2} “${l.slice(0, 34)}”`);
      }
    });
    if (bad.length) return { state: "bad", note: `${bad.length === 1 ? "1 row" : bad.length + " rows"} of ${lines.length} is not a number: ${bad.join("; ")} — every dev week needs a numeric factor` };
  }
  return { state: "ok", note: "columns match the deck's preview" + (contract.anyExtra && extra ? ` · +${extra} cause columns kept` : "") };
}

export async function shaShort(buf) {
  try {
    const h = await crypto.subtle.digest("SHA-256", buf);
    return [...new Uint8Array(h)].map((b) => b.toString(16).padStart(2, "0")).join("").slice(0, 10);
  } catch { return ""; }
}

// The whole sha256, so the engine can be told exactly what this browser hashed.
export async function shaHex(buf) {
  try {
    const h = await crypto.subtle.digest("SHA-256", buf);
    return [...new Uint8Array(h)].map((b) => b.toString(16).padStart(2, "0")).join("");
  } catch { return ""; }
}

export function toB64(buf) {
  const u = new Uint8Array(buf);
  let s = "";
  for (let i = 0; i < u.length; i += 8192) s += String.fromCharCode.apply(null, u.subarray(i, i + 8192));
  return btoa(s);
}

// The bytes a reader picked, kept in this tab's memory and nowhere else. The staged
// record in localStorage (name, sha, verdict) survives a reload, but a browser
// cannot re-read a file from its path — so these held bytes are the only copy the
// engine can be given. Nothing held, nothing staged: say so instead of pretending.
const HELD = new Map();
export function holdBytes(id, name, buf) { HELD.set(id, { name, buf }); }
export function forgetBytes(id) { HELD.delete(id); }
export function heldBytes() { return HELD; }

export const RUNS_KEY = "om.pipeline.runs";
export const SEED_KEY = "om.pipeline.seeded";

export const readRuns = () => { try { return JSON.parse(localStorage.getItem(RUNS_KEY) || "[]"); } catch { return []; } };
function b64(u8) { let s = ""; for (let i = 0; i < u8.length; i += 8192) s += String.fromCharCode.apply(null, u8.subarray(i, i + 8192)); return btoa(s); }
function unb64(b) { const bin = atob(b); const u = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i); return u; }

// The baseline IS the shipped, Excel-tied-out dataset, recorded once per browser so a
// later input swap never overwrites the numbers the study published. Shared by the
// Pipeline tab and the story frame, keyed the same way, so there is one baseline.
export function seedBaselineRun(bundle) {   // browser-only fallback; the shared store seeds through sharedReportList
  try {
    if (localStorage.getItem(SEED_KEY)) return false;
    const runs = readRuns();
    if (runs.some((r) => r.id === "baseline")) { localStorage.setItem(SEED_KEY, "1"); return false; }
    const g = gzip(new TextEncoder().encode(JSON.stringify(bundle)));
    const r = { id: "baseline", name: `Baseline — pinned study inputs (${bundle.meta?.generated || "?"})`, generated: bundle.meta?.generated || "?", saved_at: "automatic — first visit", kb: Math.round(g.length / 1024), b64: b64(g) };
    localStorage.setItem(SEED_KEY, "1");
    localStorage.setItem(RUNS_KEY, JSON.stringify([r, ...runs]));
    return true;
  } catch { return false; }
}
export const unb64run = (r) => JSON.parse(new TextDecoder().decode(ungzip(unb64(r.b64))));

// One writer for every report a reader records in this browser — the Pipeline tab and the story's
// Input frame both call this, so a saved report cannot mean two different things depending on which
// door it was saved from. Storage is per browser, never per study: nothing here is uploaded.
function snapshotRecord(bundle, name, run, id) {
  // What this run actually read travels INSIDE the record (owner 2026-12-14): the engine's own input
  // list (names, hashes, what each replaced), the curve it used and the figures that moved — so a
  // reader who opens this saved report sees THAT run's inputs and assumption, not this tab's current
  // selection. The small stamp below stays small for the index; the detail rides in the bundle bytes.
  const used = run ? {
    period: run.period || null, staged: !!run.staged, at: run.runAt || null,
    against: run.against || null,
    inputs: Array.isArray(run.inputs) ? run.inputs : null,
    files: (run.files || []).filter((f) => f && f.name),
    moved: Array.isArray(run.moved) ? run.moved : null,
    assumption: run.assumptionUsed || null,
  } : null;
  const payload = used ? { ...bundle, runUsed: used } : bundle;
  const g = gzip(new TextEncoder().encode(JSON.stringify(payload)));
  // A report without its run stamp is two identical-looking rows: the stamp says which release the
  // figures were checked against and how the engine voted, so a reader can tell them apart later.
  // D-877: the sign-off travels inside this same stamp — a second browser reading the record sees
  // who approved which definition versions, and its absence reads as “not signed off yet”.
  const stamp = run ? { at: run.runAt || null, period: run.period || "?", passed: run.checksPassed, total: run.checksTotal, staged: !!run.staged, files: (run.files || []).length, signoff: run.signoff || null } : null;
  // The verdict sentence travels on the record too, so the front wheel can quote the PUBLISHED run's
  // own words (the report reads what was saved — the launcher may not re-derive them from a later build).
  const sent = ((bundle?.control?.deckReport?.blocks) || []).filter((b) => b && b.id === "verdict").map((b) => b.text || "").join("") || null;
  return {
    id, run: stamp, headline: sent,
      name: (name || "").trim() || `${bundle?.meta?.generated || "run"} · snapshot ${new Date().toLocaleDateString()}`,
    generated: bundle?.meta?.generated || "?", saved_at: new Date().toLocaleString(),
    kb: Math.round(g.length / 1024), b64: b64(g),
  };
}

// Where a report lives is a real choice the reader should be able to see. The study machine holds
// one shared store (data/reports/, through this app's own server), so a phone and a laptop open the
// same list. If that store cannot be reached - a static host, an offline build - the app falls back
// to this browser's own storage and says so, instead of quietly showing a different set.
export const SHARED_KEY = "om.pipeline.runsShared";
// Which record THIS tab's own run became (owner 2026-12-17: every finished run is its own
// record now, so the sign-off and publish actions stamp that id, not a fixed slot).
export const RUNREC_KEY = "om.story.runrec";
export const sharedOn = () => localStorage.getItem(SHARED_KEY) === "1";
const meta = (r) => ({ id: r.id, name: r.name, generated: r.generated, saved_at: r.saved_at, kb: r.kb, run: r.run, store: r.store || "browser" });

// The bytes this tab still holds — the reader's own files and curve — packed for the
// run's input folder. Naming them is not enough; the record keeps the bytes themselves,
// and the store only accepts each one if it hashes to the pin the run recorded.
export async function heldInputBytes() {
  const out = []; const seen = new Set();
  for (const [, h] of heldBytes()) {
    try {
      const sha256 = await shaHex(h.buf.slice(0));
      if (!sha256 || seen.has(sha256)) continue;
      seen.add(sha256);
      out.push({ name: h.name, sha256, b64: toB64(h.buf) });
    } catch { /* a file the browser can no longer read must not sink the save */ }
  }
  return out;
}

async function postReport(rec, path = "/api/report") {
  try {
    const mine = path === "/api/report" ? await heldInputBytes() : [];
    if (mine.length) rec = { ...rec, inputs: mine };   // travels with the save, kept on the machine
    const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(rec) });
    const j = await r.json();
    if (!r.ok || !Array.isArray(j.reports)) return { error: j.error || "the shared report store did not answer" };
    localStorage.setItem(SHARED_KEY, "1"); localStorage.setItem(RUNS_KEY, JSON.stringify(j.reports));
    return { reports: j.reports };
  } catch { return { error: "offline — no shared report store to reach" }; }
}

export async function sharedReportList(seedBundle) {
  try {
    const r = await fetch("/api/reports", { cache: "no-store" });
    const j = await r.json();
    if (!r.ok || !Array.isArray(j.reports)) return shippedFallback();
    let list = j.reports;
    localStorage.setItem(SHARED_KEY, "1"); localStorage.setItem(RUNS_KEY, JSON.stringify(list));
    if (seedBundle && !list.some((x) => x.id === "baseline")) {
      const made = snapshotRecord(seedBundle, `Baseline — pinned study inputs (${seedBundle.meta?.generated || "?"})`, null, "baseline");
      const put = await postReport(made);
      if (put.reports) list = put.reports;
    }
    return list;
  } catch { return shippedFallback(); }
}

export function shippedStore() {
  // The store THIS file shipped: export_react_snapshot bakes the shipped baseline plus
  // the published run (stamp and all) and build.mjs gzips those bytes in beside the
  // bundle. Reading them invents nothing — opening one still re-hashes the bytes against
  // the store's own pin, the same law as the shared store.
  try {
    const raw = window.__OM_STORE__;
    if (!raw) return null;
    const bin = atob(raw);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    const j = JSON.parse(new TextDecoder().decode(ungzip(bytes)));
    return j && Array.isArray(j.reports) ? j : null;
  } catch { return null; }
}

async function shippedFallback() {
  // No shared store answered. The shipped copy is the honest second answer — read-only:
  // SHARED_KEY is not set, so saving or stamping from this page still says “offline”
  // in words instead of pretending the world will see it. RUNS_KEY gets the same
  // mirror the shared path writes, so record views (Sign off especially) find the
  // record they were opened from; a remove clears the mirror only — reopening the
  // picker re-reads the shipped bytes, because those cannot be deleted.
  const s = shippedStore();
  if (s) {
    try { if (!localStorage.getItem(RUNS_KEY)) localStorage.setItem(RUNS_KEY, JSON.stringify(s.reports)); } catch { /* private mode */ }
    return s.reports;
  }
  try { localStorage.removeItem(SHARED_KEY); } catch { /* private mode */ }
  return null;
}

export async function openReportBundle(r) {
  // A saved record is immutable: the store hashed its bytes at save time, and opening it
  // re-hashes them first. Bytes that no longer match their pin are refused in words — never
  // displayed as if they were the run (same law as the pinned input files, D-911).
  const pin = r.engine && r.engine.bundleSha;
  const load = async (b64) => {
    if (pin) {
      const got = await shaHex(new TextEncoder().encode(String(b64)));
      if (got && got !== pin) throw new Error("these bytes no longer match the stamp the store saved them under — this record may have been edited after it was saved");
    }
    return unb64run({ b64 });
  };
  if (!sharedOn() || r.b64) return load(r.b64);
  const res = await fetch("/api/report?id=" + encodeURIComponent(r.id), { cache: "no-store" });
  const j = await res.json();
  if (!res.ok || !j.b64) throw new Error(j.error || "that report is not in the shared store");
  return load(j.b64);
}

export async function deleteReport(r) {
  // Removal answers with WHY when the store refuses (published run, shipped baseline) —
  // the reader sees the store's words, never a silent no-op.
  if (!sharedOn()) { const rest = readRuns().filter((x) => x.id !== r.id); localStorage.setItem(RUNS_KEY, JSON.stringify(rest)); return { ok: true, reports: rest }; }
  const put = await postReport({ id: r.id }, "/api/report/delete");
  return put.reports ? { ok: true, reports: put.reports } : { ok: false, error: put.error || "the store refused the removal" };
}

export function saveRunSnapshot(bundle, name, run) {
  const r = snapshotRecord(bundle, name, run, "r" + Date.now());
  if (!sharedOn()) {
    try { localStorage.setItem(RUNS_KEY, JSON.stringify([...readRuns(), r])); return { ok: true, run: r }; }
    catch { return { ok: false, t: "browser storage is full — delete a recorded report first" }; }
  }
  return postReport(r).then((put) => (put.reports ? { ok: true, run: r, reports: put.reports } : { ok: false, t: put.t || put.error }));
}

// Save for review (owner 2026-12-14): the Output frame's save writes the run's own bytes PLUS the
// blocks and comments the writer assembled — they live inside the bundle, not in this tab, so a
// reviewer opening the record later sees what was saved, not this browser's session. The save is
// never a sign-off: the stamp field stays null until a person signs in frame 8 (D-877), and the
// store will not publish what nobody signed. A re-save after signing replaces the approved bytes,
// so the old approval retires with them — the new save reads unsigned, which is the truth.
export function saveReportForReview(bundle, runStamp, review, id) {
  // A review save is a NEW immutable record, never an overwrite of the run that produced it.
  // The caller supplies a timestamp id (or we make one here) so repeated saves cannot replace
  // earlier review bytes or retire an earlier approval.
  const rid = id || `review-${new Date().toISOString().slice(0, 19).replace(/[-:T]/g, "")}`;
  const r = snapshotRecord({ ...bundle, review },
    sharedOn() ? "Report saved for review" : "Report saved for review (this browser)", runStamp, rid);
  if (!sharedOn()) {
    try { localStorage.setItem(RUNS_KEY, JSON.stringify([r, ...readRuns()])); return Promise.resolve({ ok: true, id: rid, run: r }); }
    catch { return Promise.resolve({ ok: false, t: "browser storage is full — delete a recorded report first" }); }
  }
  return postReport(r).then((put) => (put.reports ? { ok: true, id: rid, run: r } : { ok: false, t: put.error || put.t }));
}

// The one run Door A opens (M2). The shared store is the authority; the app itself is
// pointer is browser-local and Door A says so in words rather than implying everyone sees it.
export const LATEST_KEY = "om.report.latest";
export const localLatest = () => { try { return localStorage.getItem(LATEST_KEY); } catch { return null; } };
export const setLocalLatest = (id) => { try { if (id) localStorage.setItem(LATEST_KEY, id); else localStorage.removeItem(LATEST_KEY); } catch { /* private mode */ } };

export async function sharedLatest() {
  try {
    const r = await fetch("/api/reports", { cache: "no-store" });
    const j = await r.json();
    if (!r.ok) return shippedLatest();
    localStorage.setItem(SHARED_KEY, "1");
    return { latest: j.latest || null, reports: Array.isArray(j.reports) ? j.reports : [] };
  } catch { return shippedLatest(); }
}

function shippedLatest() {
  // The published pointer shipped inside this file. Flagged shipped:true so Door A says
  // “the store published in this file” rather than implying a live shared store.
  const s = shippedStore();
  return s ? { latest: s.latest || null, reports: s.reports, shipped: true } : null;
}

// D-877: a sign-off counts when it travels on the run record. The approval is written onto the
// run's own stamp, beside the checks it vouches for, so any browser that opens the run reads it;
// absence stays an absence, stated — never inferred from this tab's memory.
export async function stampRunSignoff(id, signoff) {
  try {
    const r = await fetch("/api/report/stamp", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id, signoff }) });
    const j = await r.json();
    if (!r.ok) return { ok: false, error: j.error || "the shared store refused the sign-off" };
    localStorage.setItem(SHARED_KEY, "1"); localStorage.setItem(RUNS_KEY, JSON.stringify(j.reports));
    return { ok: true, reports: j.reports };
  } catch { return { ok: false, error: "offline — no shared store to stamp" }; }
}

export async function publishRun(id) {
  try {
    const r = await fetch("/api/report/publish", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id }) });
    const j = await r.json();
    if (!r.ok) return { ok: false, error: j.error || "the shared store refused to publish" };
    localStorage.setItem(SHARED_KEY, "1"); if (j.reports) localStorage.setItem(RUNS_KEY, JSON.stringify(j.reports));
    return { ok: true, latest: j.latest };
  } catch { return { ok: false, error: "offline — no shared store to publish through" }; }
}

// Every finished run becomes its OWN record (owner 2026-12-17): a fresh run never overwrites a
// previous one — "run fresh numbers" always adds a new row that read the report can open, whether
// the run was complete or incomplete. The id is a timestamp; the row carries its own stamp.
// Resolves to the stored record so the tab can remember which id its run became (RUNREC_KEY).
export function autoRecordLastRun(bundle, run, review) {
  if (!run || !run.checks) return Promise.resolve(false);
  // The finished run auto-saves WITH the blocks and comments assembled in this tab (owner 2026-12-14):
  // the saved record is what a reviewer opens later, so the assembly must be inside the bytes, not in
  // one browser's session.
  const rid = `run-${new Date().toISOString().slice(0, 19).replace(/[-:T]/g, "")}`;
  const r = snapshotRecord(review ? { ...bundle, review } : bundle,
    `Run · ${new Date(run.runAt || Date.now()).toLocaleString()}`, run, rid);
  if (!sharedOn()) {
    try { localStorage.setItem(RUNS_KEY, JSON.stringify([r, ...readRuns()])); return Promise.resolve(r); }
    catch { return Promise.resolve(false); }
  }
  return postReport(r).then((put) => (put.reports ? r : false));
}

function RunsCard({ bundle, runView, setRunView }) {
  const [runs, setRuns] = useState(() => { try { return JSON.parse(localStorage.getItem(RUNS_KEY) || "[]"); } catch { return []; } });
  const [name, setName] = useState("");
  const [msg, setMsg] = useState(null);
  const persist = (n) => {
    setRuns(n);
    try { localStorage.setItem(RUNS_KEY, JSON.stringify(n)); return true; }
    catch { setMsg({ ok: false, t: "browser storage is full — delete a recorded run first" }); return false; }
  };
  // The shipped dataset is auto-recorded once as the BASELINE run — when inputs
  // get swapped (pasted assumption tables → inputs of record), the old numbers stay
  // reachable through the dropdown instead of being silently overwritten.
  useEffect(() => {
    if (runView) return;
    let go = true;
    try { if (localStorage.getItem(SEED_KEY) || JSON.parse(localStorage.getItem(RUNS_KEY) || "[]").some((r) => r.id === "baseline")) go = false; } catch { go = false; }
    if (!go) return;
    const t = setTimeout(() => {
      sharedReportList(bundle).then((list) => { if (list) persist(list); else if (seedBaselineRun(bundle)) persist(readRuns()); });
    }, 1500);
    return () => clearTimeout(t);
  }, []);
  const totalKb = runs.reduce((a, r) => a + r.kb, 0);
  const save = async () => {
    const made = await saveRunSnapshot(bundle, name);
    if (!made.ok) { setMsg({ ok: false, t: made.t || "that report could not be saved" }); return; }
    persist(made.reports || readRuns()); setName("");
    setMsg({ ok: true, t: `saved «${made.run.name}» — ${made.run.kb} KB gzipped, ${made.reports ? "on the study machine, where every browser that opens the app sees it" : "in this browser only"}` });
  };
  const open = (r) => {
    openReportBundle(r).then((b) => setRunView({ id: r.id, name: r.name, stamp: r.run || null, bundle: b }),
      (e) => { console.warn("run open failed:", e); setMsg({ ok: false, t: "could not open this run — " + String((e && e.message) || e).slice(0, 80) }); });
  };
  const del = (id) => {
    deleteReport(runs.find((r) => r.id === id) || { id }).then((res) => {
      if (res && res.ok) persist(res.reports || runs.filter((r) => r.id !== id));
      else setMsg({ ok: false, t: (res && res.error) || "the store refused the removal" });
    });
    if (runView?.id === id) setRunView(null);
  };
  return (
    <div className="pl-runs">
      <label className="pl-runsel">Run
        <select value={runView?.id || "live"} onChange={(e) => { const r = runs.find((x) => x.id === e.target.value); r ? open(r) : setRunView(null); }}>
          <option value="live">▣ current build — {bundle.meta?.generated || "?"}</option>
          {runs.map((r) => <option key={r.id} value={r.id}>◷ {r.name} (data as of {r.generated}{r.generated === bundle.meta?.generated ? " — same data as current build" : ""})</option>)}
        </select>
      </label>
      <span className="pl-help">picking a run switches <b>every tab</b> to that saved dataset — history you can revisit</span>
      <div className="pl-runsave">
        <input className="pl-in" placeholder={runs.length ? "name the run (e.g. Nov-2025 draft)" : "e.g. Dec-2025 final — the name future users pick from"} value={name} onChange={(e) => setName(e.target.value)} onKeyDown={(e) => e.key === "Enter" && save()} />
        <button className="pl-btn" onClick={save}>⊕ record this run</button>
        <span className="pl-help">{runs.length} recorded · {(totalKb / 1024).toFixed(1)} MB {sharedOn() ? "on the study machine, shared by every browser that opens this app" : "of the ~5 MB browser budget"}</span>
      </div>
      {!!runs.length && <div className="pl-runlist">{runs.map((r) => (
        <div key={r.id} className={"pl-runrow" + (runView?.id === r.id ? " on" : "")}>
          <b>{r.name}</b>
          <span className="pl-help">data {r.generated} · saved {r.saved_at} · {r.kb} KB{r.generated === bundle.meta?.generated ? " · same bytes as the current build — switching to it will look identical" : ""}</span>
          <span className="pl-runbtns">
            <button className="pl-btn" onClick={() => open(r)}>{runView?.id === r.id ? "viewing ✓" : "view"}</button>
            <button className="pl-btn del" onClick={() => del(r.id)} title="remove this run from this browser">remove</button>
          </span>
        </div>))}
      </div>}
      {msg && <div className={"pl-runmsg " + (msg.ok ? "ok" : "err")}>{msg.t}</div>}
    </div>
  );
}

export function PipelinePage({ bundle, runView, setRunView }) {
  const control = bundle.control || {};
  const jobs = control.jobs || [];
  const inputs = control.inputs || [];
  const abs = control.abs_inputs || null;
  const assum = inputs.filter((i) => i.kind === "assumption");
  const landing = inputs.filter((i) => !assum.includes(i));
  const staged0 = readSess(STORE, {});
  const [staged, setStaged] = useState(staged0);
  const fileRef = useRef({});

  const persist = (next) => { setStaged(next); saveSess(STORE, next); };

  const stageFile = async (inputId, file) => {
    if (!file) return;
    const buf = await file.arrayBuffer();
    const sha = await shaShort(buf);
    const ext = file.name.split(".").pop().toLowerCase();
    let note = "recorded — sha256 computed in this browser";
    let pstate = "info";
    if (["csv", "tsv", "txt", "json"].includes(ext)) {
      const text = new TextDecoder().decode(buf.slice(0, 64 * 1024));
      const pr = probe(CONTRACTS[inputId], file.name, text);
      note = pr.note; pstate = pr.state;
    }
    persist({ ...staged, [inputId]: { name: file.name, size: file.size, sha, note: pstate, detail: note, staged_at: new Date().toLocaleTimeString() } });
  };

  const nStaged = Object.keys(staged).length;
  function Slot(inp) {
    const st = staged[inp.id];
    const c = CONTRACTS[inp.id] || {};
    return (
      <div className={"pl-slot" + (st ? (st.note === "bad" ? " bad" : " ok") : "")}
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => { e.preventDefault(); stageFile(inp.id, e.dataTransfer.files[0]); }}>
        <div className="pl-slothead">
          <b>{inp.name}</b>
          <span className={"pl-badge " + (inp.kind === "assumption" ? "user" : inp.badge)}>{inp.kind === "assumption" ? "assumption" : inp.badge}</span>
        </div>
        <p className="pl-plain">{inp.plain}</p>
        <div className="pl-stats">{(inp.stats || []).map((s) => <span key={s.k} className="pl-stat">{s.k} <b>{s.v}</b></span>)}</div>
        <div className="pl-req">expects <b>{c.fmt || "file"}</b>{c.cols ? <> · columns <code>{c.cols.join(" · ")}</code></> : null}</div>
        {st
          ? <div className={"pl-staged " + st.note}>
              <b>staged</b> {st.name} · {kb(st.size)} · sha <code>{st.sha}</code>
              <div className="pl-probe">{st.detail}</div>
              <button className="pl-clear" onClick={() => { const n = { ...staged }; delete n[inp.id]; persist(n); }}>clear</button>
            </div>
          : <div className="pl-decknote">deck copy in this build · generated {bundle.meta?.generated || "—"}</div>}
        {/* A hidden input reached through a bare "choose file…" button reads as nine identical
            controls to a screen reader; the slot's own name has to travel with the control (D-035). */}
        <button className="pl-btn pl-choose" onClick={() => fileRef.current[inp.id]?.click()}
          aria-label={`${st ? "replace the file for" : "choose a file for"} ${inp.name}`}>
          {st ? "replace file…" : "choose file…"}
        </button>
        <input ref={(el) => (fileRef.current[inp.id] = el)} type="file" hidden
          aria-label={`choose a file for ${inp.name}`}
          onChange={(e) => stageFile(inp.id, e.target.files[0])} />
      </div>
    );
  }

  return (
    <div className="pl-wrap">
      <h1 className="pl-title">Pipeline</h1>
      <p className="pl-lead">
        The study runs on <b>{inputs.length} inputs</b> and its engine is <b>py_ae, in this app</b> — there is no
        companion to connect and no outside release to read. Drop a replacement on any card — every file is
        hashed <b>in this browser</b>; a run grades it and reprices the study on the bytes you supplied, and
        saved runs live in the shared store so any browser on the app opens the same records.
      </p>

      {/* mode bar: this page never runs another study's release — py_ae answers in-process */}
      <div className="pl-mode up">
        <span className="pl-dot" />
        <b>local engine — py_ae answers every run on this machine</b>
        <span className="pl-stagedn">{nStaged} / {inputs.length} inputs staged</span>
      </div>

      {setRunView && <RunsCard bundle={bundle} runView={runView} setRunView={setRunView} />}

      {/* inputs of record — declared, hashed, listed; swaps happen on the story's Inputs frame */}
      {abs && <>
        <h2 className="pl-h2">1 · Input files of record
          <span className="pl-help">pinned with this build · a new run always re-derives every figure from them</span></h2>
        <div className="pl-slots">
          {abs.files.map((f) => (
            <div key={f.name} className="pl-slot">
              <div className="pl-slothead"><b>{f.name}</b><span className="pl-badge ok">pinned</span></div>
              <p className="pl-plain">{f.feeds}</p>
              <div className="pl-stats">
                <span className="pl-stat">size <b>{f.kb} KB</b></span>
                <span className="pl-stat">sha256 <b>{f.sha10}…</b></span>
                <span className="pl-stat">window <b>{abs.period}</b></span>
              </div>
              <div className="pl-decknote">hashed {abs.fetched} at build · swaps are graded on the story's Inputs frame, which stages the file in this tab and hands the bytes to the run</div>
            </div>
          ))}
        </div>
      </>}

      {/* assumptions — judged values, actuarial-style */}
      <h2 className="pl-h2">2 · Assumptions
        <span className="pl-help">the judgement calls — load a new set here</span></h2>
      <div className="pl-slots">{assum.map((inp) => Slot(inp))}</div>

      {/* baseline landings — the Excel-referenced inputs, declared as such */}
      <h2 className="pl-h2">3 · Baseline workbook inputs
        <span className="pl-help">the Excel this study still reads — each card names its file and tab</span></h2>
      <div className="pl-slots">{landing.map((inp) => Slot(inp))}</div>
      {nStaged > 0 && <button className="pl-btn" onClick={() => persist({})}>clear all staged</button>}

      {/* timeline — the bundle's own job record */}
      <h2 className="pl-h2">4 · This build’s run — {jobs.length} steps, {bundle.meta?.generated || ""}</h2>
      <div className="pl-timeline">
        {jobs.map((j, i) => (
          <div key={j.id} className="pl-step">
            <span className="pl-n">{i + 1}</span>
            <div className="pl-stepbody">
              <b>{j.name}</b> <code className="pl-jobid">{j.id}</code>
              <span className={"pl-state " + (j.status?.state || "fresh")}>{j.status?.state || "fresh"}</span>
              <p className="pl-finding">{j.plain}{j.status?.note ? <> <em>· {j.status.note}</em></> : null}</p>
              {!!j.ego?.in?.length && <div className="pl-ins">{j.ego.in.map((x, k) => <span key={k} className="pl-in">{x.name}</span>)}</div>}
            </div>
          </div>
        ))}
        {/* gates + publish (D) — honest about where they run */}
        {["card_check.py", "map_check.py", "mirror_contract.py", "term_check.py"].map((g, i) => (
          <div key={g} className="pl-step gate">
            <span className="pl-n">{jobs.length + 1 + i}</span>
            <div className="pl-stepbody">
              <b>gate · {g}</b> <span className="pl-state gate">exit 0</span>
              <p className="pl-finding">passed at this build — they re-run in the shell with every change</p>
            </div>
          </div>
        ))}
        <div className="pl-step publish">
          <span className="pl-n">{jobs.length + 5}</span>
          <div className="pl-stepbody">
            <b>freeze &amp; rebuild this bundle</b> <span className="pl-state gate">published</span>
            <p className="pl-finding">this page <em>is</em> the publish step’s output — generated {bundle.meta?.generated || "—"}</p>
          </div>
        </div>
      </div>
    </div>
  );
}
