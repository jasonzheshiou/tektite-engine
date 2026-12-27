"""numpy — numeric arrays under polars and matplotlib"""
CARD = {
    'id': 'numpy',
    'name': 'numpy',
    'stage': 'libraries',
    'library': 'numpy',
    'version': '2.5.4',
    'order': 3,
    'purpose': 'numeric arrays under polars and matplotlib',
    'used_by': ['inputs', 'calculations', 'outputs'],
}

USES = []


def measure(ctx):
    mod = __import__("numpy")
    installed = getattr(mod, "__version__", "unknown")
    return {
        "name": "numpy", "library": "numpy", "version": CARD["version"],
        "installed": installed, "purpose": CARD["purpose"], "used_by": CARD["used_by"],
        "badge": "ok" if installed == CARD["version"] else "warn",
        "stats": [{"k": "version", "v": installed}],
    }
