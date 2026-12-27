/**
 * assistant_contract — the study's assistant boots against a real host and an honest promise list.
 *
 * The dock (react_port/src/ui/ask.jsx) reaches the study's assistant through one host object:
 * mkH() publishes fallbacks, and each .js card booted from the bundle adds its own names on top.
 * A name the dock reaches for that nothing publishes is a ReferenceError in front of a reader
 * (the `tabLabels` incident), and a card that free-names a word nothing before it published
 * fails only when that code path runs — in the browser, at the worst moment.
 *
 * This gate boots every assistant card the way the app does — with(H) over the host, in the
 * order the cards declare — and refuses, by name:
 *   1. a card that does not parse, or that throws while it boots;
 *   2. a card that free-names an identifier nothing before it published (the order law: a card
 *      may use the host, its own declarations, and what earlier cards exported — never a later card);
 *   3. a name the dock reaches for (`AI.x` / `_H.x`) that no boot published;
 *   4. a card that implicitly creates a global (sloppy assignment to an undeclared name).
 *
 * Run: python scripts/assistant_contract.py   (this file is its harness)
 */
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const acorn = require("../react_port/node_modules/acorn/dist/acorn.js");
const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..");

const BUILTINS = new Set([
  "Object", "Array", "JSON", "Math", "String", "Number", "Boolean", "RegExp", "Date", "Intl",
  "Error", "TypeError", "RangeError", "SyntaxError", "Promise", "Symbol", "Set", "Map",
  "WeakMap", "WeakSet", "Proxy", "Reflect", "Infinity", "NaN", "undefined", "arguments",
  "encodeURIComponent", "decodeURIComponent", "encodeURI", "decodeURI", "parseInt", "parseFloat",
  "isNaN", "isFinite", "console", "setTimeout", "clearTimeout", "setInterval", "clearInterval",
  "queueMicrotask", "structuredClone", "fetch", "AbortController", "AbortSignal", "Response",
  "Request", "Headers", "FormData", "Blob", "URL", "URLSearchParams", "TextEncoder",
  "TextDecoder", "localStorage", "sessionStorage", "window", "document", "navigator",
  "location", "history", "crypto", "btoa", "atob", "globalThis", "Function",
]);

const bad = [];
const fail = (msg) => bad.push(msg);

// ---- the dock source ----
const dockSrc = readFileSync(path.join(ROOT, "react_port/src/ui/ask.jsx"), "utf8");

// ---- host: parse mkH() out of the dock so the contract host IS the app's real host ----
function hostKeys() {
  const start = dockSrc.indexOf("const mkH = () => ({");
  if (start < 0) throw new Error("ask.jsx no longer opens with `const mkH = () => ({` — update the contract harness");
  const i = dockSrc.indexOf("({", start) + 1;
  let depth = 0, q = null;
  for (let j = i; j < dockSrc.length; j++) {
    const c = dockSrc[j];
    if (q) { if (c === "\\") j++; else if (c === q) q = null; continue; }
    if (c === '"' || c === "'" || c === "`") { q = c; continue; }
    if (c === "(" || c === "{") depth++;
    else if (c === ")" || c === "}") { depth--; if (depth === 0) return literalKeys(dockSrc.slice(i, j + 1)); }
  }
  throw new Error("mkH literal not closed — update the contract harness");
}
function literalKeys(objText) {
  const prog = acorn.parse("(" + objText + ")", { ecmaVersion: 2022 });
  const node = prog.body[0].expression;
  if (node.type !== "ObjectExpression") throw new Error("mkH is not an object literal any more");
  const out = {};
  for (const p of node.properties) {
    if (p.type !== "Property") continue;
    const key = p.key.type === "Identifier" ? p.key.name : String(p.key.value);
    const v = p.value.type;
    out[key] = (v === "ArrowFunctionExpression" || v === "FunctionExpression"
                || v === "ObjectExpression" || v === "ArrayExpression")
      ? (() => undefined)
      : (p.value.type === "Literal" ? p.value.value : (() => undefined));
  }
  return out;
}

// ---- AST helpers ----
function walk(node, visit) {
  if (!node || typeof node !== "object") return;
  if (Array.isArray(node)) { for (const n of node) walk(n, visit); return; }
  if (node.type) visit(node);
  for (const k of Object.keys(node)) {
    if (k === "type" || k === "loc" || k === "start" || k === "end") continue;
    walk(node[k], visit);
  }
}
function namesOf(code) {
  const tree = acorn.parse(code, { ecmaVersion: 2022 });
  const boundNodes = new Set(), skipNodes = new Set(), implicitNodes = new Set();
  const bindInto = (pat) => {
    if (!pat) return;
    if (pat.type === "Identifier") { boundNodes.add(pat); return; }
    if (pat.type === "ObjectPattern") { for (const p of pat.properties) bindInto(p.type === "RestElement" ? p.argument : (p.value || p.key)); return; }
    if (pat.type === "ArrayPattern") { for (const e of pat.elements) bindInto(e); return; }
    if (pat.type === "RestElement") { bindInto(pat.argument); return; }
    if (pat.type === "AssignmentPattern") { bindInto(pat.left); return; }
  };
  walk(tree, (n) => {
    if (n.type === "VariableDeclarator") bindInto(n.id);
    if (n.type === "FunctionDeclaration" && n.id) boundNodes.add(n.id);
    if (n.type === "FunctionDeclaration" || n.type === "FunctionExpression" || n.type === "ArrowFunctionExpression")
      for (const p of n.params) bindInto(p);
    if (n.type === "CatchClause" && n.param) bindInto(n.param);
    if (n.type === "MemberExpression" && !n.computed && n.property.type === "Identifier") skipNodes.add(n.property);
    if (n.type === "Property" && !n.computed && !n.shorthand && n.key.type === "Identifier") skipNodes.add(n.key);
    if ((n.type === "LabeledStatement" || n.type === "BreakStatement" || n.type === "ContinueStatement") && n.label) skipNodes.add(n.label);
    if (n.type === "AssignmentExpression" && n.left.type === "Identifier") implicitNodes.add(n.left);
  });
  for (const b of boundNodes) skipNodes.add(b);
  const boundNames = new Set([...boundNodes].map((n) => n.name));
  const refs = new Set();
  walk(tree, (n) => { if (n.type === "Identifier" && !skipNodes.has(n)) refs.add(n.name); });
  const leaks = [...new Set([...implicitNodes].filter((id) => !boundNames.has(id.name)).map((id) => id.name))];
  return { boundNames, refs, leaks };
}

// ---- boot exactly like the dock does ----
const control = JSON.parse(readFileSync(path.join(ROOT, "react_port/sample/control.json"), "utf8"));
const ai = (control.ai || []).slice().sort((a, b) => (a.boot || 0) - (b.boot || 0));
if (!ai.length) fail("control.json publishes no assistant cards — the dock would only speak the shrug");

const host = hostKeys();
const hostNames = new Set(Object.keys(host));
const Hobj = { ...host };
// what the study's own cards actually published (Object.assign goes through [[Set]]): a dock
// name covered only by a host fallback is the silent-shrug failure the contract exists to stop
const cardPublished = new Set();
const Hproxy = new Proxy(Hobj, { set(t, k, v) { if (typeof k === "string") cardPublished.add(k); t[k] = v; return true; } });

for (const m of ai) {
  let info;
  try { info = namesOf(m.code); }
  catch (e) { fail(`assistant card ${m.id} does not parse: ${String(e.message).slice(0, 90)}`); continue; }
  const allowed = new Set([...BUILTINS, ...hostNames, ...Object.keys(Hobj), "H"]);
  const free = [...info.refs].filter((n) => !allowed.has(n) && !info.boundNames.has(n)).sort();
  if (free.length) fail(`assistant card ${m.id} free-names ${free.join(", ")} — nothing before it (host or earlier card) publishes those words`);
  const leak = info.leaks.filter((n) => !allowed.has(n)).sort();
  if (leak.length) fail(`assistant card ${m.id} assigns undeclared names ${leak.join(", ")} — a card publishes only through Object.assign(H, …)`);
  try { new Function("H", "with(H){\n" + m.code + "\n}")(Hproxy); }
  catch (e) { fail(`assistant card ${m.id} throws while booting: ${String(e.message).slice(0, 120)}`); }
}

// ---- the dock's promise list: every name it reaches for must exist after boot ----
const want = new Set([
  ...[...dockSrc.matchAll(/\bAI\.([A-Za-z_$][\w$]*)/g)].map((m) => m[1]),
  ...[...dockSrc.matchAll(/\b_H\.([A-Za-z_$][\w$]*)/g)].map((m) => m[1]),
]);
const missing = [...want].filter((n) => !(n in Hobj)).sort();
if (missing.length) fail(`the dock reaches for ${missing.join(", ")} and nothing published it — ReferenceError at render time`);
const onlyFallback = ["answer", "llmAsk", "figPack", "buildE", "applyAskGuide", "frameOf"]
  .filter((n) => n in Hobj && !cardPublished.has(n));
if (onlyFallback.length) fail(`the study's cards do not publish ${onlyFallback.join(", ")} — the dock would silently speak the host fallback (shrug) instead of this study's assistant`);
const notFn = ["answer", "llmAsk", "applyAskGuide", "buildE", "figPack", "frameOf"]
  .filter((n) => n in Hobj && typeof Hobj[n] !== "function");
if (notFn.length) fail(`assistant names must be callable: ${notFn.join(", ")}`);

if (bad.length) {
  for (const b of bad) console.log("FAIL " + b);
  console.log(`assistant_contract: ${bad.length} problem(s) — the assistant may not ship like this`);
  process.exit(1);
}
console.log(`assistant_contract: OK — ${ai.length} cards boot in order, ${cardPublished.size} names published by study code, dock reaches ${want.size} names, all real`);
