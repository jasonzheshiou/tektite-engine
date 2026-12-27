# Engine Laws — how development is made to follow the Engine

**The rule in one sentence: the Engine is the only calculator; the app is allowed to
place, slice, filter and draw what the Engine published — nothing else.** Every number
a reader ever sees must trace to the engine card that produced it. This file says what
that means in practice, and how the repository makes a dev (human or AI) obey it
physically rather than by good intentions.

## The laws (the short list)

1. **The Engine is the only calculator.** Python is its first language and JavaScript
   its second (owner, 2026-12-18): a JavaScript calculation card runs engine-side in a
   pinned node realm (`scripts/js_calc_runner.py`), never in a reader's browser. No
   statistic, quantile, p-value, model, or derived arithmetic may appear in
   `react_port/src/` — the browser may sort, slice, filter, draw and re-shape exported
   bytes (the one sanctioned recut is the Pivot lab over exported facts, bound to
   their source bytes by `lab_facts_parity`).
2. **Every printed number traces to a card.** A figure, a word, a table on a reader
   surface names the card that produced it; new values travel through
   `scripts/export_control.py` / `export_react_snapshot.py` from engine cards — never
   hand-typed into a component.
3. **Definitions belong to cards.** An input's words, place and measurement, the
   study's name, its vocabulary and its assumption store are card data
   (`engine/…`), not app strings. The assistant's entire vocabulary is the study's
   cards too (`engine/outputs/ask-*.py|js`).
4. **Absence is published, not hidden.** If a record has no sign-off, no file, no
   result, the surface says so in words; a missing thing never silently shows a zero.
5. **A figure is a printed page, not machinery.** Chart cards declare the function
   that drew them (`source_fn` / `computed_by` / `draws`); figures never become map
   nodes or fake "input cards"; group-by views are cut records, not calculations.
6. **A run qualifies its own bytes.** Checks read the bytes in the saved run, and a
   failed check disqualifies the figures it judged, everywhere they appear.

## The physical locks (how you cannot skip them)

| Lock | What it does | Can it be skipped |
|---|---|---|
| `.githooks/pre-commit` | any commit touching `engine/ py_mortality/ scripts/ react_port/src/ Source_inbox/calcs.json Source/` re-runs the whole gate suite and **blocks the commit on any FAIL** | only `git commit --no-verify`, which is the owner's decision, never an agent's |
| `scripts/hooks_check.py` (gate 21) | fails the suite if the hook path/hook script was removed or gutted — the lock locks itself | removing it also trips the next row |
| `.github/workflows/engine-laws.yml` | every push/PR runs the whole gate suite + the app build on a clean runner | a hidden commit that is never pushed never gets reviewed at all — same risk as any local repo |
| `scripts/calculation_containment.py` (gates 1–2, `--before`/`--after`) | walks the Python run closure: every file that executes must live in `engine/` or `py_mortality/` or be frozen plumbing; a new computing file or grown arithmetic fails. Also proves every published card registers where its arithmetic lives | raise the ceiling only in a commit naming the expression |
| `scripts/browser_math_ratchet.py` (gate 22) | the browser lock: every JS/JSX file under `react_port/src/` and `engine/` has a frozen arithmetic ceiling (operators + `Math.*`). Adding `a * b + 1` to app source fails the gate with file and line; a new file must have zero | the number belongs in a python card, not the component |
| `scripts/dist_bundle_check.py` (gate 23) | the served `dist/index.html` must carry the engine's *current* bundle: decodes `window.__OM_DATA__` and requires it to equal `sample/bundle.json` byte for byte | forgetting `npm run build` after an export can no longer ship green |
| `scripts/candidate_check.py` | the candidate chain: fingerprints bind every edit, an approval is byte-bound and spent after one run, and promotion (saving) opens only on a successful approved run of the exact bytes — probes also prove the JavaScript realm's walls (no fs, no network, no process, no async side-effects, no hung loops) and that `/api/calcs` keeps no second door to `save` | the refusals are the API's only path; bypassing them means editing the server, which re-trips this gate |
| `scripts/record_engine_check.py` (gate 24) | every saved report is a static engine: its bytes hash to the stamp the store wrote at save, and the bundle carries the whole engine — map nodes and edges, definitions, folder stages — agreeing with its index row | an edited or hollowed saved record fails the rebuild, and the app refuses to open it |
| `scripts/confinement_check.py` (gate 25) | the runtime jail (A12): card code executes only in `py_mortality/confine.py`'s fork child — probes prove writes, network, subprocesses and scan-time escapes all refused while a benign card still computes | a card escaping its closed world fails the suite on every commit |

The full suite: `scripts/study_gates.py` (19 checks, ~2 min). Tamper-proofing is
custom: each new refusal must be proven against a fresh artefact before it is trusted.

## The development loop (follow it in order)

1. Change the study where the thing lives: an engine card (`engine/<stage>/<id>.py|js|jsx`),
   its passport (name/plain/uses/exempt as JSON), and for calculations the code in
   `py_mortality/` the card points at.
2. Re-export and rebuild — in this order, all three:
   ```sh
   .venv/bin/python scripts/export_control.py        # cards + run → sample/control.json
   .venv/bin/python scripts/export_react_snapshot.py # + bytes    → sample/bundle.json
   npm --prefix react_port run build                 # app + bundle → react_port/dist/index.html
   systemctl --user restart om-ae-app.service      # :8734 serves the rebuilt file — the A/E app's own unit; :8722 is the sibling study's (D-085)
   ```
3. `.venv/bin/python scripts/study_gates.py` — all green, including any gate that just
   learned about your change.
4. Verify in the live app before claiming (screenshots, measured positions), then
   commit (the hook re-runs the suite anyway) and publish gh-pages when asked.

**Never**: hand-edit `react_port/dist/`; add arithmetic to `react_port/src/`; put a
figure's numbers in a component; version a live definition to make a check pass;
`--no-verify` to get past a law (fix the study or raise it with the owner).

## Adding a calculation, the compliant way

A new number needs: a card in `engine/calculations/` (passport + `src` pointer +
`USES` edges), the python function in `py_mortality/` the card names, an export
binding in `scripts/export_control.py`, and the app reads the exported value whole.
The gates then prove: the passport parses, the wires exist (dag), the printed figure
equals the exported bytes (parity), and no browser math snuck in (ratchet).

A number added **through the Engine surface** — by a human or drafted by the AI
assistant — walks the candidate chain instead: validate → **approve & run once**
(the engine validates the exact bytes, grants one byte-bound approval, runs it once
inside its sandbox, and consumes the approval) → the human looks at the output →
save. An edit retires the approval and the shown output together; the server refuses
any save whose exact bytes never completed an approved run (`candidate_chain`), so
"output before keep" is a law, not a workflow suggestion.

## For AI agents working in this repo

Read this file first. The hooks above will run your work against these laws whether or
not you remember them; the fastest path is to follow the loop, not to fight the lock.
When a gate refuses you, its message names the law and the file — that refusal is a
feature the owner asked for, not an obstacle to route around. **An agent is not a
privilege:** adding cards means the same doors a human walks — the candidate chain
through the app, or card files in `engine/` that pass every gate — and
`/api/calcs` keeps no save door that bypasses an approved run of the exact bytes.

## The browser-proof law (a flow is proved in the browser the user uses)

A record-store or run-flow change is not shipped until it was **seen on a live page**
in the browser an owner would actually open — clicked, not curled. The 2026-12-17
mortality evidence run caught a delete route that was green under curl and broken
in the browser: the picker POSTed removals to the save endpoint, so the store's
removal guards had never once been exercised by the UI that needs them. A guard
without a browser path protects nobody. The convention (owner practice, adopted
2026-12-20): flows that touch the shared record store — save, read, remove,
sign-off, publish — ship with a dated proof beside them (screenshots of the actual
steps in `work/…/archive/browser/` or a dated `docs/testing/<date>/` note), and
the ledger entry cites what was clicked. The pre-commit gates prove the bytes;
only the browser proves the flow.
