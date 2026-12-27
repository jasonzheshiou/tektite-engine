"""how this study arranges what it prints"""
CARD = {
    'id': 'deck',
    'name': 'the printed arrangement',
    'plain': 'which block answers which printed page',
    'stage': 'outputs',
    'questions': ["what comes in", "what goes out", "what is left"],
    'deck': [{"block": "headline", "page": 1, "hand": "the run"},
             {"block": "by_account", "page": 2, "hand": "the run"}],
    'notDrawn': [],
    'blocks': [{"id": "headline", "caption": "cash left, one number"},
               {"id": "by_account", "caption": "cash left by account"}],
}

USES = []
