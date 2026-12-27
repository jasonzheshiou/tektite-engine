"""A/E by claim year — a diagram IS a calculation — this card runs the real figures function; the SVG shown is that code's output"""
CARD = {
    'id': 'fig-ae-by-year',
    'name': 'A/E by claim year',
    'plain': "one line per benefit against expectation — the trend question",
    'answer': 3,
    'view': 'findings',
    'frame': 3,
    'tone': 'amber',
    'stage': 'outputs',
    'src': 'py_ae/figures.py · fig_ae_by_year()',
    'migrated': True,
    'draws': {'fn': 'fig_ae_by_year'},
    'drawInputs': [],
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['fp-by_year']
