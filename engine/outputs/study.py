"""what this study is called — its own name, in the one place it is written down

The name, the tab title, the engine heading and the identity sentence are card data, so a
study swap never edits a javascript file to rename itself (the mortality study's law; this
study inherits it).
"""
CARD = {
    'id': 'study',
    'name': 'the study’s name',
    'plain': "what this study is called, in the header, the browser tab, the engine heading and the exported file",
    'stage': 'outputs',
    'src': 'engine/outputs/study.py',
    'migrated': False,
    "calculates": False,
    "exempt_reason": 'the study’s own name and the sentences that carry it; nothing is worked out here',

    'name_shown': 'Actuarial Claim Experience Study',
    'tab_title': 'Actuarial Claim Experience Study — actual vs expected claims, proved',
    'engine_heading': 'The Actuarial Claim Experience Study — the engine',
    'identity': 'an insurance claim experience study — actual versus expected (A/E) claims',
    'report_stem': 'ae-report',
    'assumption_store': 'defs/definitions.json',
    'source_module': 'py_ae.steps',
    'figures_module': 'py_ae.figures',
    # the study's own calculation modules are first-class computation roots for the gate —
    # where arithmetic may live is the study's to say (engine law: limit the where, and let
    # the study name its where); the default root py_mortality/ stays for the kernel's own
    'computation_roots': ["py_ae/steps.py", "py_ae/inference.py", "py_ae/figures.py", "py_ae/recommend.py"],
    # where the definition gate finds fresh figures for its numeric rules: a module with an
    # invariant_values() function — the study names its witness; the gate hard-codes no study
    'invariant_values': 'py_ae.steps',
}

USES = []
