"""actual vs expected claims — a diagram IS a calculation — this card runs the real figures function; the SVG shown is that code's output"""
CARD = {
    'id': 'fig-claims-vs-expected',
    'name': 'actual vs expected claims',
    'plain': "the headline identity drawn per benefit",
    'answer': 4,
    'view': 'findings',
    'frame': 2,
    'tone': 'amber',
    'stage': 'outputs',
    'src': 'py_ae/figures.py · fig_claims_vs_expected()',
    'migrated': True,
    'draws': {'fn': 'fig_claims_vs_expected'},
    'drawInputs': [],
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['fp-pooled']
