"""Policy-year strips — expands 250,000 policies into (policy × benefit × year) exposure rows with person-years"""
CARD = {
    'id': 'fp-strips',
    'name': 'Policy-year strips',
    'plain': "expands 250,000 policies into (policy × benefit × year) exposure rows with person-years",
    'job': 1,
    'stage': 'calculations',
    'measures': ["measured"],
    'defs': ['person_years'],
    'source_fn': 'strips',
    'src': 'py_ae/steps.py · strips()',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['exposure_csv', 'person_years']


def run(ctx):
    return ctx["steps"].strips()


def measure(ctx):
    r = ctx["cards"]["fp-strips"]
    cols = r.columns
    return {"view": "story", "ego": {"in": [{"name": u} for u in USES], "does": CARD["plain"],
            "out": [{"name": CARD["name"]}],
            "rules": [{"tab": "defs/definitions.json", "formulas": len(CARD.get("defs") or [])}]}, "status": {"state": "fresh", "note": f"{r.height:,} rows · ran this build"},
            "preview": {"title": "first rows",
                        "data": {"cols": cols,
                                 "rows": [[("" if v is None else (round(v, 4) if isinstance(v, float) else str(v)))
                                           for v in row] for row in r.head(6).iter_rows()]}}}
