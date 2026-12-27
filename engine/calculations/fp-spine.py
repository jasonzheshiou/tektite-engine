"""A/E spine — every age × gender × occupation × year cell with its PY, expected and actual: the finest grain the χ² test reads"""
CARD = {
    'id': 'fp-spine',
    'name': 'A/E spine',
    'plain': "every age × gender × occupation × year cell with its PY, expected and actual: the finest grain the χ² test reads",
    'job': 14,
    'stage': 'calculations',
    'measures': ["measured"],
    'source_fn': 'spine',
    'src': 'py_ae/steps.py · spine()',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['fp-strips', 'fp-claims_window']


def run(ctx):
    return ctx["steps"].spine()


def measure(ctx):
    r = ctx["cards"]["fp-spine"]
    n = r.height if hasattr(r, "height") else 0
    return {"view": "story", "ego": {"in": [{"name": u} for u in USES], "does": CARD["plain"],
            "out": [{"name": CARD["name"]}],
            "rules": [{"tab": "defs/definitions.json", "formulas": len(CARD.get("defs") or [])}]},
            "status": {"state": "fresh", "note": f"{n:,} priced cells this build"}, "preview": None}
