"""saved from the Control page - its code runs from Source_inbox/calcs.json in the sandbox that gates the save.

This file is the card’s registry presence: its name, its words, and what it consumes.
It defines no run(ctx) on purpose: one code, one home.
"""
CARD = {
    'id': 'c092018',
    'name': 'A/E by benefit, drawn',
    'plain': "bars drawn from the study's own benefit-table card — engine bytes in, engine-drawn SVG out",
    'stage': 'calculations',
    'saved': True,
    'calculates': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['fp-benefit_table']
