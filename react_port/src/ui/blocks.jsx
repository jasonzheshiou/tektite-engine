// blocks.jsx — renders the block stream that scripts/export_react_*.py writes.
// One component per Streamlit widget the app uses; the decision about *what* a
// number means stays in Python, so this file only draws.
import React, { useMemo, useState } from "react";
import { MD, DataTable, Expander } from "./common.jsx";
import { ChartBase } from "./charts.jsx";

const M = { l: 46, r: 14, t: 26, b: 30 };
const dmy = (s) => (s ? String(s).slice(8, 10) + "/" + String(s).slice(5, 7) : String(s ?? ""));
const isDateish = (s) => /^\d{4}-\d{2}-\d{2}/.test(String(s));
const LINE = ["blue", "orange", "teal", "amber", "violet", "green"];
const AREA = ["amber", "blue", "green", "violet", "orange", "teal"];

function ticks(min, max, count = 5) {
  if (!Number.isFinite(min) || !Number.isFinite(max) || min === max) return [min || 0];
  const span = max - min;
  const step0 = Math.pow(10, Math.floor(Math.log10(span / count)));
  const err = span / count / step0;
  const step = step0 * (err >= 7.5 ? 10 : err >= 3.5 ? 5 : err >= 1.5 ? 2 : 1);
  const out = [];
  for (let v = Math.ceil(min / step) * step; v <= max + step * 1e-9; v += step) {
    out.push(Number(v.toFixed(10)));
  }
  return out;
}
const numfmt = (v) => (Math.abs(v) >= 1000 ? Math.round(v).toLocaleString("en-AU")
  : (Math.round(v * 100) / 100).toString());
const legend = (series) => (
  <div className="om-chips">
    {series.map((s) => <span className="om-chip" key={s.name}><i style={{ background: s.color }} /> {s.name}</span>)}
  </div>
);

const NUMISH = /^[+−-]?[\d][\d,\s .]*(%|pp)?$/;
function isNumCol(rows, key) {
  let seen = 0;
  for (const r of rows) {
    const v = r[key];
    if (v == null || v === "" || v === "–") continue;
    if (typeof v === "number" || NUMISH.test(String(v).trim())) { seen++; continue; }
    return false;
  }
  return seen > 0;
}
const colsOf = (rows) => (!rows || !rows.length ? []
  : Object.keys(rows[0]).map((k) => ({
      key: k, label: k, num: k === "result" ? false : isNumCol(rows, k) })));

// ── charts ────────────────────────────────────────────────────────────
/** Line, stacked area, or the weekly chart with its 95% likely-range band.
    `select` means "draw only the series the reader switched on above me". */
function LineChart({ b, fill = false, state = {} }) {
  const rows = b.rows || [];
  let series = b.series || [];
  if (b.select) series = (state[b.select] || []).map((k) => ({ key: k, name: k }));
  series = series.filter((s) => rows.some((r) => r[s.key] != null));
  if (!rows.length || !series.length) return null;
  const n = rows.length;
  const all = rows.flatMap((r) => series.map((s) => r[s.key]).filter((v) => v != null));
  if (b.band) rows.forEach((r) => [r[b.band.lo], r[b.band.hi]].forEach((v) => v != null && all.push(v)));
  const lo = b.y_domain ? b.y_domain[0] : Math.min(...all, 0);
  const hi = b.y_domain ? b.y_domain[1] : Math.max(...all, 1);
  if (!Number.isFinite(lo) || !Number.isFinite(hi)) return null;
  const w = n > 40 ? 1000 : 700;
  const h = b.height || 320;
  const colr = (k) => `var(--${(fill ? AREA : LINE)[k % 6]})`;
  // Stacked areas accumulate in column order, which is what st.area_chart does.
  let acc = new Array(n).fill(0);
  const stacks = series.map((s) => rows.map((r) => Number(r[s.key]) || 0));
  const tops = stacks.map((vals) => vals.map((v, i) => (acc[i] += v, acc[i])));
  return (
    <>
      <ChartBase w={w} h={h} xdom={ticks(0, n - 1, Math.min(10, n))} ydom={[lo, hi]}
        xFmt={(v) => { const r = rows[Math.round(v)]; if (!r) return ""; return isDateish(r[b.x]) ? dmy(r[b.x]) : String(r[b.x]); }}
        yFmt={numfmt}>
        {({ x, y }) => {
          const xs = (i) => M.l + (i / (n - 1 || 1)) * (w - M.l - M.r);
          return (
            <>
              {b.band ? (
                <polygon opacity="0.22" fill={b.band.colour} stroke="none"
                  points={[...rows.map((r, i) => `${xs(i)},${y(r[b.band.hi])}`),
                    ...rows.map((r, i) => i).reverse().map((i) => `${xs(i)},${y(rows[i][b.band.lo])}`)].join(" ")}>
                  <title>{b.band.name}</title>
                </polygon>
              ) : null}
              {b.zero_line ? <line x1={M.l} x2={w - M.r} y1={y(0)} y2={y(0)} stroke="var(--dim)" strokeDasharray="2 3" /> : null}
              {fill ? stacks.map((vals, k) => {
                const top = tops[k], bot = k ? tops[k - 1] : vals.map(() => 0);
                return (
                  <polygon key={series[k].key} fill={colr(k)} fillOpacity="0.35" stroke={colr(k)} strokeWidth="1"
                    points={[...top.map((v, i) => `${xs(i)},${y(v)}`),
                      ...bot.map((_, i) => i).reverse().map((i) => `${xs(i)},${y(bot[i])}`)].join(" ")}>
                    <title>{series[k].name}</title>
                  </polygon>
                );
              }) : series.map((s, k) => (
                <polyline key={s.key} fill="none" strokeWidth="2" stroke={s.color || colr(k)}
                  points={rows.map((r, i) => r[s.key] == null ? null : `${xs(i)},${y(r[s.key])}`).filter(Boolean).join(" ")}>
                  <title>{s.name}</title>
                </polyline>
              ))}
            </>
          );
        }}
      </ChartBase>
      {legend(series.map((s, k) => ({ ...s, color: s.color || colr(k) })))}
    </>
  );
}

/** Bars over categories — the app's st.bar_chart of a Series. */
function BarChart({ b }) {
  const rows = b.rows || [];
  const series = b.series || [];
  if (!rows.length || !series.length) return null;
  const key = series[0].key;
  const vals = rows.map((r) => Number(r[key])).filter(Number.isFinite);
  if (!vals.length) return null;
  const lo = Math.min(0, ...vals), hi = Math.max(0, ...vals);
  const n = rows.length;
  const w = Math.max(680, Math.min(1600, n * 60));
  return (
    <ChartBase w={w} h={b.height || 320} xdom={ticks(0, n - 1, Math.min(12, n))}
      ydom={[lo, hi]} padBottom={34}
      xFmt={(v) => String(rows[Math.round(v)]?.[b.x] ?? "")} yFmt={numfmt}>
      {({ y }) => rows.map((r, i) => {
        const v = Number(r[key]);
        if (!Number.isFinite(v)) return null;
        const bw = Math.max(8, ((w - M.l - M.r) / n) * 0.62);
        const cx = M.l + ((i + 0.5) / n) * (w - M.l - M.r);
        const y0 = y(0), y1 = y(v);
        return (
          <g key={i}>
            <rect x={cx - bw / 2} y={Math.min(y0, y1)} width={bw} height={Math.abs(y1 - y0)}
                  fill={b.color || `var(--${v >= 0 ? "amber" : "red"})`} opacity="0.85" rx="1">
              <title>{`${r[b.x]}: ${v}`}</title>
            </rect>
            <text x={cx} y={y(0) + (v >= 0 ? -6 : 14)} textAnchor="middle" fontSize="10.5"
                  fontFamily="var(--mono)" fill="var(--soft)">{String(r[b.x])}</text>
          </g>
        );
      })}
    </ChartBase>
  );
}

// ── controls ──────────────────────────────────────────────────────────
function Multiselect({ b, ctx }) {
  const val = ctx.state[b.key] || b.default || [];
  const toggle = (o) => ctx.set({ [b.key]: val.includes(o) ? val.filter((v) => v !== o) : [...val, o] });
  return (
    <div className="om-field" style={{ maxWidth: "none" }}>
      <label>{b.label}</label>
      <div style={{ display: "flex", flexWrap: "wrap", gap: ".3rem", marginTop: ".3rem" }}>
        {b.options.map((o) => (
          <button key={o} className="om-btn sm"
                  style={val.includes(o) ? { borderColor: "var(--amber)", color: "var(--amber)" } : undefined}
                  onClick={() => toggle(o)}>{o}</button>
        ))}
      </div>
    </div>
  );
}

/** One radio/select that swaps a whole sub-page — Streamlit's `st.radio` + if-chain. */
function Branches({ b, ctx }) {
  const cur = ctx.state[b.label] || b.options[0];
  const panel = b.panels.find((p) => p.label === cur) || b.panels[0];
  const asSelect = b.control === "select";   // Cuts wraps its segmented row; Cases needs a <select>
  return (
    <>
      <div className="om-field">
        <label>{b.label}</label>
        {asSelect ? (
          <select value={panel.label} onChange={(e) => ctx.set({ [b.label]: e.target.value })}
                  style={{ maxWidth: 520 }}>
            {b.options.map((o) => <option key={o} value={o}>{o}</option>)}
          </select>
        ) : (
          <div className="om-seg" role="tablist" style={{ flexWrap: "wrap" }}>
            {b.options.map((o) => (
              <button key={o} role="tab" aria-selected={o === panel.label}
                      className={o === panel.label ? "on" : ""}
                      onClick={() => ctx.set({ [b.label]: o })}>{o}</button>
            ))}
          </div>
        )}
      </div>
      <Blocks blocks={panel.blocks} ctx={ctx} />
    </>
  );
}

function Glossary({ b }) {
  const [q, setQ] = useState("");
  const ql = q.trim().toLowerCase();
  const hits = b.terms.filter(([t, d]) => !ql || t.toLowerCase().includes(ql) || d.toLowerCase().includes(ql));
  return (
    <>
      <div className="om-field">
        <label>🔎 Search terms</label>
        <input type="search" placeholder={b.placeholder} value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      <div className="om-help">{hits.length} of {b.terms.length} terms{ql ? ` match “${q.trim()}”` : ""}</div>
      {hits.map(([t, d]) => (
        <Expander key={t} title={t} open={!!ql}><div className="om-md"><MD text={d} /></div></Expander>
      ))}
      {!hits.length && <div className="om-info">{b.nomatch}</div>}
    </>
  );
}

// ── the Lab builder ───────────────────────────────────────────────────
const roll9 = (vals) => vals.map((_, i) => {
  let s = 0, n = 0;
  for (let k = i - 4; k <= i + 4; k++) if (Number.isFinite(vals[k])) { s += vals[k]; n++; }
  return n ? s / n : null;
});
const yearOf = (i) => String(i).slice(0, 4);

/** Resample a columnar frame the way pandas `resample("ME").sum()` does. A frame
    whose index is not a date is left alone — the same escape the app's try/except
    has, without the nonsense single-bucket chart pandas produces for year ints. */
function transform(ds, kind, agg, yearFrom) {
  let idx = ds.rows.map(String), cols = ds.columns, vals = ds.values;
  if (yearFrom > 2015 && kind === "weekly") {
    const keep = idx.map((v, i) => i).filter((i) => !isDateish(idx[i]) || +yearOf(idx[i]) >= yearFrom);
    idx = keep.map((i) => idx[i]); vals = keep.map((i) => vals[i]);
  }
  if (agg === "raw" || kind === "other") return { idx, cols, vals };
  if (agg === "9-wk MA") return { idx, cols, vals: cols.map((_, c) => roll9(vals.map((r) => r[c]))) };
  if (!idx.some(isDateish)) return { idx, cols, vals };
  const cut = agg === "monthly" ? 7 : 4;
  const groups = new Map();
  idx.forEach((v, i) => { const k = v.slice(0, cut); if (!groups.has(k)) groups.set(k, []); groups.get(k).push(i); });
  const out = [...groups.keys()].sort();
  return { idx: out, cols,
    vals: out.map((k) => cols.map((_, c) => groups.get(k).reduce((s, i) => s + (vals[i][c] || 0), 0))) };
}

function Lab({ b }) {
  const [cfg, setCfg] = useState({ src: b.labels[0][1], agg: "raw", chart: "line", cols: 2, year: 2015 });
  const [panels, setPanels] = useState([]);
  const ds = b.datasets[cfg.src];
  const label = b.labels.find((l) => l[1] === cfg.src)[0];
  const done = useMemo(() => transform(ds, b.kind[cfg.src], cfg.agg, cfg.year), [cfg, ds]);
  const cols = done.cols.filter((c) => c !== "undefined");
  const rows = done.idx.map((i, r) => ({ idx: i, ...Object.fromEntries(cols.map((c, j) => [c, done.vals[r]?.[j]])) }));
  const blockOf = (p) => {
    const sel = (p.series.length ? p.series : cols.slice(0, 8)).filter((c) => cols.includes(c));
    return { x: "idx", rows, height: 280,
      series: sel.map((c) => ({ key: c, name: b.cause_labels[c] || c })) };
  };
  const add = () => setPanels([...panels, { ...cfg, series: cols.slice(0, 8) }]);

  return (
    <>
      <div className="om-grid">
        <div className="om-field"><label>Dataset</label>
          <select value={cfg.src} onChange={(e) => setCfg({ ...cfg, src: e.target.value })}>
            {b.labels.map(([lab, key]) => <option key={key} value={key}>{lab}</option>)}
          </select></div>
        <div className="om-field"><label>Transform</label>
          <select value={cfg.agg} onChange={(e) => setCfg({ ...cfg, agg: e.target.value })}>
            {b.transforms.map((t) => <option key={t} value={t}>{t}</option>)}</select></div>
        <div className="om-field"><label>Chart</label>
          <select value={cfg.chart} onChange={(e) => setCfg({ ...cfg, chart: e.target.value })}>
            {b.charts.map((t) => <option key={t} value={t}>{t}</option>)}</select></div>
        <div className="om-field"><label>Year from</label>
          <input type="number" min="2015" max="2025" value={cfg.year}
                 onChange={(e) => setCfg({ ...cfg, year: +e.target.value })} /></div>
      </div>
      <div className="om-help">{label} · {done.idx.length} rows · {cols.length} series</div>
      <div style={{ display: "flex", gap: ".6rem", alignItems: "center", margin: ".8rem 0 0" }}>
        <button className="om-btn primary" onClick={add}>➕ Add panel</button>
        {panels.length > 0 && (
          <select value={cfg.cols} onChange={(e) => setCfg({ ...cfg, cols: +e.target.value })}
                  style={{ width: 150 }}>
            {[1, 2, 3].map((n) => <option key={n} value={n}>{n} column{n > 1 ? "s" : ""}</option>)}
          </select>)}
      </div>
      {panels.length > 0 && (
        <div style={{ display: "grid", gap: "1.4rem 2rem",
                      gridTemplateColumns: `repeat(${cfg.cols}, minmax(0,1fr))`, marginTop: "1.2rem" }}>
          {panels.map((p, i) => {
            const bk = blockOf(p);
            return (
              <div key={i}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", gap: ".5rem" }}>
                  <div className="om-help">{b.labels.find((l) => l[1] === p.src)[0]} · {p.agg} · {p.chart}</div>
                  <button className="om-btn sm" onClick={() => setPanels(panels.filter((_, j) => j !== i))}>✕</button>
                </div>
                {p.chart === "bar" ? <BarChart b={{ ...bk, series: bk.series.slice(0, 1) }} />
                  : <LineChart b={bk} fill={p.chart === "area"} />}
              </div>
            );
          })}
        </div>
      )}
      {!panels.length && <div className="om-info">Build a dataset view above and press ‘Add panel’ to start composing your own dissection.</div>}
    </>
  );
}

// ── the renderer ──────────────────────────────────────────────────────
function Block({ b, ctx }) {
  switch (b.k) {
    case "h2": return <h2>{b.text}</h2>;
    case "h3": return <h3>{b.text}</h3>;
    case "md": return <div className="om-md"><MD text={b.text} /></div>;
    case "caption": return <div className="om-help"><MD text={b.text} /></div>;
    case "metrics":
      return (
        <div className="om-metrics">
          {b.items.map((it) => (
            <div className="om-metric" key={it.label}>
              <div className="lbl">{it.label}</div>
              <div className="val">{it.value}</div>
              {it.delta ? <span className={`om-badge ${it.good === false ? "dn" : "up"}`}>{it.delta}</span> : null}
            </div>
          ))}
        </div>
      );
    case "info": return <div className="om-info"><MD text={b.text} /></div>;
    case "ok": return <div className="om-box ok"><MD text={b.text} /></div>;
    case "warn": return <div className="om-box warn"><MD text={b.text} /></div>;
    case "table": return <DataTable rows={b.rows} cols={colsOf(b.rows)} caption={b.caption} />;
    case "linechart": return <LineChart b={b} state={ctx.state} />;
    case "areachart": return <LineChart b={b} fill state={ctx.state} />;
    case "barchart": return <BarChart b={b} />;
    case "figure":
      if (b.error) return <div className="om-box warn">{b.title || "figure"}: <code>{b.error}</code></div>;
      return b.svg
        ? <div dangerouslySetInnerHTML={{ __html: b.svg }} />
        : <img src={`data:image/png;base64,${b.b64}`} alt={b.title || "figure"}
               style={{ maxWidth: "100%", border: "1px solid var(--hair)", borderRadius: 4 }} />;
    case "bullets": return <ul className="om-md">{b.items.map((t, i) => <li key={i}>{t}</li>)}</ul>;
    case "expander": return <Expander title={b.title}><Blocks blocks={b.blocks} ctx={ctx} /></Expander>;
    case "json": return <pre className="om-pre">{JSON.stringify(b.data, null, 2)}</pre>;
    case "branches": return <Branches b={b} ctx={ctx} />;
    case "multiselect": return <Multiselect b={b} ctx={ctx} />;
    case "glossary": return <Glossary b={b} />;
    case "lab": return <Lab b={b} />;
    case "pending":
      return <div className="om-box warn"><div className="bt">Not exported yet</div><MD text={b.text} /></div>;
    default: return null;
  }
}

export function Blocks({ blocks, ctx }) {
  return <>{(blocks || []).map((b, i) => <Block key={i} b={b} ctx={ctx} />)}</>;
}

/** A screen gets its own control state, so one branch's filters never leak into
    another screen's the way Streamlit's per-tab widgets don't. */
export function Screen({ data }) {
  const [state, setState] = useState({});
  const ctx = { state, set: (patch) => setState((s) => ({ ...s, ...patch })) };
  return <Blocks blocks={(data || {}).blocks} ctx={ctx} />;
}
