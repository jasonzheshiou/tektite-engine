// main.jsx — entry: decode the embedded Python snapshot and mount the shell.
import { createRoot } from "react-dom/client";
import React, { useEffect, useState } from "react";
import { ungzip } from "pako";
import { App } from "./ui/App.jsx";
import { applyDeckReport } from "./ui/story.jsx";
import { applyAskGuide } from "./ui/ask.jsx";

function decodeEmbedded(b64) {
  if (!b64) throw new Error("no data embedded in this file");
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return JSON.parse(new TextDecoder().decode(ungzip(bytes)));
}

function Boot() {
  const [state, setState] = useState({ phase: "loading" });
  useEffect(() => {
    try {
      const bundle = decodeEmbedded(window.__OM_DATA__ || "");
      applyDeckReport(bundle);   // the report the study publishes, before any frame counts it
      applyAskGuide(bundle);     // and what the dock is allowed to say about this study
      const tab = ((bundle.meta || {}).study || {}).tabTitle;
      if (tab) document.title = tab;   // the tab title is baked before the bundle exists
      setState({ phase: "ready", bundle });
    } catch (e) {
      setState({ phase: "error", error: String((e && e.stack) || e) });
    }
  }, []);
  if (state.phase === "loading") {
    return <div className="om-root" style={{ padding: "3rem" }}>
      <span className="om-spin" /> loading the mortality snapshot…</div>;
  }
  if (state.phase === "error") {
    return <div className="om-root" style={{ padding: "3rem" }}>
      <div className="om-box err"><div className="bt">Could not load the snapshot</div>
      <pre className="om-pre">{state.error}</pre>
      <div className="om-help">Build it with
        <code> ../.venv/bin/python ../scripts/export_react_snapshot.py</code> then
        <code> npm run build</code>.</div></div></div>;
  }
  return <App bundle={state.bundle} />;
}

const rootEl = document.getElementById("om-root");
rootEl.classList.add("om-root");
createRoot(rootEl).render(<Boot />);
