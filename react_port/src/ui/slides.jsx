// slides.jsx — the section registry. Every screen is the generic block renderer
// in blocks.jsx or a named page; layout lives with each page, not here.
// (Mid level, Proof lab, Cuts, Cases, Lab and the Excel mirror tabs were retired
// for the React app on 2026-12-06 by the owner — Streamlit keeps its full set.)
// Pipeline and Overview retired 2026-12-15 by the owner: every ability they held is in the
// story now — the file/workbook cards in Inputs, the assumption curve in Assumptions, the checks
// and the engine's own step record in Run, the figures in Findings (it already draws the same
// exported detectors from the same code), and the formulas in the Calculations frame after Sign
// off. Engine stays: it is where definitions are authored, and the story's definition jumps land there.
import React from "react";
import { ControlPage } from "./control.jsx";
import { Story } from "./story.jsx";

// ── registry ──────────────────────────────────────────────────────────

export const SLIDES = [
  { id: "control", label: "⚙ Engine", Render: (p) => <ControlPage {...p} /> },
  // The story flow (locked shape: Inputs → Assumptions → Run → Inference → Add your
  // graphs → Output) is appended rather than reordered: every tab id, label and hash
  // route above stays exactly as it was, so old links keep working.
  { id: "story", label: "🧭 Story", Render: (p) => <Story {...p} /> },
];
