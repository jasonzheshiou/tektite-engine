"""Policy register — the exposure — 250,000 policies with issue, expiry and per-benefit lapse dates and the underwriting factors"""
CARD = {
    'id': 'exposure_csv',
    'name': 'Policy register — the exposure',
    'plain': "250,000 policies with issue, expiry and per-benefit lapse dates and the underwriting factors",
    'stage': 'inputs',
    'kind': 'landing',
    'band': 1,
    'measures': ["measured"],
    'source': 'Source/mixed_signals · the experience bundle this study is run on',
    'origin': {'file': 'Source/mixed_signals/exposure.csv', 'tab': 'exposure.csv', 'via': 'the mixed-signals experience bundle: 250,000-policy generated book (seed 42), copied byte-for-byte from the dashboard’s bundle of record'},
}

USES = []


def measure(ctx):
    c = ctx
    import hashlib
    path = c["data"] / "exposure.csv"
    sha = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
    df = c["pl"].read_csv(c["data"] / "exposure.csv", n_rows=6)
    prev = {"title": "first rows, as the file holds them",
            "data": {"cols": df.columns, "rows": [[("" if v is None else str(v)) for v in r] for r in df.iter_rows()]}}
    return {
        "badge": "ok",
        "stats": [{"k": "file", "v": "exposure.csv"},
                  {"k": "policies", "v": f'{c["steps"].policies().height:,}'},
                  {"k": "sha256", "v": sha}],
        "preview": prev,
        "sheets": [],
        "checks": [{"label": "bytes hashed this build — a saved run keeps this digest", "state": "ok"}],
    }
