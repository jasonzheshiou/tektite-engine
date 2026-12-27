/* --card--
{
  "name": "the inference battery code",
  "plain": "draws the Inference frame's evidence: reads the verdict battery python ran on these bytes and prints every finding with its statistic, p-value and a small chart of the very evidence it judged",
  "uses": [
    "verification",
    "fp-ztests",
    "pivot-lab"
  ],
  "exempt": "it runs nothing — families() reads the battery the engine exported; a bundle without it gets the honest sentence instead (D-079)",
  "lane": "inference"
}
--card-- */
// engine/inference/inference-code.jsx — the study interrogated: run a battery of plain statistical tests
// over the exported cubes, print every finding with its statistic, p-value and a
// graph that shows the evidence. Pure arithmetic (same exported facts the Engine
// ran — no model, no guessing). Honest by design: every test shows what it assumes,
// multiple-testing is marked, and weak evidence says so in words.
import React, { useEffect, useMemo, useState } from "react";
import { gridY, axisBase, xLabels, niceTicks, fmtP, fmtAlpha } from "../../react_port/src/ui/chartkit.jsx";
import { engineJump } from "../../react_port/src/ui/common.jsx";
import { buildCube } from "../pivots/pivot-lab.jsx";
import { CN } from "../../react_port/src/ui/overview3.jsx";
// A raw column key is not a reader's name for a cause (D-035); pairs are joined with " × ".
const plainName = (s) => String(s == null ? "" : s).split(" × ").map((x) => CN[x.trim()] || x.trim()).join(" × ");

const fmtN = (v) => Math.round(v).toLocaleString();
const COLORS = ["var(--amber)", "var(--blue)", "var(--violet)", "var(--green)", "var(--faint)", "#7fd1c1", "#d98fae"];
const svgHead = (h) => `<svg viewBox="0 0 640 ${h || 300}" class="ov2-chart">`;

/* Design B (2026-12-07): every row carries its evidence drawn small — the same
   series the full click-card graph uses, so the eye compares shapes before
   reading numbers. Colors: green = rises and holds, red = falls and holds,
   faint = exploratory; amber dot marks the spot the finding points at. */
function Spark({ sp, sig }) {
  if (!sp) return <span className="inf-spark" />;
  const W = 196, H = 40, P = 5;
  let body = "";
  if (sp.k === "line") {
    const vals = sp.vals, pos = vals.filter((v) => v > 0);
    const lo = (pos.length ? Math.min(...pos) : 0) * 0.9, hi = (Math.max(...vals) || 1) * 1.06;
    const X = (i) => P + (vals.length > 1 ? i / (vals.length - 1) : 0.5) * (W - 2 * P);
    const Y = (v) => P + ((hi - v) / (hi - lo || 1)) * (H - 2 * P);
    const col = !sig ? "var(--faint)" : sp.good === undefined || sp.good === null ? "var(--blue)" : sp.good ? "var(--green)" : "var(--red)";
    body = `<polyline points="${vals.map((v, i) => `${X(i).toFixed(1)},${Y(v).toFixed(1)}`).join(" ")}" fill="none" stroke="${col}" stroke-width="2"/>`
      + `<circle cx="${X(vals.length - 1).toFixed(1)}" cy="${Y(vals[vals.length - 1]).toFixed(1)}" r="${sp.hot != null ? 4.5 : 3}" fill="${sp.hot != null ? "var(--st-obs, #b34f16)" : col}"/>`;
  } else if (sp.k === "bars") {
    const mx = Math.max(...sp.vals.map(Math.abs)) || 1, mid = H / 2, bw = (W - 2 * P) / sp.vals.length;
    body = `<line x1="${P}" y1="${mid}" x2="${W - P}" y2="${mid}" stroke="var(--hair)"/>`
      + sp.vals.map((v, i) => { const h = (Math.abs(v) / mx) * (H / 2 - 3);
          return `<rect x="${(P + i * bw + 2).toFixed(1)}" y="${(v >= 0 ? mid - h : mid).toFixed(1)}" width="${(bw - 4).toFixed(1)}" height="${Math.max(1.5, h).toFixed(1)}" fill="${v >= 0 ? "var(--green)" : "var(--blue)"}" opacity=".9"/>`; }).join("");
  } else if (sp.k === "dots") {
    const xs = sp.pts.map((p) => p[0]), ys = sp.pts.map((p) => p[1]);
    const x0 = Math.min(...xs), xw = Math.max(...xs) - x0 || 1, y0 = Math.min(...ys), yw = Math.max(...ys) - y0 || 1;
    body = sp.pts.map(([a, b]) => `<circle cx="${(P + ((a - x0) / xw) * (W - 2 * P)).toFixed(1)}" cy="${(H - P - ((b - y0) / yw) * (H - 2 * P)).toFixed(1)}" r="3.2" fill="${sig ? "var(--st-obs, #b34f16)" : "var(--faint)"}" opacity=".85"/>`).join("");
  }
  return <svg className="inf-spark" viewBox={`0 0 ${W} ${H}`} width={W} height={H} dangerouslySetInnerHTML={{ __html: body }} aria-hidden="true" />;
}
const miniLine = (vals, x0, w, y0, h, lo, hi, col, wd) => {
  const p = vals.map((v, i) => v == null ? "" : `${(x0 + (vals.length > 1 ? i / (vals.length - 1) : .5) * w).toFixed(1)},${(y0 + (hi - v) / (hi - lo || 1) * h).toFixed(1)}`).filter(Boolean).join(" ");
  return p ? `<polyline points="${p}" fill="none" stroke="${col}" stroke-width="${wd || 2}"/>` : ""; };

/* ---- the engine's own battery, drawn without being re-tested ----
   `py_mortality/inference.py` runs every test and ships the findings as data
   (words, stat, p, ci, assume, plot). The browser's job here is only to draw
   `plot` — no statistic is computed on this side any more. */
function enginePlot(p, t, big) {
  if (!p) return "";
  // The y-axis numbers hang to the left of the plot and were cut off at the edge of the enlarged
  // card (16-24 px of "55,000" missing on a phone), so the enlarged view takes extra left room.
  const vh = p.k === "bars" ? Math.max(160, 60 + (p.vals.length) * 30) : 300;
  // Both sizes of this graph need the margin, not just the enlarged one: in a phone card the
  // leftmost axis number (45,000 / 12,000 / 3,000) was losing 15-22 px of digits.
  const head = `<svg viewBox="-56 0 696 ${vh}" class="ov2-chart">`;
  if (p.k === "line") {
    const vals = p.vals, pos = vals.filter((v) => v > 0);
    const lo = (pos.length ? Math.min(...pos) : 0) * 0.9, hi = (Math.max(...vals) || 1) * 1.1 || 1;
    const n = vals.length, X = (i) => 46 + (n > 1 ? i / (n - 1) : 0.5) * 520, Y = (v) => 24 + ((hi - v) / (hi - lo || 1)) * 218;
    let s = head + gridY(lo, hi, 46, 520, 24, 218, 4, (v) => fmtN(v)) + axisBase(46, 520, 24, 218);
    // A measured value is a dot; the line behind it is only the run across the period, so it stays
    // quiet. Denser than ~130 points the dots would merge into a band, and the line carries the
    // shape on its own (the printed deck prints its weekly series as dots for the same reason).
    const dotted = n <= 130;
    s += miniLine(vals, 46, 520, 24, 218, lo, hi, dotted ? "var(--st-muted, #4f6373)" : "var(--blue)", dotted ? 1 : 2);
    if (dotted) s += vals.map((v, i) => (v == null ? "" :
      `<circle cx="${X(i).toFixed(1)}" cy="${Y(v).toFixed(1)}" r="3.6" fill="var(--st-obs, #b34f16)" opacity=".92"/>`)).join("");
    if (p.fit) s += `<line x1="${X(0).toFixed(1)}" y1="${Y(p.fit[0]).toFixed(1)}" x2="${X(n - 1).toFixed(1)}" y2="${Y(p.fit[1]).toFixed(1)}" stroke="var(--st-muted, #4f6373)" stroke-width="2" stroke-dasharray="6 4"/>`;
    if (p.chance != null) s += `<line x1="46" y1="${Y(p.chance).toFixed(1)}" x2="566" y2="${Y(p.chance).toFixed(1)}" stroke="var(--st-muted, #4f6373)" stroke-dasharray="4 3"/><text x="566" y="${(Y(p.chance) - 6).toFixed(0)}" text-anchor="end" fill="var(--st-muted, #4f6373)" font-size="9">chance ${p.chance}%</text>`;
    if (p.hot != null && vals[p.hot] != null) s += `<circle cx="${X(p.hot).toFixed(1)}" cy="${Y(vals[p.hot]).toFixed(1)}" r="6" fill="var(--st-obs, #b34f16)" stroke="#fff" stroke-width="1.8"/>`;
    const labs = p.years && p.years.length === n ? p.years.map((y) => String(y).slice(2)) : vals.map((_, i) => String(i + 1));
    return s + xLabels(n, 46, 520, 258, (i) => labs[i] || "")
      // Never draw the finding's own sentence inside the picture: every surface that shows this
      // graph prints the sentence next to it (the tile heading, or the dialog heading), and the
      // copy ran 21-514 px past the edge of a phone card. A sentence is not a chart label.
      + "</svg>";
  }
  if (p.k === "bars") {
    const bh = 26, mx = Math.max(...p.vals.map(Math.abs)) || 1, zero = 320;
    let s = head;
    p.vals.forEach((v, i) => {
      const y = 18 + i * (bh + 6), w = (Math.abs(v) / mx) * 250, x = v >= 0 ? zero : zero - w;
      const lab = (v >= 0 ? "+" : "−") + fmtN(Math.abs(v));
      s += `<text x="${(v < 0 ? x - 6 : 312)}" y="${y + bh / 2 + 3}" text-anchor="end" fill="var(--ink)" font-size="9">${(p.labels && p.labels[i]) || ""}</text>`
        + `<rect x="${x.toFixed(1)}" y="${y}" width="${Math.max(1.5, w).toFixed(1)}" height="${bh - 6}" fill="${v >= 0 ? "var(--green)" : "var(--blue)"}" opacity=".9"/>`
        // A label parked past the right edge of the picture is cut off on a phone (the widest bar
        // ended 20 px outside the graph), so a label that cannot fit outside is drawn inside the bar.
        // Inside means a real inset: flush on the bar end, the bar's own edge reads as a stroke
        // through the last digit, and a bar shorter than its label keeps the label outside the bar.
        + (x + w + 5 + lab.length * 16 <= 636
            ? `<text x="${(x + w + 5).toFixed(1)}" y="${y + bh / 2 + 3}" fill="var(--soft)" font-size="8.5">${lab}</text>`
            : w >= lab.length * 16 + 30
              ? `<text x="${(x + w - 16).toFixed(1)}" y="${y + bh / 2 + 3}" text-anchor="end" fill="#ffffff" font-size="8.5" font-weight="600">${lab}</text>`
              : `<text x="636" y="${y + bh / 2 + 3}" text-anchor="end" fill="var(--soft)" font-size="8.5">${lab}</text>`);
    });
    return s + `<line x1="${zero}" y1="12" x2="${zero}" y2="${18 + p.vals.length * (bh + 6)}" stroke="var(--hair)"/></svg>`;
  }
  if (p.k === "dots") {
    const xs = p.pts.map((q) => q[0]), ys = p.pts.map((q) => q[1]);
    const x0 = Math.min(...xs), xw = Math.max(...xs) - x0 || 1, y0 = Math.min(...ys), yw = Math.max(...ys) - y0 || 1;
    let s = head + axisBase(46, 520, 24, 218);
    p.pts.forEach(([a, b]) => { s += `<circle cx="${(46 + ((a - x0) / xw) * 520).toFixed(1)}" cy="${(240 - ((b - y0) / yw) * 216).toFixed(1)}" r="4.5" fill="var(--st-obs, #b34f16)" opacity=".85"/>`; });
    // Same as the line plot: no sentence inside the picture. A dot plot with no axis numbers of its
    // own says so in words right below it instead of drawing a sentence that cannot fit.
    return s + "</svg>";
  }
  return "";
}

/* ---- the insight chart (owner 2026-12-27) ----
   The reference dashboard's insight card, in this app's skin: the line's A/E year by
   year, each year's counting band shaded, parity dashed and named, the detector's fitted
   segments ("before" / "shock 2020–2022 ×1.42" / "after") and its marker ("shock starts"),
   and both axes named. Python ships every number and every label in `plot` (py_ae/screen
   ._plot_for); this function only places them — no statistic is computed on this side. */
function insightSeries(p, big) {
  const rows = (p.rows || []).filter((r) => r && r.ae != null);
  if (rows.length < 2) return "";
  const L = 46, W = 520, T = 26, PH = 218, H = 324;
  const ref = p.ref != null ? p.ref : 1.0;
  const pool = [ref];
  rows.forEach((r) => { pool.push(r.ae); if (r.lo != null) pool.push(r.lo); if (r.hi != null) pool.push(r.hi); });
  (p.segments || []).forEach((s) => { if (s && s.y != null) pool.push(s.y); });
  (p.fit || []).forEach((q) => { if (q && q.y != null) pool.push(q.y); });
  let lo = Math.min(...pool), hi = Math.max(...pool);
  const pad = (hi - lo || hi || 1) * 0.1;
  lo = Math.max(0, lo - pad); hi = hi + pad;
  const n = rows.length;
  const X = (i) => L + (n > 1 ? i / (n - 1) : 0.5) * W;
  const xi = (y) => { const k = rows.findIndex((r) => r.y === String(y)); return k < 0 ? null : X(k); };
  const Y = (v) => T + ((hi - v) / (hi - lo || 1)) * PH;
  // room left (70) for the A/E tick digits and the rotated axis title, room right (120)
  // for the parity label and the last year's label — the frame must show both in full.
  let s = `<svg viewBox="-70 0 ${W + L + 120} ${H}" class="ov2-chart">`
    + gridY(lo, hi, L, W, T, PH, 4, (v) => v.toFixed(1)) + axisBase(L, W, T, PH);
  const banded = rows.filter((r) => r.lo != null && r.hi != null);
  if (banded.length > 1) {
    const up = banded.map((r) => `${xi(r.y).toFixed(1)},${Y(r.hi).toFixed(1)}`);
    const dn = banded.slice().reverse().map((r) => `${xi(r.y).toFixed(1)},${Y(r.lo).toFixed(1)}`);
    s += `<polygon points="${[...up, ...dn].join(" ")}" fill="rgba(146,110,32,0.16)" stroke="none"/>`;
  }
  if (p.ref != null) {
    const rt = String(p.ref);
    // When a fitted segment ("after") rides the parity line into the right edge, its label and
    // the parity label would print on top of each other — so parity ducks under its own line there.
    const near = (p.segments || []).some((g) => g && g.label && Math.abs(g.y - ref) < (hi - lo) * 0.06
      && xi(g.to) != null && xi(g.to) > L + W * 0.7);
    const ly = Y(ref) + (near ? 12 : -4);
    s += `<line x1="${L}" x2="${L + W}" y1="${Y(ref).toFixed(1)}" y2="${Y(ref).toFixed(1)}" stroke="var(--st-muted, #4f6373)" stroke-width="1.2" stroke-dasharray="2 3"/>`
      + `<text x="${L + W}" y="${ly.toFixed(1)}" text-anchor="end" font-size="9" fill="var(--st-muted, #4f6373)">parity (${rt.includes(".") ? rt : rt + ".0"})</text>`;
  }
  (p.markers || []).forEach((m) => {
    const x = xi(m.x); if (x == null) return;
    s += `<line x1="${x.toFixed(1)}" x2="${x.toFixed(1)}" y1="${T - 8}" y2="${T + PH}" stroke="var(--st-muted, #4f6373)" stroke-width="1" stroke-dasharray="2 2" opacity=".8"/>`;
    if (m.label) s += `<text x="${(x + 4).toFixed(1)}" y="${T - 10}" font-size="9" fill="var(--soft, #5c6f7d)">${m.label}</text>`;
  });
  (p.segments || []).forEach((g) => {
    const a = xi(g.from), b = xi(g.to);
    if (a == null || b == null || a > b) return;
    s += `<line x1="${a.toFixed(1)}" x2="${b.toFixed(1)}" y1="${Y(g.y).toFixed(1)}" y2="${Y(g.y).toFixed(1)}" stroke="var(--ink, #17313f)" stroke-width="1.5" stroke-dasharray="5 3" opacity=".75"/>`;
    if (g.label) s += `<text x="${((a + b) / 2).toFixed(1)}" y="${(Y(g.y) - 5).toFixed(1)}" text-anchor="middle" font-size="9" fill="var(--soft, #5c6f7d)">${g.label}</text>`;
  });
  if (p.fit && p.fit.length > 1) {
    s += `<polyline points="${p.fit.map((q) => { const x = xi(q.x); return x == null ? "" : `${x.toFixed(1)},${Y(q.y).toFixed(1)}`; }).filter(Boolean).join(" ")}" fill="none" stroke="var(--st-muted, #4f6373)" stroke-width="1.8" stroke-dasharray="6 4"/>`;
  }
  s += `<polyline points="${rows.map((r, i) => `${X(i).toFixed(1)},${Y(r.ae).toFixed(1)}`).join(" ")}" fill="none" stroke="var(--st-obs, #b34f16)" stroke-width="1.9"/>`;
  s += rows.map((r, i) => `<circle cx="${X(i).toFixed(1)}" cy="${Y(r.ae).toFixed(1)}" r="2.8" fill="var(--st-obs, #b34f16)"><title>${r.y} · A/E ${r.ae} · obs ${r.c} / exp ${r.e}</title></circle>`).join("");
  return s + xLabels(n, L, W, T + PH + 16, (i) => rows[i].y)
    + `<text x="${L + W / 2}" y="${T + PH + 40}" text-anchor="middle" font-size="9" fill="var(--soft, #5c6f7d)">claim year</text>`
    + `<text x="-46" y="${T + PH / 2}" text-anchor="middle" font-size="9" fill="var(--soft, #5c6f7d)" transform="rotate(-90 -46 ${T + PH / 2})">A/E</text>`
    + "</svg>";
}

/* Where the claim is a window total, not a path: the A/E dot with its counting
   whisker against parity — the same picture the reference draws for those findings. */
function dotsAe(p) {
  const rows = (p.rows || []).filter((r) => r && r.value != null);
  if (!rows.length) return "";
  const L = 60, W = 500, T = 30, RH = 46, PH = Math.max(90, rows.length * RH + 20);
  const pool = [p.ref != null ? p.ref : 1.0];
  rows.forEach((r) => { pool.push(r.value); if (r.lo != null) pool.push(r.lo); if (r.hi != null) pool.push(r.hi); });
  const lo = Math.min(...pool), hi = Math.max(...pool), pad = ((hi - lo) || 0.2) * 0.18;
  const X = (v) => L + ((v - (lo - pad)) / ((hi + pad) - (lo - pad) || 1)) * W;
  let s = `<svg viewBox="0 0 640 ${PH + 56}" class="ov2-chart">` + axisBase(L, W, T, PH);
  if (p.ref != null) {
    s += `<line x1="${X(p.ref).toFixed(1)}" x2="${X(p.ref).toFixed(1)}" y1="${T}" y2="${T + PH}" stroke="var(--st-muted, #4f6373)" stroke-dasharray="2 3"/>`
      + `<text x="${(X(p.ref) + 4).toFixed(1)}" y="${T - 6}" font-size="9" fill="var(--st-muted, #4f6373)">parity (${String(p.ref).includes(".") ? p.ref : p.ref + ".0"})</text>`;
  }
  rows.forEach((r, i) => {
    const y = T + (i + 0.5) * (PH / rows.length);
    s += `<text x="${L}" y="${(y - 9).toFixed(1)}" font-size="9" fill="var(--soft, #5c6f7d)">${r.label}</text>`;
    if (r.lo != null && r.hi != null) {
      s += `<line x1="${X(r.lo).toFixed(1)}" x2="${X(r.hi).toFixed(1)}" y1="${y.toFixed(1)}" y2="${y.toFixed(1)}" stroke="var(--ink, #17313f)" stroke-width="1.4" opacity=".65"/>`
        + `<line x1="${X(r.lo).toFixed(1)}" x2="${X(r.lo).toFixed(1)}" y1="${(y - 4).toFixed(1)}" y2="${(y + 4).toFixed(1)}" stroke="var(--ink, #17313f)" opacity=".65"/>`
        + `<line x1="${X(r.hi).toFixed(1)}" x2="${X(r.hi).toFixed(1)}" y1="${(y - 4).toFixed(1)}" y2="${(y + 4).toFixed(1)}" stroke="var(--ink, #17313f)" opacity=".65"/>`;
    }
    s += `<circle cx="${X(r.value).toFixed(1)}" cy="${y.toFixed(1)}" r="4.5" fill="var(--st-obs, #b34f16)"><title>${r.label} · A/E ${r.value}</title></circle>`
      + `<text x="${(X(r.value) + 9).toFixed(1)}" y="${(y + 3).toFixed(1)}" font-size="9.5" fill="var(--ink, #17313f)">${r.value.toFixed(3)}</text>`;
  });
  return s + `<text x="${L + W / 2}" y="${PH + 44}" text-anchor="middle" font-size="9" fill="var(--soft, #5c6f7d)">A/E (window total)</text></svg>`;
}

/* ---- finding families ---- */
export function families(f) {
  // The engine runs the battery (`py_ae/inference.py`) and this page draws it.
  // A bundle exported before that module existed carries no tests, and this page no
  // longer works them out here: a p-value the tab invented cannot be traced to the run
  // that published it (D-079), so an old bundle gets the honest sentence instead.
  if (!(f && f.z && Array.isArray(f.z.families))) return [];
  return f.z.families.map((g) => ({
    key: g.key, title: g.title, note: g.note,
    tests: g.tests.map((t) => ({
      ...t, spark: t.spark,
      // Every insight draws the evidence it was judged on: the engine-exported plot
      // first (series/dots/bars, py_ae), the older spark only as the fallback it is.
      graph: (big) => (t.plot && t.plot.k === "series" ? insightSeries(t.plot, big)
        : t.plot && t.plot.k === "dots" ? dotsAe(t.plot)
          : t.plot ? enginePlot(t.plot, t, big)
            : enginePlot(t.spark, t, big)),
    })),
  }));
}

export function InferenceLab({ bundle, setHash }) {
  const f = bundle?.control?.facts;
  const fams = useMemo(() => (f ? families(f) : []), [f]);
  const nTests = useMemo(() => fams.reduce((s, x) => s + x.tests.length, 0), [fams]);
  // A run exported before the engine had a battery has nothing to show. Say so out loud,
  // and do not fill the gap with arithmetic invented here (D-109, D-079).
  const noBattery = !(f && f.z && Array.isArray(f.z.families));
  // The engine exports the α it used. If a run did not export one, nothing here makes one
  // up: the tests print their p and go unscored rather than a second calculator guessing (D-137).
  const bonf = (f && f.z && f.z.alpha) || null;
  // The engine grades its own run and exports the word; the page only prints it. A p counted from
  // a simulation can be borderline by the engine's own account and must not wear a tick.
  const verdictOf = (t) => t.verdict || (bonf == null ? "unscored" : t.p < bonf ? "survives" : "exploratory");
  const alphaLabel = bonf == null ? "no α in this run" : fmtAlpha(bonf);
  const open0 = (() => { const m = (window.location.hash || "").match(/open=([^&]+)/); return m ? decodeURIComponent(m[1]) : null; })();
  const [open, setOpen] = useState(open0);
  const cardRef = React.useRef(null);
  const [report, setReport] = useState(/report=1/.test(window.location.hash || ""));
  useEffect(() => {
    const on = () => { const h = window.location.hash || ""; const m = h.match(/open=([^&]+)/); setOpen(m ? decodeURIComponent(m[1]) : null); setReport(/report=1/.test(h)); };
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  useEffect(() => {
    if (!open) return;
    if (cardRef.current) cardRef.current.scrollIntoView({ behavior: "smooth", block: "start" });
    const off = (e) => { if (cardRef.current && !cardRef.current.contains(e.target)) setOpen(null); };
    const esc = (e) => { if (e.key === "Escape") setOpen(null); };
    document.addEventListener("pointerdown", off);
    window.addEventListener("keydown", esc);
    return () => { document.removeEventListener("pointerdown", off); window.removeEventListener("keydown", esc); };
  }, [open]);
  const survivors = useMemo(() => fams.flatMap((x) => x.tests.filter((t) => verdictOf(t) !== "exploratory" && verdictOf(t) !== "consistent").map((t) => ({ t, fam: x }))), [fams, bonf]);
  // The engine exported 'survives' and 'borderline' as different verdicts; a page that prints
  // both as survivors overstates the run (D-298). Count them as the engine named them.
  const sure = survivors.filter((s) => verdictOf(s.t) === "survives").length;
  const reportText = () => [`Inference report — ${survivors.length} of ${nTests} screen tests beat α (${alphaLabel}): ${sure} survive it, ${survivors.length - sure} borderline. Each question carries its own assumption, exported with the test: the χ² tests price every age × gender × occupation × year cell by the assumption curves; the level test assumes pure Poisson counting noise about the expected total.`,
    ...survivors.map((s) => `${s.fam.key} - ${s.t.words} — ${s.t.stat}, ${fmtP(s.t.p)}`)].join("\n");
  useEffect(() => {
    const qs = `#/inference${open ? "?open=" + encodeURIComponent(open) : report ? "?report=1" : ""}`;
    window.history.replaceState(null, "", `${window.location.pathname}${window.location.search}${qs}`);
    window.__OM_INFER = () => fams.map((x) => ({ family: x.key, findings: x.tests.map((t) => ({ id: t.id, words: t.words, stat: t.stat, p: t.p, beatsAlpha: t.p < bonf })) }));
  }, [open, fams, bonf]);

  const active = fams.flatMap((x) => x.tests).find((t) => t.id === open);
  return (
    <div className="an-wrap">
      <h2>Inference lab — <span className="ov2-v2">{nTests} tests over the whole study, each with its evidence graph</span>
        <button className={`an-chip${report ? " on" : ""}`} style={{ marginLeft: ".6rem" }} onClick={() => { setReport(!report); setOpen(null); }}>📋 report — {survivors.length} beat the line · {sure} survive</button></h2>
      {noBattery && <p className="an-hint inf-warn"><b>This run predates the engine’s test battery, so there is nothing to show.</b> The page will not work tests out here — re-run <code>scripts/export_react_snapshot.py</code> and reload, and the engine’s own tests appear.</p>}
      <p className="an-hint"><b>the engine’s own battery, drawn here</b> — every test below was run by the engine before this page was built, and this page only prints what it exported. With {nTests} tests, chance alone lights some up: findings marked <b>“✓ holds”</b> beat α={alphaLabel} — the dashboard's own α, graded per question (the screen corrects per-line streams, never this battery as a family); unmarked ones stayed consistent with expectation. Each question carries its own assumption, exported with the test.</p>
      {active && (() => { const T = active; return (
        <div className="an-graph inf-card" role="img" aria-label={T.words} ref={cardRef}>
          <div className="an-narr"><b>{T.words}</b> — {T.stat}, {fmtP(T.p)}{verdictOf(T) === "survives" ? " · ✓ survives correction" : verdictOf(T) === "borderline" ? ` · borderline — the engine counted this p from ${(T.mc_draws || 0).toLocaleString("en-AU")} simulated pools and calls it approximate, not settled` : ""}
            <button className="an-chip" onClick={() => { navigator.clipboard?.writeText(window.location.href).catch(() => {}); }}>⧉ copy finding link</button>
            <button className="an-chip" onClick={() => engineJump(T.job, setHash)}>⚙ Engine job ▸</button>
            <button className="an-chip" onClick={() => setOpen(null)}>✕ close</button></div>
          <div dangerouslySetInnerHTML={{ __html: T.graph() }} />
          <div className="an-cap"><b>test assumptions:</b> {T.assume}</div>
        </div>); })()}
      {report && (
        <div className="inf-report">
          <div className="inf-rephead">
            <div><b>Findings report</b> — <b>{survivors.length} of {nTests} tests</b> beat α={alphaLabel}, {sure} outright; the rest stayed consistent with expectation — visible, not absent.</div>
            <span className="inf-repbtns">
              <button className="an-chip" onClick={() => { navigator.clipboard?.writeText(reportText()).catch(() => { }); }}>⧉ copy text</button>
              <button className="an-chip" onClick={() => window.print()}>🖨 print / PDF</button>
              <button className="an-chip" onClick={() => setReport(false)}>← all {nTests} tests</button>
            </span>
          </div>
          {survivors.map(({ t, fam }) => (
            <div key={t.id} className="inf-card">
              <div className="an-narr"><b>{t.words}</b> — {t.stat}, {fmtP(t.p)} <span className="an-dim">· {fam.title}</span></div>
              <div dangerouslySetInnerHTML={{ __html: t.graph() }} />
              <div className="an-cap"><b>assumption:</b> {t.assume}</div>
            </div>))}
        </div>)}
      {!report && <div className="inf-jump">jump: {fams.map((fam) => (
        <button key={fam.key} className="an-chip" aria-label={`jump to the ${fam.title.split("·")[0].trim() || fam.key} family — ${fam.title}`} title={fam.title} onClick={() => document.getElementById("inf-" + fam.key)?.scrollIntoView({ behavior: "smooth", block: "start" })}>{fam.title.split("·")[0].trim() || fam.key}</button>))}</div>}
      {!report && fams.map((fam) => (
        <div key={fam.key} id={"inf-" + fam.key} className="inf-fam">
          <div className="inf-famhead"><b>{fam.title}</b><span className="an-dim">{fam.note}</span></div>
          {fam.tests.map((t) => (
            <button key={t.id} className={`inf-row${open === t.id ? " on" : ""}`} title={t.words} onClick={() => setOpen(open === t.id ? null : t.id)}>
              <span className="inf-name">{plainName(t.label || t.cause)}</span>
              <Spark sp={t.spark} sig={verdictOf(t) !== "exploratory"} />
              <span className={`inf-num${verdictOf(t) !== "exploratory" ? " strong" : ""}`}>{t.stat}<small>{fmtP(t.p)}{verdictOf(t) === "survives" ? " · ✓ holds" : verdictOf(t) === "borderline" ? " · borderline" : " · consistent"}</small></span>
            </button>))}
        </div>))}
    </div>
  );
}
