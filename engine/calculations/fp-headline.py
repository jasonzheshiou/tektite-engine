"""The headline — the whole-book answer: total actual vs expected claims and the A/E for the window"""
CARD = {
    'id': 'fp-headline',
    'name': 'The headline',
    'plain': "the whole-book answer: total actual vs expected claims and the A/E for the window",
    'job': 11,
    'stage': 'calculations',
    'measures': ["measured"],
    'source_fn': 'headline',
    'src': 'py_ae/steps.py · headline()',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['fp-by_year']


def run(ctx):
    return ctx["steps"].headline()


def measure(ctx):
    r = ctx["cards"]["fp-headline"]
    return {"view": "story", "ego": {"in": [{"name": u} for u in USES], "does": CARD["plain"],
            "out": [{"name": CARD["name"]}],
            "rules": [{"tab": "defs/definitions.json", "formulas": len(CARD.get("defs") or [])}]}, "status": {"state": "fresh", "note": "ran this build"}, "preview": {"title": "what it answered", "data": {"cols": ["key", "value"], "rows": [[str(k), str(v)[:80]] for k, v in list(r.items())[:12]]}}}
