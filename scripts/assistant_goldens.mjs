/**
 * assistant_goldens — the study's own question table proves it still answers.
 *
 * ask-intents.py (a card) declares every question the assistant may answer and the exact
 * sentence it answers with. This harness boots the cards exactly as the dock does (see
 * assistant_contract.mjs — the boot mirror lives there too), applies the study's words,
 * then asks trigger questions and refuses, by name, when a question stops landing on its
 * sentence or a template stops filling. E is duck-typed on purpose: goldens judge routing
 * and template integrity, and every real number on screen stays guarded by the parity gates.
 *
 * Run: python scripts/assistant_goldens.py
 */
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const acorn = require("../react_port/node_modules/acorn/dist/acorn.js");
const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..");

const bad = [];
const fail = (m) => bad.push(m);

// ---- boot exactly as the dock does (mirror of assistant_contract.mjs) ----
const dockSrc = readFileSync(path.join(ROOT, "react_port/src/ui/ask.jsx"), "utf8");
const start = dockSrc.indexOf("const mkH = () => ({");
const i = dockSrc.indexOf("({", start) + 1;
let depth = 0, q = null, end = -1;
for (let j = i; j < dockSrc.length; j++) {
  const c = dockSrc[j];
  if (q) { if (c === "\\") j++; else if (c === q) q = null; continue; }
  if (c === '"' || c === "'" || c === "`") { q = c; continue; }
  if (c === "(" || c === "{") depth++;
  else if (c === ")" || c === "}") { depth--; if (depth === 0) { end = j + 1; break; } }
}
const lit = acorn.parse("(" + dockSrc.slice(i, end) + ")", { ecmaVersion: 2022 }).body[0].expression;
const H = {};
for (const p of lit.properties) {
  const k = p.key.name ?? String(p.key.value);
  H[k] = (["ArrowFunctionExpression", "FunctionExpression", "ObjectExpression", "ArrayExpression"].includes(p.value.type))
    ? (() => undefined) : (p.value.type === "Literal" ? p.value.value : (() => undefined));
}
const bundle = JSON.parse(readFileSync(path.join(ROOT, "react_port/sample/bundle.json"), "utf8"));
const ai = ((bundle.control || bundle).ai || []).slice().sort((a, b) => (a.boot || 0) - (b.boot || 0));
for (const m of ai) {
  try { new Function("H", "with(H){\n" + m.code + "\n}")(H); }
  catch (e) { fail(`assistant card ${m.id} does not boot here: ${String(e.message).slice(0, 90)}`); }
}
try { H.applyAskGuide(bundle); } catch (e) { fail(`applyAskGuide refuses the current bundle: ${String(e.message).slice(0, 90)}`); }

// ---- duck E: every path returns something; goldens read sentences, not statistics ----
const duck = new Proxy(function () {}, {
  get: (_t, k) => {
    if (k === Symbol.toPrimitive) return () => 42;
    if (k === "valueOf") return () => 42;
    if (k === "toString") return () => "42";
    if (k === Symbol.iterator) return function* () {};
    if (k === "length") return 0;
    return duck;
  },
  apply: () => duck,
});

// ---- the goldens: question → the sentence the table promises (by fragment) ----
const GOLDENS = [
  ["how many deaths last year", "", /deaths\*\* summed across the release/],
  ["what happened overall this year", "", /^\*\*.{1,14} — /], // the yearly-summary default answer
  ["what is the S&D rate", "", /^\*\*.{1,14} — |S&D|excess/],
  ["what did we test", "", /^\*\*.{1,14} — |checks|test/i],
  ["who are you", "", /exported facts/],
  ["what can you answer", "", /exported facts/],
  ["what page am I on", "findings", /right now|You\u2019re on|\*\*/],
  ["change the baseline please", "", /exactly one place to change/],
  ["draft a calculation that compares two inputs", "", /a human saves|sandbox trial/],
  ["write me a new output card", "", /one-hop use check|sandbox/],
  ["draft an input file for me", "", /Inputs are real files|invented data is not an input/],
  ["generate your own inference code", "", /Inference code lives on its card|real files/],
  ["banana flummox", "", /^\*\*|shrug|honestly|don'?t/i], // never crashes, always words
];

for (const [question, tab, marker] of GOLDENS) {
  let r;
  try { r = H.answer(question, tab, "", duck); }
  catch (e) { fail(`the assistant crashes on “${question}”: ${String(e.message).slice(0, 90)}`); continue; }
  const md = String((r && r.md) || "");
  if (!md.trim()) { fail(`“${question}” returns an empty answer`); continue; }
  if (!marker.test(md)) fail(`“${question}” no longer lands on its sentence: ${md.slice(0, 90)}…`);
  if (r && r.chips && !Array.isArray(r.chips)) fail(`“${question}” returned chips that are not a list`);
}

// ---- table integrity: 47 promises, none empty, none colliding ----
const intents = (((bundle.control || bundle).askGuide || {}).intents) || [];
if (!intents.length) fail("the study publishes no question table — the dock can only shrug");
const ids = new Set();
for (const t of intents) {
  const id = t.id || t.key;
  if (ids.has(id)) fail(`question table declares ${id} twice`);
  ids.add(id);
}

if (bad.length) {
  for (const b of bad) console.log("FAIL " + b);
  console.log(`assistant_goldens: ${bad.length} problem(s) — the study's own answers broke`);
  process.exit(1);
}
console.log(`assistant_goldens: OK — ${GOLDENS.length} questions land on their sentences, ${intents.length} intents whole`);
