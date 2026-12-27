"""A/E ratio — Actual divided by Expected, defined only where Expected is positive: the study's answer, at every pooled (benefit, cut, level) cell.

The store in `defs/definitions.json` states this assumption; this card registers that the
study has it, and binds the one function that computes it (D-875).
"""
CARD = {
    'id': 'a_e_ratio',
    'name': 'A/E ratio',
    'stage': 'definitions',
    'source_fn': 'pooled',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = []   # a definition is a law, not a computation: it reads nothing
