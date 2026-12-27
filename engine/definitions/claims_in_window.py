"""Claims in the study window — Actual = claim rows whose onset year falls inside the study window, all outcomes counted, one claim per row, benefit taken from the file it arrived in.

The store in `defs/definitions.json` states this assumption; this card registers that the
study has it, and binds the one function that computes it (D-875).
"""
CARD = {
    'id': 'claims_in_window',
    'name': 'Claims in the study window',
    'stage': 'definitions',
    'source_fn': 'claims_window',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = []   # a definition is a law, not a computation: it reads nothing
