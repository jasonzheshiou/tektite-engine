/* --card--
{
  "name": "the grounding pack",
  "plain": "the numbers a model may quote, packed from this build’s exported facts before the question is asked — current view, latest-year totals, inference counts, the local answer; anything outside the pack may not be spoken",
  "uses": [
    "ai-kit",
    "ask-voice",
    "fp-pooled",
    "verification"
  ],
  "exempt": "it assembles exported figures into one block for the model; it works out nothing of its own",
  "boot": 15
}
--card-- */
// Grounding pack (EID's figures-block rule): the model may explain, never invent —
// every number it may quote is already in this block, computed from the exported cubes.
function figPack(tab, hash, E, local) {
  const PV = ASK_VOICE;
  const L = [
    TMPL(PV.pack_view || "CURRENT VIEW: {context}", { context: contextLine(tab, hash, E.fams, E.counts) }),
    TMPL(PV.pack_year || "", { year: E.LY, excess: Math.round(E.sumC(E.LY, "All Deaths", "excess")), deaths: Math.round(E.sumC(E.LY, "All Deaths", "deaths")), sdr: E.sdr(E.LY) || "n/a" }),
    TMPL(PV.pack_inference || "", { surv: E.surv.length, tests: E.tests.length, alpha: fmtAlpha(E.bonf), sure: E.survSure, borderline: E.surv.length - E.survSure }),
  ];
  if (local) L.push(TMPL(PV.pack_fact || "", { md: local.md.replace(/[*`⤷]/g, "") }));
  return L.filter(Boolean).join("\n");
}
// The study names itself on its own card; the dock only ever adds its own behavioural rules.
const SYS_RULES = () => TMPL(ASK_VOICE.system || "You are the AI Assistant inside {study}.", { study: askIdentity || "this study" });
Object.assign(H, { figPack, SYS_RULES });
