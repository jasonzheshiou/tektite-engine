# Tektite Engine

**The engine that proves its own numbers.**

**Open the app: <https://jasonzheshiou.com/tektite-engine>**
(hosted on Cloudflare Pages as a single self-contained file — no server, no install)

A fresh clone runs the same engine end to end: **1168/1168 verification checks pass**, and the two shipped records re-hash to their own stamps.


**Play this game to build this Tektite Engine yourself: [Card Forge](https://jasonzheshiou.com/card-forge/)**
— a two-minute pixel puzzle escape whose five rooms teach the engine's five laws: Python is the only calculator, the frames run in one order, no number is stamped unproved, four seals open the publish gate, and the record freezes under its own hash.

The hosted page is a full walkthrough of an A/E experience study: **how this works**
plays twelve narrated room tours plus the full film, right in the browser. The
**read the report** and **run fresh numbers** doors read live engine records, so they
need the Python engine on your machine — three commands, below.

An A/E study runs entire books of life, TPD, CI and income-protection claims through
one question: did actual claims match expected, year by year? Here every answer runs
through a calculation graph of cards, and every card keeps its own evidence.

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

## Install, run, develop

- **Just open it:** `react_port/dist/index.html` in any browser shows the app shell
  and every walkthrough; live records need the local server below.
- **Run the full app:** `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`,
  then `.venv/bin/python scripts/serve_control.py` and open `http://127.0.0.1:8734`.
  Upload a claims extract at **Inputs**, press **Run**, and the study answers itself.
- **Develop:** the source is `react_port/src/` (React, no framework server). Edit, then
  `npm --prefix react_port install && npm --prefix react_port run build` regenerates the
  single-file bundle in `react_port/dist/`. A study change flows through
  `scripts/export_control.py` → `scripts/export_react_snapshot.py` → the build, and
  `.venv/bin/python scripts/study_gates.py` must run all-green before anything is claimed.
  Once per clone run `bash scripts/install_hooks.sh` — the commit hook re-runs the whole
  suite, and the `hooks_check` gate insists it is installed.
- The Python packages (`engine/`, `py_ae/`, `scripts/`, `tests/`) are the calculator:
  the card graph, the A/E derivations and the gate suite. `pytest` exercises the engine;
  `tests/` and `react_port/dist/parity/` hold the committed ground truth.

## What is in the box

- `react_port/dist/index.html` — the whole app as one file (UI, exported data, charts).
- `AE_excel_process.xlsx` — the same A/E calculation process as an Excel workbook:
  the spreadsheet world the engine reproduces card-by-card and proves against.
- `docs/engine-laws.md` — the full contract, written as enforceable law.
- `engine/`, `py_ae/`, `defs/` — cards, derivations, definitions and vocabulary.

## Model setup (live insights)

The **AI** frame takes any OpenAI-compatible endpoint — base URL, model, key — and runs
your own samplings against the engine's fact sheet; requests go straight from your
browser, nothing is proxied. **Demo mode** replays the recorded insights instead, with
no request sent, and an amber chip keeps it honest.

MIT licensed. Built by [Jason Ou](https://jasonzheshiou.com/).
