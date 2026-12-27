"""Assumption curves — the bundle's Layer-B assumption block: age-incidence tables per 1,000 with gender and occupation multipliers — the expected side every A/E prices from"""
CARD = {
    'id': 'assumptions',
    'name': 'Assumption curves — Layer B',
    'plain': "age-incidence tables per 1,000 with gender and occupation multipliers — the expected side every A/E prices from",
    'stage': 'inputs',
    'kind': 'assumption',
    'band': 6,
    'measures': ["measured"],
    'source': 'Source/mixed_signals · the bundle’s actuarial_assumptions block',
    'origin': {'file': 'Source/mixed_signals/metadata.json', 'tab': 'assumptions.actuarial_assumptions',
               'via': 'the mixed-signals experience bundle: shipped with the data of record — every expected claim count prices from these curves, never the industry benchmarks'},
}

USES = []


def measure(ctx):
    c = ctx
    import hashlib
    path = c["data"] / "metadata.json"
    sha = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
    a = c["steps"].assumptions()["tables"]
    prev = {"title": "Death age table — every published point (age → rate per 1,000)",
            "data": {"cols": ["age", "rate_per_1000"],
                     "rows": [[str(x), f"{y:.4f}"] for x, y in zip(a["Death"]["ages"], a["Death"]["rates"])]}}
    return {
        "badge": "ok",
        "stats": [{"k": "file", "v": "metadata.json"},
                  {"k": "benefits priced", "v": f"{len(a)}"},
                  {"k": "Death table ages", "v": f"{len(a['Death']['ages'])} pts, {a['Death']['ages'][0]}–{a['Death']['ages'][-1]}"},
                  {"k": "sha256", "v": sha}],
        "preview": prev,
        "sheets": [],
        "checks": [{"label": "bytes hashed this build — a saved run keeps this digest", "state": "ok"}],
    }
