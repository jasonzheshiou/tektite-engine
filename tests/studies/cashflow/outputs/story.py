"""the study's story content, per frame — figures from the ledger, words the study's own"""
CARD = {
    'id': 'story',
    'name': 'the study’s story content',
    'plain': 'the blocks each story frame renders, measured from what the engine computed',
    'stage': 'outputs',
    'story_blocks': True,
    'calculates': False,
    'exempt_reason': 'arranges figures the calculation cards already produced; computes nothing new',
}

USES = ['project_cash']


def measure(ctx):
    rows = ctx.get("ledger_rows", [])
    table = [{"month": r[0], "account": r[1], "amount": r[2]} for r in rows]
    return {
        "sources": [
            {"k": "h2", "text": "The ledger"},
            {"k": "table", "rows": table, "caption": "the monthly ledger as loaded"},
        ],
        "projection": [
            {"k": "h2", "text": "Where the cash goes"},
            {"k": "md", "text": "Each account is rolled forward twelve months at the declared rate."},
        ],
        "report": [
            {"k": "h2", "text": "What you chose"},
            {"k": "info", "text": "The report gathers the figures you added along the way."},
        ],
    }
