# NB_projection — new business projection, clean & formula-driven

Single model point (age 35 Male, $500k SA, 25-yr term, 10,000 policies issued).
**Every non-yellow cell is a formula** — yellow = input, blue = calculation.

## Tabs

| Tab | What it is |
|---|---|
| `1_Assumptions` | every input, each a **named range** so formulas read like English (`=SA0*C3`, `Comm_Renew*O7`) |
| `2_Mortality` | qx by age, Male/Female (synthetic study Death table) |
| `3_Lapse_Rates` | lapse by policy year (12% first year → 3.5% carried) |
| `4_Premium_Scale` | **stepped (age-banded) premium** — the attained-age repricing ladder |
| `5_Projection` | one row per policy year: roll-forward → cash flows → PV |
| `6_Summary` | EPV lines, PV of profit, VNB margin, breakeven year |
| `7_Sensitivity` | PV profit at discount ±1pt — one SUMPRODUCT re-projection |
| `AnswerKey` | python mirror of every value (proves the formulas) |

## Mechanics in the Projection grid

- **Roll-forward** (cols I–M): two policy tracks — FULL and PARTIAL-lapse; each
  decrements by q_x, lapse, plus partial-lapse transfer from FULL to PART.
- **Indexation** (col C): CPI-capped factor; SA (D) and premium (E) both scale with it.
- **Premium step-up** (col E): `VLOOKUP(attained age, Premium_Scale)` × index factor.
- **Partial lapse** (cols H, J, M, N): 2% of full policies from year 6 drop to 50% SA,
  stay in force premium-ing/claiming at half (N = SA-weighted policy count).
- **Cash flows** (O–R): premiums, claim cost (incl. half-SA partial claims), initial
  commission year 1 then renewal %, acquisition + inflating maintenance + per-claim expenses.
- **Profit & PV** (S–V): PBT, discount factor, PV, cumulative PV.

## Regenerate / verify

```bash
cd benchmarks/nb_projection
../../.venv/bin/python build_nb_workbook.py
../../.venv/bin/python verify_nb.py    # LibreOffice recalc: 561 cells vs python oracle, 0 fail
```
