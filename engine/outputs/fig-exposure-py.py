"""exposure by year — a diagram IS a calculation — this card runs the real figures function; the SVG shown is that code's output"""
CARD = {
    'id': 'fig-exposure-py',
    'name': 'exposure by year',
    'plain': "person-years behind every ratio — what the A/E stands on",
    'answer': 8,
    'view': 'findings',
    'frame': 3,
    'tone': 'amber',
    'stage': 'outputs',
    'src': 'py_ae/figures.py · fig_exposure_py()',
    'migrated': True,
    'draws': {'fn': 'fig_exposure_py'},
    'drawInputs': [],
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['fp-by_year']
