# Tektite Engine

**An auditable calculation engine that shows its work.**

Tektite Engine is a **general-purpose, auditable calculation engine** supporting multiple calculation languages for building apps whose results can be traced, audited, and reproduced. The engine computes; the app presents. The Actuarial AI agent assisted Life Insurance Experience Study in this checkout is a demonstration of the engine in use, not the definition of the product.

[Open the live app](https://jasonzheshiou.com/tektite-engine-app) · [Read the guide](https://jasonzheshiou.com/tektite-engine-app#/guide) · [Read the engine laws](docs/engine-laws.md)

## Intent principle

**Every published number comes from the engine, is checked inside the run, reproduces from the shipped inputs, and is delivered by one self-contained app.**

![Actual app home: read a saved report, run fresh numbers, or open the guide](docs/ae_app_guide/screenshots/01-home-desktop.png)

*The actual app home: three doors in — read a saved report, start a fresh run, or open the guide.*

## Engine capabilities

- **Directed acyclic graph diagram view.** The [Engine canvas](react_port/src/ui/enginecanvas.jsx) shows each card and its declared dependencies as a directed graph. The [DAG checker](scripts/dag_check.py) rejects cycles, missing cards, undeclared dependencies, and broken lineage before a build is published.
- **AI agent pipeline.** An AI assistant can help draft or inspect changes. A human then validates, approves and runs the exact bytes once, inspects the output, and saves. The [approval flow](react_port/src/ui/control.jsx) keeps the calculation pipeline visible and the browser from becoming a second calculator.
- **Transparency and auditable design.** Inputs, assumptions, definitions, calculations, outputs, lineage, and sign-off remain visible. The engine performs the calculation in each card's declared language; the app presents engine-exported results.
- **General purpose.** The same card reader can load a different study. The [cashflow fixture](tests/studies/cashflow/) demonstrates use outside actuarial work; the demonstration study below is one worked example, not the product definition.

## Principles

- **One calculation authority.** Inputs, assumptions, definitions, and calculations live in engine cards. The engine performs the calculation in the card's declared language; the browser only places, slices, filters, and draws engine-exported results.

  ![A calculation card showing input rows, published output, and the code that ran](docs/ae_app_guide/screenshots/33-engine-headline-full.png)

  *The card shows the rows going in, the frame it publishes, and the code that ran.*
- **A study is a folder of cards.** `engine/inputs/`, `engine/definitions/`, `engine/calculations/`, and `engine/outputs/` declare what a study reads, means, computes, and shows. The same reader can load a different study; the cashflow fixture in `tests/studies/cashflow/` demonstrates that the kernel is not limited to actuarial work.

  ![Engine map view: 51 cards and 64 wires — inputs, definitions, calculations, outputs, inference, and AI cards with their declared dependencies](docs/ae_app_guide/screenshots/engine-map.png)

  *The whole study as one graph: 51 cards, 64 wires, every dependency declared. [Open the full card canvas](docs/ae_app_guide/screenshots/29-engine-control.png) to read each card.*
- **Proof belongs to the run.** The internal audit checks completeness, cross-footing, independent repricing, agreement between statistical methods, and byte-identical recomputation. A failed check refuses the build rather than exporting a questionable result.

  ![The Run frame: the engine's check tiles turn green and the record lists every step it ran](docs/ae_app_guide/gifs/run-checks-pass.gif)

  *A real run of the shipped record: each check tile and every listed step is exported by the engine, not drawn by the browser.*
- **Reproduction is a witness.** The reproducibility gate recomputes the shipped study and requires the current engine to reproduce the published record at its printed rounding. A separate bundle check proves that the served app carries the engine's current snapshot.

  ![Actual Inputs page showing the study's files with their SHA256 hashes](docs/ae_app_guide/screenshots/02-inputs-desktop.png)

  *The Inputs page names the files of record and their SHA256 hashes — the starting point for re-deriving every number.*
- **Records do not disappear.** Inputs are hashed, saved records are immutable, and sign-off is bound to the record that was actually run. History is preserved instead of overwritten.

  ![Actual Output page showing a saved review record](docs/ae_app_guide/screenshots/19-output-final-review.png)

  *A saved review record stays in the app exactly as it was saved; it is kept separately from the live board.*

## Quick start

### Try the hosted app

Open <https://jasonzheshiou.com/tektite-engine-app> — no install. The static shell is also in `react_port/dist/index.html`; the local server enables runs and saved records.

### Run it locally

```bash
git clone https://github.com/jasonzheshiou/tektite-engine.git
cd tektite-engine
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/serve_control.py
```

Open <http://127.0.0.1:8734>. **Read the report** opens the shipped signed record; **start a new process** runs the study.

### Verify the result

```bash
npm --prefix react_port install
.venv/bin/python scripts/study_gates.py
```

Expected: every gate prints `OK`, including the internal audit and reproducibility check.

## Demonstration: the Actuarial AI agent assisted Life Insurance Experience Study

The `engine/` cards, `py_ae/` assembler, and `Source/mixed_signals/` inputs in this checkout implement the Actuarial AI agent assisted Life Insurance Experience Study. It compares actual claims with expected claims by benefit and year, using exposure and assumption curves — one worked demonstration of the engine's principles, not a requirement that every Tektite study be actuarial.

The synthetic inputs were generated with the [Synthetic Life Insurance Data Generator](https://github.com/jasonzheshiou/Synthetic_Life_Insurance_Data_Generator), and the study replicates the experience analysis published in the [Life Insurance Experience Analysis Dashboard](https://github.com/jasonzheshiou/Life_Insurance_Experience_Analysis_Dashboard).

A fresh run of the study reports **1228/1228 verification checks pass**. The audit checks that claims are counted once, totals agree at every level, expected claims are repriced by a second path, Byar and chi-squared verdicts agree, credibility rows can be re-derived, and a second full pass is byte-identical. The shipped `run-20261227124846` record preserves its historical **1168/1168** battery; current runs use the **1228-check** internal audit. Four reasonableness flags on the shipped build are warnings, not failures. This is internal proof, not a claim of external validation.

![The Findings frame: one card per benefit — Death, CI, TPD, IP, and IP termination — each charting actual against expected by year](docs/ae_app_guide/gifs/findings-ae-charts.gif)

*The app clicking through the shipped record: five benefit cards, each charting actual, expected, and the ratio by year, with the whole book at actual-to-expected 1.063.*

## Repository map

- `engine/` — the study's card registry: inputs, definitions, calculations, inference, pivots, and outputs.
- `py_mortality/` — the shared engine kernel used to read and measure cards.
- `py_ae/` — the demonstration study's assembler, calculations, and internal audit.
- `react_port/` — the app source, exported snapshot, and self-contained build.
- `tests/studies/cashflow/` — a non-actuarial study used to prove that the engine reads other domains.
- `scripts/` — export, build, confinement, reproducibility, and repository gates.
- `data/reports/` — saved records produced by runs of the app.

## Develop

Edit engine cards or app source, then rebuild and run the gates:

```bash
.venv/bin/python scripts/export_control.py
.venv/bin/python scripts/export_react_snapshot.py
npm --prefix react_port run build
.venv/bin/python scripts/study_gates.py
```

Once per clone, `bash scripts/install_hooks.sh` installs the commit hook. Do not hand-edit `react_port/dist/`; rebuild it from the engine export.

## License

MIT — see [LICENSE](LICENSE). Built by [Jason Ou](https://jasonzheshiou.com/).
