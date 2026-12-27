"""Calibration to claim targets — the calibrate_to_target flag: whether expected totals were anchored onto the claim targets by a scalar applied after pricing"""
CARD = {
    'id': 'assump_calibration',
    'name': 'Calibration to claim targets \u2014 the flag',
    'plain': "whether expected totals were anchored onto the claim targets by a scalar applied after pricing \u2014 this study says which way it shipped, and the Assumptions frame states what that means for every rate above",
    'stage': 'inputs', 'kind': 'assumption', 'band': 6,
    'measures': ["measured"],
    'source': 'Source/mixed_signals \u00b7 actuarial_assumptions.calibrate_to_target',
    'origin': {'file': 'Source/mixed_signals/metadata.json', 'tab': 'assumptions.actuarial_assumptions.calibrate_to_target',
               'via': 'shipped with the data of record \u2014 the pricing rule the engine honoured this build'},
}

USES = []


def measure(ctx):
    c = ctx
    flag = c["steps"].calibrate_to_target()
    return {
        "badge": "ok",
        "stats": [{"k": "file", "v": "metadata.json"},
                  {"k": "calibrate_to_target", "v": "true" if flag else "false"}],
        "preview": {"title": "how expected was anchored",
                    "data": {"cols": ["the flag", "what it means for the tables above"],
                             "rows": [["true" if flag else "false",
                                       "expected sits a per-benefit scalar above the stored tables" if flag
                                       else "the scalar is already folded in \u2014 the stored tables are the rates as applied"]]}},
        "sheets": [],
        "checks": [{"label": "read from the shipped metadata this build", "state": "ok"}],
    }
