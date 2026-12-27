"""Expected claims — The claim count the exposure would produce under the shipped assumption curves: each cell priced by its own rate, summed by the definition's own function.

The store in `defs/definitions.json` states this assumption; this card registers that the
study has it, and binds the one function that computes it (D-875).
"""
CARD = {
    'id': 'expected_claims',
    'name': 'Expected claims',
    'stage': 'definitions',
    'source_fn': 'results',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = []   # a definition is a law, not a computation: it reads nothing
