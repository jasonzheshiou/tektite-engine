# The React port

The same study, the same numbers, in the house style of the
`Experience_Investigation_Dashboard` React port: warm paper, Spectral prose, one
self-contained HTML file. **Nothing is recalculated in the browser.** Every number
on every page was produced by the Python code in `../py_mortality` and exported
into this build, so the port and the Streamlit app cannot disagree.

## Build

    ../.venv/bin/python ../scripts/export_react_snapshot.py   # → sample/bundle.json
    npm install          # react, react-dom, esbuild, pako
    npm run build        # → dist/index.html (one file, ≈1.5 MiB)
    npm run serve        # static server on :8733 for a local look

`npm run build` refuses to run without `sample/bundle.json`: a build with no
numbers would look fine and say nothing.

## How the numbers get here

```
py_mortality/*  ──export_react_snapshot.py (+ export_react_screens.py)──▶  sample/bundle.json
                                                   │ gzip + base64 (build.mjs)
                                                   ▼
                              window.__OM_DATA__  ──pako──▶  blocks ──▶ React
```

Each Streamlit widget became one **block** (`h2`, `metrics`, `info`, `table`,
`linechart`, `figure`, `bullets`, `expander`, `json`, `mirror`) in the same order,
with the same label and the same rounding. `src/ui/slides.jsx` renders blocks and
never decides what a number means, so a new screen is a Python change, not a
front-end change.

## What is in the bundle today

| section | state |
|---|---|
| 🗺 Overview map | the study as one clickable engine map — every card is a pipeline node, double-click opens the same modal the Engine tab opens |
| ⚙ Engine | the study as three clickable bands — inputs (view + check), calculate (what flows into each node and out of it), answers; every string and count comes from `control.json` |
| 📊 Overview | metrics, weekly chart with the 95% likely range, cumulative excess, deck excess-by-cause table, headline findings, Figure 6 |
| 🔎 Detail | the same exported facts as Overview, re-cut by the viewer — add time, cause, sex, age, smoothing or share cuts, each one sentence with one control, and the graph recomputes client-side |
| 🧮 Pivot lab | free Excel-style pivot bench over the exported cubes — rows × columns × filter × measure, every cell recomputed client-side from the same exported facts |
| 📐 Inference lab | a battery of plain statistical tests over the exported cubes — every finding with its statistic, p-value and an evidence graph; assumptions shown, no model |
| ✅ Verification | all 89 Python-vs-workbook checks with both sides shown |
| 📖 Terminology | the 19-term glossary with live search (`ibnr` → "4 of 19 terms match "ibnr"") |

### Retired from the React port (2026-12-06)

Six further screens were retired from the React app on 2026-12-06 (commit
`3b49d67`, owner call). **Streamlit still ships four of them** — Cuts, Cases, Lab and
the 🗂 Excel mirror (`app.py` has 12 tabs, none of them Mid or Proof); **Mid level and
Proof lab were React-only builds** and now exist only as the design record. The React
nav no longer renders any of the six and old deep links fall back to the Overview map.
The live React app is the eight tabs in the table above.

| section | retired state |
|---|---|
| 🧩 Mid level | retired 2026-12-06 (React) — the study as a tour of five territories (how many · what of · who · when · against expectation) with a scorecard ranking every finding; a React-only build with no Streamlit twin, so its rationale now survives only in [`docs/redesign/MID_DETAIL_RESEARCH.md`](../docs/redesign/MID_DETAIL_RESEARCH.md) |
| 🧪 Proof lab | retired 2026-12-06 (React) — "prove it before you publish it": status board, exception ledger, twin doors, provenance dossier, publish-gate checklist; also React-only, kept as design research in the same doc |
| 🔪 Cuts | retired 2026-12-06 (React) — all 8 branches of the "Cut the data by" radio (cause of death, age & sex with the Female-default segment picker, seasonality, SDR figures, trend contribution, COVID with-vs-from, respiratory bundle, reporting & data quality); the blocks are still exported into `sample/bundle.json`, no React tab renders them; live in Streamlit |
| 🧪 Cases | retired 2026-12-06 (React) — all 8 case studies, prose and figures included; blocks still exported, unrendered; live in Streamlit |
| 🔬 Lab | retired 2026-12-06 (React) — the free-form builder: 11 datasets, `raw` / `9-wk MA` / monthly / annual transforms, line–area–bar panels you add and remove; blocks still exported, unrendered; live in Streamlit |
| 🗂 Excel mirror | retired 2026-12-06 (React) — `bridge_map.csv` (77 tabs), the tab inventory, each tab's used-cell snippet and **the twin's own output** beside it; the Python half (`py_mortality/mirror.py`, `data/bridge_map.csv`, `scripts/mirror_contract.py`) and the Streamlit 🗂 tab are unchanged |

Historical note, from the retired Lab tab: that React Lab applied its monthly/annual
transform only when the index was a real date — pandas resamples year integers into a
single 1970 bucket and draws nonsense, so the React Lab left those frames unchanged
instead of copying that Streamlit behaviour. The Cuts, Cases, Lab and mirror blocks
are still exported into `sample/bundle.json`, so the retired screens can be restored
without a Python change.

Figures travel as **inline SVG**, which is why the whole thing stays ≈1.5 MiB
rather than several megabytes of PNG. The one thing a static file cannot carry is the five
insight-layer tabs (Statistics, Advice, Ask, Report, Knowledge): they run Python and
a language model.

![Cuts → Cause of death (Cuts retired from React 2026-12-06 — capture kept for history)](../docs/react_port/cuts_cause_of_death.png)
![The Lab, panels composed in the browser (Lab retired from React 2026-12-06 — capture kept for history)](../docs/react_port/lab_area_panel.png)
![Terminology search](../docs/react_port/terminology_search.png)

## Hosting

`dist/index.html` is one file with no backend: open it from disk, serve it from
`tailscale serve`, or publish it on GitHub Pages. The Google Fonts link is the only
external request; without a network the serif/mono fallbacks are used.

Data is real mortality data. On a private repo, GitHub Pages needs a paid plan;
otherwise keep the artifact off the public internet and share the file.
