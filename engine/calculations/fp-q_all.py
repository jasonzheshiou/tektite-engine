"""Book-weighted assumption rate — SUM(expected) ÷ SUM(PY) per benefit — the realised rate the whole book prices at, per 1,000 PY"""
CARD = {
    'id': 'fp-q_all',
    'name': 'Realised assumption rate',
    'plain': "SUM(expected) ÷ SUM(PY) per benefit — the realised assumption rate per 1,000 PY the whole book is priced at",
    'job': 3,
    'stage': 'calculations',
    'measures': ["measured"],
    'defs': ['q_weighted'],
    'source_fn': 'q_all',
    'src': 'py_ae/steps.py · q_all()',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['fp-grid', 'assumptions', 'q_weighted']


def run(ctx):
    return ctx["steps"].q_all()


def measure(ctx):
    r = ctx["cards"]["fp-q_all"]
    cols = r.columns
    return {"view": "story", "ego": {"in": [{"name": u} for u in USES], "does": CARD["plain"],
            "out": [{"name": CARD["name"]}],
            "rules": [{"tab": "defs/definitions.json", "formulas": len(CARD.get("defs") or [])}]}, "status": {"state": "fresh", "note": f"{r.height:,} rows · ran this build"},
            "preview": {"title": "first rows",
                        "data": {"cols": cols,
                                 "rows": [[("" if v is None else (round(v, 4) if isinstance(v, float) else str(v)))
                                           for v in row] for row in r.head(6).iter_rows()]}}}
