/* --card--
{
  "name": "the pivot lab code",
  "plain": "the reader's free re-cut: rows × cols × filter × measure over the exported fact cubes — pure client-side re-shaping of bytes the engine published, bound to them by the cell audit (D-187, D-917)",
  "uses": [
    "fp-pooled",
    "fp-by_year"
  ],
  "exempt": "it places and re-cuts exported facts; every statistic it can show was computed in python and travels whole in the bundle",
  "lane": "pivots"
}
--card-- */
// engine/pivots/pivot-lab.jsx — free pivot lab: Excel-style rows × cols × filter × measure over
// the exported fact cubes. Pure client-side group-by; every cell recomputed from
// the same exported facts the Engine ran. Honest by construction: a cube can only
// be re-cut along the fields its export carries — the field list says exactly that.
import React, { useEffect, useMemo, useRef, useState } from "react";
import { gridY, axisBase, xLabels, spread } from "../../react_port/src/ui/chartkit.jsx";
import { valEq, engineJump } from "../../react_port/src/ui/common.jsx";

// A field's key is what the cube calls it; this is what a reader calls it. Keys stay untouched -
// the link, the saved view and the drag zones all speak the key; only the printed word changes.
const FIELD_LABEL = { benefit: "benefit", cut: "cut", level: "level", year: "claim year", ae: "actual ÷ expected (A/E)" };
export const fieldLabel = (k) => FIELD_LABEL[k] || String(k).replace(/_/g, " ");
const AE_MEAS = "ae";   // the engine-exported actual ÷ expected column, not a browser-derived rate
const isAEMeasure = (m) => m === AE_MEAS;

const CUBES = {
  pooled: { name: "pooled answers · benefit × cut × level", job: "job:fp-pooled", hint: "the published cells of the whole window — person-years, actual and expected claims, and the engine’s actual ÷ expected (A/E) per benefit, level and cut: age band, gender, smoker status, channel, state, year and more. The cuts overlap: each cut covers the whole book on its own, so every cut column agrees to the same line — compare inside one cut, don't add across cuts", dims: ["benefit", "cut", "level"], meas: ["person-years", "actual claims", "expected claims", AE_MEAS], agg: "sum" },
  byYear: { name: "by claim year · benefit × year", job: "job:fp-by_year", hint: "the yearly lines the Findings frame draws — person-years, actual and expected claims, and the engine’s actual ÷ expected (A/E) per benefit and claim year, every figure computed in python and travelling whole", dims: ["benefit", "year"], meas: ["person-years", "actual claims", "expected claims", AE_MEAS], agg: "sum" },
};

export const cubeInfo = (id) => { const c = CUBES[id] || CUBES.pooled; return { name: c.name, dims: c.dims || [], meas: c.meas || [] }; };

export function buildCube(id, f) {
  if (!f || !id) return null;
  if (id === "pooled") {
    const rows = (f.pooled || []).map(([benefit, cut, level, py, actual, expected, ae]) => (
      { benefit, cut, level, "person-years": Number(py), "actual claims": Number(actual), "expected claims": Number(expected), ae: ae == null || ae === "" ? null : Number(ae) }));
    if (!rows.length) return null;
    return { fields: { benefit: [...new Set(rows.map((r) => r.benefit))], cut: [...new Set(rows.map((r) => r.cut))], level: [...new Set(rows.map((r) => r.level))] }, rows };
  }
  if (id === "byYear") {
    const rows = (f.byYear || []).map(([benefit, year, py, actual, expected, ae]) => (
      { benefit, year, "person-years": Number(py), "actual claims": Number(actual), "expected claims": Number(expected), ae: ae == null || ae === "" ? null : Number(ae) }));
    if (!rows.length) return null;
    return { fields: { benefit: [...new Set(rows.map((r) => r.benefit))], year: [...new Set(rows.map((r) => r.year))].sort() }, rows };
  }
  return null;
}

export const ROUND_HEAD = "Totals are added from the full figures";
export const ROUND_EXPLAIN = "every cell on screen is rounded for reading, so a row or column can come out slightly different from the sum of the cells beside it — that difference is rounding, not a missing or double-counted row";

export const DASH_HEAD = "A dash means the study publishes no number for that cell";
export const DASH_EXPLAIN = "it is not a zero and not a mistake in this app\u2019s arithmetic — for example an empty re-cut sums to nothing, and a cell the study did not publish stays blank, never a guessed value";

const fmtN = (v, meas) => v == null ? "—" : meas === AE_MEAS ? Number(v.toFixed(4)).toLocaleString() : meas === "person-years" || meas === "expected claims" ? Number(v.toFixed(1)).toLocaleString(undefined, { minimumFractionDigits: 1 }) : meas === "actual claims" ? Math.round(v).toLocaleString() : String(v);
const COLORS = ["var(--amber)", "var(--blue)", "var(--violet)", "var(--green)", "var(--faint)", "#7fd1c1", "#d98fae", "#9ab8e0"];

const unreadTokens = (h) => {
  const src = h || (typeof window !== "undefined" && window.location.hash) || "";
  const qi = src.indexOf("?"); if (qi < 0) return [];
  const q = new URLSearchParams(src.slice(qi + 1));
  // Inside the story, f= is the frame number, never a filter token: reading it as one made
  // "?f=6" a filter the page "could not read", a statement about a link that said no such thing (D-532).
  const inStory = src.slice(0, qi).indexOf("story") >= 0;
  const ftok = q.get("pf") || (inStory ? "" : q.get("f") || "");
  return ftok.split("|").map((t) => t.trim()).filter((t) => t && t.indexOf("=") < 0);
};

// The bytes the reader actually arrived with. The bench normalises its own URL a beat after
// mount, so anything read from location.hash later has already lost what the link said.
const ARRIVAL = (typeof window !== "undefined" && window.location.hash) || "";
const arrivalBad = () => {
  return unreadTokens(ARRIVAL);
};

const parseQS = () => {
  const h = window.location.hash || ""; const qi = h.indexOf("?");
  if (qi < 0) return null;
  const q = new URLSearchParams(h.slice(qi + 1));
  if (!q.get("cube")) return null;
  const inStory = h.slice(0, qi).indexOf("story") >= 0;
  return { cube: CUBES[q.get("cube")] ? q.get("cube") : "pooled", rows: (q.get("rows") || "").split(",").filter(Boolean), cols: (q.get("cols") || "").split(",").filter(Boolean),
    meas: q.get("meas") || undefined, agg: q.get("agg") || undefined, mode: q.get("mode") || "raw", chart: q.get("chart") || "table",
    // `pf=` is the filter token a story-frame link writes. Inside the story the frame number lives in
    // `f=`, so reading `f` there turned "?f=6" into an invented filter the link never carried (D-532):
    // `f=` is only a filter token on the standalone Pivot route. A keyless token is no filter at all.
    filter: (() => { const ftok = q.get("pf") || (inStory ? "" : q.get("f") || ""); return Object.fromEntries(ftok.split("|").map((kv) => { const i = kv.indexOf("="); return i < 0 ? null : [kv.slice(0, i), kv.slice(i + 1)]; }).filter((kv) => kv && kv[0])); })(),
    badFilter: (() => { const ftok = q.get("pf") || (inStory ? "" : q.get("f") || ""); return ftok.split("|").map((t) => t.trim()).filter((t) => t && t.indexOf("=") < 0); })(),
    // Excel label sort deep-link (rows and columns fields share one param): zsort=cause:desc,year:desc — malformed pairs ignored (absence of a field = ascending default)
    zsort: Object.fromEntries((q.get("zsort") || "").split(",").map((p) => { const i = p.indexOf(":"); return i < 0 ? null : [p.slice(0, i), p.slice(i + 1)]; }).filter((p) => p && p[0] && p[1] === "desc")),
    // Excel Sort Largest→Smallest deep-link (value sort on Rows labels): vsort=cause:desc or vsort=deaths:asc —
    // key is a Rows-field token (Excel's per-level control) or the first Σ Values field token (what the Rows pill writes);
    // both params coexist; malformed pairs ignored (absence = today's label order).
    vsort: Object.fromEntries((q.get("vsort") || "").split(",").map((p) => { const i = p.indexOf(":"); return i < 0 ? null : [p.slice(0, i), p.slice(i + 1)]; }).filter((p) => p && p[0] && (p[1] === "desc" || p[1] === "asc"))),
    // Excel Show Values As deep-link: "pctG+pctR" positionally aligned with meas= on "+" (like agg=); raw string,
    // validated per token at the vals initializer — absent = every field "none" = legacy render.
    vas: q.get("vas") || "",
    // Excel Value Field Settings custom name deep-link: "Total deaths+" aligned with meas= on "+" (URLSearchParams
    // decodes %20/+, so labels keep spaces) — absent/empty = auto "Sum of X" label = legacy render.
    vlab: q.get("vlab") || "",
    // Excel Group Selection deep-link: JSON array [{f,n,m:[…]}] percent-encoded by URLSearchParams, so cause names
    // with spaces/parens/quotes round-trip exactly (JSON escaping covers the delimiters themselves). OMITTED entirely
    // when no groups — absent = byte-identical legacy render. f is ALWAYS the base field name (B() convention):
    // a dup instance "cause2" reads the same groups as "cause" — one grouping law per field, Excel's own model.
    grp: safeGrp(q.get("grp")) };
};
const safeGrp = (s) => { try { const a = JSON.parse(s || "[]"); return Array.isArray(a) ? a.filter((g) => g && typeof g.f === "string" && typeof g.n === "string" && Array.isArray(g.m)) : []; } catch { return []; } };

const EXAMPLES = [
  { name: "answers · benefit × cut", cube: "pooled", rows: ["benefit"], cols: ["cut"], meas: "expected claims", agg: "sum", mode: "raw", chart: "table", filter: {} },
  { name: "actual claims · year × benefit", cube: "byYear", rows: ["year"], cols: ["benefit"], meas: "actual claims", agg: "sum", mode: "raw", chart: "lines", filter: {} },
  { name: "expected claims · year × benefit", cube: "byYear", rows: ["year"], cols: ["benefit"], meas: "expected claims", agg: "sum", mode: "raw", chart: "lines", filter: {} },
  { name: "person-years · level × cut", cube: "pooled", rows: ["level"], cols: ["cut"], meas: "person-years", agg: "sum", mode: "raw", chart: "bars", filter: {} },
  { name: "actual ÷ expected · benefit × year", cube: "byYear", rows: ["benefit"], cols: ["year"], meas: AE_MEAS, agg: "sum", mode: "raw", chart: "lines", filter: {} },
  { name: "exposure by claim year", cube: "byYear", rows: ["year"], cols: [], meas: "person-years", agg: "sum", mode: "raw", chart: "bars", filter: {} },
];

const AGGL = (a) => ({ sum: "Sum", mean: "Mean", median: "Median", min: "Min", max: "Max" }[a] || a);
// The bench's foldings, in one map so the screen, the exported table and the report share a
// single implementation (D-107): adding, averaging, counting or taking extremes of exported
// rows is display of the engine's own figures — never a new statistic.
const AGGS = { sum: (a) => a.reduce((x, y) => x + y, 0), mean: (a) => a.reduce((x, y) => x + y, 0) / a.length, count: (a) => a.length, max: (a) => Math.max(...a), min: (a) => Math.min(...a) };

// The bench renders through AGGS; the plain-text report recuts through THIS function, so a cut
// added to a report carries its actual rows and can never disagree with the screen (D-107).
// Same cube builder, same grouping remap, same leave-the-total-out law (D-118) — one implementation.
// recut — the report's view of a stored cut. It no longer computes anything: it maps the
// stored spec onto pivotCompute, so the exported table is literally the table on the bench.
export function recut(f, spec) {
  if (!f || !spec || !spec.cube) return null;
  const meas = String(spec.meas || "person-years").split("+").filter(Boolean);
  const agg = String(spec.agg || "sum").split("+");
  const vas = String(spec.vas || "none").split("+");
  const vlab = String(spec.vlab || "").split("+");
  const vals = meas.map((m, i) => ({ m, a: isAEMeasure(m) ? "sum" : (AGGS[agg[i]] ? agg[i] : "sum"), s: isAEMeasure(m) ? null : (vas[i] && vas[i] !== "none" ? vas[i] : null), l: vlab[i] || "" }));
  const P = pivotCompute(f, { cube: spec.cube, rows: (spec.rows || []).map(String), cols: (spec.cols || []).map(String),
    vals, mode: spec.mode || "raw", filter: spec.filter || {}, zsort: spec.zsort || {}, vsort: spec.vsort || {}, groups: Array.isArray(spec.groups) ? spec.groups : (Array.isArray(spec.grp) ? spec.grp : []) });
  if (!P || !P.mats || !P.mats.length) return null;
  const z = P.mats[0], ri = new Map(P.rk.map((k, i) => [k, i])), ci = new Map(P.ck.map((k, j) => [k, j]));
  return { cube: spec.cube, cubeName: CUBES[spec.cube] ? CUBES[spec.cube].name : spec.cube, meas: meas[0], agg: vals[0].a,
    rows: (spec.rows || []).map(String), cols: (spec.cols || []).map(String),
    rowKeys: P.rk, colKeys: P.ck,
    cell: (a, b) => z.m[ri.get(a)][ci.get(b)], rowTotal: (a) => z.rowT[ri.get(a)], colTotal: (b) => z.colT[ci.get(b)],
    grand: (spec.mode === "ae" || isAEMeasure(meas[0])) && z.grandAE != null ? z.grandAE : P.grand, n: P.n, leftTotalOut: P.leftTotalOut, allCauseLine: P.allCauseLine, misses: P.misses || [] };
}
// Excel "Show Values As" (per Σ Values field). Hash token is `vas=`, positionally aligned with `meas=` on "+"
// exactly like agg=; all tokens "none" ⇒ the param is OMITTED, so an old hash renders byte-identically.
const VASN = { pctG: "% of grand total", pctC: "% of column", pctR: "% of row", run: "running total" };
const vasT = (t) => (t && t in VASN ? t : "none");

// A wide table inside a scrollable box gives no sign it scrolls — on a phone the extra
// columns simply do not exist as far as the reader can tell. This measures the box and
// only then says so: nothing is claimed about columns the reader cannot reach.
function TableScroll({ wide, children }) {
  const ref = useRef(null);
  const [more, setMore] = useState(false);
  useEffect(() => {
    const el = ref.current; if (!el) return;
    const check = () => setMore(el.scrollWidth - el.clientWidth > 24);
    check();
    const t = setTimeout(check, 400);
    window.addEventListener("resize", check);
    return () => { clearTimeout(t); window.removeEventListener("resize", check); };
  }, [wide]);
  return <div className="pv-tablewrap" ref={ref}>{children}
    {more && <p className="pv-swipe" role="note">↔ the table is wider than this screen — swipe it sideways to reach the rest of the columns</p>}
  </div>;
}
const loadSaved = () => { try { return JSON.parse(localStorage.getItem("om.pivotSaved") || "[]"); } catch { return []; } };

// A pivot cut, as data: what a saved view stores and what a host (the story flow) hands in
// to mount the bench at a given cut instead of reading it from the #/pivot hash.
export const specToBoot = (sp) => (sp ? {
  cube: sp.cube, rows: sp.rows, cols: sp.cols, meas: sp.meas, agg: sp.agg, vas: sp.vas, vlab: sp.vlab,
  mode: sp.mode, chart: sp.chart, filter: sp.filter || {}, zsort: sp.zsort || {}, vsort: sp.vsort || {}, grp: sp.groups || [],
  badFilter: sp.badFilter || [],
} : {});

// specToQS / urlSpec — one writer and one reader for a cut, so the dev bench's hash and a
// link handed over from the story frame are the same bytes. Before this the dev route
// inlined its own serialisation and the story frame could not write a cut at all.
export function specToQS(sp, opts) {
  const q = new URLSearchParams({ cube: sp.cube, rows: (sp.rows || []).join(","), cols: (sp.cols || []).join(","),
    meas: sp.meas || "", agg: sp.agg || "", mode: sp.mode || "raw", chart: sp.chart || "table" });
  const fk = Object.entries(sp.filter || {}).filter(([, v]) => v);
  if (fk.length) q.set((opts && opts.filterKey) || "f", fk.map(([k, v]) => `${k}=${v}`).join("|"));
  // A filter token this page cannot read must stay in the URL it arrived in. Rewriting the address
  // bar to drop it would leave the link looking clean while the table quietly ignored it (D-126).
  else { const carry = unreadTokens(); if (carry.length) q.set((opts && opts.filterKey) || "f", carry.join("|")); }
  const zs = Object.entries(sp.zsort || {}).filter(([, v]) => v === "desc");
  if (zs.length) q.set("zsort", zs.map(([k, v]) => `${k}:${v}`).join(",")); // only when set → old hash output untouched
  const vs = Object.entries(sp.vsort || {}).filter(([, v]) => v === "desc" || v === "asc");
  if (vs.length) q.set("vsort", vs.map(([k, v]) => `${k}:${v}`).join(",")); // Sort Largest→Smallest: only when set → old hash output untouched
  const vt = String(sp.vas || "").split("+");
  if (vt.some((t) => t && t !== "none")) q.set("vas", vt.join("+")); // Show Values As: aligned with meas on "+"; all-none ⇒ param OMITTED
  const lb = String(sp.vlab || "").split("+");
  if (lb.some((t) => t)) q.set("vlab", lb.join("+")); // Value Field Settings custom names: aligned with meas on "+"; all-blank ⇒ OMITTED
  const g = Array.isArray(sp.groups) ? sp.groups : [];
  if (g.length) q.set("grp", JSON.stringify(g)); // Group Selection: JSON; no groups ⇒ param OMITTED → old hashes byte-identical
  return q.toString();
}
export const urlSpec = () => { const b = parseQS(); if (!b) return null;
  return { cube: b.cube, rows: b.rows, cols: b.cols, meas: b.meas, agg: b.agg, vas: b.vas, vlab: b.vlab,
    mode: b.mode, chart: b.chart, filter: b.filter, zsort: b.zsort, vsort: b.vsort, groups: b.grp, badFilter: b.badFilter }; };

// embed = { init, onSpec }: mount at `init`, never touch the URL, and report every change
// back through onSpec so the host can store or add the cut. `init` alone (no onSpec) is a
// read-only bench, which is what the report renders a saved cut with.
// ─────────────────────────────────────────────────────────────────────────────
// pivotCompute — THE pivot. One implementation, shared by the bench on screen and
// by the plain-text report (round 49, D-161): before this, the report ran its own
// second pivot and the two disagreed on which rows counted, so the same cut printed
// 13 × 11 / 1542 on the bench and 13 × 10 / 1524 in the export.
export function pivotCompute(facts, cfg) {
  const C = cfg.C || buildCube(cfg.cube, facts);
  const rows = cfg.rows || [], cols = cfg.cols || [], vals = cfg.vals || [];
  const mode = cfg.mode || "raw", filter = cfg.filter || {}, zsort = cfg.zsort || {}, vsort = cfg.vsort || {};
  const groups = Array.isArray(cfg.groups) ? cfg.groups : [];
  const schema = CUBES[cfg.cube] || CUBES.pooled;  // an unknown cube in a shared link falls back, never blanks
  const B = (t) => { const s2 = String(t).replace(/\d+$/, ""); return schema && !schema.dims.includes(t) && schema.dims.includes(s2) ? s2 : t; };
  const GMAP = new Map(); for (const g of groups) for (const v of (g.m || [])) GMAP.set(g.f + "\u0000" + String(v), g.n);
  const RV = (r, tok) => { const b = B(tok), v = String(r[b]); const g = GMAP.get(b + "\u0000" + v); return g === undefined ? v : g; };
  if (!C || !vals.length) return null;
  // Every key below reads RV() — the group-remapped label (identity when no groups). That single switch is the whole
  // feature: filters see group names, row/col keys carry group names, subtotals collect members' facts, and the
  // Grand Total over the same fact set is unchanged by construction.
  // A filter may be spelled differently from the release's own value (cancer vs Cancer), but it may
  // never be silently unapplied: a token that matches nothing is named, not turned into a quiet zero
  // the reader could quote as a result (D-031, D-112).
  const eqv = valEq; // the app's one filter-value rule (D-635, D-637)
  // "!=keep" Excel semantics: a filter value starting with "!" drops that value instead of
  // keeping it — stacked share cuts need the whole-book row gone ("cut !Overall") or every
  // column double-counts the whole it is sharing out (D-118).
  const keepRow = (r) => Object.entries(filter).every(([k, v]) => !v || (v[0] === "!" ? !eqv(RV(r, k), v.slice(1)) : eqv(RV(r, k), v)));
  const data0 = C.rows.filter(keepRow);
  const misses = Object.entries(filter).filter(([k, v]) => v && !(v[0] === "!" ? C.rows.some((r) => !eqv(RV(r, k), v.slice(1))) : C.rows.some((r) => eqv(RV(r, k), v)))).map(([k, v]) => `${k}=${v}`);
  // the "Overall" cut sits beside the cuts that each cover the whole book, so SUMMING the
  // every death twice (round 26: a plain year cut printed 3,405,830 where the release says 1,702,921).
  // Under a sum, when both the total and its parts are in scope, the total is left out and the Grand
  // Total becomes the all-cause figure the reader means. Mean/median/max don't double-count, and a
  // filter on Cut = Overall leaves the whole-book line alone, so single-lens cuts still work.
  const partsPresent = data0.some((r) => RV(r, "cut") !== "Overall");
  const totalPresent = data0.some((r) => RV(r, "cut") === "Overall");
  const dropTotal = partsPresent && totalPresent && vals.some((v) => v.a === "sum");
  const data = dropTotal ? data0.filter((r) => RV(r, "cut") !== "Overall") : data0;
  // "actual \u00f7 expected (A/E)" — the bench's one ratio view. Every cell, subtotal, column/row total
  // and grand is the sum of actual claims OVER that grouping divided by the sum of expected claims:
  // two exported columns added under exactly the same laws as every other add-up. No ratio is ever
  // summed or averaged — the grouping changes the two operands, never the one division (owner 2026-12-20).
  const aeOn = mode === "ae";
  const sortK = (a, b) => (/^\d+$/.test(a) && /^\d+$/.test(b) ? +a - +b : String(a).localeCompare(String(b)));
  const rowKeys = new Set(), colKeys = new Set();
  for (const r of data) { rowKeys.add(rows.map((d) => RV(r, d)).join("\u00a6") || "—"); colKeys.add(cols.map((d) => RV(r, d)).join("\u00a6") || "all"); }
  // Excel Row Labels sort: per Rows level compare level i with sortK, flipped when zsort[rows[i]]==="desc".
  // Levels compare sequentially (NOT independently) so group contiguity holds; unequal-length keys (never in
  // practice — every key carries rows.length levels) fall back to the old plain sortK on the whole key.
  const cmpLevels = (a, b) => { const pa = a.split("\u00a6"), pb = b.split("\u00a6"), n = Math.min(pa.length, pb.length);
    for (let i = 0; i < n; i++) { const c = sortK(pa[i], pb[i]); if (c) return zsort[rows[i]] === "desc" ? -c : c; }
    return sortK(a, b); };
  // Excel Column Labels sort: same per-level comparator over the Columns levels. zsort is shared across both
  // zones and safe: the move rule makes a field token live in exactly one zone, so keys can never collide.
  // (Columns VALUE sort — Excel's value-sort on Column Labels — is out of scope here.)
  const cmpCols = (a, b) => { const pa = a.split("\u00a6"), pb = b.split("\u00a6"), n = Math.min(pa.length, pb.length);
    for (let i = 0; i < n; i++) { const c = sortK(pa[i], pb[i]); if (c) return zsort[cols[i]] === "desc" ? -c : c; }
    return sortK(a, b); };
  // ── raw facts per Σ Values field BEFORE the row display order is fixed (cell/group aggregates don't depend on it).
  // G = that value's grand total = the pctG denominator (grand total of the same measure, whichever rows/cols view).
  const base = vals.map((v) => {
    const cells = {}, rowVals = {}, colVals = {}, gcells = {}, gvals = {}, allVals = [];
    const ratioMeasure = isAEMeasure(v.m);
    // the two running sums behind A/E, collected per cell/key independent of which measure is chosen
    const ae = (aeOn || ratioMeasure) ? { cell: {}, row: {}, col: {}, g: {}, gc: {}, all: [0, 0] } : null;
    const accA = (mp, k, A, E) => { const p = mp[k] || [0, 0]; p[0] += A; p[1] += E; mp[k] = p; };
    for (const r of data) {
      const rk_ = rows.map((d) => RV(r, d)).join("\u00a6") || "—"; const ck_ = cols.map((d) => RV(r, d)).join("\u00a6") || "all";
      const parts = rows.map((d) => RV(r, d));
      if (ae) { const A = Number(r["actual claims"]), E = Number(r["expected claims"]);
        if (Number.isFinite(A) && Number.isFinite(E)) { accA(ae.cell, rk_ + "\u00a6" + ck_, A, E); accA(ae.row, rk_, A, E); accA(ae.col, ck_, A, E);
          ae.all[0] += A; ae.all[1] += E;
          for (let lvl = 0; lvl < parts.length; lvl++) { const gp = parts.slice(0, lvl + 1).join("\u00a6"); accA(ae.g, gp, A, E); accA(ae.gc, gp + "\u00a6" + ck_, A, E); } } }
      if (r[v.m] != null) {
        const x = Number(r[v.m]); allVals.push(x);
        (cells[rk_ + "\u00a6" + ck_] = cells[rk_ + "\u00a6" + ck_] || []).push(x);
        (rowVals[rk_] = rowVals[rk_] || []).push(x); (colVals[ck_] = colVals[ck_] || []).push(x);
        for (let lvl = 0; lvl < parts.length; lvl++) { const gp = parts.slice(0, lvl + 1).join("\u00a6");
          (gcells[gp + "\u00a6" + ck_] = gcells[gp + "\u00a6" + ck_] || []).push(x); (gvals[gp] = gvals[gp] || []).push(x); }
      }
    }
    const gm = {}, gtot = {};
    for (const [k, vv] of Object.entries(gcells)) gm[k] = AGGS[v.a](vv);
    for (const [k, vv] of Object.entries(gvals)) gtot[k] = AGGS[v.a](vv);
    if (ae) { for (const [k, p] of Object.entries(ae.gc)) gm[k] = p[1] ? p[0] / p[1] : null;
      for (const [k, p] of Object.entries(ae.g)) gtot[k] = p[1] ? p[0] / p[1] : null; }
    return { v, va: ratioMeasure ? "none" : vasT(v.s), cells, rowVals, colVals, gm, gtot,
      G: ratioMeasure && ae ? (ae.all[1] ? ae.all[0] / ae.all[1] : null) : AGGS[v.a](allVals), allVals, ae };
  });
  const ck = [...colKeys].sort(cmpCols);
  // Excel Sort Largest→Smallest: order Rows by the FIRST Σ Values field's group aggregate. Direction at level i:
  // a Rows-field key (vsort=cause:desc, Excel's per-level sort) wins; else the value-field key (vsort=deaths:desc,
  // what the Rows pill writes) applies; no key = today's label compare at that level. The per-level aggregate reuses
  // the EXACT collection the group subtotals use (gvals for vals[0]'s {m,agg}) — no new aggregation, equal to mats[0].gtot.
  // A level whose aggregate ties falls through to the next level and ultimately to cmpLevels' label compare; groups
  // stay contiguous because level i is compared before level i+1. vsort={} → vagg never built, cmpRows never used → byte-identical default.
  // Show Values As on vals[0]: the key is the TRANSFORMED display (Excel sorts what you see) — pctG rescales by the
  // grand total, pctC sums that group's % cells (per-column denominators differ, so order can differ from raw),
  // pctR is 100 everywhere (ties → label compare), run's final cumulative IS the subtotal (raw number). va=none
  // reproduces the legacy raw aggregate to the digit (gtot[k] ≡ old AGGS[v0.a](gv[k]) over identical multisets).
  const vagg = {};
  if (Object.keys(vsort).length) { const b0 = base[0];
    const colT0 = ck.map((c) => { const vs2 = b0.colVals[c]; return vs2 && vs2.length ? AGGS[b0.v.a](vs2) : null; });
    for (const [k, g] of Object.entries(b0.gtot)) vagg[k] = b0.va === "pctG" ? (b0.G ? g / b0.G * 100 : null)
      : b0.va === "pctC" ? ck.reduce((a2, c, j) => { const g2 = b0.gm[k + "\u00a6" + c]; return a2 + (g2 != null && colT0[j] ? g2 / colT0[j] * 100 : 0); }, 0)
        : b0.va === "pctR" ? 100 : mode === "ae" && b0.ae && b0.ae.g[k] && b0.ae.g[k][1] ? b0.ae.g[k][0] / b0.ae.g[k][1] : g; }
  const cmpRows = (a, b) => { const pa = a.split("\u00a6"), pb = b.split("\u00a6"), n = Math.min(pa.length, pb.length);
    for (let i = 0; i < n; i++) { const dir = vsort[rows[i]] || vsort[vals[0].m];
      if (dir) { const xa = vagg[pa.slice(0, i + 1).join("\u00a6")], xb = vagg[pb.slice(0, i + 1).join("\u00a6")];
        const na = xa == null ? -Infinity : xa, nb = xb == null ? -Infinity : xb; // missing aggregate = extreme (sorts last under desc)
        if (na !== nb) return dir === "desc" ? nb - na : na - nb; continue; } // tie → next level, ultimately label compare
      const c = sortK(pa[i], pb[i]); if (c) return zsort[rows[i]] === "desc" ? -c : c; }
    return sortK(a, b); };
  const rk = Object.keys(vsort).length ? [...rowKeys].sort(cmpRows) : [...rowKeys].sort(cmpLevels);
  // ── matrices, in the fixed display order; the Show Values As transform runs AFTER the sort so a running total
  // accumulates down the rows as displayed, within each OUTERMOST row group (no Rows field → the single row
  // accumulates across columns), and vsort compared what the reader sees.
  // Grand Total row/column cells under the % modes show 100% (Excel convention: the total of 100% is 100%);
  // under running total they show the RAW subtotal — a group's last cumulative IS its subtotal by construction,
  // so the honest total is the aggregate, not a meaningless sum of cumulations. Documented compromise.
  const mats = base.map((b0) => {
    const v = b0.v;
    let m = rk.map((r) => ck.map((c) => { const vs = b0.cells[r + "\u00a6" + c]; return vs ? AGGS[v.a](vs) : null; }));
    let rowT = rk.map((r) => b0.rowVals[r]?.length ? AGGS[v.a](b0.rowVals[r]) : null);
    const rowTRaw = rowT; // raw row subtotals — Excel's Grand Total column under % of column = row ÷ grand total
    let colT = ck.map((c) => b0.colVals[c]?.length ? AGGS[v.a](b0.colVals[c]) : null);
    const ratioOn = (mode === "ae" || isAEMeasure(v.m)) && b0.ae;
    if (b0.va === "none") {
      if (mode === "row%") m = m.map((r, i) => r.map((x) => (x != null && rowT[i] ? x / rowT[i] * 100 : null)));
      if (mode === "col%") m = m.map((r) => r.map((x, j) => (x != null && colT[j] ? x / colT[j] * 100 : null)));
      if (mode === "baseΔ%") m = m.map((r) => r.map((x) => (x != null && r[0] ? (x / r[0] - 1) * 100 : null)));
      // the ratio matrix: each cell is ITS two exported sums divided — the engine's own division done
      // on exported figures, not a re-derived rate and never a mean of the engine's ratios.
      if (ratioOn) { const RA = (p) => (p && p[1] ? p[0] / p[1] : null);
        m = rk.map((r) => ck.map((c) => RA(b0.ae.cell[r + "\u00a6" + c])));
        rowT = rk.map((r) => RA(b0.ae.row[r])); colT = ck.map((c) => RA(b0.ae.col[c])); }
    } else if (b0.va === "pctG") m = m.map((r) => r.map((x) => (x != null && b0.G ? x / b0.G * 100 : null)));
    else if (b0.va === "pctC") m = m.map((r) => r.map((x, j) => (x != null && colT[j] ? x / colT[j] * 100 : null)));
    else if (b0.va === "pctR") m = m.map((r, i) => r.map((x) => (x != null && rowT[i] ? x / rowT[i] * 100 : null)));
    else { let acc = 0, on = false, grp = null; // run — accumulate in display order, reset at each outermost group
      m = m.map((r, i) => { const g0 = String(rk[i]).split("\u00a6")[0]; if (g0 !== grp) { grp = g0; on = false; }
        return r.map((x) => { if (x == null) return null; acc = on ? acc + x : x; on = true; return acc; }); }); }
    // chart row series under the % modes = aggregate of the DISPLAYED cells (what you see plots); under running
    // total it stays the raw subtotal (last cumulative = subtotal), so hbar/pie match the table.
    if (b0.va !== "none" && b0.va !== "run") rowT = m.map((r) => { const nz = r.filter((x) => x != null); return nz.length ? AGGS[v.a](nz) : null; });
    return { v, m, rowT, rowTRaw, colT, gm: b0.gm, gtot: b0.gtot, allVals: b0.allVals, va: b0.va, G: b0.G,
      aeMode: ratioOn && b0.va === "none", grandAE: ratioOn && b0.ae.all[1] ? b0.ae.all[0] / b0.ae.all[1] : null };
  });
  const disp = []; let prev = [];
  rk.forEach((key, i) => {
    const parts = key.split("\u00a6");
    let cmn = 0; while (cmn < prev.length && cmn < parts.length && prev[cmn] === parts[cmn]) cmn++;
    for (let lvl = cmn; lvl < parts.length; lvl++) { const leaf = lvl === parts.length - 1; disp.push({ lvl, p: parts.slice(0, lvl + 1).join("\u00a6"), label: parts[lvl], leaf, i: leaf ? i : null }); }
    prev = parts;
  });
  const z = mats[0];
  // One run, every seam the caller needs: the all-cause line the total rule left out travels with the
  // result, so no second implementation has to re-derive it (round 49, D-161).
  const v0 = vals[0];
  const allCauseLine = v0 && vals.some((v) => v.a === "sum")
    ? data0.filter((r) => RV(r, "cut") === "Overall" && r[v0.m] != null).reduce((x, r) => x + Number(r[v0.m]), 0) : null;
  return { rk, ck, misses, mats, disp, n: data.length, grand: z.G, m: z.m, rowT: z.rowT, colT: z.colT, gm: z.gm, gtot: z.gtot, allVals: z.allVals, leftTotalOut: dropTotal, allCauseLine };
}

export function PivotLab({ bundle, setHash, embed = null, viewHref = null }) {
  const f = bundle?.control?.facts;
  const boot = embed ? specToBoot(embed.init) : parseQS();
  // The bench rewrites its own URL on mount, so the arrival bytes are gone by the time the
  // caption renders - the unread tokens are kept from the moment the page opened.
  const [badFilter] = useState(() => arrivalBad());

  const [cube, setCube] = useState(boot?.cube || "pooled");
  const [saved, setSaved] = useState(loadSaved);
  const [drag, setDrag] = useState(null);
  const dragX = React.useRef({ consumed: false, pos: null });
  const [overZ, setOverZ] = useState(null);
  // Excel insertion caret { z, idx }: render mirror of dragX.pos — setPos() is the ONLY writer during drag,
  // so the bar the reader sees and the index drop() consumes are one computation, never two sources of truth.
  const [caret, setCaret] = useState(null);
  const [pname, setPname] = useState("");
  // With no link to honour, a bare bench opens on its cube's first dimension in each zone rather
  // than a field typed into this file — a study whose cube has different dims never opens on a
  // blank "(cause)" column that its data has never published. And a spec that came back from a
  // saved link or this tab's memory is only honoured when every field it names still exists on
  // the cube: a stale spec from another study's bench opens on the cube's own defaults, not on
  // phantom blank columns.
  const ZDIMS = cubeInfo(cube).dims;
  const inDims = (list) => Array.isArray(list) && list.length > 0 && list.every((x) => ZDIMS.includes(String(x)));
  const [rows, setRows] = useState(inDims(boot?.rows) ? boot.rows : ZDIMS.slice(0, 1));
  const [cols, setCols] = useState(inDims(boot?.cols) ? boot.cols : ZDIMS.slice(1, 2));
  // The hash writer joins one state per Σ Values field with "+" (meas=, agg=, vas=, positionally
// aligned). URLSearchParams then decodes that "+" back into a SPACE, so a link this page wrote
// itself comes home as "sum sum" — which is not the name of any aggregator, and used to take the
// whole app down (AGGS["sum sum"] is not a function). Split it back on either character, but only
// when every piece is a real name: a measure may legitimately contain spaces ("rate per 100k"),
// so a piece that is not a known name stays exactly where it was.
const splitTokens = (s, real) => {
  const out = [];
  for (const t of String(s == null ? "" : s).split("+")) {
    const p = t.trim().split(/\s+/).filter(Boolean);
    if (p.length > 1 && p.every(real)) out.push(...p); else if (t.trim()) out.push(t.trim());
  }
  return out.filter(Boolean);
};
const mkVals = (boot, cube) => {
  const C = CUBES[cube] || CUBES.pooled;
  const ms = splitTokens(boot?.meas ?? C.meas[0], (m) => C.meas.includes(m)).filter((m) => C.meas.includes(m));
  const list = ms.length ? ms : [C.meas[0]];
  const ags = splitTokens(boot?.agg ?? C.agg, (a) => !!AGGS[a]);
  const vass = splitTokens(boot?.vas ?? "", (v) => /^[a-zA-Z]+$/.test(v));
  const labs = String(boot?.vlab || "").split("+");
  return list.map((m, i) => ({
    m,
    a: isAEMeasure(m) ? "sum" : (AGGS[ags[i]] ? ags[i] : (AGGS[ags[0]] ? ags[0] : C.agg)),
    s: isAEMeasure(m) ? "none" : vasT(vass[i]), l: labs[i] || undefined,
  }));
};

  // and its Value Field Settings custom name on `l` (blank/absent ≡ auto "Sum of X" = legacy label).
  // Living on the val object means adding / reordering / removing a value keeps its display in sync by construction;
  // the hash writer emits it as vas= positionally aligned with meas= (same "+" separator as agg=).
  // Each Σ Values instance carries its own Show Values As token on `s` (undefined ≡ "none" = legacy cell math)
  // and its Value Field Settings custom name on `l` (blank/absent ≡ auto "Sum of X" = legacy label).
  const [vals, setVals] = useState(() => mkVals(boot, boot?.cube || "pooled"));
  const [flOpen, setFlOpen] = useState(true);
  const [fq, setFq] = useState("");
  // The Field List is furniture, not data. On a wide screen the reader can park it clear of the
  // table it edits; the offset is plain component state, so changing frame or reloading discards it
  // and the panel returns to the side of the table it is docked to (D-709: a control sits beside the
  // thing it moves - the park is a temporary liberty with the reader's own screen, never a new home).
  const [flOff, setFlOff] = useState({ x: 0, y: 0 });
  const flRef = useRef(null);
  const flWide = () => typeof window !== "undefined" && window.matchMedia("(min-width:760px)").matches;
  const flHome = () => setFlOff({ x: 0, y: 0 });
  // Clamped in document space, measured afresh on every move. A window-relative clamp was the first
  // attempt and it pinned the panel: the story frame scrolls and the field list is as tall as the row
  // it sits in, so every vertical move clamped back to zero (round 315, measured). Document space
  // gives the panel the whole page to travel in and still cannot put it outside the page.
  const flTo = (cx, cy) => {
    const el = flRef.current; if (!el) return;
    const r = el.getBoundingClientRect();
    const sx = window.scrollX || 0, sy = window.scrollY || 0;
    const doc = document.documentElement;
    const bl = r.left + sx - flOff.x, bt = r.top + sy - flOff.y;
    const lo = (a, b, v) => Math.min(Math.max(Math.min(a, b), v), Math.max(a, b));
    const y = lo(8 - bt, doc.scrollHeight - r.height - 8 - bt, cy);
    setFlOff({
      x: lo(8 - bl, doc.scrollWidth - r.width - 8 - bl, cx),
      // …and the handle stays on the screen the reader is looking at, so a flung panel can never be
      // parked out of sight: its head always keeps at least 40 px inside the viewport.
      y: lo(8 - (r.top - flOff.y), window.innerHeight - 40 - (r.top - flOff.y), y)
    });
  };
  const flGrab = (e) => {
    if (e.button !== 0 || !flWide()) return;
    e.preventDefault();
    const sx = e.clientX, sy = e.clientY, ox = flOff.x, oy = flOff.y;
    const move = (ev) => flTo(ox + (ev.clientX - sx), oy + (ev.clientY - sy));
    const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
    window.addEventListener("pointermove", move); window.addEventListener("pointerup", up);
  };
  // Keyboard gets the same reach the mouse has: arrows nudge, Shift for a long step, Enter goes home.
  const flNudge = (e) => {
    if (!flWide()) return;
    const k = e.key, step = e.shiftKey ? 40 : 12;
    if (k === "Enter" || k === " ") { e.preventDefault(); flHome(); return; }
    const dx = k === "ArrowLeft" ? -step : k === "ArrowRight" ? step : 0;
    const dy = k === "ArrowUp" ? -step : k === "ArrowDown" ? step : 0;
    if (dx || dy) { e.preventDefault(); flTo(flOff.x + dx, flOff.y + dy); }
  };
  useEffect(() => {
    const on = () => { if (!flWide()) flHome(); };
    window.addEventListener("resize", on); return () => window.removeEventListener("resize", on);
  }, []);
  const [mode, setMode] = useState(boot?.mode || "raw");
  const [chart, setChart] = useState(boot?.chart || "table");
  const [filter, setFilter] = useState(boot?.filter || {});
  // Excel label sort (Rows and Columns share one map): field token → "desc" (absence = default ascending → old hashes/behavior byte-identical).
  const [zsort, setZsort] = useState(boot?.zsort || {});
  // Excel Sort Largest→Smallest: token (Rows field or first Σ Values field) → "desc"|"asc"; absent = label order (default byte-identical).
  const [vsort, setVsort] = useState(boot?.vsort || {});
  const [collapsed, setCollapsed] = useState(() => new Set());
  const [drill, setDrill] = useState(null);
  // Excel Value Field Settings (dblclick a Σ Values field button): index of the pill whose popover is open.
  const [vsf, setVsf] = useState(null);
  // Excel Group Selection: [{f: BASE field name, n: group name, m: [value strings]}]. A group is a LABEL REMAP applied
  // to the fact rows BEFORE the group-by for that field — so subtotals, Grand Total, zsort/vsort, Filters, drill
  // Show Details, charts and running totals (vas) all fall out with zero special-casing, and the Grand Total stays
  // byte-identical (relabelled facts, same sums). f is base-normalised via B() so Field2 dup instances share groups.
  const [groups, setGroups] = useState(() => boot?.grp || []);
  // A shared link whose filter could not be parsed must SAY so: an unfiltered table that
  // looks like the reader's cut is the same lie as a check mark on bytes the run never read (D-126).
  // Grouping popover (⊞ on Rows/Columns pills): field token it is open under + per-dialog scratch state.
  const [gsf, setGsf] = useState(null);
  const [gsel, setGsel] = useState([]); // values explicitly ticked for the NEW group in this dialog session
  const [goff, setGoff] = useState([]); // grouped values the user unchecked — Group applies the move-out
  const [gname, setGname] = useState("");
  const [gRen, setGRen] = useState({}); // per-group rename drafts keyed by current name
  // Close rules copy the inference finding-card (D-006): any outside click or Escape closes it.
  useEffect(() => {
    if (vsf == null && gsf == null) return;
    const key = (e) => { if (e.key === "Escape") { setVsf(null); setGsf(null); } };
    // ⊞ is the toggle button: mousedown on it must not count as "outside" or the click-toggle below would fight it.
    const away = (e) => { if (!e.target.closest(".pv-vsf")) setVsf(null); if (!e.target.closest(".pv-gsf") && !e.target.closest(".pv-gbtn")) setGsf(null); };
    window.addEventListener("keydown", key);
    window.addEventListener("mousedown", away);
    return () => { window.removeEventListener("keydown", key); window.removeEventListener("mousedown", away); };
  }, [vsf, gsf]);
  const C = useMemo(() => buildCube(cube, f), [cube, f]);
  const schema = CUBES[cube];
  // Excel Duplicate Field: a dim instance "cause2"/"year3" reads the base field's data (MS: right-click → Duplicate Field → Field2).
  const B = (t) => { const s = String(t).replace(/\d+$/, ""); return schema && !schema.dims.includes(t) && schema.dims.includes(s) ? s : t; };
  // The group remap table: "field\u0000value" → group name, keyed by BASE field name so dup instances (cause2) share it.
  // Empty when no groups → RV returns the raw label unchanged → every consumer below is byte-identical to the legacy render.
  const GMAP = useMemo(() => { const m = new Map(); for (const g of groups) for (const v of g.m) m.set(g.f + "\u0000" + String(v), g.n); return m; }, [groups]);
  const RV = (r, tok) => { const b = B(tok), v = String(r[b]); const g = GMAP.get(b + "\u0000" + v); return g === undefined ? v : g; };
  // Filter-zone option list: grouped members collapse to their group name (Excel hides members once grouped).
  // No groups → returns the untouched domain array (not a remapped copy) → options byte-identical, dups and all.
  const domOpts = (tok) => { const arr = C?.fields[B(tok)] || []; if (!GMAP.size) return arr; const s = new Set(); for (const v of arr) { const g = GMAP.get(B(tok) + "\u0000" + String(v)); s.add(g === undefined ? String(v) : g); } return [...s]; };
  const meas = vals[0]?.m || "person-years";
  const agg = vals[0]?.a || "sum";

  const viewRef = useRef("");
  const applyCfg = (c, vname) => { viewRef.current = vname || (c && c.name) || ""; setVsf(null); setGsf(null); setCube(c.cube); setRows(c.rows || []); setCols(c.cols || []); setVals([{ m: c.meas || CUBES[c.cube].meas[0], a: c.meas === AE_MEAS ? "sum" : (c.agg || CUBES[c.cube].agg), s: c.meas === AE_MEAS ? "none" : undefined }]); setMode(c.mode || "raw"); setChart(c.chart || "table"); setFilter(c.filter || {}); setGroups(Array.isArray(c.groups) ? c.groups : []); };
  const persistSaved = (list) => { try { localStorage.setItem("om.pivotSaved", JSON.stringify(list)); } catch { } setSaved(list); };
  const resetBench = () => { setVsf(null); setGsf(null); setCube(null); setFilter({}); setGroups([]); };
  const exportSaved = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(saved, null, 2)], { type: "application/json" }));
    a.download = "pivot-views.json"; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 10000); // immediate revoke truncates the blob to 0 bytes
  };
  const importSaved = async (file) => {
    try {
      const list = JSON.parse(await file.text());
      if (!Array.isArray(list)) throw 0;
      const ok = list.filter((v) => v && typeof v.name === "string" && v.cfg && CUBES[v.cfg.cube] && Array.isArray(v.cfg.rows) && Array.isArray(v.cfg.cols));
      if (!ok.length) throw 0;
      const skipped = list.length - ok.length;
      let next = [...saved];
      for (const v of ok) next = [...next.filter((x) => x.name !== v.name), v];
      persistSaved(next);
      if (skipped) window.alert(`imported ${ok.length} view(s), skipped ${skipped} unrecognised entr${skipped === 1 ? "y" : "ies"}`);
    } catch { window.alert("that file is not a pivot-views.json export — nothing changed."); }
  };
  const START = { pooled: { rows: ["benefit"], cols: ["cut"], filter: {} }, byYear: { rows: ["year"], cols: ["benefit"], filter: {} } };
  const setCubeAll = (id) => { setVsf(null); setGsf(null); setCube(id); const sc = CUBES[id], st = START[id]; setVals([{ m: sc.meas[0], a: sc.agg }]); setRows(st.rows); setCols(st.cols); setFilter(st.filter); setGroups([]); };
  const removeField = (d) => { setRows((r) => r.filter((x) => x !== d)); setCols((c) => c.filter((x) => x !== d)); setFilter((fl) => { const nf = { ...fl }; delete nf[d]; return nf; }); };
  // Excel note: clearing the Field List check box removes ALL instances of the field from the report.
  const removeAll = (x) => { setRows((r) => r.filter((t) => B(t) !== x)); setCols((c) => c.filter((t) => B(t) !== x)); setFilter((fl) => { const nf = {}; for (const k of Object.keys(fl)) if (B(k) !== x) nf[k] = fl[k]; return nf; }); };
  const moveTo = (d, to) => { setRows((r) => r.filter((x) => x !== d)); setCols((c) => c.filter((x) => x !== d)); setFilter((fl) => { const nf = { ...fl }; if (to !== "filters") delete nf[d]; else if (nf[d] === undefined) nf[d] = ""; return nf; }); if (to === "rows") setRows((r) => [...r, d]); if (to === "cols") setCols((c) => [...c, d]); };
  const toggleField = (d, on) => { if (on) moveTo(d, "rows"); else removeAll(d); };
  // Excel Duplicate Field: copy lands next to the original, named Field2 (keep adding 3, 4…); user then drags it anywhere.
  const dupDim = (zone, f, i) => { const used = new Set([...rows, ...cols, ...Object.keys(filter), ...schema.dims]); let n = 2; while (used.has(B(f) + n)) n++; const tok = B(f) + n;
    if (zone === "rows") { const r2 = [...rows]; r2.splice(i + 1, 0, tok); setRows(r2); }
    else if (zone === "cols") { const c2 = [...cols]; c2.splice(i + 1, 0, tok); setCols(c2); }
    else setFilter({ ...filter, [tok]: "" }); };
  const defaultAgg = (m) => (isAEMeasure(m) ? "sum" : (m === "rate per 100k" ? "mean" : "sum"));
  const toggleValue = (m, on) => { setVals((v) => (on && !v.some((x) => x.m === m) ? [...v, { m, a: defaultAgg(m), ...(isAEMeasure(m) ? { s: "none" } : {}) }] : on ? v : v.filter((x) => x.m !== m))); };
  // ── Group Selection mutators (Excel: Selection → Group Selection / Ungroup / rename). ──
  // Groups live on the pill's BASE field; Group applies ticked values (gsel) as the new group's members and honours
  // unchecked grouped values (goff) as move-outs. Untouched groups are preserved verbatim; emptied groups drop.
  const gField = (tok) => groups.filter((g) => g.f === B(tok));
  const groupOf = (tok, sv) => gField(tok).find((g) => g.m.map(String).includes(sv))?.n;
  const applyGroup = (tok) => {
    const b = B(tok), S = [...new Set(gsel.map(String))], OFF = new Set(goff.map(String));
    if (!S.length && !OFF.size) return;
    const others = groups.filter((g) => g.f !== b);
    const mine = gField(tok).map((g) => ({ ...g, m: g.m.map(String).filter((v) => !S.includes(v) && !OFF.has(v)) })).filter((g) => g.m.length);
    const names = new Set([...others, ...mine].map((g) => g.n));
    let n = gname.trim();
    if (n) { const base = n; let k = 2; while (names.has(n)) n = base + " " + k++; } // Excel forbids two groups sharing a name
    else { let k = 1; n = "Group 1"; while (names.has(n)) { k++; n = "Group " + k; } }
    setGroups(S.length ? [...others, ...mine, { f: b, n, m: S }] : [...others, ...mine]);
    setGsel([]); setGoff([]); setGname("");
  };
  const ungroup = (tok, name) => setGroups(groups.filter((g) => !(g.f === B(tok) && g.n === name)));
  const renameGroup = (tok, name, nnRaw) => { const nn = String(nnRaw || "").trim(); if (!nn || nn === name || gField(tok).some((g) => g.n === nn)) return; setGroups(groups.map((g) => (g.f === B(tok) && g.n === name ? { ...g, n: nn } : g))); };
  const toggleGsf = (tok) => { if (gsf === tok) setGsf(null); else { setGsf(tok); setGsel([]); setGoff([]); setGname(""); setGRen({}); } };
  // Excel: dragging a measure onto Values again ADDS a second instance (own aggregation); row/col fields move, never duplicate.
  // One write feeds BOTH consumers: dragX.pos (read by drop) and the caret state (rendered) — the caret index IS the drop index.
  const setPos = (z, idx) => { dragX.current.pos = { z, idx }; setCaret((c) => (c && c.z === z && c.idx === idx ? c : { z, idx })); };
  const caretAt = (z, i) => (caret && caret.z === z && caret.idx === i ? <span key={"cv" + z + i} className="pv-caret" aria-hidden="true" /> : null);
  // A caret outside a drop's reach would lie — suppress it where drop cannot land (measures ↔ Rows/Columns, dims ↔ Σ Values).
  const fits = (z) => !!drag && !!schema && (schema.meas.includes(B(drag.f)) ? z === "values" : z !== "values");
  const drop = (z) => {
    dragX.current.consumed = true;
    const pos = dragX.current.pos; dragX.current.pos = null; setCaret(null);
    const d = drag && typeof drag === "object" ? drag : { f: drag, src: "picker" };
    if (schema && d.f) {
      if (schema.meas.includes(d.f)) {
        if (z === "values") {
          const n = [...vals]; let k = Math.max(0, Math.min(pos && pos.z === z ? pos.idx : n.length, n.length));
          if (d.src === "zvalues") { const [it] = n.splice(d.v, 1); if (d.v < k) k--; n.splice(Math.max(0, Math.min(k, n.length)), 0, it); }
          else n.splice(k, 0, { m: d.f, a: defaultAgg(d.f) });
          setVals(n);
        }
      } else if (z !== "values") {
        const list = z === "rows" ? rows : cols; const set = z === "rows" ? setRows : setCols;
        if (pos && pos.z === z && z !== "filters") {
          // caret idx is computed over the zone AS DISPLAYED; only the pill's own removal shifts it,
          // and only for a same-zone move (a cross-zone/picker field is not yet in this list).
          let k = pos.idx; const o = list.indexOf(d.f); if (d.src === "z" + z && o !== -1 && o < k) k -= 1;
          const n = list.filter((x) => x !== d.f); n.splice(Math.max(0, Math.min(k, n.length)), 0, d.f); set(n);
          if (d.src !== "z" + z) { // Excel move semantics: leave the old zone (or Filters entry) behind
            const out = z === "rows" ? setCols : setRows; out((x) => x.filter((y) => y !== d.f));
            setFilter((fl) => { const nf = { ...fl }; delete nf[d.f]; return nf; });
          }
        } else moveTo(d.f, z);
      }
    }
    setDrag(null); setOverZ(null);
  };
  // Excel: release a zone pill outside the Field List = remove the field from the report.
  const dragEnd = () => {
    if (drag && !dragX.current.consumed) {
      const d = typeof drag === "object" ? drag : { f: drag, src: "picker" };
      if (d.src === "zvalues" && d.v != null) setVals(vals.filter((_, j) => j !== d.v));
      else if (d.f && schema && schema.dims.includes(B(d.f)) && d.src !== "picker") removeField(d.f);
    }
    dragX.current = { consumed: false, pos: null }; setDrag(null); setOverZ(null); setCaret(null);
  };
  const reorder = (list, setList, i, dir) => { const n = [...list]; const j = i + dir; if (j < 0 || j >= n.length) return; [n[i], n[j]] = [n[j], n[i]]; setList(n); };
  // Excel labels repeat instances as "Sum of X2", "Sum of X3"…; a Value Field Settings custom name (v.l)
  // replaces the auto label WHOLESALE wherever it renders — table header, pill, narr "shown as", dialog title.
  const vlab = vals.map((v, i) => v.l || (isAEMeasure(v.m) ? fieldLabel(AE_MEAS) : AGGL(v.a) + " of " + v.m) + ((k) => (k ? String(k + 1) : ""))(vals.slice(0, i).filter((o) => o.m === v.m && o.a === v.a).length));

  // A link filter naming a value this release never carried is said out loud, not rendered as an
  // empty table a reader might quote as a finding (D-031).
  const pivot = useMemo(() => pivotCompute(null, { C, rows, cols, vals, mode, filter, zsort, vsort, groups }),
    [C, rows, cols, vals, mode, filter, zsort, vsort, groups]); // eslint-disable-line react-hooks/exhaustive-deps
  const missNote = pivot && pivot.misses && pivot.misses.length
    ? ` — this filter is on ${pivot.misses.join(", ")}, which is not a value this release carries, so no rows match it and nothing below is a result`
    : "";

  useEffect(() => {
    if (embed) return; // an embedded bench is driven by its host, not by the hash
    const on = () => { if (!/^#\/pivot/.test(window.location.hash)) return; const b = parseQS(); if (b) { setCube(b.cube); setRows(b.rows); setCols(b.cols); setVals(mkVals(b, b.cube)); setMode(b.mode); setChart(b.chart); setFilter(b.filter); setZsort(b.zsort || {}); setVsort(b.vsort || {}); setGroups(b.grp || []); } else if (!/cube=/.test(window.location.hash)) { setCube("pooled"); } };
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  useEffect(() => {
    if (embed) {
      if (cube && embed.onSpec) {
        // A saved view carries the name the reader gave it; hand that up once so the report
        // calls the cut what the bench calls it, then let the ref go so a hand-built cut
        // is never mislabelled as somebody's saved view.
        const vn = viewRef.current; viewRef.current = "";
        embed.onSpec({ cube, rows, cols, meas: vals.map((v) => v.m).join("+"), agg: vals.map((v) => v.a).join("+"),
          vas: vals.map((v) => (v.s && v.s !== "none" ? v.s : "none")).join("+"), vlab: vals.map((v) => v.l || "").join("+"),
          mode, chart, filter, zsort, vsort, groups }, vn);
      }
      return;
    }
    if (!cube) { window.history.replaceState(null, "", `${window.location.pathname}${window.location.search}#/pivot`); window.__OM_PIVOT = () => ({ empty: true }); return; }
    const q = specToQS({ cube, rows, cols, meas: vals.map((v) => v.m).join("+"), agg: vals.map((v) => v.a).join("+"),
      vas: vals.map((v) => (v.s && v.s !== "none" ? v.s : "none")).join("+"), vlab: vals.map((v) => v.l || "").join("+"),
      mode, chart, filter, zsort, vsort, groups });
    window.history.replaceState(null, "", `${window.location.pathname}${window.location.search}#/pivot?${q}`);
    // groups is added to __OM_PIVOT ONLY when non-empty, so every legacy-state snapshot hashes byte-identically.
    window.__OM_PIVOT = () => ({ cube, rows, cols, meas, agg, mode, chart, filter, zsort, vsort, ...(groups.length ? { groups } : {}), matrix: pivot && { rowKeys: pivot.rk, colKeys: pivot.ck, cells: pivot.m } });
  }, [cube, rows, cols, meas, agg, mode, chart, filter, zsort, vsort, groups, pivot, embed]); // eslint-disable-line

  const chartSvg = useMemo(() => {
    if (!pivot || !pivot.m.length || !pivot.ck.length) return "";
    // charts plot the transformed values (displayed = transformed); % displays read as 0.0% — va "none"/"run" keeps
    // the exact legacy fmtN(meas) formatting, so untouched charts stay byte-identical.
    const aeView = mode === "ae" || isAEMeasure(meas);
    const f = aeView ? (v) => (v == null ? "—" : v.toFixed(2)) : pivot.mats[0].va === "none" || pivot.mats[0].va === "run" ? (v) => fmtN(v, meas) : (v) => (v == null ? "—" : v.toFixed(1) + "%");
    const W = 640, H = 300, x0 = 60, w = 520, y0 = 24, h = 210;
    const vals = pivot.m.flatMap((r) => r).filter((v) => v != null);
    if (!vals.length) return "";
    if (aeView && (chart === "pie" || chart === "stack" || chart === "area"))
      return `<svg viewBox="0 0 ${W} 120" class="ov2-chart"><text x="20" y="52" fill="var(--dim)" font-size="11">A/E is a ratio, not a count — a pie or stack adds its cells together,</text><text x="20" y="68" fill="var(--dim)" font-size="11">which a ratio never is. line, bar, bar·h or heat read it honestly.</text></svg>`;
    const mn = mode === "baseΔ%" ? Math.min(0, ...vals) : Math.min(...vals);
    const mx = mode === "baseΔ%" ? Math.max(0, ...vals) : Math.max(...vals);
    const lo = mn * (mn > 0 ? .96 : 1.06), hi = (mx * (mx > 0 ? 1.04 : 0.94)) || 1;
    const line = (ptsArr, col, wd) => { const p = ptsArr.map((v, i) => v == null ? "" : `${(x0 + (pivot.ck.length > 1 ? i / (pivot.ck.length - 1) : .5) * w).toFixed(1)},${(y0 + (hi - v) / (hi - lo || 1) * h).toFixed(1)}`).filter(Boolean).join(" "); return p ? `<polyline points="${p}" fill="none" stroke="${col}" stroke-width="${wd}"/>` : ""; };
    if (chart === "lines") {
      let s = `<svg viewBox="0 0 ${W} ${H}" class="ov2-chart">${gridY(lo, hi, x0, w, y0, h, 4, f)}${axisBase(x0, w, y0, h)}`;
      const ends = [];
      pivot.m.slice(0, 8).forEach((r, i) => {
        s += line(r, COLORS[i % COLORS.length], 1.8);
        ends.push({ col: COLORS[i % COLORS.length], lab: String(pivot.rk[i]).slice(0, 12), want: y0 + (hi - (r.filter((v) => v != null).slice(-1)[0] ?? lo)) / (hi - lo || 1) * h });
      });
      spread(ends, y0 + 2, y0 + h, 10).forEach((o) => { s += `<text x="${x0 + w + 4}" y="${o.ly.toFixed(1)}" fill="${o.col}" font-size="8" dominant-baseline="middle">${o.lab}</text>`; });
      s += xLabels(pivot.ck.length, x0, w, y0 + h + 14, (j) => { const c = String(pivot.ck[j]); return c.length > 7 ? c.slice(0, 7) : c; });
      return s + "</svg>";
    }
    if (chart === "heat") {
      const cellW = Math.min(60, w / pivot.ck.length), cellH = Math.min(30, h / pivot.rk.length);
      let s = `<svg viewBox="0 0 ${W} ${H}" class="ov2-chart">`;
      pivot.m.forEach((r, i) => { s += `<text x="${x0 - 6}" y="${y0 + i * cellH + cellH / 2 + 3}" text-anchor="end" fill="var(--dim)" font-size="7.5">${pivot.rk[i].length > 12 ? pivot.rk[i].slice(0, 12) : pivot.rk[i]}</text>`;
        r.forEach((v, j) => { const t = v == null ? 0 : Math.max(0, Math.min(1, (v - lo) / (hi - lo || 1))); s += `<rect x="${x0 + j * cellW}" y="${y0 + i * cellH}" width="${cellW - 1.5}" height="${cellH - 1.5}" fill="var(--amber)" opacity="${(0.06 + t * 0.9).toFixed(2)}"/>`; }); });
      s += pivot.ck.slice(0, 12).map((c, j) => `<text x="${x0 + j * cellW + 2}" y="${y0 + pivot.rk.length * cellH + 12}" fill="var(--dim)" font-size="7">${c.length > 8 ? c.slice(0, 8) : c}</text>`).join("");
      return s + "</svg>";
    }
    if (chart === "pie" || chart === "hbar") {
      // one series: each row total across all columns
      const series = pivot.rk.map((k, i) => ({ k, v: pivot.rowT[i] })).filter((d) => d.v != null);
      if (chart === "pie") {
        if (series.some((d) => d.v < 0)) return `<svg viewBox="0 0 ${W} 120" class="ov2-chart"><text x="20" y="60" fill="var(--dim)" font-size="11">a pie needs non-negative values — your measure goes below zero (excess / Δ%). use bars.</text></svg>`;
        const tot = series.reduce((a, d) => a + d.v, 0) || 1;
        const top = series.sort((a, b) => b.v - a.v).slice(0, 7);
        const rest = series.length > 7 ? series.slice(7).reduce((a, d) => a + d.v, 0) : 0;
        const slices = rest > 0 ? [...top, { k: `other (${series.length - 7})`, v: rest }] : top;
        const cx = 170, cy = 140, rr = 100;
        let ang = -Math.PI / 2, pv = `<svg viewBox="0 0 ${W} 300" class="ov2-chart">`;
        slices.forEach((d, i) => {
          const a1 = ang + d.v / tot * Math.PI * 2, large = a1 - ang > Math.PI ? 1 : 0;
          const x0 = cx + rr * Math.cos(ang), y0 = cy + rr * Math.sin(ang), x1 = cx + rr * Math.cos(a1), y1 = cy + rr * Math.sin(a1);
          pv += slices.length === 1 ? `<circle cx="${cx}" cy="${cy}" r="${rr}" fill="${COLORS[i % COLORS.length]}"/>`
            : `<path d="M${cx},${cy} L${x0.toFixed(1)},${y0.toFixed(1)} A${rr},${rr} 0 ${large} 1 ${x1.toFixed(1)},${y1.toFixed(1)} Z" fill="${COLORS[i % COLORS.length]}" opacity=".92"/>`;
          pv += `<rect x="310" y="${40 + i * 24}" width="10" height="10" fill="${COLORS[i % COLORS.length]}"/><text x="326" y="${49 + i * 24}" fill="var(--ink)" font-size="10">${d.k.length > 16 ? d.k.slice(0, 16) : d.k} — ${(d.v / tot * 100).toFixed(1)}%</text>`;
          ang = a1;
        });
        const dbl = pivot.rk.includes("Overall") && pivot.rk.length > 1 ? " · note: the Overall cut overlaps the other cuts — use the filter to pick one lens" : "";
        return pv + `<text x="60" y="270" fill="var(--dim)" font-size="9">slice = row total across all columns · total ${f(tot)}${dbl}</text></svg>`;
      }
      const hs = series.sort((a, b) => b.v - a.v).slice(0, 20);
      const bh2 = Math.min(24, 260 / Math.max(1, hs.length));
      const mxp = Math.max(0, ...hs.map((d) => d.v)), mxn = Math.max(0, ...hs.map((d) => -d.v));
      const span = 430, tot2 = mxp + mxn || 1, zx = 160 + mxn / tot2 * span;
      let ph = `<svg viewBox="0 0 ${W} ${hs.length * (bh2 + 6) + 34}" class="ov2-chart">`;
      ph += `<line x1="${zx.toFixed(1)}" x2="${zx.toFixed(1)}" y1="10" y2="${(hs.length * (bh2 + 6) + 16).toFixed(1)}" stroke="var(--hair2)"/>`;
      hs.forEach((d, i) => {
        const y = 14 + i * (bh2 + 6), w2 = Math.abs(d.v) / tot2 * span;
        const x = d.v >= 0 ? zx : zx - w2;
        let lx = d.v >= 0 ? zx + w2 + 4 : zx - w2 - 4, lanch = d.v >= 0 ? "start" : "end", lfill = "var(--soft)";
        if (d.v < 0 && lx < 186) { lx = zx - w2 + 5; lanch = "start"; lfill = "var(--ink)"; }
        ph += `<text x="150" y="${y + bh2 / 2 + 3}" text-anchor="end" fill="var(--ink)" font-size="9">${d.k.length > 22 ? d.k.slice(0, 22) : d.k}</text>
          <rect x="${x.toFixed(1)}" y="${y}" width="${w2.toFixed(1)}" height="${bh2}" fill="${d.v >= 0 ? "var(--green)" : "var(--blue)"}" opacity=".9"/>
          <text x="${lx.toFixed(1)}" y="${y + bh2 / 2 + 3}" text-anchor="${lanch}" fill="${lfill}" font-size="8.5">${f(d.v)}</text>`;
      });
      return ph + "</svg>";
    }
    if (chart === "stack" || chart === "area") {
      // stacked share figures — the printed deck's Fig 9 (share of each year's deaths) and Fig 13
      // (annual SDR by cause) are stacked drawings; the cells underneath are the same audited
      // exports the table shows, so this is a drawing style, not a second calculator.
      const S = pivot.m.slice(0, 12), labs = pivot.rk.slice(0, 12).map(String);
      if (S.some((r) => r.some((v) => v != null && v < 0)))
        return `<svg viewBox="0 0 ${W} 120" class="ov2-chart"><text x="20" y="60" fill="var(--dim)" font-size="11">a stack only reads upward — this measure dips below zero (excess, Δ%). use bars, or cut actuals instead.</text></svg>`;
      const top = Math.max(1e-9, ...pivot.ck.map((_, j) => S.reduce((a, r) => a + (r[j] || 0), 0)));
      let leg = labs.map((k, i) => `<rect x="${x0 + w - 132}" y="${y0 + 2 + i * 13}" width="8" height="8" fill="${COLORS[i % COLORS.length]}"/><text x="${x0 + w - 120}" y="${y0 + 9 + i * 13}" fill="var(--dim)" font-size="7.5">${k.length > 18 ? k.slice(0, 18) : k}</text>`).join("");
      if (pivot.rk.length > 12) leg += `<text x="${x0 + w - 120}" y="${y0 + 9 + 12 * 13}" fill="var(--dim)" font-size="7.5">+${pivot.rk.length - 12} more (in the table)</text>`;
      const xl = xLabels(pivot.ck.length, x0, w, y0 + h + 14, (j) => { const c = String(pivot.ck[j]); return c.length > 7 ? c.slice(0, 7) : c; });
      if (chart === "stack") {
        let s = `<svg viewBox="0 0 ${W} ${H}" class="ov2-chart">${gridY(0, top, x0, w, y0, h, 4, f)}${axisBase(x0, w, y0, h)}`;
        const cw2 = w / pivot.ck.length, bw2 = Math.max(3, Math.min(64, cw2 - 8));
        pivot.ck.forEach((c, j) => {
          let acc = 0; const bx = x0 + j * cw2 + (cw2 - bw2) / 2;
          S.forEach((r, i) => {
            const v = r[j]; if (v == null || v <= 0) return;
            const yT = y0 + h - (acc + v) / top * h, hh = v / top * h;
            s += `<rect x="${bx.toFixed(1)}" y="${yT.toFixed(1)}" width="${bw2.toFixed(1)}" height="${hh.toFixed(1)}" fill="${COLORS[i % COLORS.length]}" opacity=".92"/>`;
            acc += v;
          });
          if (mode === "col%" || mode === "row%") s += `<text x="${(bx + bw2 / 2).toFixed(1)}" y="${(y0 + h - top / top * h - 4).toFixed(1)}" fill="var(--dim)" font-size="7" text-anchor="middle">100%</text>`;
        });
        return s + xl + leg + "</svg>";
      }
      const xa = (j) => x0 + (pivot.ck.length > 1 ? j / (pivot.ck.length - 1) : 0.5) * w;
      const cum = pivot.ck.map(() => 0);
      let s = `<svg viewBox="0 0 ${W} ${H}" class="ov2-chart">${gridY(0, top, x0, w, y0, h, 4, f)}${axisBase(x0, w, y0, h)}`;
      S.forEach((r, i) => {
        const pts = r.map((v, j) => { const add = v || 0, prev = cum[j]; cum[j] = prev + add; return [xa(j), prev, add]; });
        const up = pts.map(([x, p, a]) => `${x.toFixed(1)},${(y0 + (top - p - a) / top * h).toFixed(1)}`);
        const dn = pts.map(([x, p]) => `${x.toFixed(1)},${(y0 + (top - p) / top * h).toFixed(1)}`).reverse();
        s += `<polygon points="${up.concat(dn).join(" ")}" fill="${COLORS[i % COLORS.length]}" opacity=".82"/>`;
      });
      return s + xl + leg + "</svg>";
    }
    // bars
    const bw = Math.min(26, w / pivot.ck.length / Math.max(1, Math.min(pivot.rk.length, 4)));
    let s = `<svg viewBox="0 0 ${W} ${H}" class="ov2-chart">`;
    const ybase = (lo < 0 && hi > 0) ? y0 + hi / (hi - lo) * h : y0 + h;
    s += gridY(lo, hi, x0, w, y0, h, 4, f)
      + `<line x1="${x0}" x2="${x0 + w}" y1="${ybase.toFixed(1)}" y2="${ybase.toFixed(1)}" stroke="var(--hair2)"/>`;
    pivot.ck.forEach((c, j) => {
      const cx = x0 + j * (w / pivot.ck.length) + 4;
      pivot.m.slice(0, 4).forEach((r, i) => {
        const v = r[j]; if (v == null) return;
        const bh = Math.abs(v) / (hi - lo || 1) * h;
        const top = v >= 0 ? ybase - bh : ybase;
        s += `<rect x="${cx + i * (bw + 2)}" y="${top.toFixed(1)}" width="${bw}" height="${bh.toFixed(1)}" fill="${COLORS[i % COLORS.length]}" opacity=".9"/>`;
        // A bar in a report has to say its own number: axis ticks alone left added bar blocks
        // readable only as a shape. Label when there is room, stay silent when there is not.
        if (bw >= 13 || pivot.ck.length <= 8) {
          const ly = Math.max(y0 + 8, v >= 0 ? top - 3 : top + bh + 8);
          s += `<text x="${(cx + i * (bw + 2) + bw / 2).toFixed(1)}" y="${ly.toFixed(1)}" fill="var(--dim)" font-size="7.5" text-anchor="middle">${f(v)}</text>`;
        }
      });
    });
    { const gw = w / pivot.ck.length, cen = x0 + gw / 2 - 6, need = Math.ceil(46 / Math.max(8, gw)); let lastX = -1e9;
      pivot.ck.forEach((c, j) => { if (j % need) return; const x = cen + j * gw; if (x - lastX < 34) return; lastX = x; s += `<text x="${x.toFixed(1)}" y="${y0 + h + 13}" fill="var(--dim)" font-size="7.5" text-anchor="middle">${c.length > 8 ? c.slice(0, 8) : c}</text>`; }); }
    return s + "</svg>";
  }, [pivot, chart, meas, mode]);

  const vshow = vals.map((v, i) => (v.s && v.s !== "none" ? `${vlab[i]} = ${VASN[v.s]}` : null)).filter(Boolean);
  // A transformed % display reads like Excel's 0.0% (fmtN would round a 4.7% cell to "5" under a deaths measure);
  // raw and running-total cells keep fmtN(meas). va "none" ⇒ byte-identical legacy formatting.
  const fmtV = (mat, x) => (mat.aeMode ? (x == null ? "—" : x.toFixed(2)) : mat.va === "none" || mat.va === "run" ? fmtN(x, mat.v.m) : x == null ? "—" : x.toFixed(1) + "%");
  const narr = `${fieldLabel(meas)} · ${agg} — by ${rows.map(fieldLabel).join("+") || "—"}${cols.length ? " × " + cols.map(fieldLabel).join("+") : ""}${mode !== "raw" ? ` (${mode === "ae" ? "actual \u00f7 expected (A/E)" : mode})` : ""}${vshow.length ? " · shown as: " + vshow.join(", ") : ""} · ${pivot?.n ?? 0} rows`;
  // ⊞ Group Selection popover — the Excel dialog: field values with checkboxes + name + Group, then per existing
  // group a Rename draft + Ungroup. Anchored inside the pill like .pv-vsf; D-006 close rules live in the effect above.
  const groupPop = (tok) => gsf !== tok ? null : (
    <span className="pv-gsf" role="dialog" aria-label={"Group values — " + tok}>
      <b>Group values — {tok}</b>
      <div className="pv-gvals">
        {(C?.fields[B(tok)] || []).map((v) => { const sv = String(v), gn = groupOf(tok, sv), SL = gsel.map(String), OL = goff.map(String);
          const on = SL.includes(sv) || (!!gn && !OL.includes(sv));
          return <label key={sv}><input type="checkbox" checked={on} onChange={(e) => {
            if (e.target.checked) { setGsel([...new Set([...SL, sv])]); setGoff(OL.filter((x) => x !== sv)); }
            else { setGsel(SL.filter((x) => x !== sv)); if (gn) setGoff([...new Set([...OL, sv])]); }
          }} />{sv}{gn ? <i className="pv-gtag">{gn}</i> : null}</label>; })}
      </div>
      <label>Name<input aria-label="Group name" value={gname} placeholder="auto: Group 1" onChange={(e) => setGname(e.target.value)} /></label>
      <span className="pv-gacts"><button className="an-chip" disabled={!gsel.length && !goff.length} onClick={() => applyGroup(tok)}>⊞ Group</button></span>
      {gField(tok).map((g) => <span key={g.n} className="pv-gitem"><b title={g.m.join(", ")}>{g.n}</b><i className="pv-gn">{g.m.length}</i>
        <input aria-label={"Rename " + g.n} value={gRen[g.n] || ""} placeholder="new name…" onChange={(e) => setGRen({ ...gRen, [g.n]: e.target.value })} />
        <button disabled={!(gRen[g.n] || "").trim()} onClick={() => { renameGroup(tok, g.n, gRen[g.n]); setGRen({ ...gRen, [g.n]: "" }); }}>Rename</button>
        <button onClick={() => ungroup(tok, g.n)}>Ungroup</button></span>)}
      <span className="an-dim">tick values → Group; un-tick a grouped value to move it out · Esc / click away closes · writes grp= to the link</span></span>
  );

  // the footnote needs the same law outside the memo — cheap recompute, never a guess. It also counts
  // the two sums it is talking about, so the reader sees the seam in the release instead of meeting it
  // as a Grand Total that disagrees with the all-cause figure quoted elsewhere on the page.
  const sumV = vals.find((v) => v.a === "sum");
  const inCut = (r) => Object.entries(filter).every(([k, v]) => !v || RV(r, k) === v);
  const sumWhere = (keep) => C && sumV ? C.rows.filter((r) => r.cause && inCut(r) && keep(r) && r[sumV.m] != null)
    .reduce((a, r) => a + Number(r[sumV.m]), 0) : 0;
  const totalLine = sumWhere((r) => r.cut === "Overall");
  const partsLine = sumWhere((r) => r.cut !== "Overall");
  const sumTotalsOver = !!sumV && !!C && totalLine > 0 && partsLine > 0 && !filter.cut;
  const seam = Math.round(totalLine - partsLine);
  const hasBlank = !!pivot && pivot.mats.some((mt) => mt.m.some((row) => row.some((x) => x == null)));
  return (
    <div className="an-wrap">
      <h2>Pivot lab — <span className="ov2-v2">re-cut the exported cubes any way Excel would</span></h2>
      {sumTotalsOver && <p className="an-hint load fact"><b>The Overall cut is left out of these sums</b> — it is the whole book on its own, sitting in the same column as the age, gender and mix cuts that each also cover every claim; adding it as well would count every claim twice. <b>Filter → Cut → Overall</b> shows that line by itself.
        {seam === 0
          ? <> On this cut the causes add to <b>{fmtN(partsLine, sumV.m)}</b>, which is what the release publishes as all causes.</>
          : <> On this cut the causes add to <b>{fmtN(partsLine, sumV.m)}</b> while the release's own all-cause line for the same rows is <b>{fmtN(totalLine, sumV.m)}</b> — a <b>{fmtN(Math.abs(seam), sumV.m)}</b>-claim difference that is in the exported figures, not in this page's arithmetic.</>}</p>}
      {sumV && <p className="an-hint fact"><b>{ROUND_HEAD}</b> — {ROUND_EXPLAIN}.</p>}
      {hasBlank && <p className="an-hint fact"><b>{DASH_HEAD}</b> — {DASH_EXPLAIN}. The same dash is printed in the exported report.</p>}
      <p className="an-hint"><b>click a field to move it</b> none → rows → columns · pick measure, aggregate, values-as, chart. Every cell recomputes client-side from the same exported facts — the bench <b>adds up exported counts</b> (person-years, actual claims, expected claims) along the fields the engine published; the <b>actual ÷ expected (A/E)</b> view divides a cell's own two exported sums — the engine's own division on exported figures, never a rate re-derived or a ratio averaged.</p>
      {!cube && (
        <div className="pv-empty">
          <b>The bench is empty.</b>
          <p>Click an <b>example</b> or a <b>saved view</b> below to load a cut, or start blank over one dataset:</p>
          <div className="pv-blankstart">{[["pooled", "blank · the 148 published answer cells"], ["byYear", "blank · benefit × claim year"]].map(([id, lab]) => (
            <button key={id} className="an-chip" onClick={() => setCubeAll(id)}>＋ {lab}</button>))}
            <span className="pv-filter">both cubes carry only exported counts — the bench adds them up; A/E divides two of those sums, never re-derives a rate</span></div>
        </div>)}
      {cube && <>
      <div className="an-engrow"><button className="an-chip" onClick={() => engineJump(schema.job, setHash)}>⚙ Engine job behind this cube ▸</button>
        <span className="an-dim">fields available: {schema.dims.map(fieldLabel).join(" · ")} — {schema.meas.map(fieldLabel).join(" · ")}</span></div>
      <div className="pv-fields">
        <select value={cube} onChange={(e) => setCubeAll(e.target.value)} aria-label="data" title={schema.hint}>{["pooled", "byYear", ...(!["pooled", "byYear"].includes(cube) ? [cube] : [])].map((id) => <option key={id} value={id}>data · {CUBES[id].name}</option>)}</select>
        <select aria-label="show the numbers as" value={mode} onChange={(e) => setMode(e.target.value)}><option value="raw">raw</option><option value="ae">actual ÷ expected (A/E)</option><option value="row%">% of row</option><option value="col%">% of column</option><option value="baseΔ%">Δ% vs first col</option></select>
        <span className="pv-charts">{[["table", "▦ table"], ["lines", "∿ line"], ["bars", "▮ bar"], ["stack", "▥ stack"], ["area", "▩ area"], ["hbar", "▬ bar·h"], ["pie", "◕ pie"], ["heat", "▨ heat"]].map(([id, lab]) => (
          <button key={id} className={`an-chip an-ychip${chart === id ? " on" : ""}`} onClick={() => setChart(id)}>{lab}</button>))}</span>
        <button className={`an-chip${flOpen ? " on" : ""}`} onClick={() => setFlOpen(!flOpen)}>☰ field list</button></div>
      <div className="an-dim" style={{ margin: "0 0 .3rem" }}>{schema.hint}</div>
      {cube === "pooled" && f?.headline ? <div className="an-dim" style={{ margin: "0 0 .4rem" }}>
        <b>study totals</b> the published whole book is <b>{fmtN(f.headline.claims, "actual claims")}</b> actual claims
        against <b>{fmtN(f.headline.expected, "expected claims")}</b> expected over {f.headline.window}
        — <b>A/E {f.headline.ae}</b>, tied 1,168/1,168 to the dashboard’s published frames.
        The cuts overlap — each cut covers the whole book on its own — so every cut column agrees to the same line and the row total repeats the book once per cut.
      </div> : null}
      <div className="an-narr">{narr} — <b>{pivot ? `${pivot.rk.length} rows × ${pivot.ck.length} cols` : "∑ Values field is empty — tick a measure in the Field List"}</b>
        <button className="an-chip" onClick={() => { navigator.clipboard?.writeText(viewHref ? viewHref() : window.location.href).catch(() => { }); }}>⧉ copy view link</button>
        <button className="an-chip" onClick={() => {
          // The file has to be the grid the reader is looking at, not a summary of it (D-105): serialize the
          // rendered table, so its column labels and totals can never disagree with the screen, and a count
          // never arrives as "2793.00" (D-104).
          const tbl = document.querySelector(".pv-table");
          const clean = (t) => { const x = String(t || "").replace(/\s+/g, " ").trim(); return /^[-+]?[\d,]+(\.\d+)?$/.test(x) ? x.replace(/,/g, "") : x; };
          const csv = tbl ? [].slice.call(tbl.querySelectorAll("thead tr, tbody tr, tfoot tr")).map((tr) => [].slice.call(tr.children).map((c) => clean(c.innerText)).join("\t")) : [rows.concat(cols).join("\t") || ""];
          const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([csv.join("\n")], { type: "text/csv" })); a.download = "pivot.csv"; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 10000);
        }}>⤓ pivot.csv</button></div>
      <div className="pv-mid"><div className="pv-stage">
      {chart === "table" ? (
        <>
        <TableScroll wide={`${pivot?.rk.length}x${pivot?.ck.length}`}><table className="pv-table"><thead><tr><th>{rows.length > 1 ? "Row Labels" : rows.join(" \\ ") || ""}</th>{pivot?.mats.flatMap((mat, t) => pivot.ck.map((c, j) => <th key={t + "\u00a6" + j}>{pivot.mats.length > 1 ? (cols.length ? c + " ▸ " : "") + vlab[t] : c}</th>))}{pivot?.mats.map((mat, t) => <th key={"gt" + t}>{pivot.mats.length > 1 ? vlab[t] : "Grand Total"}</th>)}</tr></thead>
          <tbody>{pivot?.disp.map((d, di) => {
            const anc = d.p.split("\u00a6");
            for (let l = 0; l < d.lvl; l++) if (collapsed.has(anc.slice(0, l + 1).join("\u00a6"))) return null;
            const per = pivot.mats.map((mat) => {
              const va = mat.va || "none";
              const gt = d.leaf ? mat.rowT[d.i] : mat.gtot[d.p];
              const raw = d.leaf ? mat.m[d.i] : pivot.ck.map((c) => mat.gm[d.p + "\u00a6" + c]);
              if (va === "none") {
                const cells = d.leaf ? raw : (mode === "row%" ? raw.map((x) => (x != null && gt ? x / gt * 100 : null))
                  : mode === "col%" ? raw.map((x, j) => (x != null && mat.colT[j] ? x / mat.colT[j] * 100 : null))
                    : mode === "baseΔ%" ? raw.map((x) => (x != null && raw[0] ? (x / raw[0] - 1) * 100 : null)) : raw);
                // The Grand Total column under the bench-level % modes follows the law already documented
                // below: % of row lands on 100, % of column is the Excel row÷grand share, and a base-change
                // has no meaningful row aggregate so it prints an em dash. An empty string here used to
                // render as "0" — a number no release ever produced (D-031).
                return { mat, cells, tot: mode === "raw" || mode === "ae" ? gt : mode === "row%" ? 100
                  : mode === "col%" ? (gt != null && mat.G ? gt / mat.G * 100 : null) : null };
              }
              // Show Values As display rows: leaf cells arrived transformed (they live in the matrix); a group row
              // transforms its own subtotals (Excel shows transformed subtotals); a running-total row shows its raw
              // subtotals (last cumulative = subtotal). Documented choice: the Grand Total ROW cells show 100% under
              // every % mode (Excel would re-divide the column total by the grand total there); the Grand Total
              // COLUMN is the aggregate of the displayed cells — % of row lands on 100%, % of grand total on the
              // row's share (the whole-book row ≈ 50.0% when overlapped), % of column on the Excel row÷grand share (raw subtotal ÷ G).
              const cells = (d.leaf || va === "run") ? raw
                : raw.map((x, j) => { const dn = va === "pctG" ? mat.G : va === "pctC" ? mat.colT[j] : gt; return x != null && dn ? x / dn * 100 : null; });
              const nz = cells.filter((x) => x != null);
              const sub = d.leaf ? mat.rowTRaw[d.i] : gt;
              return { mat, cells, tot: va === "run" ? gt : va === "pctC" ? (sub != null && mat.G ? sub / mat.G * 100 : null) : (nz.length ? AGGS[mat.v.a](nz) : null) };
            });
            const lab = d.label === "undefined" ? "(blank)" : d.label;
            return <tr key={di} className={d.leaf ? "" : "pv-grp"}>
              <td className="pv-rh" style={{ paddingLeft: (8 + d.lvl * 16) + "px" }}>
                {!d.leaf && <span className="pv-xb" title={collapsed.has(d.p) ? "expand" : "collapse"} onClick={() => { const n = new Set(collapsed); if (n.has(d.p)) n.delete(d.p); else n.add(d.p); setCollapsed(n); }}>{collapsed.has(d.p) ? "+" : "\u2212"}</span>}
                <span className={d.leaf ? "" : "pv-gl"}>{lab}</span></td>
              {per.flatMap((p2, t) => p2.cells.map((x, j) => <td key={t + "\u00a6" + j} title="double-click = show details" onDoubleClick={() => setDrill({ r: d.p, c: pivot.ck[j], lab, ms: p2.mat.v.m })}>{fmtV(p2.mat, x)}</td>))}
              {per.map((p2, t) => <td key={"t" + t} className="pv-t">{fmtV(p2.mat, p2.tot)}</td>)}</tr>;
          })}
            {pivot && <tr className="pv-grand"><td className="pv-rh">Grand Total</td>{pivot.mats.flatMap((mat, t) => mat.colT.map((x, j) => <td key={t + "\u00a6" + j}>{mat.va !== "none" ? fmtV(mat, mat.va === "run" ? x : (x == null ? null : 100)) : mat.aeMode ? fmtV(mat, x) : mode === "raw" ? fmtN(x, mat.v.m) : ""}</td>))}{pivot.mats.map((mat, t) => <td key={"g" + t} className="pv-t">{mat.va !== "none" ? fmtV(mat, mat.va === "run" ? AGGS[mat.v.a](mat.allVals) : (AGGS[mat.v.a](mat.allVals) ? 100 : null)) : mat.aeMode ? fmtV(mat, mat.grandAE) : mode === "raw" ? fmtN(AGGS[mat.v.a](mat.allVals), mat.v.m) : ""}</td>)}</tr>}</tbody></table></TableScroll>
        {drill && (() => {
          // Match on the REMAPPED labels (a group row's drill.r is the group name), display the RAW ones —
          // Excel Show Details on a group opens the underlying member records with their original values.
          const list = (C?.rows || []).filter((x) => Object.entries(filter).every(([k, v]) => !v || RV(x, k) === v)
            && (rows.length ? (rows.map((d2) => RV(x, d2)).join("\u00a6").startsWith(drill.r + "\u00a6") || rows.map((d2) => RV(x, d2)).join("\u00a6") === drill.r) : true)
            && (cols.length ? cols.map((d2) => RV(x, d2)).join("\u00a6") === drill.c : true));
          const f2 = [...rows, ...cols];
          return <div className="pv-drill"><div className="an-cap"><b>Show details</b> — the fact rows behind <b>{drill.lab}</b>{drill.col !== "all" ? <> × <b>{drill.col}</b></> : null} · {list.length} row{list.length === 1 ? "" : "s"}
            <button className="an-chip" onClick={() => setDrill(null)}>✕ close</button></div>
            <div className="pv-tablewrap"><table className="pv-table"><thead><tr>{f2.map((f) => <th key={f}>{fieldLabel(f)}</th>)}<th>{drill.ms || meas}</th></tr></thead>
              <tbody>{list.slice(0, 50).map((x, i) => <tr key={i}>{f2.map((f) => <td key={f} className="pv-rh">{String(x[B(f)] ?? "—")}</td>)}<td>{fmtN(x[drill.ms || meas], drill.ms || meas)}</td></tr>)}</tbody></table>
              {list.length > 50 ? <span className="an-dim">first 50 of {list.length} shown — Excel would open a new sheet; this bench keeps it inline</span> : null}</div></div>;
        })()}
        </>
      ) : <div className="an-graph" role="img" aria-label={narr} dangerouslySetInnerHTML={{ __html: chartSvg }} />}
      <div className="an-cap"><b>Now showing:</b> {narr}{missNote}{badFilter.length ? ` — this link carried a filter this page could not read (${badFilter.join(", ")}), so this table is UNFILTERED, not the cut the link described` : ""}
        <button className="an-chip" onClick={resetBench}>✕ clear bench — saved views stay</button></div>
      </div>{flOpen && <aside ref={flRef} className={`pv-fl${flOff.x || flOff.y ? " flmoved" : ""}`}
        style={flOff.x || flOff.y ? { transform: `translate(${flOff.x}px,${flOff.y}px)` } : undefined}>
        <div className="pv-flhead" tabIndex={flWide() ? 0 : -1} onPointerDown={flGrab} onKeyDown={flNudge} onDoubleClick={flHome}
             title={flWide() ? "drag to park this panel clear of the table · arrow keys nudge it · double-click or Enter puts it back" : null}>
          <b>PivotTable Field List</b>{flWide() && <span className="pv-flhint" aria-hidden="true">⠿ drag to move{flOff.x || flOff.y ? " · ⤺ home" : ""}</span>}
          {flWide() && (flOff.x || flOff.y) ? <button className="pv-del" aria-label="return the field list to the side of the table" title="back to the side of the table" onClick={flHome}>⤺</button> : null}
        </div>
        <div className="pv-flt">Choose fields to add to report:</div>
        <input className="pv-fsearch" aria-label="search the fields on this cube" placeholder="Search" value={fq} onChange={(e) => setFq(e.target.value)} />
        <div className="pv-fcheck">
          {[...schema.dims, ...schema.meas].filter((x) => !fq || x.toLowerCase().includes(fq.toLowerCase())).map((x) => {
            const isM = schema.meas.includes(x);
            const on = isM ? vals.some((v) => v.m === x) : rows.some((t) => B(t) === x) || cols.some((t) => B(t) === x) || Object.keys(filter).some((k) => B(k) === x);
            return <label key={x} className="pv-grip" draggable title={isM ? "drag to Σ Values · tick adds to Values" : "drag to a zone · tick adds to Rows"}
              onDragStart={(e) => { setDrag({ f: x, src: "picker" }); dragX.current = { consumed: false, pos: null }; e.dataTransfer.setData("text/plain", x); e.dataTransfer.effectAllowed = "move"; }} onDragEnd={dragEnd}>
              <input type="checkbox" checked={on} onChange={(e) => (isM ? toggleValue(x, e.target.checked) : toggleField(x, e.target.checked))} />{isM ? "Σ " : ""}{fieldLabel(x)}</label>;
          })}
        </div>
        <div className="pv-flzones">
          <div className={`pv-fz${overZ === "filters" ? " overz" : ""}`} onDragOver={(e) => { e.preventDefault(); dragX.current.pos = null; setCaret(null); setOverZ("filters"); }} onDragLeave={() => setOverZ(null)} onDrop={(e) => { e.preventDefault(); drop("filters"); }}>
            <b>Filters</b>{Object.keys(filter).map((d) => <span key={d} className="pv-pill2"><span className="pv-grip" draggable onDragStart={() => { setDrag({ f: d, src: "zfilters" }); dragX.current = { consumed: false, pos: null }; setCaret(null); }} onDragEnd={dragEnd}>{d}</span>
              <select aria-label={`filter ${fieldLabel(d)} to`} value={filter[d]} onChange={(ev) => setFilter({ ...filter, [d]: ev.target.value })}><option value="">(All)</option>{domOpts(d).map((v2) => <option key={String(v2)} value={String(v2)}>{String(v2)}</option>)}</select>
              <button className="pv-del" aria-label="duplicate this field" title="duplicate field — Excel names the copy Field2" onClick={() => dupDim("filters", d, 0)}>⧉</button>
              <button className="pv-del" aria-label="remove this field from the cut" onClick={() => removeField(d)}>×</button></span>)}{!Object.keys(filter).length && <i>drag fields here</i>}</div>
          <div className={`pv-fz${overZ === "cols" ? " overz" : ""}`} onDragOver={(e) => { e.preventDefault(); if (fits("cols")) setPos("cols", cols.length); else { dragX.current.pos = null; setCaret(null); } setOverZ("cols"); }} onDragLeave={() => setOverZ(null)} onDrop={(e) => { e.preventDefault(); drop("cols"); }}>
            <b>Columns</b>{cols.map((f, i) => [caretAt("cols", i), <span key={f} className="pv-pill2" onDragOver={(e) => { e.preventDefault(); e.stopPropagation(); e.dataTransfer.dropEffect = "move"; const b = e.currentTarget.getBoundingClientRect(); const k = i + (e.clientX > b.left + b.width / 2 ? 1 : 0); if (fits("cols")) setPos("cols", k); else { dragX.current.pos = null; setCaret(null); } }}><span className="pv-grip" draggable onDragStart={() => { setDrag({ f, src: "zcols" }); dragX.current = { consumed: false, pos: null }; setCaret(null); }} onDragEnd={dragEnd}>{fieldLabel(f)}</span>
              <select aria-label={`move ${fieldLabel(f)} between zones`} value="" onChange={(ev) => { const t = ev.target.value; if (t === "-2") reorder(cols, setCols, i, -1); else if (t === "2") reorder(cols, setCols, i, 1); else if (t === "sdesc") setZsort({ ...zsort, [f]: "desc" }); else if (t === "sasc") { const n = { ...zsort }; delete n[f]; setZsort(n); } else if (t) moveTo(f, t); }}><option value="">move…</option><option value="-2">← left</option><option value="2">→ right</option><option value="rows">→ Rows</option><option value="filters">→ Filters</option><option value="sasc">⍐ A→Z</option><option value="sdesc">⍑ Z→A</option></select>
              <button className="pv-del pv-gbtn" aria-label="group the values of this field" title="group values — Excel Group Selection" onClick={() => toggleGsf(f)}>⊞</button>
              <button className="pv-del" aria-label="duplicate this field" title="duplicate field — Excel names the copy Field2" onClick={() => dupDim("cols", f, i)}>⧉</button>
              <button className="pv-del" aria-label="remove this field from the cut" onClick={() => removeField(f)}>×</button>{groupPop(f)}</span>])}{caretAt("cols", cols.length)}{!cols.length && <i>drag fields here</i>}</div>
          <div className={`pv-fz${overZ === "rows" ? " overz" : ""}`} onDragOver={(e) => { e.preventDefault(); if (fits("rows")) setPos("rows", rows.length); else { dragX.current.pos = null; setCaret(null); } setOverZ("rows"); }} onDragLeave={() => setOverZ(null)} onDrop={(e) => { e.preventDefault(); drop("rows"); }}>
            <b>Rows</b>{rows.map((f, i) => [caretAt("rows", i), <span key={f} className="pv-pill2" onDragOver={(e) => { e.preventDefault(); e.stopPropagation(); e.dataTransfer.dropEffect = "move"; const b = e.currentTarget.getBoundingClientRect(); const k = i + (e.clientX > b.left + b.width / 2 ? 1 : 0); if (fits("rows")) setPos("rows", k); else { dragX.current.pos = null; setCaret(null); } }}><span className="pv-grip" draggable onDragStart={() => { setDrag({ f, src: "zrows" }); dragX.current = { consumed: false, pos: null }; setCaret(null); }} onDragEnd={dragEnd}>{fieldLabel(f)}</span>
              <select aria-label="move this field" value="" onChange={(ev) => { const t = ev.target.value;
                if (t === "-2") reorder(rows, setRows, i, -1); else if (t === "2") reorder(rows, setRows, i, 1);
                else if (t === "sdesc") { const v = { ...vsort }; delete v[f]; delete v[meas]; setVsort(v); setZsort({ ...zsort, [f]: "desc" }); }
                else if (t === "sasc") { const v = { ...vsort }; delete v[f]; delete v[meas]; setVsort(v); const n = { ...zsort }; delete n[f]; setZsort(n); }
                // Excel Sort Largest→Smallest on this level: keyed by the FIRST Σ Values field (hash gains vsort=deaths:desc);
                // clears any label sort on this pill — one sort mode per level. ⍐/⍑ above restore label order (delete vsort).
                else if (t === "vdesc" || t === "vasc") { const v = { ...vsort }; delete v[f]; v[meas] = t === "vdesc" ? "desc" : "asc"; setVsort(v); const n = { ...zsort }; delete n[f]; setZsort(n); }
                else if (t) moveTo(f, t); }}><option value="">move…</option><option value="-2">↑ outer</option><option value="2">↓ inner</option><option value="cols">→ Columns</option><option value="filters">→ Filters</option><option value="sasc">⍐ A→Z</option><option value="sdesc">⍑ Z→A</option><option value="vdesc">⤓ high→low</option><option value="vasc">⤒ low→high</option></select>
              <button className="pv-del pv-gbtn" aria-label="group the values of this field" title="group values — Excel Group Selection" onClick={() => toggleGsf(f)}>⊞</button>
              <button className="pv-del" aria-label="duplicate this field" title="duplicate field — Excel names the copy Field2" onClick={() => dupDim("rows", f, i)}>⧉</button>
              <button className="pv-del" aria-label="remove this field from the cut" onClick={() => removeField(f)}>×</button>{groupPop(f)}</span>])}{caretAt("rows", rows.length)}{!rows.length && <i>drag fields here</i>}</div>
          <div className={`pv-fz${overZ === "values" ? " overz" : ""}`} onDragOver={(e) => { e.preventDefault(); if (fits("values")) setPos("values", vals.length); else { dragX.current.pos = null; setCaret(null); } setOverZ("values"); }} onDragLeave={() => setOverZ(null)} onDrop={(e) => { e.preventDefault(); drop("values"); }}>
            <b>Σ Values</b>{vals.map((v, i) => [caretAt("values", i), <span key={i} className="pv-pill2" title="double-click = Value Field Settings (name · summarize · show data as)" onDoubleClick={(e) => { if (!e.target.closest("select,button,input,.pv-vsf")) setVsf(i); }} onDragOver={(e) => { e.preventDefault(); e.stopPropagation(); e.dataTransfer.dropEffect = "move"; const b = e.currentTarget.getBoundingClientRect(); const k = i + (e.clientX > b.left + b.width / 2 ? 1 : 0); if (fits("values")) setPos("values", k); else { dragX.current.pos = null; setCaret(null); } }}><span className="pv-grip" draggable onDragStart={() => { setDrag({ f: v.m, v: i, src: "zvalues" }); dragX.current = { consumed: false, pos: null }; setCaret(null); }} onDragEnd={dragEnd}>{vlab[i]}</span>
              <select aria-label="summarize this value by" value={v.a} disabled={isAEMeasure(v.m)} title={isAEMeasure(v.m) ? "A/E always divides summed actual claims by summed expected claims" : undefined} onChange={(ev) => setVals(vals.map((x, j) => (j === i ? { ...x, a: ev.target.value } : x)))}>{Object.keys(AGGS).map((a) => <option key={a} value={a}>{a}</option>)}</select>
              {/* Excel Show Values As — one choice per value field, written to the hash as vas= (aligned with meas=). */}
              <select aria-label={"Show values as — " + vlab[i]} title={isAEMeasure(v.m) ? "A/E is always shown as actual ÷ expected; other value transforms do not apply" : "Show Values As — " + vlab[i]} value={v.s || "none"} disabled={isAEMeasure(v.m)} onChange={(ev) => setVals(vals.map((x, j) => (j === i ? { ...x, s: ev.target.value } : x)))}><option value="none">as is</option>{Object.entries(VASN).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
              <select aria-label="move this value field" value="" onChange={(ev) => reorder(vals, setVals, i, +ev.target.value)}><option value="">move…</option><option value="-1">←</option><option value="1">→</option></select>
              <button className="pv-del" aria-label="remove this value" onClick={() => setVals(vals.filter((_, j) => j !== i))}>×</button>
              {/* Excel Value Field Settings — dblclick the value field button. Same three controls as the pill's own
                  selects; every change writes the SAME vals entry (one source of truth → same agg=/vas=/vlab= hash). */}
              {vsf === i && <span className="pv-vsf" role="dialog" aria-label={"Value Field Settings — " + vlab[i]}>
                <b>Value Field Settings — {vlab[i]}</b>
                <label>Custom label<input aria-label="Custom label" value={v.l || ""} placeholder={isAEMeasure(v.m) ? "auto: actual ÷ expected (A/E)" : "auto: " + AGGL(v.a) + " of " + v.m} onChange={(ev) => setVals(vals.map((x, j) => (j === i ? { ...x, l: ev.target.value || undefined } : x)))} /></label>
                <label>Summarize by<select aria-label="Summarize by" value={v.a} disabled={isAEMeasure(v.m)} onChange={(ev) => setVals(vals.map((x, j) => (j === i ? { ...x, a: ev.target.value } : x)))}>{Object.keys(AGGS).map((a) => <option key={a} value={a}>{a}</option>)}</select></label>
                <label>Show data as<select aria-label="Show data as" value={v.s || "none"} disabled={isAEMeasure(v.m)} onChange={(ev) => setVals(vals.map((x, j) => (j === i ? { ...x, s: ev.target.value } : x)))}><option value="none">as is</option>{Object.entries(VASN).map(([k, lab2]) => <option key={k} value={k}>{lab2}</option>)}</select></label>
                <span className="an-dim">live-apply · Esc / click away closes · writes agg= vas= vlab= to the link</span></span>}</span>])}{caretAt("values", vals.length)}{!vals.length && <i>drag a measure here</i>}
            {vals.length > 1 && <div className="an-dim pv-flnote">table shows every value · charts plot the first</div>}</div>
        </div>
      </aside>}</div>
      </>}
      <div className="pv-library">
        <div className="pv-libhead"><b>Examples</b><span className="an-dim">ready-made cuts — click to load</span></div>
        <div className="pv-lib">{EXAMPLES.map((x) => (
          <button key={x.name} className={`an-chip pv-preset${cube === x.cube && rows.join() === (x.rows || []).join() && cols.join() === (x.cols || []).join() ? " on" : ""}`} onClick={() => applyCfg(x)}>{x.name}</button>))}</div>
        <div className="pv-libhead"><b>Saved views</b><span className="an-dim">stored in this browser — survive resets</span>
          {saved.length > 0 && <button className="an-chip" onClick={exportSaved}>⤓ export JSON</button>}
          <label className="an-chip pv-import">⤒ import JSON
            <input type="file" accept="application/json,.json" onChange={(e) => { const f2 = e.target.files?.[0]; if (f2) importSaved(f2); e.target.value = ""; }} /></label></div>
        <div className="pv-lib">
          {saved.map((v) => (
            <span key={v.name} className="pv-saved">
              <button className="an-chip" onClick={() => applyCfg(v.cfg, v.name)}>{v.name}</button>
              <button className="pv-del" aria-label="delete this saved view" title="delete saved view" onClick={() => { if (window.confirm(`Delete saved view "${v.name}"?`)) persistSaved(saved.filter((x) => x.name !== v.name)); }}>×</button>
            </span>))}
          {!saved.length && <span className="an-dim">nothing saved yet</span>}
          {cube && <span className="pv-save">
            <input value={pname} onChange={(e) => setPname(e.target.value)} placeholder="name this view"
              onKeyDown={(e) => { if (e.key === "Enter" && pname.trim()) { persistSaved([...saved.filter((x) => x.name !== pname.trim()), { name: pname.trim(), cfg: { cube, rows, cols, meas, agg, mode, chart, filter, groups } }]); setPname(""); } }} />
            <button className="an-chip" disabled={!pname.trim()} onClick={() => { persistSaved([...saved.filter((x) => x.name !== pname.trim()), { name: pname.trim(), cfg: { cube, rows, cols, meas, agg, mode, chart, filter, groups } }]); setPname(""); }}>💾 save</button>
          </span>}
        </div>
      </div>
    </div>
  );
}
