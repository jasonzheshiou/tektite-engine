"""A/E by attained-age band — a diagram IS a calculation — this card runs the real figures function; the SVG shown is that code's output"""
CARD = {
    'id': 'fig-ae-by-ageband',
    'name': 'A/E by attained-age band',
    'plain': "grouped bars, 18-29 through 70-up — where the deviation lives by age",
    'answer': 5,
    'view': 'findings',
    'frame': 4,
    'tone': 'amber',
    'stage': 'outputs',
    'src': 'py_ae/figures.py · fig_ae_by_ageband()',
    'migrated': True,
    'draws': {'fn': 'fig_ae_by_ageband'},
    'drawInputs': [],
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['fp-pooled']
