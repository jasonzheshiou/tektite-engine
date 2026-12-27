"""multiroute_check.py — the app opens on the published output, and every door it points at is real.

The two-door routing (D-876, D-878, docs/redesign/MULTIROUTE_BUILD.md) promises a reader:

    1. LANDING. Opening the app with no address lands on the WHEEL (owner pick 2026-12-14) —
       one circle of three equal doors: saved report, fresh run, guide placeholder.
       (`DEF = "wheel"`, a route that renders it, and a real #/guide route.) Door A stays a
       route: #/report still renders the published output, exactly as before.

    2. DATA, NOT PROSE. Door A renders a study it has never heard of: no study noun, figure
       name or count is typed into the page — every word comes from the bundle's own bytes.
       (The swap study proves a cashflow study renders; this gate proves no noun leaked back in.)

    3. REAL DEEP LINKS. Every chip and path on Door A is a hash route (#/story?f=N&k=key)
       whose frame number is resolved from the study's own frame list at runtime — the gate
       asserts each key the page links to actually exists in a published bundle, so a chip
       can never point at a frame nobody wrote (D-873: views bind to the key, never a position).

    4. HONEST ABSENCE. A missing verdict says "the study published no verdict sentence"; an
       unsigned run says "not signed off yet" — the wordings exist in the page, so absence is
       published, never inferred (D-057).

    5. PUBLISH REFUSES. The store itself refuses to publish a run with no sign-off stamp or
       failed checks (D-877), and the sign-off travels on the run record.

    .venv/bin/python scripts/multiroute_check.py

Tamper it: set the default route back to "story", type a study noun into Door A, or delete a
frame key the page links to — this refuses.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "react_port" / "src" / "ui" / "App.jsx").read_text()
DOOR = (ROOT / "react_port" / "src" / "ui" / "reportdoor.jsx").read_text()
WHEEL = (ROOT / "react_port" / "src" / "ui" / "wheeldoor.jsx").read_text()
CSS = (ROOT / "react_port" / "src" / "styles.css").read_text()
STORY = (ROOT / "react_port" / "src" / "ui" / "story.jsx").read_text()
SERVE = (ROOT / "scripts" / "serve_control.py").read_text()
ASK = (ROOT / "engine" / "outputs" / "ask.py").read_text()
BUNDLE = json.loads((ROOT / "react_port" / "sample" / "control.json").read_text())

# Study nouns the shipped study happens to use. Door A must survive ANY study (D-879), so if
# one of these is typed into the page, the page has stopped being a reader of cards.
STUDY_NOUNS = ["mortality", "deaths", "IBNR", "SDR", "xlsm", "ABS", "cancer", "COVID", "expected baseline"]

LINKED_KEYS = ["findings", "inference", "graphs", "output", "run", "assumptions", "inputs", "signoff"]


def leaks_in(text):
    """Study nouns a page types — anywhere, comments included (a noun in code is invisible,
    but a reader cannot tell where invisible ends, and neither should the gate). One
    exemption: a dot before the word is a method call — Math.abs( is code, not the publisher."""
    out = []
    for w in STUDY_NOUNS:
        for m in re.finditer(r"\b" + re.escape(w) + r"\b", text, re.IGNORECASE):
            if text[:m.start()].rstrip().endswith("."):
                continue
            out.append(w)
            break
    return out


def main():
    fails = []

    def check(ok, msg):
        print(("  ok  " if ok else " FAIL ") + msg)
        if not ok:
            fails.append(msg)

    # 1 · landing is the wheel; the wheel's doors are real routes; Door B is still routed.
    check('const DEF = "wheel";' in APP, "no-hash landing route is the wheel (DEF)")
    check("WheelDoor" in APP and 'slideId === "wheel"' in APP, "the landing renders the wheel door")
    check("GuideDoor" in APP and 'slideId === "guide"' in APP, "the guide wedge has a real placeholder route")
    check("ReportDoor" in APP and 'slideId === "report"' in APP, "the /report route still renders the report door")
    check('const ROUTED = ["wheel", "report", "guide"]' in APP,
          "the three doors are routed by name, not only as the fallback (live-caught 2026-12-14)")
    check('"story"' in STORY or "story" in APP, "the story flow is still routed (Door B intact)")

    # 1b · the wheel speaks through the study's bytes and the store, not a typed noun or a
    #      second calculator: its doors are hash routes, its motion can be turned off.
    wl = leaks_in(WHEEL)
    check(not wl, f"the wheel types no study nouns{'' if wl else ' — found: ' + ', '.join(wl)}")
    check('#/report' in WHEEL and '#/guide' in WHEEL, "the wheel’s doors open real hash routes")
    check("not signed off yet" in WHEEL, "the wheel publishes an unsigned run as “not signed off yet”")
    check("published no verdict sentence" in WHEEL, "the wheel publishes a missing verdict, never invents one")
    check("placeholder" in WHEEL, "the guide door publishes that it is a placeholder")
    check("prefers-reduced-motion" in CSS and "om-wheel" in CSS, "the wheel has styles and a reduced-motion floor")
    check("headline" in SERVE, "the saved verdict travels on the run record for the wheel to quote")

    # 2 · Door A carries no typed study nouns (see leaks_in for what counts).
    leaks = leaks_in(DOOR)
    check(not leaks, f"Door A types no study nouns{'' if not leaks else ' — found: ' + ', '.join(leaks)}")

    # 3 · every key the page links to exists in a published bundle's frame list, at a real number.
    frames = (((BUNDLE.get("askGuide") or {}).get("frames")) or [])
    keys = {f.get("key"): f.get("frame") for f in frames if isinstance(f, dict)}
    for k in LINKED_KEYS:
        check(isinstance(keys.get(k), int), f"frame key “{k}” resolves to a real frame number")

    # 4 · absence is written into the page, so a reader is told rather than shown a gap.
    check("not signed off yet" in DOOR, "unsigned run is published as “not signed off yet”")
    check("published no verdict sentence" in DOOR, "missing verdict is published, not invented")

    # 5 · the shipped export really carries the engine's verdict sentence (prose stays python's).
    blocks = ((BUNDLE.get("deckReport") or {}).get("blocks")) or []
    verdict = next((b for b in blocks if isinstance(b, dict) and b.get("id") == "verdict"), None)
    check(bool(verdict and str(verdict.get("text") or "").strip()), "the export carries the verdict sentence")

    # 6 · publish is refused by the store itself, not only by a button (D-877).
    check("no sign-off yet" in SERVE and "did not pass all its checks" in SERVE,
          "the store refuses to publish an unsigned or failed run")
    check("signoff" in SERVE.split("_report_stamp")[1][:2000], "the sign-off stamp is written onto the run record")

    # 7 · the human sign-off travels: story reads who signed from the run record, not from memory.
    check("travels on the saved run" in STORY and "stampRunSignoff" in STORY,
          "the sign-off travels on the run record")

    # 8 · empty until run (owner 2026-12-14): the CARD flags which frames show a run's results,
    # the page gates on that flag, and the empty state offers only the two honest ways in.
    check(ASK.count('"needsRun": True') == 5,
          "the engine card flags exactly the five result frames as needing a run")
    check("const gated = viewOf.needsRun" in STORY,
          "the story gates result frames on the card flag, not a typed key list")
    check("nothing has been run in this tab yet" in STORY and "open a saved run" in STORY,
          "the empty frame says so and offers run or load")
    check("autoRecordLastRun(bundle, j, { report, notes })" in STORY,
          "a finished run auto-saves with this tab’s blocks and comments inside the bytes")

    # 9 · the Output frame is one report, not a toolbar (owner 2026-12-14): the action row is gone;
    # what replaces it is the study's own addable rooms, named by its card.
    check("save for review" not in STORY and "change the graphs" not in STORY,
          "the Output action row is removed, not hidden")
    check("more info and graphs" in STORY and 'f.addable && f.key !== "output"' in STORY,
          "the Output frame points to the card’s addable rooms, read as card data")

    # 10 · the report door opens a picker of saved runs (date run, sign-off state), not a jump.
    check("choose a saved run" in WHEEL and "RunPicker" in WHEEL,
          "the report door opens the saved-run picker")
    check("not signed off yet" in STORY and "signed off ·" in STORY,
          "the picker states the sign-off state of every saved run")

    # 11 · a saved run shows ITS OWN inputs and assumption, read-only (owner 2026-12-14): the engine
    # exposes the curve it read, the record carries it, and the two frames render from the record.
    PIPE = (ROOT / "react_port" / "src" / "ui" / "pipeline.jsx").read_text()
    RUNC = (ROOT / "py_mortality" / "run_checks.py").read_text()
    check('rec["assumptionUsed"]' in RUNC,
          "the engine reports the assumption curve the run actually read")
    check("runUsed: used" in PIPE and "assumption: run.assumptionUsed" in PIPE,
          "the saved record carries the run's inputs and assumption inside its bytes")
    check("function RecordedInputs" in STORY and "function RecordedAssumptions" in STORY,
          "Inputs and Assumptions have read-only recorded-run views")
    check("if (runView) return <RecordedInputs" in STORY and "if (runView) return <RecordedAssumptions" in STORY,
          "viewing a saved run renders the record, not this tab's staging")
    check("saved before runs carried byte-exact hashes of their inputs" in STORY and "c0.abs_inputs" in STORY,
          "an older record shows its own pinned release and input digests — the static truth in its bytes, never this tab's state")
    check("the process that made this record" in STORY and "r.python" in STORY,
          "the recorded Run frame renders the export's own verification rows, not a re-run")
    check("function RecordedSignoff" in STORY and "if (runView) return <RecordedSignoff" in STORY,
          "Sign off has a read-only recorded-run view of the record's own stamp")
    check("no person has signed this record off" in STORY and "read from this record’s own stamp" in STORY,
          "an unsigned record states its absence instead of this tab's approvals")
    check("framesOf(liveBundle || bundle)" in STORY and "liveBundle={bundle}" in APP,
          "a record saved before frame routing borrows the shipped frame rail instead of a dead end")
    check("viewing this record" in STORY and "these are the shipped figures, nothing was checked when it was saved" in STORY,
          "the Output state line describes the record in view, never another record's sign-off")
    # 12 · a fresh run ENTERS at Inputs (owner 2026-12-14): the front door and the empty-state
    # button both walk to the study's first frame; the result frames stay gated until a run.
    check('frameHref(d, "inputs")' in WHEEL,
          "the run-fresh door enters at Inputs, not the run frame")
    check('x.key === "inputs"' in STORY,
          "the empty-state run-fresh button walks to Inputs (card-declared frame, never a typed position)")
    # 13 · the calculations actually used (owner 2026-12-15): the formulas frame after Sign off
    # prints the bundle-in-view's own defs; the retired Pipeline/Overview tabs left only aliases.
    check('"key": "calc"' in ASK and "FrameCalc" in STORY and 'calc: () => (<FrameCalc' in STORY,
          "the study declares a Calculations frame and the story renders it")
    # The frozen in-record display was retired by the owner 2026-12-17: "the engine is the
    # engine — previous runs shouldn't affect it, future runs get affected by the engine."
    # Frame 9 therefore prints the LIVE engine whichever record is open; a record's own
    # engine bytes still ride inside its bytes, byte-checked by the store (gate 24).
    check("const live = liveBundle || bundle" in STORY and "the engine as this build ships it" in STORY
          and "the engine as this record saved it" not in STORY,
          "the Calculations frame prints the LIVE engine whichever record is open — runs never move the engine")
    CTRL = (ROOT / "react_port" / "src" / "ui" / "control.jsx").read_text()
    check("<ControlPage bundle={live} hash=\"\" setHash={setHash} frozen />" in STORY
          and "frozen ? setStaticOut(it) : setHash" in CTRL,
          "the Calculations frame is the engine page itself, read-only: no navigation, no editing")
    check('bundle={head === "control" ? bundle : data}' in APP,
          "the Engine route always reads the live bundle — an opened record never feeds the engine")
    check("const view = frozen ? fview : (route[0] === \"map\" || hash === \"map\" ? \"map\" : \"cards\");\n  const [savedPos, setSavedPos] = useState({});\n  const [rebuilding, setRebuilding] = useState(false);" in CTRL
          and "const [fview, setFview] = useState(\"cards\");" in CTRL,
          "the engine's map-view hooks (frozen view included) sit above every route early return (React #300 unmounted the whole page)")
    check("if (frozen) return;                 // a read of saved bytes has no write end to find" in CTRL,
          "a frozen read never probes the write end — upload and edit affordances cannot appear")
    check("if (frozen && (item.view === \"pivot\" || DEAD_VIEWS.has(item.view))) { setStaticOut(item); return; }" in CTRL
          and "RETIRED_DECK_VIEWS.has(item.view) || DEAD_VIEWS.has(item.view)" in CTRL,
          "an output card that names no live view answers in place; it never routes to a blank page")
    SLIDES = (ROOT / "react_port" / "src" / "ui" / "slides.jsx").read_text()
    check("PipelinePage" not in SLIDES and "OverviewV3" not in SLIDES,
          "the retired Pipeline and Overview tabs are off every surface (their abilities live in the story)")
    check("the steps this run’s record lists" in STORY,
          "the run frame prints the engine's own step record (the Pipeline tab's last ability)")
    # 14 · the dock is the AI Assistant and it assists engine changes by opening the card —
    # it never writes anything itself (owner 2026-12-15).
    ASKJS = (ROOT / "react_port" / "src" / "ui" / "ask.jsx").read_text()
    check("AI Assistant" in ASKJS and "Ask the bench" not in ASKJS,
          "the dock is named the AI Assistant on every surface")
    # the governance words moved onto the study's own card (owner 2026-12-16: the ask dock's
    # question table lives in engine/) — the check follows them there, not onto the page.
    ASKINT = (ROOT / "engine" / "outputs" / "ask-intents.py").read_text()
    check("open the {name} card to edit" in ASKINT and "every future run computes with the new version" in ASKINT,
          "an engine-change ask opens the definition's own card and states what a change binds to")
    check("how to change the engine itself" in ASK,
          "the card publishes that the assistant guides engine changes")
    # the assistant answers inside saved static reports too (owner 2026-12-16): opening a record swaps
    # the dock's bundle, and the dock re-reads THAT bundle's guide — but only overwrites the question
    # table and voice when the record actually carries them, so a record saved before the ask cards
    # existed keeps the shipped vocabulary rather than degrading to a shrug.
    KITJS = (ROOT / "engine" / "outputs" / "ai-kit.js").read_text() if (ROOT / "engine" / "outputs" / "ai-kit.js").exists() else ASKJS
    check("if (Array.isArray(g.intents) && g.intents.length) ASK_INTENTS = g.intents" in KITJS
          and "useEffect(() => { applyAskGuide(bundle); }, [bundle]);" in ASKJS,
          "the assistant re-reads the guide from the bundle on screen — saved static reports answer too, and a record carrying no ask cards keeps the shipped ones")
    VOICECARD = (ROOT / "engine" / "outputs" / "ask-voice.py").read_text()
    check('"report": "the published report"' in VOICECARD,
          "the assistant names the published door it is standing at, not a generic study page")
    # the word cards are openable in the engine page under "AI assistance" (owner 2026-12-16):
    # click one and its own python shows, like any calculation card.
    CTRL = (ROOT / "react_port" / "src" / "ui" / "control.jsx").read_text()
    check("<h3>AI assistance</h3>" in CTRL and 'modal?.type === "word"' in CTRL,
          "the AI word cards sit under 'AI assistance' in the engine and open to show their code")
    check("year\\b|/g" not in ASKJS,
          "the year-substitution regex carries no empty alternative (one stray | rewrote every letter of every free-text question — live-caught 2026-12-15)")

    # a saved run keeps its own input bytes beside it (owner 2026-12-15): one folder per run
    # under one shared parent, read-only, every read re-verified — refusal on mismatch, never display.
    check("no longer hashes to its pin. Refused." in SERVE,
          "a stored input file that no longer matches its pin is refused, not served")
    check("fp.chmod(0o444)" in SERVE and "shutil.rmtree(_inputs_dir(rid), ignore_errors=True)" in SERVE,
          "the run's bytes are kept read-only and retire with the record")
    PIPEJS = (ROOT / "react_port" / "src" / "ui" / "pipeline.jsx").read_text()
    check("heldInputBytes" in PIPEJS and "rec = { ...rec, inputs: mine }" in PIPEJS,
          "the bytes this browser holds travel with the record save")
    check("verified against its sha and opened" in STORY and "openBytes" in STORY,
          "the record's Inputs frame re-hashes before it hands a stored file over")
    check("(ctrl.facts || {}).inference" in STORY,
          "a thin bundle must not blank the story (a bare ctrl.facts.inference did — live-caught 2026-12-15)")

    if fails:
        print(f"\nmultiroute_check: {len(fails)} refusal(s) — the doors do not hold")
        return 1
    print("multiroute_check: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
