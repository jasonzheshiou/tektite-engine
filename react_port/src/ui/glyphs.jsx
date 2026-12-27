// glyphs.jsx — the engine's line icons (owner 2026-12-15: "make it minimal words, add images").
// One source, two sizes: 18px in a band's circle, 104px as the watermark behind a card.
// Shapes carry meaning, not decoration: books = libraries, inbox = inputs, scales = definitions,
// gear = calculations, chart = outputs, nodes = the graph.
import React from "react";

const PATHS = {
  lib: (<><path d="M5 3.5h4.2v17H5zM11.6 3.5h4.2v17h-4.2z" /><path d="M18.1 4.6l2.9.8-3 15.6-2.9-.9z" /></>),
  input: (<><path d="M12 3v9.5" /><path d="M8.4 8.9L12 12.5l3.6-3.6" /><path d="M4 16.5v2a2 2 0 002 2h12a2 2 0 002-2v-2" /></>),
  law: (<><path d="M12 3.5v17M5 8h14" /><path d="M8 8l-3 6.4a3 3 0 006 0zM19 8l-3 6.4a3 3 0 006 0z" /><path d="M8.5 20.5h7" /></>),
  calc: (<><circle cx="12" cy="12" r="3.2" /><path d="M12 2.8v3M12 18.2v3M2.8 12h3M18.2 12h3M5.5 5.5l2.1 2.1M16.4 16.4l2.1 2.1M18.5 5.5L16.4 7.6M7.6 16.4l-2.1 2.1" /></>),
  chart: (<><path d="M4 20h16" /><path d="M7 20v-5.5M12 20V8.5M17 20v-8" /></>),
  word: (<><path d="M4.5 5.2h15v10h-9.2L6 18.8v-3.6H4.5z" /></>),
  graph: (<><circle cx="6" cy="6.5" r="2.2" /><circle cx="18" cy="6.5" r="2.2" /><circle cx="12" cy="17.5" r="2.2" /><path d="M8.2 6.5h7.6M7.4 8.3l3.3 7.4M16.6 8.3l-3.3 7.4" /></>),
};

export function Glyph({ g, className, title }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6"
         strokeLinecap="round" strokeLinejoin="round" aria-hidden={title ? undefined : "true"} role={title ? "img" : undefined}>
      {title ? <title>{title}</title> : null}{PATHS[g] || null}
    </svg>
  );
}
