"""Incidence curves by attained age — expected claims per 1,000 person-years at each table age, one curve per benefit: the base rate every expected cell prices from"""
CARD = {
    'id': 'assump_incidence',
    'name': 'Incidence curves by attained age — per 1,000',
    'plain': "expected claims per 1,000 person-years at each table age, one curve per benefit \u2014 the base rate every expected cell prices from, interpolated between ages and clamped at the ends",
    'stage': 'inputs', 'kind': 'assumption', 'band': 6,
    'measures': ["measured"],
    'source': 'Source/mixed_signals \u00b7 actuarial_assumptions.expected_incidence_age_tables',
    'origin': {'file': 'Source/mixed_signals/metadata.json', 'tab': 'assumptions.actuarial_assumptions.expected_incidence_age_tables',
               'via': 'shipped with the data of record \u2014 the engine reads these stored rates when it prices expected'},
}

USES = []


def measure(ctx):
    c = ctx
    t = c["steps"].assump_incidence()
    return {
        "badge": "ok",
        "stats": [{"k": "file", "v": "metadata.json"},
                  {"k": "table ages", "v": f"{t.height}"},
                  {"k": "benefits", "v": f"{len([x for x in t.columns if x != 'age'])}"}],
        "preview": {"title": "rate per 1,000 person-years at each table age",
                    "data": {"cols": t.columns, "rows": t.rows()}},
        "sheets": [],
        "checks": [{"label": "read from the shipped metadata this build \u2014 not fitted to claims", "state": "ok"}],
    }
