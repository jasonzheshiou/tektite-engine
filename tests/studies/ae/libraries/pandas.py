"""pandas — the one place this library is declared for this study"""
CARD = {
    'id': 'pandas', 'name': 'pandas', 'stage': 'libraries', 'library': 'pandas',
    'version': '3.1.1', 'order': 1, 'purpose': 'tabular data frames for the A/E folds',
    'used_by': ['calculations'],
}
USES = []
def measure(ctx):
    import importlib.metadata as md
    try: installed = md.version('pandas')
    except Exception: installed = 'not installed'
    return {"name": "pandas", "library": "pandas", "version": CARD["version"],
            "installed": installed, "purpose": CARD["purpose"], "used_by": CARD["used_by"],
            "badge": "ok" if installed == CARD["version"] else "warn",
            "stats": [{"k": "version", "v": installed}]}
