"""A/E heat by factor — a diagram IS a calculation — this card runs the real figures function; the SVG shown is that code's output"""
CARD = {
    'id': 'fig-factor-heat',
    'name': 'A/E heat by factor',
    'plain': "every risk-factor level × benefit, A/E annotated — read before you act on any cell",
    'answer': 7,
    'view': 'findings',
    'frame': 5,
    'tone': 'amber',
    'stage': 'outputs',
    'src': 'py_ae/figures.py · fig_factor_heat()',
    'migrated': True,
    'draws': {'fn': 'fig_factor_heat'},
    'drawInputs': [],
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['fp-pooled']
