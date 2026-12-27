"""Occupation multipliers — seven occupational classes, each a per-benefit multiplier applied on top of the age rate"""
CARD = {
    'id': 'assump_occupation',
    'name': 'Occupation multipliers \u2014 seven classes by benefit',
    'plain': "seven occupational classes, each carrying a per-benefit multiplier applied on top of the age rate \u2014 hazardous work costs more, white collar is the 1.00 shape",
    'stage': 'inputs', 'kind': 'assumption', 'band': 6,
    'measures': ["measured"],
    'source': 'Source/mixed_signals \u00b7 actuarial_assumptions.occupation_multipliers',
    'origin': {'file': 'Source/mixed_signals/metadata.json', 'tab': 'assumptions.actuarial_assumptions.occupation_multipliers',
               'via': 'shipped with the data of record \u2014 applied per life by the class the register records'},
}

USES = []


def measure(ctx):
    c = ctx
    t = c["steps"].assump_multipliers()
    rows = [list(r) for r in t.rows() if str(r[0]).startswith("Occupation")]
    return {
        "badge": "ok",
        "stats": [{"k": "file", "v": "metadata.json"},
                  {"k": "classes", "v": f"{len(rows)}"},
                  {"k": "applied", "v": "on top of the age rate"}],
        "preview": {"title": "multiplier by class, then Death \u00b7 CI \u00b7 TPD \u00b7 IP",
                    "data": {"cols": ["class", "Death", "CI", "TPD", "IP"], "rows": rows}},
        "sheets": [],
        "checks": [{"label": "read from the shipped metadata this build \u2014 not fitted to claims", "state": "ok"}],
    }
