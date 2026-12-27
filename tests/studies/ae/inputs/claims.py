"""the claims register — every claim across the four benefits, onset and outcome"""
CARD = {
    'id': 'claims',
    'name': 'the claims register',
    'plain': 'claims for Death, CI, TPD and IP, one row per claim with its onset date',
    'stage': 'inputs',
    'band': 2,
    'measures': ['claims'],
}

USES = []


def measure(ctx):
    df = ctx["claims"]
    per = df.groupby("benefit").size().to_dict()
    return {
        "name": "the claims register", "badge": "ok",
        "stats": [{"k": "claims", "v": f"{len(df):,}"}],
        "preview": {"title": "claims by benefit",
                    "data": {"cols": ["benefit", "claims"],
                             "rows": [[b, int(per.get(b, 0))] for b in ["Death", "CI", "TPD", "IP"]]}},
        "checks": [{"label": "all four benefits present",
                    "passed": set(per) == {"Death", "CI", "TPD", "IP"},
                    "detail": ", ".join(f"{b}={per.get(b, 0)}" for b in ["Death", "CI", "TPD", "IP"])}],
        "sheets": ["claims_death.csv", "claims_ci.csv", "claims_tpd.csv", "claims_ip.csv"],
    }
