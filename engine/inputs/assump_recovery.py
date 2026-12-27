"""Assumed IP recovery curves — the monthly recovery probability by diagnosis the termination A/E compares the book against"""
CARD = {
    'id': 'assump_recovery',
    'name': 'Assumed IP recovery curves \u2014 monthly by diagnosis',
    'plain': "the assumed monthly recovery probability per diagnosis \u2014 monotonically falling, then flat; the termination A/E compares what the book actually did against these exact curves",
    'stage': 'inputs', 'kind': 'assumption', 'band': 6,
    'measures': ["measured"],
    'source': 'Source/mixed_signals \u00b7 actuarial_assumptions.assumed_recovery_curves',
    'origin': {'file': 'Source/mixed_signals/metadata.json', 'tab': 'assumptions.actuarial_assumptions.assumed_recovery_curves',
               'via': 'shipped with the data of record \u2014 read per claim month by the recovery frames the screen uses'},
}

USES = []


def measure(ctx):
    c = ctx
    r = c["steps"].assump_recovery()
    head = r
    import json
    full = json.loads((c["data"] / "metadata.json").read_text())["assumptions"]["actuarial_assumptions"]["assumed_recovery_curves"]["IP"]
    return {
        "badge": "ok",
        "stats": [{"k": "file", "v": "metadata.json"},
                  {"k": "diagnoses", "v": f"{len(full)}"},
                  {"k": "months per curve", "v": f"{len(next(iter(full.values())))}"}],
        "preview": {"title": "every twelfth month of each curve \u2014 the file you may restate; rows you list override that month",
                    "data": {"cols": ["diagnosis", "month", "rate"], "rows": head.rows()}},
        "sheets": [],
        "checks": [{"label": "read from the shipped metadata this build \u2014 not fitted to claims", "state": "ok"}],
    }
