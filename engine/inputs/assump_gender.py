"""Gender factors — the multiplier the age rate carries for female lives, one per benefit; male is the 1.00 base"""
CARD = {
    'id': 'assump_gender',
    'name': 'Gender factors \u2014 female adjustment per benefit',
    'plain': "the multiplier the age rate carries for female lives, one per benefit \u2014 male is the 1.00 base",
    'stage': 'inputs', 'kind': 'assumption', 'band': 6,
    'measures': ["measured"],
    'source': 'Source/mixed_signals \u00b7 actuarial_assumptions.gender_factors',
    'origin': {'file': 'Source/mixed_signals/metadata.json', 'tab': 'assumptions.actuarial_assumptions.gender_factors',
               'via': 'shipped with the data of record \u2014 applied to every female life the engine prices'},
}

USES = []


def measure(ctx):
    c = ctx
    tbl = c["steps"].assumptions()["tables"]
    rows = [[b, "%.2f" % tbl[b]["gender"]] for b in tbl]
    return {
        "badge": "ok",
        "stats": [{"k": "file", "v": "metadata.json"},
                  {"k": "benefits", "v": f"{len(rows)}"},
                  {"k": "base", "v": "male = 1.00"}],
        "preview": {"title": "multiplier applied to female lives",
                    "data": {"cols": ["benefit", "factor"], "rows": rows}},
        "sheets": [],
        "checks": [{"label": "read from the shipped metadata this build \u2014 not fitted to claims", "state": "ok"}],
    }
