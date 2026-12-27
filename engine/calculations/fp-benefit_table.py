"""A/E by benefit — one row per benefit: exposure, actual, expected, A/E"""
CARD = {
    'id': 'fp-benefit_table',
    'name': 'A/E by benefit',
    'plain': "one row per benefit: exposure, actual, expected, A/E",
    'job': 12,
    'stage': 'calculations',
    'measures': ["measured"],
    'source_fn': 'benefit_table',
    'src': 'py_ae/steps.py · benefit_table()',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['fp-pooled']


def run(ctx):
    return ctx["steps"].benefit_table()


def measure(ctx):
    r = ctx["cards"]["fp-benefit_table"]
    table = {"cols": list(r[0].keys()), "rows": [[str(v)[:40] for v in row.values()] for row in r[:12]]}
    return {"view": "story", "ego": {"in": [{"name": u} for u in USES], "does": CARD["plain"],
            "out": [{"name": CARD["name"]}],
            "rules": [{"tab": "defs/definitions.json", "formulas": len(CARD.get("defs") or [])}]}, "status": {"state": "fresh", "note": "ran this build"}, "preview": {"title": "what it answered", "data": table}}
