"""PY by factor — person-years cut every way the study reports: gender, age band, gender×band, calendar year, occupation, smoker, state, channel, premium type, super"""
CARD = {
    'id': 'fp-py_factor',
    'name': 'PY by factor',
    'plain': "person-years cut every way the study reports: gender, age band, gender×band, calendar year, occupation, smoker, state, channel, premium type, super",
    'job': 4,
    'stage': 'calculations',
    'measures': ["measured"],
    'defs': ['age_band'],
    'source_fn': 'py_factor',
    'src': 'py_ae/steps.py · py_factor()',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['fp-grid', 'fp-strips', 'age_band']


def run(ctx):
    return ctx["steps"].py_factor()


def measure(ctx):
    r = ctx["cards"]["fp-py_factor"]
    cols = r.columns
    return {"view": "story", "ego": {"in": [{"name": u} for u in USES], "does": CARD["plain"],
            "out": [{"name": CARD["name"]}],
            "rules": [{"tab": "defs/definitions.json", "formulas": len(CARD.get("defs") or [])}]}, "status": {"state": "fresh", "note": f"{r.height:,} rows · ran this build"},
            "preview": {"title": "first rows",
                        "data": {"cols": cols,
                                 "rows": [[("" if v is None else (round(v, 4) if isinstance(v, float) else str(v)))
                                           for v in row] for row in r.head(6).iter_rows()]}}}
