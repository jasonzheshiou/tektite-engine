"""what the Ask dock is allowed to say about this study — its own name and what each frame is for"""
CARD = {
    'id': 'ask',
    'name': 'what the ask dock may say about this study',
    'plain': "the study's name for itself and what each story frame is for — the dock reads these instead of carrying the study's vocabulary in the page",
    'stage': 'outputs',
    'src': 'engine/outputs/ask.py',
    'migrated': False,
    "calculates": False,
    "exempt_reason": 'words shown to a reader and to a configured model about this study; nothing is worked out here',

    'name_rule': {"prefix": "A/E experience data · ", "extensions": [".csv", ".xlsx"]},
    'greeting': "I read the page you're on and answer from the exported facts — never invented. Ask, or tap a suggestion:",
    'knows': ["the whole-book A/E and each benefit's", "A/E by year, gender, age band and risk factor",
              "which differences are significant and which are noise", "definitions (person-years, Q, A/E)",
              "where every number lives and which card produced it",
              "how to change the engine itself — it opens the definition's own card and states what the change binds to"],
    'knows_chips': ["What was the overall A/E?", "Which benefit ran hottest?", "Is CI significantly above expectation?",
                    "What is person-years?", "Where do I re-cut the data?"],
    'stage_blurbs': {"input": "the 250,000-policy register, four claim files and the shipped assumption curves — hashed, row-counted, dated",
                     "assumption": "person-years, the realised assumption rate, the A/E ratio — one implementation each, physically checked",
                     "calculation": "every step from strips to pooled answer ran this build and passed the internal audit — counted once, cross-footed, repriced, deterministic",
                     "output": "what this page shows is what the run exported; the browser re-cuts, it never calculates"},
    'frames': [
        {"frame": 1, "name": "Inputs", "describes": "which data files the numbers come from, hashed and counted", "icon": "📥", "key": "inputs"},
        {"frame": 2, "name": "Assumptions", "describes": "the definitions and the assumption curves the whole study stands on, with their formulas", "icon": "⚖️", "key": "assumptions"},
        {"frame": 3, "name": "Run", "describes": "what this build did and what it cost", "icon": "▶️", "key": "run", "hint": "A full build run takes roughly eight seconds; a staged run re-checks the files named above without changing the shipped release."},
        {"frame": 4, "name": "Findings", "describes": "the answer: A/E overall, by benefit, by termination, by year, by factor", "icon": "📈", "key": "findings", "needsRun": True},
        {"frame": 5, "name": "Pivot bench", "describes": "re-cut the answer: benefit, cut, level, year, factor — the bench folds exported rows only", "icon": "🧮", "key": "graphs", "needsRun": True},
        {"frame": 6, "name": "Output", "describes": "the reader's report, block by block", "icon": "📄", "key": "output", "needsRun": True},
        {"frame": 7, "name": "Sign off", "describes": "four approvals — Inputs, Assumptions, Run, Calculation — each stamped onto the record itself: every browser that opens the record reads the same \u2713, and a person may change or withdraw one from any saved record", "icon": "✍️", "key": "signoff", "needsRun": True},
        {"frame": 8, "name": "Calculation", "describes": "the calculation registry: the calculation preserved in a saved report and the live engine used by every future run", "icon": "🗺️", "key": "engine", "tagline": "the calculation behind a saved report · the live engine for future runs", "lead": "a saved report keeps the calculation that generated it inside its own bytes. The live engine shown here is what every future run uses — **runs never move the engine; the engine moves every run that follows.** Change a definition on its Engine card and every future run uses it; each saved record keeps the engine it was computed with inside its own bytes, and the store proves those bytes still match."},
        {"frame": 9, "name": "Inference", "describes": "which deviations survive a significance test", "icon": "🔬", "key": "inference", "line": "Insights", "needsRun": True},
        {"frame": 10, "name": "AI", "describes": "a configured language model reads what the study's own cards printed — what it means, what not to conclude, what to do next; every figure it quotes was printed by the engine, and the run that said it is stamped here", "icon": "✨", "key": "recommend", "line": "Insights"},
    ],
    # the Sign-off frame's sections are the study's own division (owner 2026-12-27): one approval
    # per section, stamped on the record and changeable from any saved record; the page carries
    # no list of its own.
    'signoff_sections': [
        {"key": "inputs", "name": "Inputs", "asks": "the files that went in — their bytes, hashes and counts — vouched for as the right inputs for this study"},
        {"key": "assumptions", "name": "Assumptions", "asks": "the assumption curves and definitions the figures were priced with — vouched for as the ones this study should stand on"},
        {"key": "calculation", "name": "Calculation", "asks": "the calculation itself — each definition approved as the study's own implementation"},
        {"key": "output", "name": "Output", "asks": "everything this output carries — each block traces to the frame that drew it and the bytes it was made from — vouched for as the report a reader should receive"},
    ],
}

USES = []
