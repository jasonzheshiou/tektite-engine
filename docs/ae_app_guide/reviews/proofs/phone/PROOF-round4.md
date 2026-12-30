# Phone film round 4 — the downloader flow (2026-12-30)

`phone-review-fixed.mp4` (351.267 s, 780×1688) was recorded against a **fresh public
clone** of the canonical repo — `git clone https://github.com/jasonzheshiou/tektite-engine.git`
into `/home/jason/tektite-engine-download`, served by its own `scripts/serve_control.py`
on **127.0.0.1:8735**. Frames carry the twin build stamp `fdc8ed3* · built Dec 28 2026
16:36`. Inputs are picked from the clone's `Source/mixed_signals/`; assumption curves
are own-named files (`scripts/staged_files/human_names/`, bytes identical to baselines).

| film time | frame | what it shows |
|---|---|---|
| 98 s | `proof-inputs-your-files.jpg` | badge "7 files · hashed by SHA256 this build · **6 YOURS**"; ci_claims card "your file ci_claims.csv · sha e036b4f0de · recorded for the engine to read at run" + "put the shipped file back" |
| 236 s | `proof-curves-staged.jpg` | curve staged under own name — "your file benefit_basis_curves.csv · sha a7cad26738", "columns match the deck's preview", "the engine reads it when you press run" |
| 266 s | `proof-live-findings.jpg` | live Findings after the green run on the twin app — Death 1.001, CI 1.0193, TPD 1.0051, IP 1.1495, IP Termination 0.8841 |

The take saved `run-20261229235248` + `review-20261229235333` inside the clone's store;
decoded, both show `checks_passed:1168 / checks_total:1168` and the receipt lists the
human-named staged curves with their sha256s. Staged study inputs are audit-only by
design (the engine refuses to run on them), so the film shows load → audit → one-click
"put the shipped file back" → run; the EID row (thirteen csvs, one slot) stays shipped,
as narrated.
