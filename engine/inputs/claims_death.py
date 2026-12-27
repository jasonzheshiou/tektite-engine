"""Claims — Death — every death claim in the book: onset date, attained age, outcome"""
CARD = {
    'id': 'claims_death',
    'name': 'Claims — Death',
    'plain': "every death claim in the book: onset date, attained age, outcome",
    'stage': 'inputs',
    'kind': 'landing',
    'band': 2,
    'measures': ["measured"],
    'source': 'Source/mixed_signals · the experience bundle this study is run on',
    'origin': {'file': 'Source/mixed_signals/death_claims.csv', 'tab': 'death_claims.csv', 'via': 'the mixed-signals experience bundle: 250,000-policy generated book (seed 42), copied byte-for-byte from the dashboard’s bundle of record'},
}

USES = []


def measure(ctx):
    c = ctx
    import hashlib
    path = c["data"] / "death_claims.csv"
    sha = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
    df = c["pl"].read_csv(c["data"] / "death_claims.csv", n_rows=6)
    prev = {"title": "first rows, as the file holds them",
            "data": {"cols": df.columns, "rows": [[("" if v is None else str(v)) for v in r] for r in df.iter_rows()]}}
    return {
        "badge": "ok",
        "stats": [{"k": "file", "v": "death_claims.csv"},
                  {"k": "claims", "v": f'{len(c["steps"].claims().filter(c["steps"].claims()["benefit"] == "Death")):,}'},
                  {"k": "sha256", "v": sha}],
        "preview": prev,
        "sheets": [],
        "checks": [{"label": "bytes hashed this build — a saved run keeps this digest", "state": "ok"}],
    }
