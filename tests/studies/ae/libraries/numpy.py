"""numpy — the one place this library is declared for this study"""
CARD = {
    'id': 'numpy', 'name': 'numpy', 'stage': 'libraries', 'library': 'numpy',
    'version': '2.5.4', 'order': 2, 'purpose': 'numeric arrays under the frames',
    'used_by': ['calculations'],
}
USES = []
def measure(ctx):
    import importlib.metadata as md
    try: installed = md.version('numpy')
    except Exception: installed = 'not installed'
    return {"name": "numpy", "library": "numpy", "version": CARD["version"],
            "installed": installed, "purpose": CARD["purpose"], "used_by": CARD["used_by"],
            "badge": "ok" if installed == CARD["version"] else "warn",
            "stats": [{"k": "version", "v": installed}]}
