// ask.jsx — the bench's AI Assistant dock: the COSMETIC host only. Every part of the
// assistant that decides or computes — the guide, the router, the grounding pack, the model
// call — lives on the study's own cards in engine/outputs/*.js and is booted from the bundle
// at load: `with(H)` gives each card the app's data plumbing and nothing else. A study that
// publishes no assistant code gets the honest fallbacks below, never a crash (owner 2026-12-16:
// the assistant is engine; react is cosmetics).
import React, { useEffect, useMemo, useRef, useState } from "react";
import { causeExcess, isAggregateRow } from "./story.jsx";
import { DECK_GAP, DECK_NOTE } from "./control.jsx";
import { buildCube, fieldLabel } from "../../../engine/pivots/pivot-lab.jsx";
import { families } from "../../../engine/inference/inference-code.jsx";
import { engineJump, prettyPeriod } from "./common.jsx";
import { fmtAlpha, fmtP } from "./chartkit.jsx";
import { cubeInfo, urlSpec } from "../../../engine/pivots/pivot-lab.jsx";
import { DEFAULT_REPORT, reportList, cutFrom, cutName } from "./story.jsx";

const BUILD = (typeof __BUILD__ === "undefined" ? "unbuilt" : String(__BUILD__).split(" · ")[0]);

// The host object every study card sees: the app's own data plumbing and print words, plus
// honest fallbacks standing in for every name the dock and kit publish. Nothing else reaches
// study code.
const mkH = () => ({
  buildCube, fieldLabel, families, causeExcess, isAggregateRow, DEFAULT_REPORT, reportList, cutFrom, cutName,
  fmtAlpha, fmtP, prettyPeriod, engineJump, DECK_GAP, DECK_NOTE, cubeInfo, urlSpec,
  applyAskGuide: () => 0, frameOf: (h) => Number((String(h || "").match(/[?&]f=(\d+)/) || [])[1] || 0),
  buildE: () => ({ fams: [], tests: [], counts: {}, causes: [], gloss: [] }),
  contextLine: () => "the study app", inStory: (go) => String(go || ""), STORY_TARGET: {},
  answer: () => ({ md: "This study publishes no assistant code — the frames themselves carry its answers.", chips: [], src: undefined }),
  figPack: () => "", SYS_RULES: () => "Answer only from the figures block you are given.",
  loadCfg: () => ({ url: "", model: "", key: "" }), llmOn: () => false, LLM_KEY: "om.ask.llm",
  llmModels: async () => { throw new Error("no assistant code published"); },
  llmAsk: async () => { throw new Error("no assistant code published"); },
  TMPL: (t) => String(t == null ? "" : t),
  ASK_VOICE: {}, ASK_GREETING: "", ASK_SUGGEST: {}, ASK_FRAME_POS: {}, ASK_YEARS: {}, ASK_KNOWS: [], ASK_CHIPS: [],
});
let _H = mkH();
let _lastBundle = null;

// Boot the study's own assistant: every .js card's bytes, in the order the cards declare,
// each evaluated against the host. A card that throws is named on the console and skipped —
// one broken card must not take the dock down; the remaining cards and fallbacks answer.
function bootInto(bundle) {
  const H = mkH();
  const list = ((((bundle || {}).control) || {}).ai || []).slice().sort((a, b) => (a.boot || 0) - (b.boot || 0));
  for (const m of list) {
    try { new Function("H", "with(H){\n" + m.code + "\n}")(H); }
    catch (e) { console.error("assistant card failed to boot:", m && m.id, e); }
  }
  return H;
}

export function applyAskGuide(bundle) {
  if (!bundle) return 0;
  const ai = ((bundle.control || {}).ai) || [];
  // a record saved before the study had assistant code keeps the assistant that shipped, exactly
  // as its guide keeps the vocabulary it carried — absence on a record never blanks the dock (D-840).
  if (ai.length && bundle !== _lastBundle) { _H = bootInto(bundle); _lastBundle = bundle; }
  return _H.applyAskGuide(bundle);
}
// live view of whatever study code booted last — the dock reads every assistant name through it.
// exported so the story's AI frame can run through the same booted cards as the dock does.
export const AI = new Proxy({}, { get: (_t, k) => _H[k] });

export function AskDock({ bundle, tab, hash, setHash }) {
  const [open, setOpen] = useState(false);
  // Drag and resize are the reader's, not ours: set on demand, thrown away on close so
  // reopening always returns to the same original place and size.
  const [geo, setGeo] = useState(null);
  const dragRef = useRef(null);
  const close = () => { setOpen(false); setGeo(null); };
  const startDrag = (e, mode) => {
    const el = dragRef.current; if (!el) return;
    const r = el.getBoundingClientRect();
    const sx = e.clientX, sy = e.clientY, w = r.width, h = r.height;
    e.preventDefault();
    const move = (ev) => {
      const dx = ev.clientX - sx, dy = ev.clientY - sy;
      const nx = Math.max(8, Math.min(window.innerWidth - 120, r.left + dx));
      const ny = Math.max(8, Math.min(window.innerHeight - 60, r.top + dy));
      setGeo(mode === "move" ? { left: nx, top: ny } : { left: r.left, top: r.top, width: Math.max(320, Math.min(window.innerWidth - 16, w + dx)), height: Math.max(240, Math.min(window.innerHeight - 16, h + dy)) });
    };
    const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
    window.addEventListener("pointermove", move); window.addEventListener("pointerup", up);
  };
  // A dock the reader dragged or resized can end up outside a viewport that later shrinks
  // (rotate a tablet, narrow a window). On a phone there is no Escape, so a dock off-screen
  // is a dock with no way out until a reload — every resize pulls it back inside the screen
  // it is actually in, keeping its size where the screen can still hold it.
  useEffect(() => {
    if (!open) return;
    const clamp = () => setGeo((g) => {
      if (!g) return g;
      if (g.width == null) {
        // moved only: keep the place while the screen can still hold it, otherwise fall
        // back to the layout the stylesheet picks for this screen, which always fits
        const el = dragRef.current;
        const w = el ? el.getBoundingClientRect().width : 360;
        if (g.left + w <= window.innerWidth - 8 && g.top + 120 <= window.innerHeight) return g;
        return null;
      }
      const w = Math.min(g.width, window.innerWidth - 16);
      const h = Math.min(g.height, window.innerHeight - 16);
      return { left: Math.max(8, Math.min(window.innerWidth - w - 8, g.left)),
               top: Math.max(8, Math.min(window.innerHeight - h - 8, g.top)), width: w, height: h };
    });
    window.addEventListener("resize", clamp);
    return () => window.removeEventListener("resize", clamp);
  }, [open]);
  const [view, setView] = useState("chat");
  const [cfg, setCfg] = useState(() => AI.loadCfg());
  const [testMsg, setTestMsg] = useState(null);
  const [thinking, setThinking] = useState(false);
  const [log, setLog] = useState(() => { try { localStorage.removeItem("om.ask"); } catch { /* private mode */ } try { return JSON.parse(sessionStorage.getItem("om.ask") || "[]").slice(-60); } catch { return []; } });
  const [draft, setDraft] = useState("");
  const E = useMemo(() => _H.buildE(bundle), [bundle]);
  // Opening a saved run swaps this dock's bundle (App.setData); re-read that bundle's own guide so the
  // assistant standing inside a saved static report speaks with the frames and year THAT bundle published.
  useEffect(() => { applyAskGuide(bundle); }, [bundle]);
  const bodyRef = useRef(null); const inRef = useRef(null);
  useEffect(() => { try { sessionStorage.setItem("om.ask", JSON.stringify(log.slice(-60))); } catch { /* private mode */ } }, [log]);
  useEffect(() => { if (bodyRef.current) bodyRef.current.scrollTop = bodyRef.current.scrollHeight; }, [log, open]);
  useEffect(() => { if (open && inRef.current) inRef.current.focus(); }, [open]);
  useEffect(() => { const on = (e) => { if (e.key === "Escape") setOpen(false); }; window.addEventListener("keydown", on); return () => window.removeEventListener("keydown", on); }, []);
  // The story frame has a ✨ in its header: dispatching "om:ask" opens this dock from
  // anywhere, so terminology and Ask AI stay reachable inside the guided flow without
  // the story owning any of the dock's state.
  useEffect(() => { const on = () => setOpen(true); window.addEventListener("om:ask", on); return () => window.removeEventListener("om:ask", on); }, []);
  const localAnswer = (q) => AI.answer(q, tab, window.location.hash.slice(2), E);
  const push = (m) => setLog((L) => [...L, m]);
  const send = async (text) => {
    const q = (text ?? draft).trim(); if (!q) return;
    setDraft("");
    push({ r: "u", t: q });
    const a = localAnswer(q);
    if (!AI.llmOn(cfg)) { push({ r: "a", t: a.md, c: a.chips || [], s: a.src || AI.ASK_VOICE.src_fallback || "live view state (URL)", b: BUILD }); return; }
    setThinking(true);
    try {
      const thread = log.slice(-5).flatMap((m) => (m.r === "u" ? [{ role: "user", content: m.t }] : [{ role: "assistant", content: m.t.replace(/[*`⤷]/g, "") }]));
      // the study's model card owns the call and the fallback law; the page only presents what comes back
      const r = await AI.llmAsk(cfg, E, a, thread, q, tab, window.location.hash.slice(2));
      push({ r: "a", t: r.md, c: r.c || a.chips || [], s: r.s, b: BUILD });
    } finally { setThinking(false); }
  };
  const goChip = (c) => {
    if (c.job && String(c.job).startsWith("draft:")) {
      // the assistant drafted it; the human reviews and saves it through the same gates
      const role = String(c.job).slice(6);            // "calc" | "output"
      try { sessionStorage.setItem("om.draft", JSON.stringify({ role, code: String(c.code || "") })); } catch (e) { /* private mode */ }
      close();   // the dock must not sit over the editor it just handed off to (QA S4, 2026-12-21: it blocked the approve button)
      engineJump(`new:${role}`, setHash);
      return;
    }
    if (c.job) { close(); engineJump(c.job, setHash); }   // any engine hand-off dismisses the dock, same reason
    else if (c.go && c.go !== "n/a") setHash(tab === "story" ? AI.inStory(c.go) : c.go);
    else send(c.t);
  };
  // Each frame's questions arrive on its card; the frame itself is resolved by key or position (D-840).
  const frameNum = AI.frameOf(hash);
  const frameKey = (hash.match(/[?&]k=([\w-]+)/) || [])[1] || "";
  const frame = frameNum || AI.ASK_FRAME_POS[frameKey] || 0;

  // Each tab's opening questions are the voice card's now; a tab it did not name offers nothing extra.
  const TAB_SUGGEST = AI.ASK_VOICE.dev_suggest || {};
  const LOOKING = AI.ASK_VOICE.fallbackSuggest || "What am I looking at?";
  const SUGGEST = (tab === "story" ? (AI.ASK_SUGGEST[frame] && AI.ASK_SUGGEST[frame].length ? AI.ASK_SUGGEST[frame] : [LOOKING]) : TAB_SUGGEST[tab])
    || (AI.ASK_VOICE.suggest_fallback || []).map((t) => AI.TMPL(t, { latest: AI.ASK_YEARS.latest })).filter((t) => t && !/\{\w+\}/.test(t));
  return (
    <>
      {!open && <button className="ask-fab" title="ask the AI Assistant about this page, the data, or changing the engine" onClick={() => setOpen(true)}><span className="ask-star">✦</span> AI Assistant</button>}
      {open && (
        <div ref={dragRef} className="ask-dock" role="complementary" aria-label="AI Assistant" style={geo ? { left: geo.left, top: geo.top, right: "auto", bottom: "auto", transform: "none", ...(geo.width ? { width: geo.width, height: geo.height } : {}) } : undefined}>
          <div className="ask-head ask-drag" onPointerDown={(e) => startDrag(e, "move")} title="drag to move">
            <b><span className="ask-star">✦</span> AI Assistant</b>
            <span className="ask-tabs">
              <button className={view === "chat" ? "on" : ""} onClick={() => setView("chat")}>chat</button>
              <button className={view === "cfg" ? "on" : ""} onClick={() => { setView("cfg"); setTestMsg(null); }}>⚙ AI</button>
            </span>
            <span className="ask-headbtns">
              {view === "chat" && <button title="clear the thread" aria-label="clear this thread and start a new one" onClick={() => setLog([])}>⟲</button>}
              <button title="close" aria-label="close the ask dock" onClick={close}>✕</button>
            </span>
          </div>
          <div className="ask-ctx" title={AI.TMPL(AI.ASK_VOICE.ctxTitle || "", {})}>
            {AI.contextLine(tab, hash, E.fams, E.counts)} · {AI.llmOn(cfg) ? "AI: " + cfg.model : "local fact engine"}
          </div>
          {view === "cfg" && <div className="ask-cfg">
            <p>Point the bench at any <b>OpenAI-compatible</b> endpoint — LAN vLLM, Ollama <code>/v1</code>, LM Studio, llama.cpp server, or a hosted key. With no endpoint configured, every answer is computed locally from the exported cubes.</p>
            <label>Base URL (…/v1)<input className="pv-in" placeholder="http://192.168.1.10:8000/v1" value={cfg.url} onChange={(e) => setCfg({ ...cfg, url: e.target.value })} /></label>
            <label>Model id<input className="pv-in" placeholder="Qwen3.8-Flash-Next" value={cfg.model} onChange={(e) => setCfg({ ...cfg, model: e.target.value })} /></label>
            <label>API key <small>(optional, stored only in this browser)</small><input className="pv-in" type="password" placeholder="••••" value={cfg.key} onChange={(e) => setCfg({ ...cfg, key: e.target.value })} /></label>
            <div className="ask-cfgbtns">
              <button onClick={() => { try { localStorage.setItem(AI.LLM_KEY, JSON.stringify(cfg)); } catch { /* private mode */ } setTestMsg({ ok: true, t: llmOn(cfg) ? AI.TMPL(AI.ASK_VOICE.cfgSavedLlm || "", { model: cfg.model }) : AI.TMPL(AI.ASK_VOICE.cfgSavedLocal || "", {}) }); }}>save</button>
              <button disabled={!/^https?:\/\/.+/.test(cfg.url)} onClick={async () => { setTestMsg(null); try { const ids = await AI.llmModels(cfg); setTestMsg({ ok: true, t: ids.length ? AI.TMPL(AI.ASK_VOICE.cfgTestModels || "", { list: ids.slice(0, 6).join(", ") + (ids.length > 6 ? " …" : "") }) : AI.TMPL(AI.ASK_VOICE.cfgTestNone || "", {}) }); } catch (e) { setTestMsg({ ok: false, t: AI.TMPL(AI.ASK_VOICE.cfgTestFail || "", { err: String(e.message || e).slice(0, 60) }) }); } }}>test connection</button>
            </div>
            {testMsg && <div className={"ask-test" + (testMsg.ok ? " ok" : " err")}>{testMsg.t}</div>}
            <p className="ask-cfghint">Grounding rule (from the EID bench): the model only sees numbers inside the Figures block — the same exported facts the pages show — and the local fact engine answers whenever the AI is off or unreachable. Nothing invented, either way.</p>
          </div>}
          {view === "chat" && <div className="ask-body" ref={bodyRef}>
            {!log.length && <div className="ask-greet">{AI.ASK_GREETING || AI.ASK_VOICE.greetFallback || "Ask, or tap a suggestion:"}</div>}
            {log.map((m, i) => m.r === "u"
              ? <div key={i} className="ask-u">{m.t}</div>
              : <div key={i} className="ask-a"><span dangerouslySetInnerHTML={{ __html: mdLite(m.t) }} />{m.s && <span className="ask-src">⤷ {m.s}</span>}
                  {m.r === "a" && m.b && m.b !== BUILD && <span className="ask-src ask-stale" title={`this answer was computed by build ${m.b}, and this page is ${BUILD}`}>⤷ answered on build {m.b} — this page has been rebuilt since, so ask again for the current figures</span>}
                  {!!m.c?.length && <span className="ask-chips">{m.c.filter((c, j, arr) => arr.findIndex((x) => x.t === c.t) === j).map((c, j) => <button key={j} onClick={() => goChip(c)}>{c.t}</button>)}</span>}</div>)}
            {thinking && <div className="ask-a ask-think">{cfg.model} is thinking…</div>}
            {!log.length && !thinking && <div className="ask-chips ask-sug">{SUGGEST.map((t) => <button key={t} onClick={() => send(t)}>{t}</button>)}</div>}
          </div>}
          {view === "chat" && <div className="ask-input">
            <textarea ref={inRef} rows={1} placeholder={AI.TMPL(AI.ASK_VOICE.placeholder || "ask the assistant about {tab}…", { tab: AI.tabLabels()[tab] || AI.ASK_VOICE.studyWord || "the study" })} value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }} />
            <button className="ask-send" onClick={() => send()} title="send" aria-label="send the question">↑</button>
          </div>}
          <div className="ask-resize" onPointerDown={(e) => startDrag(e, "size")} title="drag to resize" />
        </div>
      )}
    </>
  );
}

// tiny markdown subset: **bold**, `code`, newlines — no links, nothing executes.
function mdLite(s) {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\n/g, "<br/>");
}