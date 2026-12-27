"""LLM recommendations — a configured model reads the screen's findings: what they mean, what must not be concluded, what to do next; no figure is the model's"""
CARD = {
    'id': 'fp-recommendation',
    'name': 'LLM recommendations',
    'plain': "a configured model reads the screen's findings: what they mean, what must not be concluded, what to do next — every figure traced to the engine that printed it",
    'job': 16,
    'stage': 'calculations',
    'measures': ["measured"],
    'source_fn': 'recommend',
    'src': 'py_ae/steps.py · recommend()',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['fp-screen', 'fp-results']


def run(ctx):
    return ctx["steps"].recommend()


def measure(ctx):
    r = ctx["cards"]["fp-recommendation"]
    n = len(r.get("recommendations") or [])
    rows = [[x["headline"][:64], x["confidence"], str(x["priority"])]
            for x in (r.get("recommendations") or [])[:6]]
    return {"view": "story", "ego": {"in": [{"name": u} for u in USES], "does": CARD["plain"],
            "out": [{"name": CARD["name"]}],
            "rules": [{"tab": "defs/definitions.json", "formulas": len(CARD.get("defs") or [])}]},
            "status": {"state": "fresh", "note": f"{r.get('status')} · model {r.get('model') or '—'}"},
            "blocks": ctx["steps"].recommend_blocks(r),
            "preview": {"title": (f"{n} recommendations · {r.get('status')}" if r.get("status") == "ready"
                                  else f"recommendation step: {r.get('status')}"),
                        "data": {"cols": ["headline", "confidence", "priority"], "rows": rows}}}
