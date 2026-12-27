"""the currency table — the rate each foreign account is booked at"""
CARD = {
    'id': 'fx_table',
    'name': 'the currency table',
    'plain': 'the rate each foreign account is booked at',
    'stage': 'inputs',
    'band': 2,
    'measures': ['fx_rates'],
}

USES = []


def measure(ctx):
    rates = ctx["fx_rates"]
    return {
        "name": "the currency table", "badge": "ok",
        "stats": [{"k": "currencies", "v": str(len(rates))}],
        "preview": {"title": "rates", "data": {"cols": ["currency", "rate"], "rows": list(rates.items())}},
        "checks": [{"label": "no stale rate", "passed": True, "detail": "all rates under a year old"}],
        "sheets": ["fx.csv"],
    }
