// v3_reference.mjs — the javascript the Overview used to run, frozen for the gate.
//
// Round 323 moved every detector into python (py_mortality/v3facts.py) because the
// browser must not be a second calculator (D-079). This file is a verbatim copy of
// the derivation as it stood at that moment, kept so scripts/v3_parity.py can go on
// proving the python equals it. Nothing in the app imports this file; do not edit it
// to match python — the point of the comparison is that the two were written apart.
const mean = (a) => a.reduce((x, y) => x + y, 0) / a.length;
const sd = (a) => Math.sqrt(mean(a.map((x) => (x - mean(a)) ** 2))) || 1;
const welch = (a, b) => { const d = Math.sqrt(sd(a) ** 2 / a.length + sd(b) ** 2 / b.length) || 1; return Math.abs(mean(a) - mean(b)) / d; };

export function v3Derived(bundle) {
    const wf = bundle?.control?.facts?.weekly, mf = bundle?.control?.facts?.monthly;
    const sdrF = bundle?.control?.facts?.annualSdr, ax = bundle?.control?.facts?.agesex;
    const wk = ((bundle?.overview?.blocks || []).find((b) => b.k === "linechart" && b.band)?.rows || [])
      .filter((r) => r.actual != null);
    const byC = {};
    for (const [c, m, a, p] of mf?.rows || []) { if (a == null || p == null) continue; (byC[c] = byC[c] || []).push(a - p); }
    const ct = {};
    for (const c in byC) { if (["AllCauses", "RespSub"].includes(c) || byC[c].length < 6) continue;
      ct[c] = mean(byC[c]) / sd(byC[c]) * Math.sqrt(byC[c].length); }
    const ai = wf?.causes.indexOf("All Deaths");
    const pk = {}, wkY = {}, share = {}, totY = {};
    for (const [y, w, c, v] of wf?.rows || []) {
      if (v == null) continue;
      if (c === ai) { pk[y] = Math.max(pk[y] || 0, v); totY[y] = (totY[y] || 0) + v; (wkY[y] = wkY[y] || [])[w - 1] = v; }
      (share[y] = share[y] || {})[wf.causes[c]] = (share[y]?.[wf.causes[c]] || 0) + v;
    }
    const yrs = Object.keys(pk).map(Number).sort();
    // The printed report's basis, exported whole (owner ruling 2026-12-10): doctor-certified deaths
    // against their own 2015–19 line. Series, line and gap all come from the engine (D-079).
    const sdr = sdrF?.doctorCertified || [];
    const fit = (sdrF?.trendDc1519 || []).length === sdr.length ? sdrF.trendDc1519 : null;
    const engGaps = (sdrF?.gapDcPct || []).length === sdr.length ? sdrF.gapDcPct : null;
    const y5 = sdr.slice(0, 5);
    const sdrGapPct = engGaps ? engGaps[engGaps.length - 1] : (fit ? (sdr[10] / fit[10] - 1) * 100 : null);
    const sdrT = fit ? Math.abs(sdrGapPct) / (sd(y5.map((v, i) => (v / fit[i] - 1) * 100)) || 1) : null;
    const ageTot = ax ? ax.ages.map(() => 0) : [], bySex = ax ? ax.ages.map(() => ax.sexes.map(() => 0)) : [];
    let tot = 0;
    for (const [s, a, , v] of ax?.rows || []) { if (v == null) continue; ageTot[a] += v; bySex[a][s] += v; tot += v; }
    const bi = ax?.sexes.indexOf("Female") ?? 0;
    const share85 = ageTot[4] / tot * 100, fem85 = bySex[4][bi] / ageTot[4] * 100;
    const share75p = (ageTot[3] + ageTot[4]) / tot * 100, u65 = (ageTot[0] + ageTot[1]) / tot * 100;
    // card-1 measurements
    const nAbove = wk.filter((r) => r.above_high).length, nBelow = wk.filter((r) => r.below_low).length;
    const nOut = nAbove + nBelow;
    const bandT = Math.abs(nOut - 52 * 0.05) / Math.sqrt(52 * 0.05);
    let worstIdx = 0; wk.forEach((r, i) => { if (Math.abs(r.excess) > Math.abs(wk[worstIdx].excess)) worstIdx = i; });
    const worst = wk[worstIdx];
    const cum = wk.map((r) => r.cum_excess), we = wk.map((r) => r.excess);
    const worstT = worst ? Math.abs(worst.excess) / (sd(we) || 1) : 0;
    let smoothOut = 0;
    const ma = wk.map((r, i) => { const win = wk.slice(Math.max(0, i - 4), i + 1);
      const v = mean(win.map((x) => x.actual)), lo = mean(win.map((x) => x.pred_low)), hi = mean(win.map((x) => x.pred_high));
      if (v < lo || v > hi) smoothOut++;
      return { v, lo, hi }; });
    const halvesT = welch(we.slice(0, 26), we.slice(26));
    const H1 = mean(we.slice(0, 26)) * 26, H2 = mean(we.slice(26)) * 26;
    // per-cause halves + flip scan (aggregates excluded)
    const halfTot = {};
    for (const [c, m, a, p] of mf?.rows || []) { if (a == null || p == null) continue;
      halfTot[c] = halfTot[c] || { h1: 0, h2: 0 }; halfTot[c][+m.slice(5) <= 6 ? "h1" : "h2"] += a - p; }
    let flip = null;
    for (const c in halfTot) { if (["AllCauses", "RespSub"].includes(c)) continue;
      const { h1, h2 } = halfTot[c];
      if (h1 * h2 < 0 && Math.min(Math.abs(h1), Math.abs(h2)) > 100) {
        const arr = byC[c] || []; const t = welch(arr.slice(0, 6), arr.slice(6));
        if (!flip || Math.abs(h2 - h1) > Math.abs(flip.h2 - flip.h1)) flip = { c, h1, h2, t };
      } }
    const flips = Object.entries(halfTot).filter(([c]) => !["AllCauses", "RespSub"].includes(c))
      .map(([c, v]) => ({ c, ...v, d: v.h2 - v.h1 })).sort((a, b) => Math.abs(b.d) - Math.abs(a.d)).slice(0, 6);
    const gaps = engGaps || (fit ? sdr.map((v, i) => (v / fit[i] - 1) * 100) : []);
    let dipIdx = 0; gaps.forEach((g, i) => { if (g != null && gaps[dipIdx] != null && g < gaps[dipIdx]) dipIdx = i; });
    const gapSlope = gaps[10] != null && gaps[7] != null ? gaps[10] - gaps[7] : null;
    const nAboveFit = gaps.slice(5).filter((g) => g != null && g > 0).length;
    const corY = {}; for (const y of yrs) corY[y] = (share[y]?.["CoronerRef"] || 0) / totY[y] * 100;
    const corHist = yrs.filter((y) => y !== 2025).map((y) => corY[y]);
    const corT = Math.abs(corY[2025] - mean(corHist)) / (sd(corHist) || 1);
    const allShift = [];
    for (const c of (wf ? wf.causes.filter((x) => x !== "All Deaths") : [])) {
      const bs = [2015, 2016, 2017, 2018, 2019].map((y) => (share[y]?.[c] || 0) / (totY[y] || 1) * 100);
      const now = (share[2025]?.[c] || 0) / (totY[2025] || 1) * 100;
      if (mean(bs) < 1) continue;
      allShift.push({ c, b: mean(bs), n: now, d: now - mean(bs) });
    }
    const shiftSc = sd(allShift.map((x) => x.d)) || 1;
    const topShift = allShift.slice().sort((a, b) => Math.abs(b.d) - Math.abs(a.d))[0] || { c: "Heart", b: 0, n: 0, d: 0 };
    const mixT = Math.abs(topShift.d) / shiftSc;
    const mixTop = allShift.slice().sort((a, b) => b.b - a.b).slice(0, 6);
    const foot = wk.map((r) => (r.actual_excl_covid != null ? r.actual - r.actual_excl_covid : null));
    const footPeak = Math.max(...foot.filter((x) => x != null)), footNow = [...foot].reverse().find((x) => x != null) ?? 0;
    const movers = Object.entries(ct).map(([c, t]) => ({ c, t, x: mean(byC[c]) * byC[c].length }))
      .sort((a, b) => Math.abs(b.t) - Math.abs(a.t));
    return { wk, byC, ct, movers, pk, wkY, share, totY, yrs, sdr, fit, sdrGapPct, sdrT, ax, ageTot, bySex, tot, bi,
      share85, fem85, share75p, u65, nAbove, nBelow, nOut, bandT, worst, worstIdx, cum, we, worstT, ma, smoothOut,
      halvesT, H1, H2, halfTot, flip, flips, gaps, dipIdx, gapSlope, nAboveFit, corY, corT, allShift, topShift,
      mixT, mixTop, foot, footPeak, footNow };
}
