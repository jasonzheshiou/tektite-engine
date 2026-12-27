// Shared chart-formatting kit (goal: fix presentation defects across all graphs).
// Research verdict (Tufte + dashboard practice): quiet but VISIBLE full-width gridlines at
// round ("nice") ticks, axis baseline, tick labels that never collide with each other or the
// data. Renderers import these instead of hand-rolling 3-point grids.
// ── the deck's mark grammar, shared by every chart in the app ──────────────────
// Read off the printed figures (docs/figure_parity/deck-p08-fig06.png, deck-p15-fig10.png):
//   what actually happened  = dots (orange, weekly · sign-coloured, annual)
//   the model or the smoothed line = a solid line
//   a fitted or alternative series = a dashed line
//   a range                 = a pale fill
// Dots are an HTML overlay, not SVG circles: every story chart paints into a stretched
// viewBox (preserveAspectRatio="none"), which would squash a <circle> into an ellipse,
// and a stretched marker cannot honour the phone minimum in rendered px (D-124).
import React from "react";

// pts: [{x: percent across the plot, y: percent down the plot, cls?, title?}]
export const DotLayer = ({ pts, cls = "" }) => (
  <span className={`stx-dots ${cls}`} aria-hidden="true">
    {pts.map((p, i) => <i key={i} className={p.cls || ""} style={{ left: `${p.x}%`, top: `${p.y}%` }}
      {...(p.title ? { "data-t": p.title } : {})} />)}
  </span>
);

// Percent positions for a series, from a chart's own X/Y that already return percentages.
export const dotPts = (rows, key, X, Y, filt) => rows
  .map((r, i) => (r[key] == null || (filt && !filt(r, i)) ? null : { x: X(i), y: Y(r[key]), title: String(r[key]) }))
  .filter(Boolean);

// A legend swatch that is the same mark the chart draws (a dot for a dot series).
export const Swatch = ({ kind, cls = "" }) => <i className={`stx-swatch ${kind} ${cls}`} />;

// Research verdict (Tufte + dashboard practice): quiet but VISIBLE full-width gridlines at
// round ("nice") ticks, axis baseline, tick labels that never collide with each other or the
// data. Renderers import these instead of hand-rolling 3-point grids.
export const niceTicks = (lo, hi, n = 4) => {
  if (!(hi > lo)) return [lo];
  const raw = (hi - lo) / n, mag = 10 ** Math.floor(Math.log10(raw)), nrm = raw / mag;
  const step = (nrm < 1.5 ? 1 : nrm < 3.5 ? 2 : nrm < 7.5 ? 5 : 10) * mag;
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + step * 1e-9; v += step) out.push(+v.toFixed(10));
  return out;
};
export const fmtTick = (v) => (Math.abs(v) >= 1000 ? v.toLocaleString("en-AU") : `${+v.toFixed(1)}`);
// full-width dashed gridlines at nice values + right-aligned tick labels
export const gridY = (lo, hi, x0, w, y0, h, n = 4, tickFmt = fmtTick) =>
  niceTicks(lo, hi, n).map((v) => {
    const y = (y0 + (hi - v) / (hi - lo || 1) * h).toFixed(1);
    return `<line x1="${x0}" x2="${x0 + w}" y1="${y}" y2="${y}" stroke="var(--hair2)" stroke-dasharray="3 5"/>
      <text x="${x0 - 6}" y="${y}" fill="var(--dim)" font-size="8.5" text-anchor="end" dominant-baseline="middle">${tickFmt(v)}</text>`;
  }).join("");
export const axisBase = (x0, w, y0, h) => `<line x1="${x0}" x2="${x0 + w}" y1="${(y0 + h).toFixed(1)}" y2="${(y0 + h).toFixed(1)}" stroke="var(--hair2)"/>`;
// x tick labels thinned so labels never touch: ~1 per 46 px, last point always labelled
// On a phone the viewBox paints at roughly half scale, so 46 user-units is only ~25 px on the
// screen: labels that "fit" in user units collide in the real world. Sized by rendered px (D-124).
export const narrowView = () => typeof window !== "undefined" && window.innerWidth < 430;
export const xLabels = (n, x0, w, yBase, lab) => {
  if (!n) return "";
  const per = narrowView() ? 64 : 46, touch = narrowView() ? 42 : 30;
  const fit = Math.max(2, Math.floor(w / per)), step = Math.max(1, Math.ceil(n / fit));
  let s = "", lastX = -1e9;
  const put = (i) => {
    const x = n > 1 ? x0 + i / (n - 1) * w : x0 + w / 2;
    if (x - lastX < touch) return; // never let adjacent labels touch
    lastX = x;
    // The first and last tick keeps its own anchor so it cannot spill over the edge of the plot:
    // centred, the opening year label reached the leftmost y-axis number and the two touched.
    const anchor = i === 0 ? "start" : i === n - 1 ? "end" : "middle";
    s += `<text x="${x.toFixed(1)}" y="${yBase}" fill="var(--dim)" font-size="8" text-anchor="${anchor}">${lab(i)}</text>`;
  };
  for (let i = 0; i < n; i += step) put(i);
  if (n > 1) put(n - 1);
  return s;
};
// collision-free end-of-line labels: items [{L, want}] → same objects with .ly spread ≥ gap inside [yTop, yBot]
export const spread = (items, yTop, yBot, gap = 10) => {
  const it = [...items].sort((a, b) => a.want - b.want);
  let prev = -1e9;
  for (const o of it) { o.ly = Math.max(o.want, yTop, prev + gap); prev = o.ly; }
  if (prev > yBot) { let nxt = yBot; for (let i = it.length - 1; i >= 0; i--) { it[i].ly = Math.min(it[i].ly, nxt); nxt = it[i].ly - gap; } }
  return it;
};

// p-values and α are printed with the digits a reader needs to check the rule against them.
// toFixed(4) made two different α both read "α = 0.0004" while one kept 10 findings and the other 9,
// and it printed "α = 0.0000" at the strict stops — a number a reader cannot act on (round 26).
export const fmtAlpha = (v) => { const n = Number(v); if (!isFinite(n)) return "—";
  if (n === 0) return "< 0.000001"; return n >= 0.01 ? n.toFixed(3) : n.toPrecision(2); };
export const fmtP = (p) => { const n = Number(p); if (!isFinite(n)) return "p = —";
  if (n === 0) return "p < 0.000001"; return "p = " + (n >= 0.01 ? n.toFixed(3) : n.toPrecision(2)); };
