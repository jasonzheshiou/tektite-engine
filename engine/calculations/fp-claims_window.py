"""Claims in window — claims joined to policy factors, filtered to onset years inside the window — asserted gender-consistent with the register"""
CARD = {
    'id': 'fp-claims_window',
    'name': 'Claims in window',
    'plain': "claims joined to policy factors, filtered to onset years inside the window — asserted gender-consistent with the register",
    'job': 5,
    'stage': 'calculations',
    'measures': ["measured"],
    'defs': ['claims_in_window'],
    'source_fn': 'claims_window',
    'src': 'py_ae/steps.py · claims_window()',
    'migrated': True,
}

# cards this one consumes, by id — the engine draws its diagram from these
USES = ['claims_death', 'claims_ci', 'claims_tpd', 'claims_ip', 'exposure_csv', 'claims_in_window']


def run(ctx):
    return ctx["steps"].claims_window()


def measure(ctx):
    r = ctx["cards"]["fp-claims_window"]
    cols = r.columns
    return {"view": "story", "ego": {"in": [{"name": u} for u in USES], "does": CARD["plain"],
            "out": [{"name": CARD["name"]}],
            "rules": [{"tab": "defs/definitions.json", "formulas": len(CARD.get("defs") or [])}]}, "status": {"state": "fresh", "note": f"{r.height:,} rows · ran this build"},
            "preview": {"title": "first rows",
                        "data": {"cols": cols,
                                 "rows": [[("" if v is None else (round(v, 4) if isinstance(v, float) else str(v)))
                                           for v in row] for row in r.head(6).iter_rows()]}}}
