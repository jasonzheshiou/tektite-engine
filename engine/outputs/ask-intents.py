"""what the ask dock answers, in what order, in whose words — the study's question table

Order is priority: the first intent whose `asks` regex matches answers it. `{holes}` are
filled only with values already exported — the browser adds no arithmetic.
"""
CARD = {
    'id': 'ask-intents',
    'name': 'the ask dock’s question table',
    'plain': "every question the dock answers, its trigger words, its answer template and its chips",
    'stage': 'outputs',
    'src': 'engine/outputs/ask-intents.py',
    'migrated': False,
    "calculates": False,
    "exempt_reason": 'the words and routing of the dock’s answers; every number a template asks for is read from what the engine already exported',

    'intents': [
        {"id": "overall", "when": "any",
         "asks": [r"overall|whole.?book|total|what(?:'s| is) the answer(?! key)|what was the a/?e|how did (the book|we)( do| perform)|a/e.*overall"],
         "md": "For **{window}**, across all four benefits: **{claims} actual claims against {expected} expected** — an overall **A/E of {ae}**. Every figure on this page folds from that same run, tied to the dashboard’s own stored A/E frames.",
         "chips": [{"t": "Which benefit ran hottest?"}, {"t": "Is the book significantly above expectation?"}]},

        {"id": "benefit", "when": "any",
         "asks": [r"\b(death|ci|tpd|ip)\b.*(a/?e|actual|expected|claims|how)|how.*(death|ci|tpd|ip)|which benefit"],
         "md": {"any": "By benefit over the whole window: **Death {ae_death} · CI {ae_ci} · TPD {ae_tpd} · IP {ae_ip}**. The open question stays open: the book runs above parity overall and IP is the standout — what is selection, what is claim behaviour, and does IP need an assumption conversation?",
                "year": "In **{year}**, **{benefit}** ran **A/E {ae}** — **{actual}** actual claims against **{expected}** expected. The Pivot bench re-folds the same rows by any other cut.",
                "yearMissing": "The published year rows hold no **{benefit}** row for **{year}** — and this dock will not invent one. The Pivot bench shows exactly which years the engine published for {benefit}."},
         "chips": [{"t": "Is IP running above its assumption?"}, {"t": "Show me A/E by year"}]},

        {"id": "trend", "when": "any",
         "asks": [r"trend|by year|over time|which year|getting worse|getting better"],
         "md": "A/E by claim year is on the Findings frame — one line per benefit, with the dashed line marking expectation. The CalendarYear cut is in the Pivot bench too, so you can re-fold it however the board wants it.",
         "chips": [{"t": "Which year deviated most?"}, {"t": "open the A/E by claim year figure", "job": "fig-ae-by-year"}]},

        {"id": "significance", "when": "any",
         "asks": [r"significan|p.?value|chance|noise|by luck|probab"],
         "md": "The Inference frame runs the battery: **{zNote}** Of the **{tests}** tests, **{sure} beat α outright** ({surv} including the borderline ones). Cells near the line are exactly the ones to watch, not to act on.",
         "chips": [{"t": "Which factor levels look significant?"}, {"t": "open the inference frame", "go": "story?f=5"}]},

        {"id": "definition", "when": "any",
         "asks": [r"what (is|are) (a/?e|person.?years|q\b|exposure|the assumption curves|the published frames)|definition|how (is|do you) (calculat|comput|defin)"],
         "md": "The definitions live on cards and bind exactly one function each: **person-years** = covered overlap days ÷ 365.25 per benefit-year cell; **expected claims** = each cell’s assumption rate (age table × gender × occupation, per 1,000) × its person-years; **realised assumption rate** = SUM(expected) ÷ SUM(PY); **A/E** = actual ÷ expected where expected > 0. Ask about one and I open its card — that card is the only place it can change.",
         "chips": [{"t": "What is person-years?", "job": "def:person_years"},
                   {"t": "What is the realised assumption rate?", "job": "def:q_weighted"},
                   {"t": "What is the A/E ratio?", "job": "def:a_e_ratio"}]},

        {"id": "cut", "when": "any",
         "asks": [r"re.?cut|pivot|bench|cross.?tab|own cut|however.*(board|want)|where do i (slice|cut|filter)"],
         "md": "The **Pivot bench** — frame {benchFrame} — re-folds the published answer rows however you ask: benefit, cut, level, year, factor. It folds exported rows only; the folding is display, never a new statistic.",
         "chips": [{"t": "open the Pivot bench", "go": "story?f=6"}]},

        {"id": "checks", "when": "any",
         "asks": [r"checks?( do| did)?( all)? (pass|passed|tie|tied)|did .*checks|all pass|verification|1168|1228|do the numbers tie|published.?frames|internal.?audit|audited|proved twice"],
         "md": "This build's answer is tied to the dashboard’s own published A/E frames: **{passed}/{total} verification checks pass** — benefit totals with Byar intervals, every benefit-year, every χ² and every credibility row, recomputed from the input files. That tie is re-checked by the engine's own gates on every commit, not just when this page was built.",
         "chips": [{"t": "Which frames is the study tied to?"}, {"t": "What was the overall A/E?"}]},

        {"id": "whatAmI", "when": "any",
         "asks": [r"what am i (looking at|on)|which frame|what is this frame|^where am i"],
         "md": "{context}. Ask me a number and I answer from the exported facts behind it.",
         "chips": [{"t": "What was the overall A/E?"}, {"t": "What can you answer?"}]},

        {"id": "draftCard", "when": "any",
         "asks": [r"(draft|write|sketch|propose|generate|produce|make|plot|draw)\b[^?!]{0,36}\b(calculation|calc|calc card|calculation card|output|output card|graph card|chart card|new step)\b|\bnew (calculation|calc|output card|graph|chart|plot)\b|^plot\b"],
         "md": "**I draft, a human saves, and the save skips nothing.** I can write the starting point of a **calculation** or an **output** card — including one that draws a picture: coordinates computed engine-side, the page only places them. Opening my draft prefills the engine's own editor, and from there it runs the same physical path a hand-written card runs: validate the exact bytes → **approve & run once** inside the sandbox → you look at the real output → only then does save open. **A card that never completed an approved run is not saved**, by me or by anyone. My draft is a suggestion in your review queue, never a writer's shortcut.",
         "src": "the gated save path: validate → approve & run once → promote (Engine tab)",
         "chips": [{"t": "Open the editor with my calculation draft", "job": "draft:calc", "code": "def run(ctx):\n    # Drafted by the AI assistant — a starting point, not an answer.\n    # Read only what you declare: ctx[\"cards\"][\"<id>\"], ctx[\"defs\"][\"<name>\"], ctx[\"load\"].\n    # Return a small dict, a list of rows, or a DataFrame — one approved run gates the save.\n    return {\"draft\": \"fill me in\"}\n"},
                   {"t": "Open the editor with my output draft", "job": "draft:output", "code": "def run(ctx):\n    # Drafted by the AI assistant — a starting point, not an answer.\n    # Compute the numbers engine-side, then draw: return {\"svg\": \"<svg …>…</svg>\"}\n    # and the page will place the picture (it computes nothing itself).\n    # Read only what you declare: ctx[\"cards\"][\"<id>\"], ctx[\"defs\"][\"<name>\"], ctx[\"load\"].\n    return {\"draft\": \"fill me in\"}\n"}]},

        {"id": "draftBlocked", "when": "any",
         "asks": [r"(draft|write|sketch|propose|generate|fabricate|invent)\b[^?!]{0,36}\b(input|input file|source file|raw data|data file|claim file|policy register|inference|inference code|your (own )?(words|code|answers|content)|assistant (code|content|words)|question table)\b"],
         "md": "I won't draft that — **not because a door is hidden, but because a draft here would be a lie.** **Inputs are real files**: bytes a human uploads and the store seals with its sha — invented claim data is not an input. **Inference code lives on its card** in the engine, and **my own answers are cards too** — a human edits them and the engine's gates grade the edit. What I *can* draft is **calculations** and **outputs**, because those have a gated editor you review, run once, and save.",
         "src": "what an input is in this study — cards, not forms",
         "chips": [{"t": "Then draft a calculation instead"}, {"t": "Which files are the inputs here?", "go": "story?f=1"}]},

        {"id": "engineChange", "when": "any",
         "asks": [r"(change|edit|modify|update|adjust|retire|remove|replace|rewrite|add)\b[^?!]{0,44}\b(engine|definition|formula|equation|calculation|function|card)\b|(how|can|could|i) (do i|change|edit).{0,28}(person.?years|exposure|q table|a/e|definition|formula)"],
         "md": "**Every definition here has exactly one place to change: its own card.** Every figure that uses it binds to this one definition, and the gate physically refuses a second implementation — so there is one door, and it is the card. **Every future run computes with the new version**; every saved record keeps the formula it was computed with. I change nothing myself.",
         "chips": [{"t": "open the assumptions frame", "go": "story?f=2"}]},

        {"id": "help", "when": "any",
         "asks": [r"what can you (do|answer)|help\b|^hi\b|^hello|who are you"],
         "md": "I answer from **the exported facts themselves** — the same numbers every page shows, and I know which tab you're on. This study proves **{claims} actual claims against {expected} expected** for 2015–2024, A/E **{ae}**, every figure tied to the dashboard’s published frames. Try:",
         "chips": [{"t": "What was the overall A/E?"}, {"t": "Which benefit ran hottest?"},
                   {"t": "Is CI significant?"}, {"t": "What am I looking at?"}]},
    ],
}

USES = []
