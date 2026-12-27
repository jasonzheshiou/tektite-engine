"""Published-frames tie — the study's figures against the dashboard's own stored A/E frames — counts exact, PY/Expected/χ²/credibility within 1e-6; a miss refuses the build"""
CARD = {
    'id': 'fp-tie',
    'name': 'Published-frames tie',
    'plain': "benefit totals, every benefit-year, every χ² and every credibility row against the dashboard's stored frames — counts exact, figures within 1e-6; a miss refuses the build",
    'job': 10,
    'stage': 'calculations',
    'measures': ["measured"],
    'source_fn': 'tie',
    'src': 'py_ae/steps.py · tie()',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['fp-pooled', 'fp-by_year', 'fp-spine']


def run(ctx):
    r = ctx["steps"].tie()
    return {"n": r["n"], "ok": r["ok"], "note": "every figure ties the dashboard's published frames"}


def measure(ctx):
    r = ctx["cards"]["fp-tie"]
    return {"view": "story", "ego": {"in": [{"name": u} for u in USES], "does": CARD["plain"],
            "out": [{"name": CARD["name"]}],
            "rules": [{"tab": "defs/definitions.json", "formulas": len(CARD.get("defs") or [])}]}, "status": {"state": "fresh", "note": f"{r['ok']}/{r['n']} checks tie the dashboard's published frames"}, "preview": None}
