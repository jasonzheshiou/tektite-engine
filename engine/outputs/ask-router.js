/* --card--
{
  "name": "the question router",
  "plain": "how a typed question finds its answer: the study's intents in their declared order, then the honest shrug — never a guess",
  "uses": [
    "ai-kit",
    "ask-intents",
    "ask-voice",
    "ask-grounding"
  ],
  "exempt": "routing order and trigger matching; every figure an answer carries comes from the exported facts, never from here",
  "boot": 20
}
--card-- */
function answer(qRaw, tab, hash, E) {
  const qFrame = frameOf(hash);   // which story frame the reader is standing in
  // A reader says "last year", not "2024". Translate their English into the year this build
  // actually runs on, once, before any route matches — a study that publishes no year keeps
  // the reader's own words rather than being answered with a year typed into this file.
  let q = qRaw.toLowerCase().trim();
  if (ASK_YEARS.latest) {
    q = q.replace(/\bthis year\b|\bthe latest year\b/g, ASK_YEARS.latest)
         .replace(/\blast year\b|\bthe most recent year\b/g, ASK_YEARS.latest)
         .replace(/\bthe year before\b|\bprior year\b|\btwo years ago\b/g, ASK_YEARS.prior || ASK_YEARS.latest);
  }
  const pivotish = tab === "pivot" || tab === "story?f=6" || (tab === "story" && qFrame === 6);
  const wst = tab === "detail" ? "detail" : tab === "verification" ? "verification" : pivotish ? "pivotish" : tab === "story" ? "story" : "any";
  const joinWords = (a) => a.length === 1 ? a[0] : a.slice(0, -1).join(", ") + ((ASK_VOICE.context_bits || {}).joinAnd ? TMPL((ASK_VOICE.context_bits || {}).joinAnd, { last: a[a.length - 1] }) : ", and " + a[a.length - 1]);

  // Every hole a template names is filled from bytes the engine exported — reading and
  // selecting rows is display, arithmetic lives in python (the display formatters below do
  // grouping only, never a new figure).
  const F = (E.ctl && E.ctl.facts) || {};
  const HEAD = F.headline || {};
  const Z = F.z || {};
  const N1 = (v) => (v == null ? "—" : Number(v).toLocaleString("en-AU", { maximumFractionDigits: 1 }));
  const N0 = (v) => (v == null ? "—" : Number(v).toLocaleString("en-AU", { maximumFractionDigits: 0 }));
  // The whole-book A/E of each benefit is a published test (the battery's Overall family);
  // picking it out is a slice, rounding it for display changes no value.
  const AE4 = (v) => (v == null ? "—" : Number(v).toFixed(4));
  const OVF = ((Z.families || []).find((x) => x.key === "Overall") || {}).tests || [];
  const aeOf = (benefit) => { const t = OVF.find((x) => x.b === benefit && x.lv === "All"); return t ? t.ae : null; };

  // Drafting requests reach the draft intents BEFORE the engine-change route: the assistant
  // may draft calculations and outputs into the gated editor, and says honestly what it will
  // never draft (inputs are real bytes; inference and its own words are cards a human edits).
  // The draft chip carries the code; the candidate chain gates everything after it.
  { const it = tryIt("draftBlocked", q, wst); if (it && rxA(it, q)) return CARD(it); }
  { const it = tryIt("draftCard", q, wst); if (it && rxA(it, q)) return CARD(it); }

  // The engine-change route: the dock assists with engine changes using the governance words
  // the intents card publishes, opens the definition's own card when the question names one,
  // and never writes anything itself.
  { const it = tryIt("engineChange", q, wst); if (it && rxA(it, q)) {
    const defsN = (E.ctl && E.ctl.defs) || [];
    const hitD = defsN.filter((x) => String(x.name || "").toLowerCase().split(/[^a-z0-9]+/).filter((w) => w.length > 3).some((w) => q.includes(w)))[0] || null;
    return hitD ? CARD(it, { name: hitD.name, version: hitD.version, id: hitD.id }, "def") : CARD(it, {}, "any");
  } }

  { const it = tryIt("help", q, wst); if (it && rxA(it, q)) {
    if (HEAD.ae == null) return CARD(it, {}, "none");
    return CARD(it, { claims: N0(HEAD.claims), expected: N1(HEAD.expected), ae: HEAD.ae });
  } }

  { const it = tryIt("whatAmI", q, wst); if (it && rxA(it, q)) {
    const name = (STORY_FRAME[qFrame] || [])[0] || "the study";
    return CARD(it, { frameName: name, context: contextLine(tab, hash, E.fams, E.counts) });
  } }

  // The study's headline answer, quoted from the exported headline — the same bytes the
  // frames print, never a second calculation.
  { const it = tryIt("overall", q, wst); if (it && rxA(it, q) && HEAD.ae != null) {
    return CARD(it, { window: HEAD.window, claims: N0(HEAD.claims), expected: N1(HEAD.expected), ae: HEAD.ae });
  } }

  // By benefit: a year in the question picks that benefit's published year row; otherwise
  // the whole-book row of each benefit answers.
  { const it = tryIt("benefit", q, wst); if (it && rxA(it, q)) {
    const bKey = (HEAD.benefits || []).filter((b) => q.includes(String(b).toLowerCase()))[0] || null;
    const yHit = (q.match(/20[12]\d/) || [])[0] || null;
    if (bKey && yHit) {
      const row = (F.byYear || []).find((r) => r[0] === bKey && String(r[1]) === yHit) || null;
      if (row) return CARD(it, { year: yHit, benefit: bKey, actual: N0(row[3]), expected: N1(row[4]), ae: row[5] }, "year");
      return CARD(it, { benefit: bKey, year: yHit }, "yearMissing");
    }
    const a = {}; let full = (HEAD.benefits || []).length > 0;
    (HEAD.benefits || []).forEach((b) => { const v = aeOf(b); a["ae_" + String(b).toLowerCase()] = AE4(v); if (v == null) full = false; });
    if (full) return CARD(it, a);
  } }

  { const it = tryIt("trend", q, wst); if (it && rxA(it, q)) return CARD(it); }

  { const it = tryIt("significance", q, wst); if (it && rxA(it, q) && Z.note) {
    return CARD(it, { zNote: Z.note, tests: Z.n_tests, sure: E.survSure, surv: E.surv.length });
  } }

  { const it = tryIt("definition", q, wst); if (it && rxA(it, q)) return CARD(it); }

  // "where do I re-cut the data?" is answerable from the deck itself — the bench frame is
  // published on the study's frame card; naming its position comes from that card, not here.
  { const it = tryIt("cut", q, wst); if (it && rxA(it, q)) {
    return CARD(it, { benchFrame: ASK_FRAME_POS["graphs"] || ASK_FRAME_POS["pivot"] || "?" });
  } }

  // The tie is the study's claim: quote the exported tally, count and all.
  { const it = tryIt("checks", q, wst); if (it && rxA(it, q)) {
    const M = E.meta || {};
    if (M.checks_passed == null || M.checks_total == null) return CARD(it, {}, "none");
    return CARD(it, { passed: M.checks_passed, total: M.checks_total });
  } }

  // Nothing matched. The shrug, the "I know" list and the fallback chip source are the voice
  // card's words; the chips offered are whatever the study's guide exported.
  return { md: TMPL(ASK_VOICE.shrug || "", { knowsBit: ASK_KNOWS.length ? TMPL(ASK_VOICE.knowsBit || "", { knows: joinWords(ASK_KNOWS) }) : "" }),
    src: ASK_VOICE.src_fallback || "live view state (URL)",
    chips: (ASK_CHIPS.length ? ASK_CHIPS : (ASK_SUGGEST[qFrame] || []).slice(0, 4)).map((qq) => ({ t: qq })) };
}
Object.assign(H, { answer });
