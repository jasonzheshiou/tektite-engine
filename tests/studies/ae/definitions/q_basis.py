"""the reinsurer basis — the assumption that Expected rests on the supplied q table"""
CARD = {
    'id': 'q_basis',
    'name': 'the reinsurer q basis',
    'plain': 'Expected claims use the reinsurer q table as supplied, book-weighted by exposure',
    'stage': 'definitions',
}

USES = []


def describe(ctx):
    return {"name": "the reinsurer q basis",
            "meaning": "Q_all(benefit) = SUM(PY*q)/SUM(PY); Expected(level) = PY(level) x Q_all"}
