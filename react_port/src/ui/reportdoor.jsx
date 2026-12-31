// reportdoor.jsx — Door A: the app opens on the study's own published output (D-876, D-878).
//
// A reader who wants the answer should not walk the pipeline. Door A renders what a run already
// published — the verdict sentence python wrote, the study's own five questions, a hero figure
// the engine drew — over one trust line whose every item links to the room that proves it.
// Publish in Door B is the only action that moves what opens here (M2). Three rules bind:
//   · everything on screen is read from bundle bytes or a run record — no study nouns, no
//     figures and no counts are typed in this file (the swap gate proves it with a cashflow study);
//   · absence is published, never invented — no verdict says so, no stamp says “not signed off yet”;
//   · every chip is a real hash route, so back, cold-open and a shared link all behave.
import React, { useEffect, useState } from "react";
import { sharedLatest, openReportBundle, readRuns, localLatest, sharedOn } from "./pipeline.jsx";

// Which frame number answers a key — resolved from the study's own frame guide at runtime,
// never a hard-coded position (D-873: frames are card data; views bind to the key).
const frameHref = (d, key) => {
  const f = (((d || {}).askGuide || {}).frames || []).find((x) => x.key === key);
  return f ? `#/story?f=${f.frame}&k=${f.key}` : null;
};

export function ReportDoor({ bundle, hash, runApi }) {
  const arg = (hash.split("/")[1] || "").split("?")[0];
  const [st, setSt] = useState({ loading: true, shown: null, rec: null, note: null, local: false, shipped: false });

  useEffect(() => {
    let live = true;
    (async () => {
      let recs = [], latest = null, reachable = false, shipped = false;
      const j = await sharedLatest();
      if (j) { reachable = !j.shipped; shipped = !!j.shipped; recs = j.reports; latest = j.latest; }
      else { recs = readRuns(); latest = localLatest(); }
      const wantId = arg || latest || null;
      const rec = wantId ? recs.find((r) => r.id === wantId) : null;
      if (!live) return;
      if (!rec) {
        // Nothing published at this address: show the shipped build and SAY so — never pretend
        // the shipped build was published, and never open a different run silently (D-057).
        setSt({ loading: false, shown: bundle, rec: null, local: !reachable && !shipped, shipped,
          note: arg ? `no run with that address is in the ${reachable ? "shared store" : "browser’s store"} — showing the shipped build instead`
                    : "nothing has been published yet — showing the shipped build; press ▶ run it to produce a run" });
        return;
      }
      try {
        const b = await openReportBundle(rec);
        if (!live) return;
        setSt({ loading: false, shown: b, rec, local: !reachable && !shipped, shipped,
          note: arg && arg !== latest ? `an archived run opened by its own address` : null });
      } catch (e) {
        if (live) setSt({ loading: false, shown: bundle, rec: null, local: !reachable && !shipped, shipped,
          note: `that run could not be opened (${String((e && e.message) || e).slice(0, 80)}) — showing the shipped build instead` });
      }
    })();
    return () => { live = false; };
  }, [arg, bundle]);

  if (st.loading) return <div className="stx-frame om-report"><p className="stx-help">opening the published run…</p></div>;
  const b = st.shown || bundle;
  const d = (b && b.control) || {};
  const m = (b && b.meta) || {};
  const deck = d.deckReport || null;
  const rows = (deck && deck.blocks) || [];
  const verdict = rows.find((x) => x.id === "verdict") || null;
  const stamp = st.rec && st.rec.run ? st.rec.run : null;
  const study = stamp && stamp.signoff ? stamp.signoff : null;

  const href = (key) => frameHref(d, key);
  const link = (key, cls, children) => {
    const h = href(key);
    if (!h) return <span className={cls + " no"}>{children}</span>;
    // A Door A reader who walks into a room walks in WITH the published run: the story frames are
    // empty until something was run in the tab (owner 2026-12-14), so these links hand over the
    // very record this door is showing — the reader sees its figures, not an empty bench.
    const carry = (e) => {
      if (!st.rec || !runApi || !runApi.setRunView) return;
      e.preventDefault();
      runApi.setRunView({ id: st.rec.id, name: st.rec.name, stamp: st.rec.run || null, bundle: st.shown });
      location.hash = h.replace(/^#/, "");
    };
    return <a className={cls} href={h} onClick={carry}>{children}</a>;
  };

  const five = ((deck && deck.questions) || []).map((qid) => ({
    q: rows.find((x) => x.id === qid),
    prints: ((deck.deck || []).find((r) => r.block === qid) || {}).prints,
  }));
  const hero = ((d.outputs) || []).find((o) => typeof o.figure === "string" && o.figure.indexOf("<svg") >= 0) || null;
  const heroInDeck = hero && deck ? (deck.deck || []).some((r) => r.block === hero.id) : false;
  // No internal check counts on the report (owner ruling 2026-12-14): the verdict states the
  // study's result, and a run's own checks live in the Run room where a reader can go look —
  // reciting "89/89" or "16/16" here would quote scaffolding as if it were the finding.
  const conf = (d.signoff || {}).conformance || {};
  const wb = (m.workbooks || [])[0] || null;
  const asum = ((d.inputs) || []).find((i) => i.kind === "assumption") || null;

  return (
    <div className="stx-frame om-report">
      <div className="om-report-head">
        <span className="om-report-kicker">
          {(m.study && m.study.name) || m.title || "this study"}
          {d.facts && d.facts.totals && d.facts.totals.releaseYear ? <> · release {String(d.facts.totals.releaseYear)}</> : null}
          {" · generated "}<span className="mono">{m.generated}</span>
        </span>
        <span className="om-report-acts">
          <a className="stx-ghostbtn" href="#/">◂ menu</a>
          <a className="stx-btn om-report-run" href="#/story">▶ run it</a>
        </span>
      </div>

      {st.rec && <p className="om-report-how">showing published run <b>{st.rec.name}</b> · saved {st.rec.saved_at}
        {st.local ? " — the latest pointer here is browser-local: no shared store is reachable, so other browsers may see a different latest" : null}
        {st.shipped ? " — this is the store shipped inside this file: every reader of this copy sees the same record, signed the same way; stamping or republishing takes the study server" : null}</p>}
      {st.note && <p className="om-report-how note">{st.note}</p>}

      <div className={"om-report-verdict " + (verdict && verdict.tone === "down" ? "down" : "up")}>
        {verdict && verdict.text
          ? <h2 className="om-report-hero">{verdict.text}</h2>
          : <h2 className="om-report-hero absent">the study published no verdict sentence.</h2>}
      </div>

      <div className="stx-card">
        <h3 className="stx-subh">the study’s own questions</h3>
        {five.length === 0 && <p className="stx-help">this study published no question list.</p>}
        {five.map(({ q, prints }, i) => q && (
          <div key={q.id || i} className="stx-row"><div className="stx-rowmain">
            <h3>{q.name}</h3>{prints ? <p>{prints}</p> : null}
          </div><div className="stx-rowact">{link("findings", "stx-linktag", "open Findings →")}</div></div>))}
      </div>

      {hero && (
        <div className="stx-card om-report-figure">
          <h3 className="stx-subh">{hero.name || "the run’s figure"} {heroInDeck && <span className="stx-linktag">in the report ✓</span>}</h3>
          <div className="om-report-svg" dangerouslySetInnerHTML={{ __html: hero.figure }} />
          <p className="stx-help"><button className="stx-linktag" style={{ border: 0, background: "none", cursor: "pointer" }}
            onClick={() => { window.__LAB_OPEN = `out:${hero.id}`; location.hash = "#/control";
                             setTimeout(() => window.dispatchEvent(new Event("lab-open")), 50); }}>
            ⚙ the engine card that drew this ▸</button></p>
        </div>)}

      <div className="om-report-paths">
        {["findings", "inference", "graphs"].map((k) => {
          const f = ((d.askGuide || {}).frames || []).find((x) => x.key === k);
          return f ? link(k, "stx-row om-report-path", <>
            <div className="stx-rowmain"><h3>{f.icon || "•"} {f.name}</h3><p>{f.describes || f.tagline || ""}</p></div>
            <span className="stx-rowact stx-linktag">evidence →</span></>) : null;
        })}
        {link("output", "stx-row om-report-path", <>my report · the reader’s own report, block by block →</>)}
      </div>

      <div className="stx-card om-report-trust">
        <h3 className="stx-subh">trust line — every claim one hop from its room</h3>
        <div className="om-report-trustline">
          {study
            ? link("signoff", "om-report-titem ok", <>✓ signed off · <b>{study.by}</b> · {study.at ? new Date(study.at).toLocaleString() : "?"}</>)
            : link("signoff", "om-report-titem none", "○ not signed off yet")}
          {asum ? link("assumptions", "om-report-titem", <>assumption in force · <b>{asum.name}</b></>) : null}
          {conf.state ? link("signoff", "om-report-titem " + (conf.state === "pass" ? "ok" : "none"),
            <>same definition {conf.state === "pass" ? "enforced" : "BROKEN"}</>) : null}
          {wb ? link("inputs", "om-report-titem", <>source <code>{wb.file}</code> · sha {String(wb.sha256).slice(0, 10)}…</>) : null}
        </div>
      </div>
    </div>
  );
}
