"""polars — the dataframe engine every A/E step runs on"""
CARD = {
    'id': 'polars',
    'name': 'polars',
    'stage': 'libraries',
    'library': 'polars',
    'version': '2.2.0',
    'order': 1,
    'purpose': 'lazy dataframes: exposure strips, the PY grids, the claim folds — all of it',
    'used_by': ['inputs', 'calculations'],
}

USES = []


def measure(ctx):
    import polars
    installed = polars.__version__
    return {
        "name": "polars", "library": "polars", "version": CARD["version"],
        "installed": installed, "purpose": CARD["purpose"], "used_by": CARD["used_by"],
        "badge": "ok" if installed == CARD["version"] else "warn",
        "stats": [{"k": "version", "v": installed}],
    }
