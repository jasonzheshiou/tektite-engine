"""Attained-age band — Age at 31 December of the exposure year (year − birth year), banded 18-29 / 30-39 / 40-44 / 45-49 / 50-54 / 55-59 / 60-64 / 65-69 / 70-up. Claim onset age uses INT((onset − dob)/365).

The store in `defs/definitions.json` states this assumption; this card registers that the
study has it, and binds the one function that computes it (D-875).
"""
CARD = {
    'id': 'age_band',
    'name': 'Attained-age band',
    'stage': 'definitions',
    'source_fn': 'py_factor',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = []   # a definition is a law, not a computation: it reads nothing
