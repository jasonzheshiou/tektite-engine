// wheeldoor.jsx — the front page: three equal doors (owner's pick 2026-12-14, re-cut the same
// day: "simple three equal size but Vertical thirds, bigger in the desktop view as well").
//
// The doors are a launcher, not a calculator: they open the saved report (Door A unchanged), send
// a fresh run to the study's own frames, and hold an honest placeholder for the guide. Nothing
// here computes and no study noun is typed — the verdict line is read from the published RUN
// RECORD (the report reads what was saved, D-883), falling back to the shipped build with words
// that say so. The doors are full-height vertical thirds on desktop, full-width stacked thirds
// on a phone; each panel IS the link (big target, no hidden affordance), and they are ordinary
// hash routes so keyboard and screen readers get a plain list by default.
import React, { useEffect, useState } from "react";
import { sharedLatest, readRuns, localLatest, openReportBundle } from "./pipeline.jsx";
import { RunPicker, resetFreshTab } from "./story.jsx";

// frame key → real frame number, read from the study's own guide (never a typed position, D-873).
const frameHref = (d, key) => {
  const f = (((d || {}).askGuide || {}).frames || []).find((x) => x.key === key);
  return f ? `#/story?f=${f.frame}&k=${f.key}` : null;
};

export function WheelDoor({ bundle, runApi }) {
  const d = (bundle && bundle.control) || {};
  const m = (bundle && bundle.meta) || {};
  // A fresh run STARTS at Inputs (owner 2026-12-14): the door that runs fresh numbers enters the
  // first frame, not the run itself — until a run happens, the result frames say so themselves.
  const runHref = frameHref(d, "run");
  const freshHref = frameHref(d, "inputs") || runHref;
  const outHref = frameHref(d, "output");
  const shipped = (((d.deckReport || {}).blocks) || []).find((b) => b && b.id === "verdict");
  const [st, setSt] = useState({ rec: null, loaded: false, local: false });
  const [pick, setPick] = useState(false);
  const [pickErr, setPickErr] = useState(null);

  // which run is published: the shared store first, then this browser's pointer (same order as Door A)
  useEffect(() => {
    let live = true;
    (async () => {
      const j = await sharedLatest();
      if (!live) return;
      if (j) { setSt({ rec: j.reports.find((r) => r.id === j.latest) || null, loaded: true, local: false }); return; }
      const lid = localLatest();
      setSt({ rec: lid ? readRuns().find((r) => r.id === lid) || null : null, loaded: true, local: true });
    })();
    return () => { live = false; };
  }, []);

  const so = st.rec && st.rec.run && st.rec.run.signoff;
  const soAt = so && so.at ? new Date(so.at).toLocaleString() : "?";
  const verdict = (st.rec && st.rec.headline) || (shipped && shipped.text) || "";
  const src = st.rec
    ? (st.rec.headline ? `published run · saved ${st.rec.saved_at}`
      : `no sentence was saved with that run — these are the shipped build’s words · saved ${st.rec.saved_at}`)
    : "nothing has been published yet — these are the shipped build’s words";
  // The front page says one thing: the study's name (owner 2026-12-15: "make it bigger and
  // remove the release text and generated"). The release year and the generation stamp still
  // live where they are evidence — the sidebar snapshot box and every record's own bytes.
  const head = `${(m.study && m.study.name) || m.title || "this study"}`;

  // The report door opens a PICKER of saved runs (owner 2026-12-14): date it ran, whether anyone
  // signed it off. Opening one loads it as saved and lands in the study's Report frame — the same
  // place Door B's output frame shows, one block at a time, comments and all.
  const openSaved = (r) => openReportBundle(r)
    .then((b) => {
      if (!runApi || !runApi.setRunView) { location.hash = "/report"; return true; }
      runApi.setRunView({ id: r.id, name: r.name, stamp: r.run || null, savedAt: r.saved_at || null, bundle: b });
      location.hash = (outHref || "#/report").replace(/^#/, "");
      return true;
    })
    .catch(() => { setPickErr("that record could not be opened from the store — it is still saved; try again."); return false; });

  const doors = [
    { ico: "📄", t: "Open Saved Reports", btn: true,
      line: verdict || "the study published no verdict sentence.",
      meta: `${so ? `✓ signed off · ${so.by} · ${soAt}` : "○ not signed off yet"} · ${src}`,
      act: "choose a saved run →" },
    { ico: "▶", t: "Starting a New Process", href: freshHref, reset: true,
      line: "the engine re-reads the release again, start to finish — this tab is cleared first (staged files, last run, sign-off, notes): a completely new run that lands as its own new record.",
      act: freshHref ? "start at Inputs →" : null,
      meta: runHref ? null : "this study publishes no run room" },
    { ico: "✎", t: "How this app works", href: "#/guide",
      line: "the film, then one short narrated walkthrough per room — real clicks, a real run, nothing staged. The offline written guide is one tap away inside.",
      act: "watch the walkthroughs →" },
  ];

  return (
    <div className="stx-frame om-wheel-page">
      <div className="om-wheel-kick">{head}</div>
      <div className="om-doors">
        {doors.map((p) => {
          // Owner 2026-12-15: doors carry the heading alone. The sentence and the run's state
          // are not deleted — they ride on the door's hover tip, one glance away.
          const tip = [p.line, p.meta].filter(Boolean).join(" — ");
          const kids = <>
            <span className="om-door-ico" aria-hidden="true">{p.ico}</span>
            <h3 className="om-door-t">{p.t}</h3>
            {p.act ? <span className={"om-door-act" + (p.soon ? " soon" : "")}>{p.act}</span> : null}
          </>;
          return p.btn
            ? <button key={p.t} className="om-door" title={tip} onClick={() => { setPickErr(null); setPick(true); }}>{kids}</button>
            : p.href
            ? <a key={p.t} className="om-door" href={p.href} title={tip}
                 onClick={() => { if (p.reset) resetFreshTab(); }}>{kids}</a>
            : <div key={p.t} className="om-door off" aria-disabled="true" title={tip}>{kids}</div>;
        })}
      </div>
      {pickErr && <p className="stx-help" style={{ textAlign: "center", color: "#9f1239" }}>{pickErr}</p>}
      {pick && <RunPicker bundle={bundle} heading="open a saved report"
        onOpen={(r) => openSaved(r).then((ok) => { if (ok) setPick(false); })}
        onClose={() => setPick(false)} />}
    </div>
  );
}

// GuideDoor — the third door: the study's own walkthrough, walked as a journey stepper
// (owner's pick, option C, 2026-12-27): the film first, then one short narrated video per
// room, in the app's own order — opened drawers fill the progress rail. Every clip is a real
// recording of this app played from /guide/; the browser only places and plays bytes.
// Owner 2026-12-27 goal: how this works carries the two new films too — the AI-built clean
// engine (staged, real cards) and the human tour of the real app. Data literals, no arithmetic.
const FILMS = [
  [11, "11-build", "build it with an AI agent", "1:32", "a clean engine, card by card — real cards, real python"],
  [12, "12-use", "use it, as a human", "2:21", "findings, pivot, assistant, diagram trace, sign-off"],
];
const TOUR = [
  [1, "inputs", "01-inputs", "1:04", "the seven input files and their hashes"],
  [2, "assumptions", "02-assumptions", "0:44", "the seven assumption cards and their baselines"],
  [3, "run", "03-run", "0:51", "a real run, start to 1168/1168 passed"],
  [4, "findings", "04-findings", "0:37", "the five benefit cards and the engine drawings"],
  [5, "graphs", "05-pivot", "0:29", "actual ÷ expected by any cut you choose"],
  [6, "output", "06-output", "0:26", "what this run publishes, block by block"],
  [7, "signoff", "07-signoff", "1:08", "all four approvals, actually clicked"],
  [8, "engine", "08-calc", "0:29", "the whole engine, step by step"],
  [9, "inference", "09-inference", "0:34", "the engine’s own findings, with evidence charts"],
  [10, "recommend", "10-ai", "0:36", "claims that count their own samplings"],
];

// Owner 2026-12-28: the clips carry their captions BURNED into the picture (house navy chip),
// so the players must not load a second set — no <track> elements here, and the sidecar .vtt
// files live under tabs/captions/ where no player auto-loads them.
function TourDrawer({ n, name, dur, why, file, poster, onWatched }) {
  const el = React.useRef(null);
  React.useEffect(() => { if (n === 0 && el.current) el.current.open = true; }, [n]);
  return (
    <details ref={el} className="stx-tour-step"
      onToggle={(e) => {
        if (!e.currentTarget.open) return;
        if (n > 0) onWatched(n);   // owner 2026-12-28: NO autoplay — the drawer opens paused; the reader presses play
      }}>
      <summary>
        <span className="stx-tour-n">{n === 0 ? "▶" : n}</span>
        <h3>{name}</h3>
        <span className="stx-tour-dur">{dur} · {why}</span>
      </summary>
      <div className="stx-tour-body">
        <video controls preload="none" poster={poster} src={`/guide/${file}.mp4`} playsInline></video>
      </div>
    </details>
  );
}

export function GuideDoor({ bundle }) {
  const d = (bundle && bundle.control) || {};
  const frames = ((d.askGuide || {}).frames) || [];
  const fname = (k, alt) => (frames.find((x) => x.key === k) || {}).name || alt;
  const [seen, setSeen] = useState(() => new Set());
  const watched = (n) => setSeen((s) => (s.has(n) ? s : new Set(s).add(n)));
  return (
    <div className="stx-frame om-report">
      <div className="om-report-head">
        <span className="om-report-kicker">instructions</span>
        <a className="stx-ghostbtn" href="#/">◂ back to the doors</a>
      </div>
      <div className="stx-card">
        <div className="stx-tour-rail">
          {TOUR.map(([n]) => <span key={n} className={`stx-tour-dot${seen.has(n) ? " hit" : ""}`} />)}
          {FILMS.map(([n]) => <span key={n} className={`stx-tour-dot${seen.has(n) ? " hit" : ""}`} />)}
        </div>
        <TourDrawer n={0} name="Introduction to the Tektite Engine — Update anywhere. Prove every number" dur="2:05" why="the story, start to finish"
          file="engine-promotion-full" poster="/guide/posters-full2.jpg"
          onWatched={watched} />
        {TOUR.map(([n, k, file, dur, why]) => (
          <TourDrawer key={k} n={n} name={fname(k, k)} dur={dur} why={why}
            file={`tabs/${file}`} poster={`/guide/tabs/posters/${file}.jpg`}
            onWatched={watched} />
        ))}
        {/* owner 2026-12-28: the two build/use films close the list — numbers ascend 01…12 */}
        {FILMS.map(([n, stem, name, dur, why]) => (
          <TourDrawer key={stem} n={n} name={name} dur={dur} why={why}
            file={`tabs/${stem}`} poster={`/guide/tabs/posters/${stem}.jpg`}
            onWatched={watched} />
        ))}
        <p className="stx-help">Prefer it in writing? <a className="stx-ghostbtn"
          href="/guide/index.html">the offline human guide →</a></p>
      </div>
    </div>
  );
}
