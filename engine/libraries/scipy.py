"""scipy — Poisson tests in the significance battery (one import: scipy.stats)"""
CARD = {
    'id': 'scipy',
    'name': 'scipy',
    'stage': 'libraries',
    'library': 'scipy',
    'version': '1.18.1',
    'order': 5,
    'purpose': 'Poisson tests in the significance battery (one import: scipy.stats)',
    'used_by': ['inputs', 'calculations', 'outputs'],
}

USES = []


def measure(ctx):
    mod = __import__("scipy")
    installed = getattr(mod, "__version__", "unknown")
    return {
        "name": "scipy", "library": "scipy", "version": CARD["version"],
        "installed": installed, "purpose": CARD["purpose"], "used_by": CARD["used_by"],
        "badge": "ok" if installed == CARD["version"] else "warn",
        "stats": [{"k": "version", "v": installed}],
    }
