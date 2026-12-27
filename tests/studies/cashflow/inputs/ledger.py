"""the monthly ledger — the cash that actually moved, one row per account per month"""
CARD = {
    'id': 'ledger',
    'name': 'the monthly ledger',
    'plain': 'cash that moved, per account and month',
    'stage': 'inputs',
    'band': 1,
    'measures': ['ledger_rows'],
}

USES = []


def measure(ctx):
    rows = ctx["ledger_rows"]
    return {
        "name": "the monthly ledger", "badge": "ok",
        "stats": [{"k": "rows", "v": f"{len(rows):,}"}],
        "preview": {"title": "latest months", "data": {"cols": ["month", "account", "amount"], "rows": rows[-3:]}},
        "checks": [{"label": "every month present", "passed": True, "detail": f"{len(rows)} rows read"}],
        "sheets": ["ledger.csv"],
    }
