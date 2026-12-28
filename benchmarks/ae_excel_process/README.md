# AE_excel_process — multi-tab Actual/Over/Expected Excel process workbook

A deliberately hard-to-track **A/E experience-study workbook** generated from **fresh
synthetic data** (seed **1213**, 30,000 policies, study 2015–2024), replicating the
cut structure of `Experience_Investigation_Dashboard` (Gender, Occupation Class, Smoker,
State, Distribution Channel, Premium Type, Inside Super, Age Band, Calendar Year,
Gender×Band × Death/CI/TPD/IP). Purpose: benchmark input for the Actuarial-Calculation-Engine
DAG — one large, strictly acyclic, cross-sheet dependency graph with ~2,400 externally
checkable answer cells.

## Regenerate

```bash
cd benchmarks/ae_excel_process
../../.venv/bin/python generate_data.py     # synthetic book + rate/PY inputs (data/)
../../.venv/bin/python build_workbook.py    # AE_excel_process.xlsx + data/answer_key_*.csv + verify_targets.json
../../.venv/bin/python verify_workbook.py   # LibreOffice recalc vs python oracle
```

## Statistical basis (internally consistent)

* **Exposure (PY):** central exposure per policy-year strip, age = last birthday at 31 Dec,
  per benefit coverage window (`has_*` flag and `{benefit}_lapse_date`).
* **q-table:** implied `q = generator Expected / PY` (the generator's own `expected_counts`
  via `experience.analysis.ae._compute_one`), aggregated over years, smoothed ±2 ages,
  rounded to 6 s.f. — a stand-in "reinsurer table".
* **Workbook Expected:** `E(level, yr) = PY(level, yr) × Q(index)`; every Q is *itself a formula*:
  `Q = Σ(PY×q mask) / Σ(PY mask)` over the Exp grids (Qidx tab).
* **Actual:** every claim row in window (all outcomes; `Declined` shown but not excluded).
* **Recon consequence:** workbook overall A/E sits **0.2–0.4 pt** from the generator's own A/E
  (e.g. Death 0.9904 vs 0.9883) — the difference is the re-anchored/smoothed q-table plus
  31-Dec age basis. `Summary_Overall` carries the diff column deliberately.

## Tab map (40 sheets)

**Hardcoded inputs (deliberately — they are raw data):** `Policy_Data` cols A–S
(policy master: dates, factors, cover flags), `Q_Base` (reinsurer q-table),
`Clm_*` event cols A–G (ids, text onset dates, outcome, diagnosis), `Map_Bands`,
`1_Config`, `AnswerKey_*` (oracle).

**Everything else is formulas** (~1.25M formula cells):

| Group | Tabs | Derivation |
|---|---|---|
| Exposure engine | `Policy_Data` T–BD | `YEAR(dob)` + 40 per-benefit×year PY-strip columns: `IF(cov,MAX(0,MIN(expiry,lapse,31 Dec)−MAX(issue,1 Jan)+1)/365.25)` |
| Inputs→grids | `Exp_Death/CI/TPD/IP` | PY cell = `SUMPRODUCT(byear=hdr−age, gnd, PYcol)`; q = `SUMIFS(Q_Base)`; band = `LOOKUP` |
| Factor grids | `PYFac_*` (9 tabs) | `SUMIFS`/`SUMPRODUCT` over Policy_Data PY strips, age via `hdr−YEAR` on the fly |
| Claims | `Clm_*` | age = `INT((DATEVALUE(text)−VLOOKUP dob)/365)`, gender/factors = **binary** `VLOOKUP(...,1)` on sorted policy ids |
| Formula brain | `Qidx` (MMULT Q indexes), `_Chaos` (hidden), `_Help_Hidden` | |
| Cut tabs | `Cut_Gender/OccClass/Smoker/State/Channel/PremType/InsideSuper/AgeBand/CalendarYear/GendBand` | pure formulas, 4 benefit blocks each |
| Recon | `Summary_Overall` | cross-sheet SUM + model-run compare |


## Why it is hard to track (all legal Excel)

* **1.25M formula cells**; the deepest chain runs policy master → 40 PY-strip cols → Exp grid →
  Qidx Q → Cut EXP → Cut AE → All-years total (7 dependency levels).
* Claim rows carry **binary VLOOKUP helper columns** (`range_lookup=1`, silently dependent on
  sorted policy ids) back to `Policy_Data` — 6 per row, 4.7k rows.
* Onset dates stored as **text** → `DATEVALUE`/`VALUE(MID(...))` → study-window flag via named
  ranges → `LOOKUP` banding; attained age is `INT(days/365)` (generator's convention, *not* birthday age).
* Cut cells chain **INDEX(MATCH(OFFSET(block)))** into stacked per-benefit blocks, `COUNTIFS`
  over 65k-row ranges, then `EXP = PY × Qidx-ref` and `AE = IFERROR(ACT/EXP,"")`.
* `Qidx` rebuilds rates with `MMULT` row-totals × masks instead of storing any rate per cut.
* `Summary_Overall` reaches into *another cut tab's tail columns* (`Cut_Gender!AQ..AR`).
* Hidden `_Chaos` tab: `OFFSET/COUNTA` moving range, wildcard `SUMIF`, `INDIRECT(CONCATENATE(...))`,
  binary `MATCH` on `Map_Bands`; decoy `CutRefs` named range.
* 136 legitimate `#DIV/0!` cells in `Qidx`/`Cut_AgeBand`/`Cut_GendBand` — zero-exposure bands
  (e.g. 70-up with no in-force); AE cells resolve to `""` via `IFERROR`, oracle to NaN.

## Verification (this run)

`verify_workbook.py`: converts through **headless LibreOffice** (full recalc of all 1.25M
formulas, ~90 s) and compares **2,388 recorded AE cells** against the python key:
**2,108 numeric matches (≤1e-8), 280 NaN↔blank consistent, 0 failures.** The recalc caught
two real bugs: an `inside_super` True/No mapping mismatch (whole cut silently 0) and the
attained-age convention (`days//365`, not calendar year-diff).

Engine note: graph is strictly acyclic; ~1.25M nodes, stress in both width (~2.4k checkable
output cells fed by COUNTIFS/SUMPRODUCT ranges over 30k-row tables) and depth (7-level chains).
