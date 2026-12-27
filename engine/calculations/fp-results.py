"""Yearly results — PY × Q_all vs actual at every (benefit, cut, level, year) — the join where A/E is born"""
CARD = {
    'id': 'fp-results',
    'name': 'Yearly results',
    'plain': "PY × Q_all vs actual at every (benefit, cut, level, year) — the join where A/E is born",
    'job': 7,
    'stage': 'calculations',
    'measures': ["measured"],
    'defs': ['expected_claims'],
    'source_fn': 'results',
    'src': 'py_ae/steps.py · results()',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['fp-py_factor', 'fp-claims_factor', 'fp-q_all', 'expected_claims']


def run(ctx):
    return ctx["steps"].results()


def measure(ctx):
    r = ctx["cards"]["fp-results"]
    cols = r.columns
    return {"view": "story", "ego": {"in": [{"name": u} for u in USES], "does": CARD["plain"],
            "out": [{"name": CARD["name"]}],
            "rules": [{"tab": "defs/definitions.json", "formulas": len(CARD.get("defs") or [])}]}, "status": {"state": "fresh", "note": f"{r.height:,} rows · ran this build"},
            "preview": {"title": "first rows",
                        "data": {"cols": cols,
                                 "rows": [[("" if v is None else (round(v, 4) if isinstance(v, float) else str(v)))
                                           for v in row] for row in r.head(6).iter_rows()]}}}
