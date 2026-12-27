"""Pooled answers — the answer grid: one row per (benefit, cut, level) with PY, actual, expected and A/E — completed at zero-exposure levels"""
CARD = {
    'id': 'fp-pooled',
    'name': 'Pooled answers',
    'plain': "the answer grid: one row per (benefit, cut, level) with PY, actual, expected and A/E — completed at zero-exposure levels",
    'job': 8,
    'stage': 'calculations',
    'measures': ["measured"],
    'defs': ['a_e_ratio'],
    'source_fn': 'pooled',
    'src': 'py_ae/steps.py · pooled()',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['fp-results', 'a_e_ratio']


def run(ctx):
    return ctx["steps"].pooled()


def measure(ctx):
    r = ctx["cards"]["fp-pooled"]
    cols = r.columns
    return {"view": "story", "ego": {"in": [{"name": u} for u in USES], "does": CARD["plain"],
            "out": [{"name": CARD["name"]}],
            "rules": [{"tab": "defs/definitions.json", "formulas": len(CARD.get("defs") or [])}]}, "status": {"state": "fresh", "note": f"{r.height:,} rows · ran this build"},
            "preview": {"title": "first rows",
                        "data": {"cols": cols,
                                 "rows": [[("" if v is None else (round(v, 4) if isinstance(v, float) else str(v)))
                                           for v in row] for row in r.head(6).iter_rows()]}}}
