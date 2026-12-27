/* --card--
{
  "name": "the assistant’s shared kit",
  "plain": "the machinery every assistant card leans on: the guide that reads this study's published words into the dock, the template filler, and the live fact view of the exported cubes this run shipped",
  "uses": [
    "ask-voice"
  ],
  "exempt": "template filling and reshaping already-exported figures for questions; it works out no statistic of its own",
  "boot": 10
}
--card-- */
const fmtRunWhen = (iso) => {
  const d = iso ? new Date(iso) : null;
  if (!d || isNaN(d.getTime())) return String(iso || "(time not stated)");
  return d.toLocaleString(undefined, { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" }); // same shape the frames print, one clock for the app
};
// Which file the reader actually dropped into a slot, read from this tab's staging record (D-114).
// Which words name which slot is the study's: the voice card publishes them, the page looks up.
const slotRoles = () => ASK_VOICE.slot_roles || {};
// Which release the run's bytes belong to: the names say it when they spell it, otherwise the engine
// says what the tables publish up to. Never borrow the pinned period for a foreign release (D-116).
const runRelease = (r, short) => {
  const named = r.bytesPeriod || r.bytesContentPeriod;
  if (named) return short ? prettyPeriod(named) : TMPL(ASK_VOICE.relNamed || "", { period: prettyPeriod(named) });
  // Only the run as a whole mixes: some of those tables came from the build, not from the reader (D-586).
  return TMPL(short ? ASK_VOICE.relMixedShort || "" : ASK_VOICE.relMixed || "",
    { period: prettyPeriod(r.period) || TMPL(ASK_VOICE.relPinnedWord || "", {}) });
};
const suppliedNameFor = (tableName) => {
  const low = String(tableName || "").toLowerCase();
  const roles = slotRoles();
  const k = Object.keys(roles).filter((w) => low.indexOf(w) >= 0)[0];
  if (!k) return "";
  try { const st = JSON.parse(sessionStorage.getItem("om.pipeline.staged") || "{}"); const e = st[roles[k]];
    return e && e.name ? String(e.name) : ""; } catch (e) { return ""; }
};

const fmtN = (v) => Math.round(v).toLocaleString();

const mean = (a) => a.reduce((x, y) => x + y, 0) / a.length;
const qs = (hash) => { const i = (hash || "").indexOf("?"); const o = {}; if (i >= 0) for (const [k, v] of new URLSearchParams(hash.slice(i + 1))) o[k] = v; return o; };

const tabLabels = () => ASK_VOICE.tab_labels || {};
const tabLabel = (t) => tabLabels()[t] || t;

// What each story frame is, in the reader's words. The ask dock promises it reads the page you
// are on, and on the story that means the frame plus whatever live state the frame carries.
// Filled from `control.askGuide`, authored on engine/outputs/ask.py, when the snapshot decodes:
// which frame is which and what the study calls itself are the study's words, not this file's. A
// frame the guide says nothing about is named by its number rather than by a gloss invented here.
const STORY_FRAME = {};
const ASK_YEARS = {};
const ASK_KNOWS = [];
const ASK_CHIPS = [];
let ASK_GREETING = "";
const ASK_FRAME_POS = {};
const ASK_SUGGEST = {};
let ASK_INTENTS = [];   // the study's question table, authored on engine/outputs/ask-intents.py
let ASK_VOICE = {};     // the dock's own words, authored on engine/outputs/ask-voice.py
let askIdentity = "";
let frameCount = 0;   // how many frames the study published — never typed here

// The card table holds every answer's words; the page keeps only the mechanism the templates
// name — values already exported or already in this tab's records, never arithmetic it invents.
const TMPL = (t, v) => String(t == null ? "" : t).replace(/\{(\w+)\}/g, (m, k) => (v && v[k] != null ? String(v[k]) : m));
const BIT = (it, name, vals = {}) => { const t = (it.bits || {})[name]; return t == null ? "" : TMPL(t, vals); };
const VPICK = (x, variant) => (x && typeof x === "object" && !Array.isArray(x))
  ? (x[variant] != null ? x[variant] : x.any != null ? x.any : x.__default__ != null ? x.__default__ : "")
  : (x == null ? "" : String(x));
const CHIPFILL = (c, v) => ({ ...(c.t != null ? { t: TMPL(c.t, v) } : {}), ...(c.go ? { go: c.go } : {}), ...(c.job ? { job: TMPL(c.job, v) } : {}), ...(c.code != null ? { code: TMPL(c.code, v) } : {}) });
const CARD = (it, vals = {}, variant = "", srcVariant) => {
  const chipsRaw = it.chips == null ? [] : (Array.isArray(it.chips) ? it.chips : (VPICK(it.chips, variant) || []));
  return {
    md: TMPL(typeof it.md === "string" ? it.md : VPICK(it.md, variant), vals) + (it.mdTail ? TMPL(it.mdTail, vals) : ""),
    src: TMPL(VPICK(it.src, srcVariant === undefined ? variant : srcVariant), vals) || undefined,
    chips: chipsRaw.map((c) => CHIPFILL(c, vals)),
  };
};
const IT = (id) => ASK_INTENTS.find((x) => x && x.id === id) || null;
const okWhen = (it, wst) => !it.when || it.when === "any" || it.when === wst
  || (it.when === "storyOr6" && (wst === "story" || wst === "pivotish"))
  || (it.when === "pivotish" && wst === "pivotish");
// A question finds its intent only if the card is there, the surface matches, and the reader's
// words do; an intent the study did not publish simply is not answerable, and the shrug says so.
const tryIt = (id, q, wst) => {
  const it = IT(id);
  if (!it || !okWhen(it, wst)) return null;
  try {
    if (it.skipIf && new RegExp(it.skipIf, "i").test(q)) return null;
    if (it.andIf && !new RegExp(it.andIf, "i").test(q)) return null;
  } catch { return null; }
  return it;
};
const rxA = (it, q) => { try { return (it.asks || []).some((a) => new RegExp(a, "i").test(q)); } catch { return false; } };
function applyAskGuide(bundle) {
  const g = ((bundle || {}).control || {}).askGuide || {};
  askIdentity = String(g.identity || "");
  Object.keys(ASK_YEARS).forEach((k) => delete ASK_YEARS[k]);
  Object.entries(g.years || {}).forEach(([k, v]) => { if (v) ASK_YEARS[k] = String(v); });
  ASK_KNOWS.length = 0;
  (Array.isArray(g.knows) ? g.knows : []).forEach((k) => { if (String(k).trim()) ASK_KNOWS.push(String(k).trim()); });
  ASK_CHIPS.length = 0;
  (Array.isArray(g.knows_chips) ? g.knows_chips : []).forEach((k) => { if (String(k).trim()) ASK_CHIPS.push(String(k).trim()); });
  ASK_GREETING = String(g.greeting || "");
  Object.keys(ASK_FRAME_POS).forEach((k) => delete ASK_FRAME_POS[k]);
  (Array.isArray(g.frames) ? g.frames : []).forEach((f) => { if (f && f.key && f.frame) ASK_FRAME_POS[f.key] = f.frame; });
  Object.keys(ASK_SUGGEST).forEach((k) => delete ASK_SUGGEST[k]);
  // Which questions a frame can answer is that frame's card's business; {latest} is the build's year,
  // filled here from what the run published, so the page holds no calendar of its own (D-840).
  (Array.isArray(g.frames) ? g.frames : []).forEach((f) => {
    if (f && f.frame && Array.isArray(f.suggests) && f.suggests.length) {
      ASK_SUGGEST[f.frame] = f.suggests.map((qq) => String(qq).replace("{latest}", ASK_YEARS.latest || ""));
    }
  });
  Object.keys(STORY_FRAME).forEach((k) => delete STORY_FRAME[k]);
  (Array.isArray(g.frames) ? g.frames : []).forEach((f) => {
    if (f && f.frame) STORY_FRAME[f.frame] = [String(f.name || ""), String(f.describes || "")];
  });
  frameCount = Object.keys(STORY_FRAME).length || 1;
  // A record's own bundle may re-drive the dock (opening a saved run calls this again). Overwrite the
  // question table and voice ONLY when this bundle actually carries them — a record saved before the
  // study had ask cards keeps the shipped vocabulary rather than blanking the assistant to a shrug.
  if (Array.isArray(g.intents) && g.intents.length) ASK_INTENTS = g.intents;
  if (g.voice && typeof g.voice === "object" && Object.keys(g.voice).length) ASK_VOICE = g.voice;
  // publish the mutable state to the host at every guide refresh — other cards read it from H
  Object.assign(H, { ASK_INTENTS, ASK_VOICE, ASK_GREETING, askIdentity, frameCount });
  return Object.keys(STORY_FRAME).length;
}
function frameOf(hash) {
  // One place decides which story frame the reader is standing in: the position they were sent with,
  // or the key on the frame's card. Before this, the context line and the suggestions each parsed the
  // hash their own way, so a reader sent by a card key was told they were on the first frame (D-836).
  const h = String(hash || "");
  const n = Number((h.match(/[?&]f=(\d+)/) || [])[1] || 0);
  if (n) return n;
  return ASK_FRAME_POS[(h.match(/[?&]k=([\w-]+)/) || [])[1] || ""] || 0;
}
function contextLine(tab, hash, fams, C) { C = C || {};
  const q = qs(hash);
  if (tab === "story") {
    const f = Math.min(frameCount, Math.max(1, frameOf(hash) || 1));   // key or position, one answer (D-838)
    const [name, gloss] = STORY_FRAME[f] || [TMPL(ASK_VOICE.frameFallback || "frame {f}", { f }), TMPL(ASK_VOICE.frameGuideMissing || "", {})];
    // How many frames the study published is counted from its own card (frameCount) — a study
    // that gains or drops a frame must never be miscounted by this file.
    const bits = [`Story · frame ${f} of ${frameCount} (${name})`, gloss];
    if (f === 5) {
      // Name the α actually in force, including the default — the frame always holds findings to a
      // line, so leaving it out made a fresh link look like it was testing against nothing.
      const n = (fams || []).reduce((a, x) => a + (x.tests ? x.tests.length : 0), 0) || 1;
      bits.push(TMPL((ASK_VOICE.context_bits || {}).f5alpha || "", { alpha: fmtAlpha(Number(q.alpha) || C.alpha || 0.05 / n), n }));
    }
    if (f === 6 && q.cube) bits.push(TMPL((ASK_VOICE.context_bits || {}).f6cut || "cut from the {cube} data", { cube: q.cube }));
    return bits.join(" — ");
  }
  if (tab === "story?f=6") {
    // The cube and measure named here are the bench's own defaults read off the study's cube
    // card — a bare link says what the bench actually shows, never a measure typed into this file.
    const ci = cubeInfo(q.cube || null) || {};
    const bits = [ci.name || q.cube || "the bench", `${(q.meas || (ci.meas || [])[0] || "values").split("+").join(" + ")}·${(q.agg || "sum").split("+")[0]}`];
    if (q.rows) bits.push("by " + q.rows.split(",").join(" × ") + (q.cols ? " × " + q.cols.split(",").join(" ×") : ""));
    if (q.f) bits.push("filtered " + decodeURIComponent(q.f).replace(/\|/g, ", "));
    if (q.mode && q.mode !== "raw") bits.push(q.mode + " values");
    return `Pivot lab — ${bits.join(" · ")}`;
  }
  if (tab === "detail") {
    const V = ASK_VOICE.detail_views || {};
    const bits = [V[q.view || "byYear"] || q.view];
    if (q.cause) bits.push(decodeURIComponent(q.cause));
    if (q.years) bits.push(q.years);
    if (q.smooth) bits.push("MA" + q.smooth);
    return `Detail bench — ${bits.join(" · ")}`;
  }
  if (tab === "story?f=5") {
    const open = q.open ? fams.flatMap((x) => x.tests).find((t) => t.id === q.open) : null;
    const CB = ASK_VOICE.context_bits || {};
    const nT = (fams || []).reduce((a, x) => a + (x.tests ? x.tests.length : 0), 0);
    return open ? TMPL(CB.f5open || "", { words: open.words, stat: open.stat, p: fmtP(open.p) })
      : TMPL(CB.f5closed || "", { n: nT });
  }
  const DTV = ASK_VOICE.dev_tabs || {};
  const cv = { jobs: C.jobs, outs: C.outs, inp: C.inp, cards: C.cards, ver: C.ver, gloss: C.gloss };
  return `${tabLabel(tab)} — ${DTV[tab] != null ? TMPL(DTV[tab], cv) : (DTV.__default__ || "study page")}`;
}
function buildE(bundle) {
    const ctl = bundle?.control || {};
    const f = ctl.facts;
    const fams = f ? families(f) : [];
    const tests = fams.flatMap((x) => x.tests);
    // the engine's exported α is the one in force; 0.05/n is only a fallback for a bundle that ships none
    const engAlpha = (f && f.inference && f.inference.alpha) || null;
    const bonf = engAlpha || 0.05 / Math.max(1, tests.length);
    // The engine's verdict words are the only ruling: a borderline test is not a survivor (D-298).
    const word = (t) => t.verdict || (t.p < bonf ? "survives" : "exploratory");
    const surv = tests.filter((t) => word(t) !== "exploratory" && word(t) !== "consistent");
    const survSure = surv.filter((t) => word(t) === "survives").length;
    const gloss = (bundle?.terminology?.blocks?.find((b) => b.k === "glossary") || {}).terms || [];
    const counts = { alpha: engAlpha, jobs: ctl.jobs?.length || 0, outs: (ctl.outputs || []).length, inp: ctl.inputs?.length || 0, cards: bundle?.overview?.blocks?.length || 0, ver: bundle?.verification?.blocks?.length || 0, gloss: gloss.length };
    const DVIEWS = ASK_VOICE.detail_views || {};
    // Detail-bench lines for the A/E study's own two cuts. Everything read here is a byte the
    // engine exported — the kit adds no calculator. The mortality-era weekly/agesex/sdr cubes
    // left with the 2026-12-20 scoping sweep; this app answers from its own engine only.
    const detailFact = (q) => {
      const DL = ASK_VOICE.detail_lines || {};
      const head = ((ctl.meta || {}).headline) || {};
      const view = q.view || "byYear";
      if (view === "ae") return `A/E ${head.ae != null ? head.ae : "—"} over ${head.window || "the book"}: ${head.claims != null ? fmtN(head.claims) : "—"} claims against ${head.expected != null ? fmtN(head.expected) : "—"} expected.`;
      if (view === "benefits") return ((head.benefits || []).map((b) => `${b.benefit ?? b.name ?? "line"} A/E ${b.ae ?? "—"}`).join(" · ")) || "";
      if (view === "pooled") return TMPL(DL.pooled || "", { view: DVIEWS.pooled || "pooled answers", cut: q.cut ? decodeURIComponent(q.cut) : "the whole book", claims: head.claims != null ? fmtN(head.claims) : "—", expected: head.expected != null ? fmtN(head.expected) : "—", ae: head.ae != null ? head.ae : "—" });
      if (view === "trend") return TMPL(DL.byYear || "", { view: DVIEWS.trend || DVIEWS.byYear || "A/E by claim year", range: head.window || "the claims window" });
      return TMPL(DL.byYear || "", { view: DVIEWS.byYear || view, range: head.window || "the claims window" });
    };
      return { fams, tests, bonf, surv, survSure, engAlpha, gloss, detailFact, DVIEWS, counts,
        ctl: bundle?.control || {},
        abs: bundle?.control?.abs_inputs || null, outs: (bundle?.control?.outputs || []).length,
        causeTable: (((bundle?.overview?.blocks || []).find((b) => b.k === "table") || {}).rows || []).filter((r) => !isAggregateRow(r)),
    tot: bundle?.control?.facts?.totals || null, meta: bundle?.control?.meta || null,
        trendNote: bundle?.control?.facts?.trendNote || null,
          // The study already wrote the sentence that reconciles the deck's trend with the
          // engine's, and exports it under its own name (D-560). The browser copies it verbatim
          // and never retypes a figure from it (D-054, D-163).
        };
}
const STORY_TARGET = {
  pivot: "story?f=6", inference: "story?f=5", detail: "story?f=4", overview2: "story?f=4",
  map: "story?f=3", control: "story?f=3", pipeline: "story?f=3", terminology: "story?terms=1",
};
const inStory = (go) => { const head = String(go || "").split("?")[0]; if (head === "story") return go; return STORY_TARGET[head] || "story?f=4"; };
// the shared machinery the other assistant cards and the dock call through H
Object.assign(H, { fmtRunWhen, slotRoles, runRelease, suppliedNameFor, fmtN, mean, qs, tabLabels, tabLabel,
  STORY_FRAME, ASK_YEARS, ASK_KNOWS, ASK_CHIPS, ASK_FRAME_POS, ASK_SUGGEST, ASK_INTENTS, ASK_VOICE, ASK_GREETING,
  TMPL, BIT, VPICK, CHIPFILL, CARD, IT, okWhen, tryIt, rxA, applyAskGuide, frameOf, contextLine, buildE,
  STORY_TARGET, inStory, askIdentity, frameCount });
