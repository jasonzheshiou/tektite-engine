"""Internal audit — every figure proved twice inside this repo: claims counted once, totals cross-footed both ways, expected repriced by a second path, a byte-identical second pass; a miss refuses the build"""
CARD = {
    'id': 'fp-audit',
    'name': 'Internal audit',
    'plain': "claims counted exactly once, every total cross-footed from both ends, expected claims repriced by a second independent path, two statistical methods forced to agree, and the whole build recomputed byte-identical; a miss refuses the build",
    'job': 10,
    'stage': 'calculations',
    'measures': ["measured"],
    'source_fn': 'audit',
    'src': 'py_ae/steps.py · audit()',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['fp-pooled', 'fp-by_year', 'fp-spine']


def run(ctx):
    r = ctx["steps"].audit()
    return {"n": r["n"], "ok": r["ok"], "note": "every figure proved twice, inside this repo"}


def measure(ctx):
    r = ctx["cards"]["fp-audit"]
    return {"view": "story", "ego": {"in": [{"name": u} for u in USES], "does": CARD["plain"],
            "out": [{"name": CARD["name"]}],
            "rules": [{"tab": "defs/definitions.json", "formulas": len(CARD.get("defs") or [])}]}, "status": {"state": "fresh", "note": f"{r['ok']}/{r['n']} internal audit checks passed"}, "preview": None}
