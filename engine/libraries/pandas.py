"""pandas — the kernel's own modules (enginefolder table previews, loader mirrors)"""
CARD = {
    'id': 'pandas',
    'name': 'pandas',
    'stage': 'libraries',
    'library': 'pandas',
    'version': '3.1.1',
    'order': 4,
    'purpose': "the kernel's own modules (enginefolder table previews, loader mirrors)",
    'used_by': ['inputs', 'calculations', 'outputs'],
}

USES = []


def measure(ctx):
    mod = __import__("pandas")
    installed = getattr(mod, "__version__", "unknown")
    return {
        "name": "pandas", "library": "pandas", "version": CARD["version"],
        "installed": installed, "purpose": CARD["purpose"], "used_by": CARD["used_by"],
        "badge": "ok" if installed == CARD["version"] else "warn",
        "stats": [{"k": "version", "v": installed}],
    }
