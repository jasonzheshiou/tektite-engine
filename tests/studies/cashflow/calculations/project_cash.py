"""project cash — rolls the ledger forward at the declared rate"""
CARD = {
    'id': 'project_cash',
    'name': 'project cash',
    'plain': 'rolls the ledger forward twelve months at the declared rate',
    'stage': 'calculations',
    'job': 1,
    'measures': ['ledger_rows'],
}

USES = ['ledger', 'discount_rate']


def measure(ctx):
    rows = ctx["ledger_rows"]
    return {
        "status": {"state": "fresh", "note": f"{len(rows)} months carried forward"},
        "ego": {"in": [{"name": "the monthly ledger", "refs": len(rows)}],
                "does": "compounds each account forward and books it in the present",
                "out": [{"name": "the projection"}], "rules": []},
        "preview": {"title": "first projected months",
                    "data": {"cols": ["month", "amount"], "rows": [[r[0], r[2]] for r in rows[:2]]}},
        "view": "pivot",
    }
