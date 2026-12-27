"""Realised assumption rate — One rate per benefit for the whole book: expected ÷ exposure over every cell the shipped assumption curves price.

The store in `defs/definitions.json` states this assumption; this card registers that the
study has it, and binds the one function that computes it (D-875).
"""
CARD = {
    'id': 'q_weighted',
    'name': 'Realised assumption rate',
    'stage': 'definitions',
    'source_fn': 'q_all',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = []   # a definition is a law, not a computation: it reads nothing
