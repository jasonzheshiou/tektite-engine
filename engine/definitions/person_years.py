"""Person-years of exposure — One policy's exposure inside one calendar year and one benefit: the overlap of its in-force days with the year, counted only where the benefit is covered, scaled to /365.25.

The store in `defs/definitions.json` states this assumption; this card registers that the
study has it, and binds the one function that computes it (D-875).
"""
CARD = {
    'id': 'person_years',
    'name': 'Person-years of exposure',
    'stage': 'definitions',
    'source_fn': 'strips',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = []   # a definition is a law, not a computation: it reads nothing
