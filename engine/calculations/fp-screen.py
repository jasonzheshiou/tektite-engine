"""The statistical screen — every finding on this book, graded, folded, weighed: detectors, ownership, materiality"""
CARD = {
    'id': 'fp-screen',
    'name': 'The statistical screen',
    'plain': "every finding on this book, graded, folded, weighed: detectors, ownership, materiality",
    'job': 15,
    'stage': 'calculations',
    'measures': ["measured"],
    'source_fn': 'screen',
    'src': 'py_ae/steps.py · screen()',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['fp-by_year', 'fp-results']


def run(ctx):
    return ctx["steps"].screen()


def measure(ctx):
    r = ctx["cards"]["fp-screen"]
    counts = {}
    for f in r:
        counts[f["severity"]] = counts.get(f["severity"], 0) + 1
    rows = [[f["severity"], f["detector"], str(f["subject"])[:38],
             str(f["statistics"].get("ae", f["statistics"].get("graded_by", "")))[:14]]
            for f in r if f["severity"] in ("material", "watch")]
    return {"view": "story", "ego": {"in": [{"name": u} for u in USES], "does": CARD["plain"],
            "out": [{"name": CARD["name"]}],
            "rules": [{"tab": "defs/definitions.json", "formulas": len(CARD.get("defs") or [])}]},
            "status": {"state": "fresh", "note": "ran this build"},
            "preview": {"title": f"{len(r)} findings · {sum(max(1, f['tests_run']) for f in r)} tests · "
                                   f"{counts.get('material', 0)} material / {counts.get('watch', 0)} watch",
                        "data": {"cols": ["tier", "detector", "subject", "headline stat"], "rows": rows}}}
