#!/usr/bin/env python3
"""study_swap_check.py — prove the engine reads a study that is not this one.

The engine's own study is a mortality study. That is not the engine's fault and should not be the next
study's problem, so this reads a complete second study — a twelve-month **cashflow projection**, whose
cards never say "cause", "ask", "study" or "report" as a name — through the same reader the export uses.
Every band is produced the way the export produces it: the cards' own `measure(ctx)`, their own declared
place, their own vocabulary. Then it deletes a card and adds one, and says what changed.

A cashflow study is not supported by pretending the mortality cards are generic; it works because cards
are found by what they declare (D-796), and two cards claiming one role is refused.

Run: .venv/bin/python scripts/study_swap_check.py
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from py_mortality import enginefolder as _ef  # noqa: E402

FIXTURE = ROOT / "tests" / "studies" / "cashflow"
CTX = {
    "ledger_rows": [["2026-01", "Revenue", 120], ["2026-02", "Revenue", 132],
                    ["2026-03", "Licences", 40], ["2026-04", "Support", 18]],
    "fx_rates": {"USD": 1.51, "EUR": 1.64},
}

fails: list[str] = []
notes: list[str] = []


def check(label, got, want):
    if got == want:
        notes.append(f"  ok   {label}: {got if not isinstance(got, list) or len(got) < 5 else str(len(got)) + ' items'}")
    else:
        fails.append(f"  FAIL {label}: got {got!r}, expected {want!r}")


def refuses(label, fn, says):
    try:
        fn()
    except Exception as exc:  # noqa: BLE001 — the refusal arriving is the point
        if says in str(exc):
            notes.append(f"  ok   {label}: refused — {str(exc)[:78]}")
        else:
            fails.append(f"  FAIL {label}: refused the wrong thing — {str(exc)[:90]}")
        return
    fails.append(f"  FAIL {label}: nothing refused")


def copy_tree() -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="swap-")) / "study"
    shutil.copytree(FIXTURE, tmp)
    return tmp


cards = _ef.scan(FIXTURE)
check("the folder reads clean", cards["problems"], [])
check("cards read", len(cards["cards"]), 11)
made = cards["cards"]

words = _ef.study_words(made) or {}
check("the study names itself", words.get("name"), "Cashflow projection")
check("and its export stem", words.get("reportStem"), "cashflow-report")

guide = _ef.ask_guide(made) or {}
check("the guide's frames", [f["key"] for f in guide.get("frames") or []],
      ["sources", "projection", "report"])
check("a frame may own its questions", (guide.get("frames") or [{}])[1].get("suggests"),
      ["How much cash is left in {latest}?", "Which month turns negative?"])

cols, renames = _ef.cause_words(made)
check("the accounts it prints", cols[:2], ["Revenue", "Licences"])
check("and the source's spelling", renames, {"Licence": "Licences"})
check("which rows are totals", _ef.cause_aggregates(made)[0], ["TOTAL - all revenue"])

inputs = _ef.measure_inputs(made, CTX, engine_dir=FIXTURE)
check("the Input band measured", [i["id"] for i in inputs], ["ledger", "fx_table"])
check("with the run's own figures", inputs[0]["stats"], [{"k": "rows", "v": "4"}])

jobs = _ef.measure_jobs(made, CTX, engine_dir=FIXTURE)
check("the Calculate band measured", [j["id"] for j in jobs], ["project_cash"])
check("and says what it did", jobs[0]["ego"]["does"],
      "compounds each account forward and books it in the present")

band = _ef.answer_band(made)
check("the Output band is assembled", [o["id"] for o in band], ["projection"])
check("placed where the card said", (band[0]["view"], band[0]["tone"]), ("pivot", "amber"))

rep = _ef.report_arrangement(made) or {}
check("its printed arrangement", [b["id"] for b in rep.get("blocks") or []], ["headline", "by_account"])

# The story flow is card data too: a study publishes each frame's body from its story card's
# measure(ctx), figures from the compute chain — the page draws generic blocks, types no study copy.
story = _ef.story_arrangement(made, CTX, engine_dir=FIXTURE) or {}
check("the story frames carry content", sorted(story), ["projection", "report", "sources"])
check("a frame's body is generic blocks", [b["k"] for b in story.get("sources") or []], ["h2", "table"])
check("the frame's table is the run's own rows", len((story.get("sources") or [{}, {}])[1].get("rows") or []), 4)
nostory = copy_tree()
(nostory / "outputs" / "story.py").unlink()
check("deleting the story card publishes no story content",
      _ef.story_arrangement(_ef.scan(nostory)["cards"], CTX, engine_dir=nostory), None)

gone = copy_tree()
(gone / "outputs" / "projection.py").unlink()
after = _ef.scan(gone)["cards"]
check("deleting the output card leaves 10", len(after), 10)
check("and the Output band follows", _ef.answer_band(after), [])
check("while the Input band is untouched", [i["id"] for i in _ef.measure_inputs(after, CTX, engine_dir=gone)],
      ["ledger", "fx_table"])

grown = copy_tree()
(grown / "outputs" / "variance.py").write_text(
    '"""what came in against what was forecast"""\n'
    "CARD = {'id': 'variance', 'name': 'forecast against actual', 'plain': 'where the forecast was wrong',\n"
    "        'stage': 'outputs', 'answer': 2, 'view': 'pivot', 'tone': 'plain'}\nUSES = ['project_cash']\n",
    encoding="utf-8")
added = _ef.scan(grown)["cards"]
check("adding an output card makes 2 answers", [o["id"] for o in _ef.answer_band(added)],
      ["projection", "variance"])

dual = copy_tree()
(dual / "calculations" / "twoway.py").write_text(
    "CARD = {'id': 'twoway', 'name': 'a card with two producers', 'stage': 'calculations', 'job': 3}\n"
    "USES = []\n\ndef compute(ctx):\n    return {}\n\ndef run(ctx):\n    return {}\n", encoding="utf-8")
try:
    clash = _ef.contract_conflicts(_ef.scan(dual)["cards"])
except Exception as exc:  # noqa: BLE001
    clash = [str(exc)]
check("one card may not produce figures two ways",
      [x.split(" — ")[0] for x in clash],
      ["engine/calculations/twoway.py produces figures two ways"])
check("the second study declares one producer per card", _ef.contract_conflicts(made), [])

clean = _ef.undeclared_uses(made)
check("the second study leans on nothing missing", clean, [])

orphan = copy_tree()
(orphan / "definitions" / "discount_rate.py").unlink()
try:
    dangling = _ef.undeclared_uses(_ef.scan(orphan)["cards"])
except Exception as exc:  # noqa: BLE001
    dangling = [str(exc)]
check("deleting a definition names who leaned on it",
      [d.split(" — ")[0] for d in dangling],
      ["engine/calculations/project_cash.py uses 'discount_rate', which this study no longer has"])

# The same definition is physically enforced for ANY study, in either protocol (D-876). The
# cashflow discount rate is a stated assumption; bind it to a card that computes it and the engine
# refuses a second claimant — only the bound card implements the concept, everyone else consumes it.
cf_store = json.loads((FIXTURE / "defs" / "definitions.json").read_text(encoding="utf-8"))
check("the second study's definitions agree with their cards",
      _ef.definition_conflicts(made, cf_store), [])
check("a stated assumption needs no physical binding",
      _ef.definition_conformance(made, cf_store), [])

bound = copy_tree()
bs = json.loads((bound / "defs" / "definitions.json").read_text(encoding="utf-8"))
bs["discount_rate"]["computed_by"] = "rate_basis"
(bound / "defs" / "definitions.json").write_text(json.dumps(bs), encoding="utf-8")
(bound / "calculations" / "rate_basis.py").write_text(
    "CARD = {'id': 'rate_basis', 'name': 'the rate basis', 'stage': 'calculations', 'job': 8,\n"
    "        'defs': ['discount_rate']}\nUSES = ['discount_rate']\n\n"
    "def compute(ctx):\n    return {'value': 0.02}\n", encoding="utf-8")
check("the bound card may implement its definition",
      _ef.definition_conformance(_ef.scan(bound)["cards"], bs), [])
(bound / "calculations" / "impostor.py").write_text(
    "CARD = {'id': 'impostor', 'name': 'a second claimant', 'stage': 'calculations', 'job': 9,\n"
    "        'defs': ['discount_rate']}\nUSES = []\n\ndef compute(ctx):\n    return {}\n", encoding="utf-8")
check("a second claimant of one definition is refused",
      [x.split(" — ")[0] for x in _ef.definition_conformance(_ef.scan(bound)["cards"], bs)],
      ["impostor claims definition 'discount_rate', but that definition is computed by 'rate_basis'"])

twice = copy_tree()
(twice / "outputs" / "second_guide.py").write_text(
    "CARD = {'id': 'second_guide', 'name': 'another guide', 'stage': 'outputs',\n"
    "        'frames': [{'frame': 1, 'key': 'x', 'name': 'X', 'icon': '•'}]}\nUSES = []\n", encoding="utf-8")
refuses("two cards claiming the frame guide",
        lambda: _ef.ask_guide(_ef.scan(twice)["cards"]), "declared by two cards")

keyless = copy_tree()
(keyless / "outputs" / "guide.py").write_text(
    (keyless / "outputs" / "guide.py").read_text(encoding="utf-8").replace('"key": "projection", ', ""),
    encoding="utf-8")
refuses("a frame that cannot be routed to",
        lambda: _ef.ask_guide(_ef.scan(keyless)["cards"]), "has no `key`")

total = sum(1 for c in FIXTURE.rglob("*.py"))
mortality = [w for w in ("mortality", "death", "cause", "SDR", "ABS")
             if any(w.lower() in p.read_text(encoding="utf-8").lower() for p in FIXTURE.rglob("*.py"))]
check("the second study never borrows the first study's words", mortality, [])

print("study_swap_check — a second study, read by the same engine")
for line in notes:
    print(line)
for line in fails:
    print(line)
print(f"{len(notes)} checks passed, {len(fails)} failed · {total} cards in the second study")
sys.exit(1 if fails else 0)
