# AE_process — the clean A/E experience study

The readable sibling of `../ae_excel_process` (same data, same methodology,
**40 tabs → 10 tabs**, no hidden sheets, no INDIRECT, every formula in plain sight).

## Tabs

| Tab | What it is |
|---|---|
| `1_Assumptions` | `StartYr`, `EndYr` + age-band table — all named ranges |
| `2_Policy_Data` | INPUT: 30k policies (dates, factors, cover flags) + transparent **PY-strip** columns (year-headed `=IF(cov…date overlap…)` formulas) |
| `3_Claims` | INPUT: all claims stacked (`Benefit` column); age/gender/year/band/in-window/factors are plain formulas |
| `4_Expected_Rates` | INPUT: q table benefit × gender × age |
| `5_Exposure` | PY grid (age × gender × year) per benefit; `Total PY × q` row; one **Q_all** cell per benefit: `SUM(PY·q)/SUM(PY)` |
| `6_Py_By_Factor` | tidy long table: Benefit, Cut, Level, Year, PY (one SUMPRODUCT each) |
| `7_AE_Results` | one section per cut: **Actual** (COUNTIFS) / **Expected** (PY × Q_all) / **A/E** per benefit |
| `8_Summary` | workbook overall A/E vs the generator model run |
| `AnswerKey` | independent python calculation mirroring every result |

## Methodology (same as AE_excel_process)

- **Actual** = claim rows with onset year in [StartYr, EndYr], all outcomes.
- **Expected(level)** = PY(level) × Q_all(benefit), Q_all book-weighted — no per-cut rate tables stored anywhere.
- Attained age = `INT((onset − dob)/365)` (generator convention; claims' own age column matches).
- VLOOKUPs use `range_lookup=TRUE` (binary) — safe because `policy_id` is sorted zero-padded text.
- Workbook A/E differs from the model run by ~0.2–0.4 pt by design (re-anchored smoothed q, 31-Dec age basis) — see `8_Summary` diff column.

## Cuts covered

Gender, OccClass, Smoker, State, Channel, PremType, InsideSuper, AgeBand — pooled over all years, per benefit (Death/CI/TPD/IP).

## Regenerate / verify

```bash
cd benchmarks/ae_process
../../.venv/bin/python build_ae_process.py     # writes AE_process.xlsx + data/answer key (+ ../ae_excel_process/data inputs)
../../.venv/bin/python verify_ae_process.py    # LibreOffice recalc ~80 s: 2,088 cells, 0 fail
```
