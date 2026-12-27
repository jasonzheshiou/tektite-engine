"""what the assistant may say about this study, and what each reader frame is for"""
CARD = {
    'id': 'guide',
    'name': 'the reader guide',
    'plain': 'what each frame is for, in the study’s own words',
    'stage': 'outputs',
    'name_rule': {'prefix': 'Ledger Export, ', 'extensions': ['.csv']},
    'findings': [{'key': 'cash_left', 'q': 'cash left at the end of the horizon', 'icon': '💰', 'fig': 'runway', 'drill': 'd'}],
    'greeting': 'I read this page and answer only from the projected ledger you loaded. Ask, or tap a suggestion:',
    'knows': ["cash on hand and runway", "inflows and outflows by category", "the month the balance turns"],
    'knows_chips': ['How much cash is left?', 'Which category spends most?', 'When does the balance turn?'],
    'stage_blurbs': {'input': 'the ledger and the FX table parse and their totals agree', 'assumption': 'the discount rate sits inside the band the study allows', 'calculation': 'the projection covers every period the ledger reports', 'output': 'the projection printed matches the projection computed'},
    'frames': [
        {"frame": 1, "key": "sources", "name": "Sources", "icon": "🧾", "describes": "the ledger and the rates",
                "suggests": ["What came in last month?", "Which account moves the most?"]},
        {"frame": 2, "key": "projection", "tagline": "see where the cash goes", "lead": "Every figure below is projected from the ledger you loaded, at the rate the study declares.", "name": "Projection", "icon": "📈", "describes": "the twelve months ahead",
                "suggests": ["How much cash is left in {latest}?", "Which month turns negative?"]},
        {"frame": 3, "key": "report", "name": "Report", "icon": "📄", "describes": "what you chose to keep",
                "suggests": ["What did I take out?"]},
    ],
}

USES = []
