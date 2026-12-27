"""matplotlib — what draws every published figure"""
CARD = {
    'id': 'matplotlib',
    'name': 'matplotlib',
    'stage': 'libraries',
    'library': 'matplotlib',
    'version': '3.11.2',
    'order': 2,
    'purpose': 'the Agg backend renders every figure card to SVG during the export',
    'used_by': ['outputs'],
}

USES = []


def measure(ctx):
    import matplotlib
    installed = matplotlib.__version__
    return {
        "name": "matplotlib", "library": "matplotlib", "version": CARD["version"],
        "installed": installed, "purpose": CARD["purpose"], "used_by": CARD["used_by"],
        "badge": "ok" if installed == CARD["version"] else "warn",
        "stats": [{"k": "version", "v": installed}],
    }
