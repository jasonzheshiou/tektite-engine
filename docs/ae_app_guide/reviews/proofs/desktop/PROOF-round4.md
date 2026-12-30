# Desktop film round 4 — the downloader flow (2026-12-30)

`desktop-review.mp4` (393.333 s, 1920×1200) was recorded against a **fresh public clone**
of the canonical repo — `git clone https://github.com/jasonzheshiou/tektite-engine.git`
into `/home/jason/tektite-engine-download`, run by its own `scripts/serve_control.py` on
**127.0.0.1:8735**. Every frame below carries the twin build stamp `fdc8ed3* · built
Dec 28 2026 16:36`. Inputs are picked from the clone's own `Source/mixed_signals/`;
assumption curves are picked with **own human filenames** (`scripts/staged_files/human_names/`,
bytes identical to the baselines, map in `map.json`).

| film time | frame | what it shows |
|---|---|---|
| 106 s | `proof-inputs-your-files.jpg` | all six input rows flipped to "your file … in force ✓ — read when you run" with "put the shipped file back"; header badge "7 files · hashed by SHA256 this build · **6 YOURS**" |
| 243 s | `proof-curves-staged.jpg` | Assumptions staged under own names — `ip_recovery_select.csv` sha a5f2234433, `benefit_basis_curves.csv` sha a7cad26738, "the engine reads it when you press run" |
| 272 s | `proof-green-run-1168.jpg` | green run summary on the twin app — "10 · Published-frames tie · 1168/1168 checks tie the dashboard's published frames", every line fresh |

The take saved its own records inside the clone's store: `run-20261229235258` and
`review-20261229235411` (phone take: `run-20261229235248` + `review-20261229235333`);
decoded bundles show `checks_passed:1168 / checks_total:1168`, and the receipt block
carries the human filenames with their sha256s, e.g.
`{"name":"benefit_basis_curves.csv","source":"staged · assumptions · sha a7cad26738"}`.

Inputs stay staged-for-audit only: the run re-prices on the staged curve files but the
engine refuses staged study inputs by design, so the film shows the honest human flow —
load, audit, one-click "put the shipped file back", then run. The EID benchmark row is
thirteen csvs in one single-file slot and stays as shipped (known limitation, narrated).
