// overview3.jsx — the A/E study's own chart layer: the two figures the Findings frame
// draws from engine-exported grids. The browser places points; every value on them
// was computed by py_ae. The mortality-era v3 graph set left with the 2026-12-20
// scoping sweep (this app answers from its own engine only — owner ruling).

// Name expansion for terse figure labels. The A/E study ships no abbreviations:
// its engine exports whole words ("A/E by benefit", "IP × 2019"), so the map is empty
// and callers pass names through untouched. The mortality-era cause map left with the
// 2026-12-20 scoping sweep.
export const CN = {};

export function aeYearSvg(rows, name) {
  if (!rows || rows.length < 2) return "";
  const X0 = 46, W = 560, Y0 = 26, H = 216, n = rows.length;
  const vals = rows.map((r) => r.ae);
  let lo = Math.min(1, ...vals), hi = Math.max(1, ...vals);
  const pad = (hi - lo) * 0.12 || 0.05;
  hi += pad; lo -= pad;
  const X = (i) => X0 + (i * W) / (n - 1);
  const Y = (v) => Y0 + ((hi - v) / (hi - lo)) * H;
  const grid = [0, 1, 2, 3, 4].map((k) => {
    const y = (Y0 + (k * H) / 4).toFixed(1), v = hi - (k * (hi - lo)) / 4;
    return `<line x1="${X0}" x2="${X0 + W}" y1="${y}" y2="${y}" stroke="var(--hair2)"/>` +
      `<text x="${X0 - 6}" y="${(Number(y) + 4).toFixed(1)}" text-anchor="end" font-size="11" fill="var(--dim)">${v.toFixed(2)}</text>`;
  }).join("");
  const par = `<line x1="${X0}" x2="${X0 + W}" y1="${Y(1).toFixed(1)}" y2="${Y(1).toFixed(1)}" stroke="var(--red)" stroke-dasharray="4 4"/>` +
    `<text x="${X0 + W}" y="${(Y(1) - 6).toFixed(1)}" text-anchor="end" font-size="11" fill="var(--red)">parity 1.000</text>`;
  const path = rows.map((r, i) => `${X(i).toFixed(1)},${Y(r.ae).toFixed(1)}`).join(" ");
  const dots = rows.map((r, i) =>
    `<circle cx="${X(i).toFixed(1)}" cy="${Y(r.ae).toFixed(1)}" r="4.5" fill="var(--blue)">` +
    `<title>${r.year} — A/E ${r.txt}</title></circle>`).join("");
  const xl = rows.map((r, i) =>
    `<text x="${X(i).toFixed(1)}" y="${Y0 + H + 20}" text-anchor="middle" font-size="11" fill="var(--dim)">${r.year}</text>`).join("");
  return `<svg viewBox="0 0 640 300" class="ov2-chart" role="img" aria-label="A/E by year for ${name}">` +
    `${grid}${par}<polyline points="${path}" fill="none" stroke="var(--blue)" stroke-width="1.6" opacity=".35"/>${dots}${xl}</svg>`;
}

export function aeFactorSvg(rows, name) {
  if (!rows || !rows.length) return "";
  const W = 640, RH = 26, LBL = 176, X0 = 186, BW = 360;
  const h = 20 + rows.length * RH;
  const mx = Math.max(...rows.map((r) => r.ae), 0.001);
  const par = mx >= 1 ? `<line x1="${(X0 + (1 / mx) * BW).toFixed(1)}" x2="${(X0 + (1 / mx) * BW).toFixed(1)}" y1="8" y2="${h - 14}" stroke="var(--red)" stroke-dasharray="3 3"/>` : "";
  const bars = rows.map((r, i) => {
    const y = 10 + i * RH, bw = (r.ae / mx) * BW;
    return `<text x="${LBL}" y="${y + 11}" text-anchor="end" font-size="12" fill="var(--ink)">${r.level}</text>` +
      `<rect x="${X0}" y="${y}" width="${bw.toFixed(1)}" height="13" rx="3" fill="${r.ae >= 1 ? "var(--red)" : "var(--blue)"}"/>` +
      `<text x="${(X0 + bw + 7).toFixed(1)}" y="${y + 11}" font-size="12" fill="var(--dim)">A/E ${r.txt}</text>`;
  }).join("");
  return `<svg viewBox="0 0 ${W} ${h}" class="ov2-chart" role="img" aria-label="A/E by ${name}">${par}${bars}</svg>`;
}
