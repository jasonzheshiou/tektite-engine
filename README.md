# Tektite Engine

**The engine that proves its own numbers.**

**Open the app: <https://jasonzheshiou.com/tektite-engine>**
(hosted on Cloudflare Pages as a single self-contained file — no server, no install)

**Play this game to build this Tektite Engine yourself: [Card Forge](https://jasonzheshiou.com/card-forge/)**
— a two-minute pixel puzzle escape whose five rooms teach the engine's five laws: Python is the only calculator, the frames run in one order, no number is stamped unproved, four seals open the publish gate, and the record freezes under its own hash.

An A/E study runs entire books of life, TPD, CI and income-protection claims through
one question: did actual claims match expected, year by year? Here every answer runs
through a calculation graph of cards, and every card keeps its own evidence. A fresh
clone runs the same engine end to end: **1228/1228 verification checks pass — every one internal**, and the
shipped record re-hashes to its own stamp, signed section by section.

## Start here (30 seconds)

1. **Watch how it works** — open `docs/ae_app_guide/films.html` in any browser:
   twelve narrated room tours, the two-minute full story, and two films of a real
   person driving the app from a fresh clone of this repo, files and all.
   The full screenshot guide is `docs/ae_app_guide/index.html`.
2. **Or just open the app shell**: `react_port/dist/index.html` in any browser —
   the walkthroughs play there too; live records need the local server below.
3. **Run the real thing** (three commands):

   ```bash
   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   .venv/bin/python scripts/serve_control.py
   # open http://127.0.0.1:8734
   ```

   Door **read the report** opens the one signed record shipped in this repo
   immediately; door **start a new process** re-runs the whole study on your machine.
4. **Prove it yourself** (two extra commands, once per clone):

   ```bash
   bash scripts/install_hooks.sh
   npm --prefix react_port install
   .venv/bin/python scripts/study_gates.py   # all 21 green — the engine proves itself
   ```

## The law of the engine

- **Python is the only calculator.** The browser places, slices, filters and draws
  bytes the engine exported — it never derives a number of its own.
- **Every printed figure traces to the card that produced it**, with its definition,
  inputs and result. Click a number; the card that made it opens beside it.
- **Runs are sealed records.** Inputs are hashed, results are written once, and a
  saved record is byte-identical on re-check — hash-verified forever, never edited.
- **AI reads, engine proves.** Model insights only ever cite engine figures and are
  replayed from the record in demo mode; nothing a model says can enter the numbers.

That law is why the engine is safe under AI-assisted development: agents may only code
through the existing foundation, and the gates refuse any change that breaks proof.

## How to use the app, room by room

The eight tabs are one pipeline, left to right. Nothing is computed in the browser —
every figure on every tab is a byte the Python engine exported.

1. **Inputs — the files of record.** The study inputs are hashed by SHA256 and listed
   with their bytes (see [Where the input files live](#where-the-input-files-live)).
   Each card has **load your own file**: pick any file and the app hashes it and shows
   exactly what your bytes did. A supplied input is *audited*, never silently
   re-published — press **put the shipped file back** to restore the shipped bytes
   with one click. The engine refuses to run on replaced inputs; this is deliberate.
2. **Assumptions — the pricing deck.** Seven curve cards (incidence, recovery,
   gender, occupation, defaults, calibration, benefit basis). Same idea, different
   law: here **your own files are honoured** — stage any of them and the next run is
   re-priced on your bytes, with a receipt listing what was staged and each sha.
   A malformed file is refused with the exact missing columns named.
3. **Run.** One big **▶ run everything** button. Python sweeps the whole book —
   1,228 internal audit checks — while the bar tracks it. A finished run is saved automatically as
   its own immutable record.
4. **Findings.** Five cards — Death, CI, TPD, IP, IP Termination — each with its
   A/E headline and an A/E-by-year chart drawn from engine bytes. Open a card for the
   factor-level evidence and the Python that made it.
5. **Pivot bench.** Actual ÷ expected sliced any way you like, ratio-of-sums totals.
6. **Output.** Everything the study publishes, as the engine exported it.
7. **Sign off.** Four approvals live on the record itself — **Inputs, Assumptions,
   Calculation, Output**. Expand a section, review it, sign with a name (typed notes
   autosave), edit or withdraw. A run cannot be published until every section is
   signed; a run with failed checks cannot be signed at all.
8. **Calculation.** The engine's own graph and figures, node by node, from the run
   that made them.

Records are immutable and hash-verified. Reviewing and re-signing creates a **new**
record; a saved record is never edited.

## Where the input files live

The shipped study's bytes sit in this repo, hashed in `data/digests.json`:

| card | file | what it is |
|---|---|---|
| death_claims | `Source/mixed_signals/death_claims.csv` | claim rows: benefit, occurrence and payment dates |
| ci_claims | `Source/mixed_signals/ci_claims.csv` | critical-illness claim rows |
| tpd_claims | `Source/mixed_signals/tpd_claims.csv` | total-permanent-disability claim rows |
| ip_claims | `Source/mixed_signals/ip_claims.csv` | income-protection claim rows |
| exposure | `Source/mixed_signals/exposure.csv` | person-years by month × age × sex × class |
| scenario_notes | `Source/mixed_signals/scenario_notes.json` | study scenario notes read at run |
| EID benchmark frames | `benchmarks/eid_published/` (13 csv, shown as one card) | published external A/E frames the tie-check reads |

Assumption baselines are downloadable from each Assumptions card (**download the
baseline**) and are byte-identical to what the published figures were priced with.
To change the study honestly: replace files through the app, press run, read the
receipt — the published-frames tie then decides whether the new answer still ties.

## Saved records and sign-off

`data/reports/` is the shared store this app reads and writes:

- `baseline.json` — the pinned study inputs as shipped.
- `run-20261227124846.json` — the study's run, **1168/1168** (the battery as it stood at signing — history stays true), all four sections
  signed (Inputs, Assumptions, Calculation, Output), published as the record Door A
  opens. `latest.json` names it; `index.json` carries each record's stamp.
- Everything else was removed on 2026-12-30 so a downloader sees exactly one signed
  report. Sign-offs live in `index.json` beside the checks they vouch for — open the
  Sign off tab and you see who approved what, when.

## What is in the box

| folder | what it is |
|---|---|
| `react_port/dist/index.html` | the whole app as one file: UI, exported data, charts |
| `react_port/src/` | the app's source (React; it never calculates) |
| `engine/` | the calculation graph: cards, definitions, vocabulary — the only calculator |
| `py_ae/` | the A/E derivations (exposure, actual, expected, A/E, tests) |
| `py_mortality/` | mortality tables and the guide/static helper |
| `defs/definitions.json` | the study's definitions file the engine reads |
| `insight_bridge/`, `_engine_ae/` | the AI claim-insight bridge and its export scaffolding |
| `scripts/` | the runner and the gate suite: `serve_control.py`, `study_gates.py`, exports |
| `tests/` | pytest ground truth |
| `benchmarks/` | published external EID frames + the screen set the recommendation ladder uses |
| `Source/mixed_signals/` | the study's input files (table above) |
| `data/digests.json` | SHA256 of every input and output the study ships |
| `data/reports/` | the saved-record store (previous section) |
| `docs/ae_app_guide/` | the human guide: `index.html`, `films.html`, all films + captions |
| `docs/engine-laws.md` | the full contract, written as enforceable law |
| `benchmarks/ae_excel_process/` | the same A/E process as an Excel workbook (`AE_excel_process.xlsx`) — the spreadsheet world the engine reproduces card-by-card |
| `requirements.txt`, `LICENSE` | pins and MIT terms |

## Develop

Edit `react_port/src/` (React, no framework server), then
`npm --prefix react_port install && npm --prefix react_port run build` regenerates the
single-file bundle in `react_port/dist/`. A study change flows through
`scripts/export_control.py` → `scripts/export_react_snapshot.py` → the build, and
`.venv/bin/python scripts/study_gates.py` must run all-green before anything is
claimed. Once per clone run `bash scripts/install_hooks.sh` — the commit hook re-runs
the whole suite, and the `hooks_check` gate insists it is installed.

## Model setup (live insights)

The **AI** frame takes any OpenAI-compatible endpoint — base URL, model, key — and runs
your own samplings against the engine's fact sheet; requests go straight from your
browser, nothing is proxied. **Demo mode** replays the recorded insights instead, with
no request sent, and an amber chip keeps it honest.

MIT licensed. Built by [Jason Ou](https://jasonzheshiou.com/).
