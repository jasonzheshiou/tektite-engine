"""how the ask dock talks about itself and the corners of the app — its voice

Nothing here calculates. The dock still typed its own shrug, its glossary-miss line, the
sentence it hands a configured model as instructions, the names it prints for the dev tabs
and detail views, and the labels it uses when an AI endpoint answers or falls back. Those are
words this study chose, not plumbing; they live here and reach the dock as
`control.askGuide.voice`. `{holes}` are filled by the dock with state it already holds —
never with numbers it invents. A study that ships no voice card gets a dock that says only
what the exported facts and the frame guide can carry, in the few structural words the page
is allowed to keep.
"""
CARD = {
    'id': 'ask-voice',
    'name': 'the ask dock’s own words',
    'plain': "the dock’s shrug, glossary-miss line, model instructions, tab glosses and footline labels — how the dock speaks when no intent answers",
    'stage': 'outputs',
    'src': 'engine/outputs/ask-voice.py',
    'migrated': False,
    "calculates": False,
    "exempt_reason": 'words the dock speaks about itself, the model and the app’s surfaces; no figure is worked out here',

    'voice': {
        # the last resort: nothing matched. {knowsBit} is the capability list joined in words.
        "shrug": "I couldn't tie that to a number in this bundle — and I won't guess.{knowsBit} Try a suggestion:",
        "knowsBit": " I know: {knows}.",
        # definition asked, term genuinely absent: {knows} nothing — just the near-miss lead.
        "glossMissing": "That exact term isn't in the glossary — these are the closest entries:",

        # instructions handed to an operator-configured model. {study} is the study's own identity.
        "system": "You are the AI Assistant inside {study}. Rules: (1) State NO number that is not in the Figures block — if the answer needs a number that isn't there, say what you CAN answer instead. (2) Be brief (max ~90 words), plain words, no chart drawing, no ASCII art. (3) You may name which tab shows what. (4) Honest about uncertainty; the study marks findings that survive correction. (5) If the reader asks to CHANGE how something is calculated, you change nothing yourself: name the definition's own card as the one place to change (the Calculations frame after Sign off lists the formulas), say every future run adopts a change while saved records keep their own formulas, and offer to open the card.",
        # the grounding pack lines wrapped around the exported numbers.
        "pack_view": "CURRENT VIEW: {context}",
        "pack_year": "Window {year}: actual claims {deaths}; expected {excess}; A/E per 1.00 {sdr}",
        "pack_inference": "Inference: {surv} of {tests} tests beat Bonferroni (α={alpha}); {sure} survive it, {borderline} borderline.",
        "pack_fact": "FACT-ENGINE READ OF THIS QUESTION (same numbers the pages show): {md}",

        # footlines: who answered.
        "brain_local": "",
        "brain_llm": "LLM {model} · grounded on {src}",
        "brain_unreachable": "AI unreachable ({err}) — local fact engine answered instead",
        "src_fallback": "live view state (URL)",
        # how the dock names its own UI: the second brain lines and the dock's placeholder.
        "groundedDefault": "exported cubes",
        "placeholder": "ask the assistant about {tab}…", "studyWord": "the study",
        "greetFallback": "Ask, or tap a suggestion:", "fallbackSuggest": "What am I looking at?",
        # which release a run's bytes belong to — the dock's own words for the three states (D-116).
        "relNamed": "your files’ release: **{period}**", "relPinnedWord": "pinned",
        "relMixedShort": "this run mixes releases — the Run frame names which table sits on which year",
        "relMixed": "stamped against the **{period}** release this build pins — this run mixes releases, and the Run frame names which table sits on which year",
        # a frame the engine published no guide for, and a rebuilt cut that could not be rebuilt.
        "frameFallback": "frame {f}", "frameGuideMissing": "this build’s engine published no guide for this frame, so the dock names only its number",
        "cutUnbuilt": "one that could not be rebuilt",
        # the dock's own chrome lines: the context badge and the settings pane's save messages.
        "ctxTitle": "what Copilot calls “in the context of” — live from your view",
        "cfgSavedLlm": "Saved — answers now route through {model} (grounded on the exported figures; local engine stays the fallback).",
        "cfgSavedLocal": "Saved — no endpoint set, local fact engine stays in charge.",
        "cfgTestModels": "models: {list}", "cfgTestNone": "reachable — no models listed",
        "cfgTestFail": "unreachable: {err}",
        # the heading over the numbers block handed to a configured model.
        "pack_figsHeader": "Figures (exported facts — the only numbers you may use):",

        # what each surface is, in the reader's words. {counts} holes fill from what the build exports.
        "tab_labels": {"story": "Story", "control": "Engine", "report": "the published report", "wheel": "the front door", "guide": "the reading guide"},
        "dev_tabs": {
            "map": "the engine map: {jobs} jobs feeding {outs} exported figures, every one click-traceable",
            "control": "{jobs} engine job cards over {inp} input files — the provenance layer",
            "overview2": "the story Overview — {cards} exported cards with the headline figures",
            "verification": "{ver} claim blocks cross-checked against the workbooks",
            "terminology": "the glossary — {gloss} load-bearing terms, each one used somewhere in the app",
            "pipeline": "the intake page — {inp} input files and the assumption sets this build read, then {jobs} run steps in order",
            # the front doors and the published output — a reader here looks at a run's frozen figures,
            # not a live bench, so the assistant answers about the record on screen (D-876).
            "report": "the study’s own published output — the verdict python wrote, its questions and their figures, each one a hop from the room that proves it",
            "wheel": "the front door — pick the study’s published report or walk the story from the top",
            "guide": "the reading guide — how the study is laid out and where each kind of answer lives",
            "__default__": "study page",
        },
        "detail_views": {
            "trend": "A/E by claim year",
            "benefits": "A/E by benefit",
            "agesex": "Age × sex",
            "level": "Cause level across years",
            "ae": "Actual over expected",
        },
        # how the dock describes the detail bench's current cut, per view.
        "detail_lines": {
            "cause2025": "{view}, {year} ({cut}): all-cause excess {excess} — biggest mover {top}.",
            "agesex": "{view}, {year} ({label}): {n} deaths — age×sex has no cause column, so it never joins the cause cubes.",
            "sdr": "{view}, {year}: {rate} deaths per 100k, age-standardised so eras compare honestly.",
            "level": "{view} under your cut ({cut}): {n} deaths total over {range}{causeBit} — levels vs the 2015–19 baseline, not modelled excess{seam}.",
            "weekly": "{view} under your cut ({cut}): {n} deaths in the window{causeBit} — one line per year, weeks 1–52{seam}.",
            "seam": " — the release's own all-cause line for those weeks is {line}, a {diff}-death difference in the export, not in this addition",
            "causeFor": " for {cause}", "acrossCauses": " across the causes",
            "weeksWord": "weeks", "axDefault": "all ages, both sexes",
        },
        # the live-state lines of the context sentence.
        "context_bits": {
            "f5alpha": "held to α = {alpha} · {n} tests in the family",
            "f6cut": "cut from the {cube} data",
            "f5open": "Inference lab — open finding: “{words}” ({stat}, {p})",
            "f5closed": "Inference lab — {n} tests over the whole study, every one with its evidence graph",
            "cutsLine": "This report is carrying {n} cut{s} from the Pivot lab: **{names}** — each one is recalculated from the release every time the report opens, so its figures are the release's, not a saved picture of it.",
            "cardLine": " You are on **card {n}**, the card this link selected; whatever it shows is on this screen, so ask me about a number on it.",
            "joinAnd": ", and {last}"
        },
        # the intake slot an editor name the reader used belongs to: frame words → stored role.
        "slot_roles": {"month of occurrence": "abs_monthly_hist", "week of occurrence": "abs_weekly_hist",
                       "monthly dashboard": "abs_dash_monthly", "weekly dashboard": "abs_dash_weekly"},
        # opener questions for the dev tabs (the story’s come from each frame’s card).
        "dev_suggest": {
            "terminology": ["What is the A/E ratio?", "What are person-years?", "What is the book-weighted Q?", "What am I looking at?"],
            "pipeline": ["What are person-years?", "Define dev week", "How many deaths in total?", "What am I looking at?"],
            "inference": ["Is CI significantly below expectation?", "Which benefit ran hottest?", "What is the A/E ratio?", "What am I looking at?"],
            "pivot": ["Where do I re-cut the data?", "How many deaths in total?", "Which benefit ran hottest?", "What am I looking at?"],
        },
        # the dock's own fallback suggestions when a frame or tab publishes none. {latest} is the build's year.
        "suggest_fallback": ["What was the overall A/E?", "Which benefit ran hottest?", "Is CI significantly below expectation?", "What am I looking at?"],
    },
}
