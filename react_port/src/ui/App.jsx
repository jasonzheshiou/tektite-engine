// App.jsx — the shell: sidebar (title, snapshot box, workbook provenance, "Go to"
// nav) plus the main slide area, with the same section shown as a front tab strip.
// Structure and controls follow the Experience Investigation react_port; the copy
// follows the Streamlit app (app.py), because this is the same study in another skin.
import React, { useEffect, useState } from "react";
import { SLIDES } from "./slides.jsx";
import { AskDock } from "./ask.jsx";
import { ReportDoor } from "./reportdoor.jsx";
import { WheelDoor, GuideDoor } from "./wheeldoor.jsx";
import { fmtInt } from "./common.jsx";
import { sharedOn, sharedReportList, openReportBundle, readSess, saveSess } from "./pipeline.jsx";

const VIEWS = SLIDES;
// which saved record this tab opened, remembered across refreshes (plan S2, owner 2026-12-17):
// only the id is kept — the bytes are re-read from the store on return, never a stale snapshot
const RECORD_KEY = "om.recordView";

function useHash() {
  const read = () => (location.hash || "").replace(/^#\/?/, "");
  const [hash, setHashState] = useState(read);
  useEffect(() => {
    const on = () => setHashState(read());
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  const set = (h) => { location.hash = h.startsWith("/") ? h : `/${h}`; };
  return [hash, set];
}

const isMobile = () => window.matchMedia("(max-width: 760px)").matches;

export function App({ bundle }) {
  const [data, setData] = useState(bundle);
  const [runView, setRunView] = useState(null);
  const runApi = {
    runView,
    setRunView: (rv) => {
      saveSess(RECORD_KEY, rv ? rv.id : null);
      if (rv) { setData(rv.bundle); setRunView(rv); } else { setData(bundle); setRunView(null); }
    },
  };
  // a refresh returns to the record this tab was reading — the store is asked again, so a
  // record that was removed since simply comes back to the live build (absence is the truth)
  useEffect(() => {
    const rid = readSess(RECORD_KEY, null);
    if (!rid || runView) return undefined;
    return void sharedReportList()
      .then((rows) => {
        const r = (rows || []).find((x) => x && x.id === rid);
        if (!r) { saveSess(RECORD_KEY, null); return undefined; }
        return openReportBundle(r).then((b) =>
          runApi.setRunView({ id: r.id, name: r.name, stamp: r.run || null, savedAt: r.saved_at || null, bundle: b }));
      })
      .catch(() => saveSess(RECORD_KEY, null));
  }, []);
  // "▶ run fresh numbers" clears this tab's whole run picture (owner 2026-12-21) — the keys
  // go in story.jsx's resetFreshTab, and the open record must leave with them: a fresh pass
  // has run nothing, so no saved run may still be wearing the frames.
  useEffect(() => {
    const clear = () => { saveSess(RECORD_KEY, null); setData(bundle); setRunView(null); };
    window.addEventListener("om-clear-record", clear);
    return () => window.removeEventListener("om-clear-record", clear);
  }, [bundle]);
  const [hash, setHash] = useHash();
  // The app LANDS on the wheel now (owner pick 2026-12-14): one circle of three equal doors —
  // the saved report, a fresh run, the guide placeholder. Door A itself did not move: #/report
  // opens exactly what it always did, and the wheel’s first door opens it. Every earlier tab id,
  // label and hash route is untouched — #/story deep links resolve as before.
  const DEF = "wheel";
  const head = (hash.split("/")[0] || DEF).split("?")[0];
  // The Overview map is no longer its own tab: it is the engine's second view (round 333),
  // so an old #/map address still lands on the engine — and asks it for the map.
  // Pipeline and Overview retired 2026-12-15 (owner): their abilities live in the story frames now,
  // so old addresses land in the story instead of a dead tab.
  const ALIAS = { map: "control", pipeline: "story", overview2: "story" };
  // report, wheel and guide are ROUTES, not tabs — they live outside VIEWS, so the fallback must
  // know them by name. (Today's live catch: with DEF moved to the wheel, #/report silently fell
  // back to the wheel because Door A used to render only by being the fallback itself. The gate
  // text-matched the old behaviour and proved nothing — the browser is the proof.)
  const ROUTED = ["wheel", "report", "guide"];
  const slideId = ALIAS[head] || (VIEWS.some((v) => v.id === head) || ROUTED.includes(head) ? head : DEF);
  // Door A is a route, not a tab (slides.jsx stays untouched) — the wheel and its guide page
  // are routes too, and unknown addresses now fall to the wheel, because the 404 notice says so:
  // a fallback that showed a technical tab while claiming the wheel would be the oldest lie on
  // the page (D-057).
  const report = slideId === "report";
  const wheel = slideId === "wheel";
  const guide = slideId === "guide";
  const active = VIEWS.find((s) => s.id === slideId) || VIEWS[0];
  // A phone's tab strip scrolls; the tab you are on must arrive in view, or the page you
  // are reading looks like one you never opened. (Measured at 390 px: 835 of 362 px.)
  useEffect(() => { const el = document.querySelector(".om-main > .om-seg button.on"); if (el && el.scrollIntoView) el.scrollIntoView({ inline: "center", block: "nearest" }); }, [slideId]);
  // An address that matches no page used to render the story in silence: the URL kept
  // saying #/overview3 while the screen showed something else (round 45). Substituting is
  // fine, doing it without saying so is not — the reader cannot fix a link they cannot see
  // is broken (D-057: nothing on screen may imply something that did not happen).
  const unknown = head !== DEF && head !== "report" && head !== "guide" && !VIEWS.some((v) => v.id === head) && !(head in ALIAS);

  // One look everywhere: the Ocean scheme the story uses, on the technical pages too (rounds 286-288).
  // The old warm-black skin stayed selectable, and every browser that had ever picked it kept opening
  // a page that looked like a different product, so the stored choice is cleared and there is no
  // switch left to disagree with. A reader who wants the dark look back gets asked first - it is not
  // a default anyone falls into by accident.
  useEffect(() => {
    try { localStorage.removeItem("om.skin"); } catch { /* private mode */ }
    // The skin selectors in styles.css key off an html/body attribute, not a class.
    // Both carry it: .om-root declares the tokens itself, so inheritance alone cannot flip it.
    document.documentElement.setAttribute("data-theme", "light");
    const root = document.getElementById("om-root");
    if (root) root.setAttribute("data-theme", "light");
  }, []);

  // Self-updating map: if the live build on disk stops matching the build
  // this page booted with — a card saved, an agent rebuild, a git pull —
  // a pill offers one reload, so the map's links always match the engine.
  const [changed, setChanged] = useState(false);
  useEffect(() => {
    let base = null, live = true;
    const poll = () => fetch("/api/version").then((r) => (r.ok ? r.json() : null))
      .then((v) => {
        if (!v || v.error || !live) return;
        if (!base) base = v;
        else if (v.size !== base.size || v.mtime !== base.mtime) setChanged(true);
      })
      .catch(() => { /* server busy or file serving: silent */ });
    poll();
    const t = setInterval(poll, 30000);
    return () => { live = false; clearInterval(t); };
  }, []);

  // Controls hide: desktop collapses the rail, phone keeps it as an off-canvas
  // drawer that closes itself on navigation. Choice persists across visits.
  const [side, setSide] = useState(() => {
    try { return localStorage.getItem("om.side") || (isMobile() ? "hidden" : "open"); }
    catch { return isMobile() ? "hidden" : "open"; }
  });
  useEffect(() => { try { localStorage.setItem("om.side", side); } catch { /* private mode */ } }, [side]);
  const goto = (id) => { setHash(id); if (isMobile()) setSide("hidden"); };

  const m = data.meta || {};
  // The story and the report are the two full-bleed doors: on either of them the rail and the tab
  // strip step out of the way entirely (owner: the app is the door, the workspace is underneath).
  // Developer mode inside the story brings the workspace back; any other tab returns
  // to today's shell untouched.
  const story = slideId === "story" || report || wheel || guide;
  return (
    <div className={"om-shell" + (side === "open" ? " side-open" : "") + (story ? " om-story" : "")}>
      {changed && <button className="om-newbuild" onClick={() => location.reload()}>
        ↻ the engine changed — click for the new links</button>}
      {unknown && <div className="om-404" role="status">
        <b>nothing lives at <code>/{head.length > 26 ? head.slice(0, 26) + "…" : head}</code></b>
        <span> — the wheel is shown instead. Its three doors open the published report, a fresh run, and (soon) the guide; <code>⌗ dev</code> inside the study’s frames opens the Engine, where the study’s technical surfaces live.</span>
        <button onClick={() => { location.hash = "/"; }}>go to the wheel</button>
      </div>}
      {side === "hidden" && <button className="om-fab" aria-label="show controls" onClick={() => setSide("open")}>☰</button>}
      {side === "open" && isMobile() && <div className="om-scrim" onClick={() => setSide("hidden")} />}
      <aside className="om-side">
        <button className="om-hidebtn" onClick={() => setSide("hidden")} title="close this menu"><span className="om-hidebtn-p">✕ close</span><span className="om-hidebtn-d">◧ hide</span></button>
        <h1 className="title">{(m.study || {}).name || "the study"}<br /><span className="em">the engine</span></h1>
        <div className="om-box ok">
          <span className={runView ? "bt run" : "bt"}>{runView ? "Viewing recorded run" : "Python snapshot loaded"}</span>
          <div className="om-help" style={{ marginTop: ".3rem" }}>
            Every figure on every page is exported by the study&rsquo;s Python engine and never
            recalculated here · generated <span className="mono">{m.generated}</span>
          </div>
        </div>


        <hr className="hair" />
        <div className="om-field">
          <label>Go to</label>
          <nav className="om-nav">
            <button className={slideId === "wheel" ? "on" : ""} onClick={() => goto("wheel")}>
              <span className="dot" /> 🚪 Front
            </button>
            {VIEWS.map((s) => (
              <button key={s.id} className={s.id === slideId ? "on" : ""}
                      onClick={() => goto(s.id)}>
                <span className="dot" /> {s.label}
              </button>
            ))}
          </nav>
        </div>

        <hr className="hair" />
        <details className="om-exp">
          <summary>Source data files</summary>
          <div className="exp-body">
            {(m.workbooks || []).map((w) => (
              <div key={w.name} style={{ marginBottom: ".45rem" }}>
                <b className="mono">{w.file}</b>
                <div className="om-help">{w.mbytes} MB · sha256 {w.sha256}</div>
              </div>
            ))}
            <div className="om-help">
              <b>Deck</b>: <span className="mono">{m.deck}</span><br />
              <b>Python</b>: {m.python}
            </div>
          </div>
        </details>
        {/* the trust story stays true and steps out of the way (owner 2026-12-15: minimal words) —
            the whole claim is one click away, never deleted. */}
        <details className="om-help om-trust" style={{ marginTop: ".8rem" }}>
          <summary>why nothing is calculated here</summary>
          The headline figures come from the same Python engine that generates the study&rsquo;s
          own dashboard, and a standing contract check keeps the two honest.
          Nothing is calculated here: the Overview&rsquo;s detectors and the 2015&ndash;19 line behind
          &ldquo;back to normal?&rdquo; both arrive exported from the engine, and a build gate proves
          the exported figures equal the arithmetic they replaced. The one recut this page still
          performs is re-folding a published table to answer a question you asked it &mdash; and it
          says so where it appears.
        </details>
      </aside>

      <main className="om-main">
        <div className={"om-seg" + (story ? " om-seg-quiet" : "")} role="tablist" style={{ marginBottom: "1.4rem" }}>
          {/* one tab back to the front doors from anywhere (owner 2026-12-15) */}
          <button role="tab" aria-selected={wheel} className={wheel ? "on" : ""} onClick={() => goto("wheel")}>🚪 Front</button>
          {VIEWS.map((s) => (
            <button key={s.id} role="tab" aria-selected={s.id === slideId}
                    className={s.id === slideId ? "on" : ""} onClick={() => goto(s.id)}>
              {s.label}
            </button>
          ))}
        </div>
        {runView && <div className="om-runbar">▣ viewing recorded run <b>{runView.name}</b> — a dataset {sharedOn() ? "saved on the study machine, shared by every browser that opens this app" : "saved in this browser"}, not the live build
          <button onClick={() => runApi.setRunView(null)}>back to current build</button></div>}
        {wheel
          ? <WheelDoor bundle={data} runApi={runApi} />
          : guide
            ? <GuideDoor bundle={data} />
            : report
              ? <ReportDoor bundle={data} hash={hash} setHash={setHash} runApi={runApi} />
              : <active.Render bundle={head === "control" ? bundle : data} hash={hash} setHash={setHash} liveBundle={bundle} {...runApi} />}
      </main>
      <AskDock bundle={data} tab={slideId} hash={hash} setHash={setHash} />
    </div>
  );
}
