"""Study parameters — the frozen study facts the bundle ships with: seed 42, 250,000-policy book, the 2015–2024 window"""
CARD = {
    'id': 'metrics_json',
    'name': 'Study parameters',
    'plain': "the frozen study facts the bundle ships with: seed 42, 250,000-policy book, the 2015–2024 window",
    'stage': 'inputs',
    'kind': 'landing',
    'band': 7,
    'measures': ["measured"],
    'source': 'Source/mixed_signals · the experience bundle this study is run on',
    'origin': {'file': 'Source/mixed_signals/metadata.json', 'tab': 'metadata.json', 'via': 'the mixed-signals experience bundle: 250,000-policy generated book (seed 42), copied byte-for-byte from the dashboard’s bundle of record'},
}

USES = []


def measure(ctx):
    c = ctx
    import hashlib
    path = c["data"] / "metadata.json"
    sha = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
    import json as _j
    obj = _j.loads((c["data"] / "metadata.json").read_text())
    prev = {"title": "what the file declares",
            "data": {"cols": ["key", "value"],
                     "rows": [[k, str(v)[:60]] for k, v in list(obj.items())[:6]]}}
    return {
        "badge": "ok",
        "stats": [{"k": "file", "v": "metadata.json"},
                  {"k": "keys", "v": str(len(c["steps"].metrics()))},
                  {"k": "sha256", "v": sha}],
        "preview": prev,
        "sheets": [],
        "checks": [{"label": "bytes hashed this build — a saved run keeps this digest", "state": "ok"}],
    }
