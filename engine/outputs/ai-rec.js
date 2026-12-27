/* --card--
{
  "name": "the AI frame's run",
  "plain": "the reading the card builds, run live from this browser: the shipped prompt is forwarded untouched to the configured endpoint — through the study server when it answers, direct when the page stands alone — every sampling is parsed against the contract, guarded against figures the fact sheet never printed, stamped and stored; the page presents, this card runs",
  "uses": [
    "ask-model"
  ],
  "exempt": "the model-call contract for the AI frame: forwards the engine's prompt bytes, keeps keys in this browser, and its only arithmetic is the ledger guard the python card's rule ported plus the transport's URL and timing — no figure of the study is computed here",
  "boot": 40
}
--card-- */
// The run path for the AI frame. Everything it sends was built by the engine's card
// (recKit: system, user, allowed set, signature) — the browser forwards, parses,
// guards against invented figures, and stamps the run. Port of the same contract the
// python card enforces at build time (py_ae/recommend.py), so a live run grades
// exactly like a build-time one (owner 2026-12-19).

const REC_KEY = "om.airecs";

// the %.4g the python guard uses, ported: 4 significant digits, no trailing-zero padding
const g4 = (v) => { try { return String(parseFloat(Number(v).toPrecision(4))); } catch (e) { return String(v); } };
const NUM_RE = () => /\d[\d,]*(?:\.\d+)?/g;

// numbers_in(): raw token and its .4g form — same set, same rule as the card
function recNumbers(text) {
  const out = new Set(); const re = NUM_RE(); const s = String(text == null ? "" : text);
  let m; while ((m = re.exec(s))) { const v = m[0].replace(/,/g, ""); out.add(v); out.add(g4(v)); }
  return out;
}

// unsourced_numbers(): verbatim port of the card's rule — separators stripped,
// small bare integers exempt (count words, not measurements), percentages matched
// against sheet ratios ×100. Anything left is printed on the card, never hidden.
function recUnsourced(prose, allowed) {
  const re = NUM_RE(); const out = []; let m; const s = String(prose == null ? "" : prose);
  while ((m = re.exec(s))) {
    const v = m[0].replace(/,/g, "");
    if (allowed.has(v)) continue;
    const n = Number(v); if (!isFinite(n)) continue;
    if (Math.abs(n) < 10 && v.indexOf(".") < 0) continue;
    if (allowed.has(g4(n)) || allowed.has(g4(n / 100))) continue;
    out.push(v);
  }
  return Array.from(new Set(out)).sort();
}

// parse_reply(): the JSON contract, fences stripped defensively — same as the card
function recParse(text) {
  let t = String(text == null ? "" : text).trim();
  if (t.indexOf("```") === 0) t = t.replace(/^```[a-z]*\s*/, "").replace(/```\s*$/, "");
  const start = t.indexOf("{");
  if (start < 0) throw new Error("no JSON object in reply");
  const end = t.lastIndexOf("}");
  const body = end > start ? t.slice(start, end + 1) : t.slice(start);
  const data = JSON.parse(body);
  const recs = data && data.recommendations;
  if (!Array.isArray(recs)) throw new Error('reply has no "recommendations" list');
  return recs;
}

// _validate(): same fields, same caps, same guard set the python card would grade with
function recValidate(rec, kit) {
  if (!rec || typeof rec !== "object") return null;
  const rid = String(rec.id || "").trim();
  if (!/^[a-z0-9][a-z0-9-]{0,40}$/.test(rid || "")) return null;
  let conf = String(rec.confidence || "medium").trim().toLowerCase();
  if (["high", "medium", "low"].indexOf(conf) < 0) conf = "medium";
  let prio = parseInt(rec.priority, 10); if (!isFinite(prio)) prio = 3;
  let actions = rec.actions || []; if (typeof actions === "string") actions = [actions];
  if (!Array.isArray(actions)) actions = [];
  let cites = rec.citations || rec.evidence || []; if (typeof cites === "string") cites = [cites];
  if (!Array.isArray(cites)) cites = [];
  const prose = [String(rec.headline || ""), String(rec.rationale || "")]
    .concat(actions.map(String)).join(" ");
  const allowed = new Set((kit && kit.allowed) || []);
  return {
    id: String((kit && kit.analystId) || "reading") + "/" + rid, analyst: (kit && kit.analystId) || "reading",
    analyst_label: (kit && kit.analyst) || "the reading",
    priority: Math.max(1, prio), subject: String(rec.subject || "").slice(0, 120),
    headline: String(rec.headline || "").slice(0, 400), rationale: String(rec.rationale || "").slice(0, 1200),
    actions: actions.map((a) => String(a).slice(0, 300)).slice(0, 4), confidence: conf,
    citations: cites.map((c) => String(c).slice(0, 80)).slice(0, 12),
    unsourced: recUnsourced(prose, allowed),
  };
}

// the transport: analyst replies are long — its own ceiling and timeout, not the dock's.
// When the study's own server is reachable the call rides it (POST /api/llm): browsers
// cannot POST to a model gateway that does not answer the CORS preflight, and the gateway
// is not ours to configure. The server forwards these bytes and reads nothing. With no
// server (a standalone build) the call goes direct — and if the gateway blocks it, the
// failure says exactly that instead of hiding.
async function recChat(c, messages, base) {
  // the reader's own settings popup decides how hard the model may think and answer (owner 2026-12-27);
  // the defaults are what the card always used, so a browser that never opened the popup is unchanged
  const payload = { model: c.model, messages,
    temperature: (typeof c.temperature === "number" ? c.temperature : 0.2),
    max_tokens: (parseInt(c.maxTokens, 10) > 0 ? parseInt(c.maxTokens, 10) : 65536),
    stream: false, reasoning_effort: c.reasoning || "xhigh" };
  const direct = async () => {
    const res = await fetch(v1(c.url) + "/chat/completions", {
      method: "POST", signal: AbortSignal.timeout(1200000),
      headers: { "content-type": "application/json", ...(c.key ? { authorization: "Bearer " + c.key } : {}) },
      body: JSON.stringify(payload),
    });
    if (!res.ok) { const b = await res.text().catch(() => ""); throw new Error("HTTP " + res.status + (b ? ": " + b.slice(0, 200) : "")); }
    return res.json();
  };
  let j = null; let viaRelay = false;
  if (base) {
    try {
      const res = await fetch(base + "/api/llm", {
        method: "POST", signal: AbortSignal.timeout(1200000),
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ url: c.url, key: c.key || "", ...payload }),
      });
      const b = await res.json().catch(() => null);
      if (res.ok && b && !b.error) { j = b; viaRelay = true; }
      else if (b && b.error) throw new Error(String(b.error).slice(0, 240));
      else throw new Error("HTTP " + res.status);
    } catch (e) {
      const net = (e && e.name === "TypeError") || /fetch|network|abort/i.test(String(e && e.message || e));
      if (!net) throw e;   // the relay answered with a real error — surface it, don't silently re-send
      try { j = await direct(); }
      catch (e2) { throw new Error("the study server relay did not answer (" + String(e.message || e).slice(0, 90)
        + ") and a direct call was blocked too (" + String(e2.message || e2).slice(0, 120) + ")"); }
    }
  } else j = await direct();
  const text = (j && j.choices && j.choices[0] && j.choices[0].message && j.choices[0].message.content) || "";
  if (!String(text).trim()) throw new Error("the model returned an empty answer" + (viaRelay ? " (through the study server)" : ""));
  return { text: String(text), raw: j };
}

function recLoad() {
  try {
    const v = JSON.parse(localStorage.getItem(REC_KEY) || "null");
    return v && Array.isArray(v.runs) ? v : { runs: [], meta: null };
  } catch (e) { return { runs: [], meta: null }; }
}
function recSave(state) { try { localStorage.setItem(REC_KEY, JSON.stringify(state)); } catch (e) { /* private mode */ } }
function recStale(state, kit) {
  return !!(state && state.runs && state.runs.length && state.meta && kit && state.meta.signature !== kit.signature);
}

// the run: samplings serial, each stamped; presses append while the signature matches —
// the same storage law the dashboard's LLM frame carries (D-856 lineage)
async function recRun(cfg, kit, n, tick, base) {
  const out = []; const t0 = Date.now();
  for (let i = 1; i <= n; i++) {
    if (tick) tick(i, n);
    const s0 = Date.now();
    try {
      const r = await recChat(cfg, [{ role: "system", content: kit.system }, { role: "user", content: kit.user }], base);
      const secs = (Date.now() - s0) / 1000;
      const finish = (r.raw && r.raw.choices && r.raw.choices[0] && r.raw.choices[0].finish_reason) || null;
      if (finish === "length") {
        out.push({ ok: false, seconds: secs, error: "cut off at the reply ceiling — try a shorter task or a bigger ceiling", rawText: r.text });
        continue;
      }
      let recs = [];
      try { recs = recParse(r.text).map((x) => recValidate(x, kit)).filter(Boolean); }
      catch (e) { out.push({ ok: false, seconds: secs, error: "the reply carried no readable answer in the requested shape", rawText: r.text }); continue; }
      out.push({ ok: true, seconds: secs, recommendations: recs, rawText: r.text,
        model: (r.raw && r.raw.model) || cfg.model || "", usage: (r.raw && r.raw.usage) || null, finish,
        reasoning: cfg.reasoning || "xhigh" });
    } catch (e) {
      out.push({ ok: false, seconds: (Date.now() - s0) / 1000, error: String(e && e.message || e).slice(0, 300) });
    }
  }
  const prev = recLoad();
  const carry = (prev.meta && prev.meta.signature === kit.signature && Array.isArray(prev.runs)) ? prev.runs : [];
  // the ledger keeps adding: samplings accumulate so the frame can say how many of ALL
  // recorded samplings made a claim (owner 2026-12-27) — the cap is generous, not gone
  const all = carry.concat(out).slice(-200);
  const meta = { at: Date.now(), seconds: (Date.now() - t0) / 1000, samplings: all.length,
    answered: all.filter((r) => r.ok).length, signature: kit.signature, promptSha: kit.promptSha,
    model: cfg.model || "", reasoning: cfg.reasoning || "xhigh" };
  const state = { runs: all, meta };
  recSave(state);
  return state;
}

// recDemo(): demo mode (owner 2026-12-27, like the dashboard's LLM frame): no request is sent.
// The sampling recorded for this build — the pinned generation's own validated bytes, shipped
// inside kit.pinnedRecs — is appended to the ledger as a fresh stamp, honestly marked replayed.
function recDemo(kit) {
  const pin = (kit && Array.isArray(kit.pinnedRecs) && kit.pinnedRecs.length) ? kit.pinnedRecs : null;
  if (!pin) throw new Error("this build ships no recorded reading to replay — turn demo off and name an endpoint");
  const prev = recLoad();
  const carry = (prev.meta && prev.meta.signature === kit.signature && Array.isArray(prev.runs)) ? prev.runs : [];
  const run = { ok: true, demo: true, seconds: 0, recommendations: pin, rawText: "",
    model: String(kit.pinnedModel || "") || "the recorded reading", reasoning: "recorded", at: Date.now() };
  const all = carry.concat([run]).slice(-200);
  const state = { runs: all, meta: { at: Date.now(), seconds: 0, samplings: all.length,
    answered: all.filter((r) => r.ok).length, signature: kit.signature, promptSha: kit.promptSha,
    model: run.model, reasoning: "recorded", demo: true } };
  recSave(state);
  return state;
}

function recHm(s) {
  const x = Number(s) || 0;
  return x >= 60 ? (Math.floor(x / 60) + " min " + Math.round(x % 60) + " s") : (Math.round(x * 10) / 10) + " s";
}

Object.assign(H, { REC_KEY, recNumbers, recUnsourced, recParse, recValidate, recChat, recLoad, recSave, recStale, recRun, recDemo, recHm });
