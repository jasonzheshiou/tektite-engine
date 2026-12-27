"""the exposure census — one row per policy, the lives the study stands on"""
CARD = {
    'id': 'exposure',
    'name': 'the exposure census',
    'plain': 'one row per policy: issue, expiry, lapse, cover flags and the rating factors',
    'stage': 'inputs',
    'band': 1,
    'measures': ['exposure'],
}

USES = []


def measure(ctx):
    df = ctx["exposure"]
    return {
        "name": "the exposure census", "badge": "ok",
        "stats": [{"k": "policies", "v": f"{len(df):,}"}],
        "preview": {"title": "first policies",
                    "data": {"cols": ["policy_id", "gender", "issue", "expiry"],
                             "rows": df.head(3)[["policy_id", "gender", "policy_issue_date",
                                                  "policy_expiry_date"]].astype(str).values.tolist()}},
        "checks": [{"label": "every policy has an issue and expiry date",
                    "passed": bool(df["policy_issue_date"].notna().all() and df["policy_expiry_date"].notna().all()),
                    "detail": f"{len(df)} policies read"}],
        "sheets": ["exposure.csv"],
    }
