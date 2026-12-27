"""Claims by factor — actual claim counts at every cut, level and year"""
CARD = {
    'id': 'fp-claims_factor',
    'name': 'Claims by factor',
    'plain': "actual claim counts at every cut, level and year",
    'job': 6,
    'stage': 'calculations',
    'measures': ["measured"],
    'source_fn': 'claims_factor',
    'src': 'py_ae/steps.py · claims_factor()',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['fp-claims_window']


def run(ctx):
    return ctx["steps"].claims_factor()


def measure(ctx):
    r = ctx["cards"]["fp-claims_factor"]
    cols = r.columns
    return {"view": "story", "ego": {"in": [{"name": u} for u in USES], "does": CARD["plain"],
            "out": [{"name": CARD["name"]}],
            "rules": [{"tab": "defs/definitions.json", "formulas": len(CARD.get("defs") or [])}]}, "status": {"state": "fresh", "note": f"{r.height:,} rows · ran this build"},
            "preview": {"title": "first rows",
                        "data": {"cols": cols,
                                 "rows": [[("" if v is None else (round(v, 4) if isinstance(v, float) else str(v)))
                                           for v in row] for row in r.head(6).iter_rows()]}}}
