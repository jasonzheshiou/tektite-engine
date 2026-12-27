"""A/E by gender — a diagram IS a calculation — this card runs the real figures function; the SVG shown is that code's output"""
CARD = {
    'id': 'fig-ae-by-gender',
    'name': 'A/E by gender',
    'plain': "female and male books against their own expected counts",
    'answer': 6,
    'view': 'findings',
    'frame': 4,
    'tone': 'amber',
    'stage': 'outputs',
    'src': 'py_ae/figures.py · fig_ae_by_gender()',
    'migrated': True,
    'draws': {'fn': 'fig_ae_by_gender'},
    'drawInputs': [],
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['fp-pooled']
