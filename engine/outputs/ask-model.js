/* --card--
{
  "name": "the model call",
  "plain": "your browser ↔ any OpenAI-compatible endpoint (vLLM, Ollama /v1, LM Studio, a hosted key): the chat call, the timeout, the key kept in your browser only, and the rule that no endpoint or a failed call falls back to the local fact engine",
  "uses": [
    "ai-kit",
    "ask-voice",
    "ask-grounding"
  ],
  "exempt": "the transport contract to a configured model endpoint; it computes no figure and stores no credential beyond this browser",
  "boot": 30
}
--card-- */
const LLM_KEY = "om.ask.llm";
const loadCfg = () => { try { return JSON.parse(localStorage.getItem(LLM_KEY) || "null") || { url: "", model: "", key: "" }; } catch { return { url: "", model: "", key: "" }; } };
const llmOn = (c) => /^https?:\/\/.+/.test(c.url) && !!c.model;
// EID-style leniency: bare host accepted — /v1 is appended unless the URL already names a version.
const v1 = (u) => { const t = u.replace(/\/$/, ""); return /\/v\d+$/.test(t) ? t : t + "/v1"; };
async function llmChat(c, messages) {
  const res = await fetch(v1(c.url) + "/chat/completions", {
    method: "POST", signal: AbortSignal.timeout(30000),
    headers: { "content-type": "application/json", ...(c.key ? { authorization: "Bearer " + c.key } : {}) },
    body: JSON.stringify({ model: c.model, messages, temperature: 0.3, max_tokens: 900 }) });
  if (!res.ok) throw new Error("HTTP " + res.status + " " + res.statusText);
  const j = await res.json();
  const t = j?.choices?.[0]?.message?.content;
  if (!t) throw new Error("empty reply");
  return String(t).trim();
}
async function llmModels(c) {
  const res = await fetch(v1(c.url) + "/models", { signal: AbortSignal.timeout(8000), headers: c.key ? { authorization: "Bearer " + c.key } : {} });
  if (!res.ok) throw new Error("HTTP " + res.status);
  const j = await res.json();
  return (j?.data || []).map((m) => m.id).filter(Boolean);
}
// one place says what a configured call is, and what happens when there isn't one: the local
// fact answer comes back named, never a silent downgrade. The law lives here, not on the page.
async function llmAsk(cfg, E, local, thread, q, tab, hash) {
  try {
    const sys = SYS_RULES() + "\n\n" + TMPL(ASK_VOICE.pack_figsHeader || "", {}) + "\n" + figPack(tab, hash, E, local);
    const md = await llmChat(cfg, [{ role: "system", content: sys }, ...thread, { role: "user", content: q }]);
    return { md, s: TMPL(ASK_VOICE.brain_llm || "", { model: cfg.model, src: local.src || ASK_VOICE.groundedDefault || "" }) };
  } catch (e) {
    return { md: local.md, c: local.chips || [], s: TMPL(ASK_VOICE.brain_unreachable || "", { err: String(e.message || e).slice(0, 40) }), fellBack: true };
  }
}
Object.assign(H, { LLM_KEY, loadCfg, llmOn, v1, llmChat, llmModels, llmAsk });
