"""A/E by year — the trend view: actual, expected and A/E per benefit per year"""
CARD = {
    'id': 'fp-by_year',
    'name': 'A/E by year',
    'plain': "the trend view: actual, expected and A/E per benefit per year",
    'job': 9,
    'stage': 'calculations',
    'measures': ["measured"],
    'source_fn': 'by_year',
    'src': 'py_ae/steps.py · by_year()',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['fp-results']


def run(ctx):
    return ctx["steps"].by_year()


def measure(ctx):
    r = ctx["cards"]["fp-by_year"]
    cols = r.columns
    return {"view": "story", "ego": {"in": [{"name": u} for u in USES], "does": CARD["plain"],
            "out": [{"name": CARD["name"]}],
            "rules": [{"tab": "defs/definitions.json", "formulas": len(CARD.get("defs") or [])}]}, "status": {"state": "fresh", "note": f"{r.height:,} rows · ran this build"},
            "preview": {"title": "first rows",
                        "data": {"cols": cols,
                                 "rows": [[("" if v is None else (round(v, 4) if isinstance(v, float) else str(v)))
                                           for v in row] for row in r.head(6).iter_rows()]}}}
