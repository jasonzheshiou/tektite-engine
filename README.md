# Tektite Engine

**An actuarial A/E engine that proves its own numbers.**

Tektite Engine turns claims, exposure, and assumptions into actual-versus-expected (A/E) results. It is for actuaries and developers who want a traceable calculation, not a black box.

[Open the live app](https://jasonzheshiou.com/tektite-engine) · [Watch the guide](https://jasonzheshiou.com/guide/films.html) · [Learn the laws with Card Forge](https://jasonzheshiou.com/card-forge/)

[![Open the black box: input, calculation, and output cards](docs/ae_app_guide/posters-full2.jpg)](https://jasonzheshiou.com/guide/films.html)

## Quick start

### Try the hosted app

Open <https://jasonzheshiou.com/tektite-engine> — no install. The static shell is also in `react_port/dist/index.html`; the local server enables runs and saved records.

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

## Why it proves itself

- **Python is the only calculator.** The browser places, slices, filters, and draws engine-exported bytes; it never derives the study's numbers.
- **Internal audit:** a fresh run reports **1228/1228 verification checks pass**. `py_ae/audit.py` checks completeness, crossfooting, second-path repricing, credibility, and byte-identical determinism. A miss refuses the build. No dashboard, workbook, or external answer key is needed.
- **Drift gate:** `scripts/run_reproducibility_check.py` reproduces every printed figure of the shipped signed record at its printed rounding.
- **Sealed records:** inputs are hashed, saved records are immutable, and sign-off has four sections — Inputs, Assumptions, Calculation, Output.

## What you can do

- Hash inputs and assumptions, restore baselines, and stage assumption files for re-pricing.
- Read A/E by benefit and claim year, open factor evidence, and slice exported facts in the pivot bench.
- Inspect the calculation graph, output, inference, and replayed AI/demo insights.
- Sign off a run and create a new immutable record without overwriting history.

## Documentation

- [Human guide](https://jasonzheshiou.com/guide/index.html) — offline screenshots and the full walkthrough.
- [Films](https://jasonzheshiou.com/guide/films.html) — narrated tab tours and the full story.
- [Engine laws](docs/engine-laws.md) — the rules that keep calculation and provenance together.
- `engine/`, `py_ae/`, and `react_port/` — the calculation registry, Python engine, and app.

## Limits and history

On the shipped build, the audit also prints four reasonableness flags; they are warnings, not failures. The shipped `run-20261227124846` record preserves its historical **1168/1168** battery; current runs use the **1228-check** internal audit. The audit is internal proof, not a claim of external validation.

## Develop

Edit the engine or app source, then rebuild with `scripts/export_control.py`, `scripts/export_react_snapshot.py`, and `npm --prefix react_port run build`. Run `.venv/bin/python scripts/study_gates.py` before claiming a change. Once per clone, `bash scripts/install_hooks.sh` installs the commit hook.

## License

MIT — see [LICENSE](LICENSE). Built by [Jason Ou](https://jasonzheshiou.com/).
