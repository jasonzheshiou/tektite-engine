"""Statistical screen — the dashboard's own tests per benefit: χ² fit across every spine cell, level deviance with its Byar interval; p, verdict, sparkline"""
CARD = {
    'id': 'fp-ztests',
    'name': 'Statistical screen',
    'plain': "the dashboard's own tests per benefit: χ² goodness of fit across every spine cell, level deviance with its Byar interval, credibility blend; α = 0.05",
    'job': 13,
    'stage': 'calculations',
    'measures': ["measured"],
    'source_fn': 'build',
    'src': 'py_ae/steps.py · build()',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['fp-results', 'fp-pooled', 'fp-by_year', 'fp-spine']


def run(ctx):
    return ctx["inference"].build(ctx["cards"]["fp-results"], ctx["cards"]["fp-pooled"],
                                  ctx["steps"].BENEFITS, ctx["steps"].YEARS)


def measure(ctx):
    return {"view": "story", "ego": {"in": [{"name": u} for u in USES], "does": CARD["plain"],
            "out": [{"name": CARD["name"]}],
            "rules": [{"tab": "defs/definitions.json", "formulas": len(CARD.get("defs") or [])}]}, "status": {"state": "fresh", "note": "battery ran this build"}, "preview": None}
