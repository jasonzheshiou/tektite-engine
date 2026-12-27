"""Default rates outside the table ages — the fallback incidence a life beyond the published age table prices at; Death interpolates and clamps instead"""
CARD = {
    'id': 'assump_defaults',
    'name': 'Default rates outside the table ages',
    'plain': "the fallback incidence per 1,000 for a life outside the published age table; Death has no fallback \u2014 it is interpolated between table ages and clamped at the ends",
    'stage': 'inputs', 'kind': 'assumption', 'band': 6,
    'measures': ["measured"],
    'source': 'Source/mixed_signals \u00b7 actuarial_assumptions.expected_incidence_default_rates',
    'origin': {'file': 'Source/mixed_signals/metadata.json', 'tab': 'assumptions.actuarial_assumptions.expected_incidence_default_rates',
               'via': 'shipped with the data of record \u2014 the out-of-range rule the pricing follows per benefit'},
}

USES = []


def measure(ctx):
    c = ctx
    tbl = c["steps"].assumptions()["tables"]
    out = "interpolated in table, clamped at the ends"
    rows = [[b, ("%.4f" % tbl[b]["default"]) if tbl[b]["default"] is not None else out] for b in tbl]
    return {
        "badge": "ok",
        "stats": [{"k": "file", "v": "metadata.json"},
                  {"k": "with a fallback rate", "v": f"{len([r for r in rows if r[1][0].isdigit()])} of {len(rows)}"}],
        "preview": {"title": "rate per 1,000 used outside the table ages",
                    "data": {"cols": ["benefit", "default rate"], "rows": rows}},
        "sheets": [],
        "checks": [{"label": "read from the shipped metadata this build \u2014 not fitted to claims", "state": "ok"}],
    }
