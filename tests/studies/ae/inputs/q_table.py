"""the reinsurer q table — the mortality/morbidity basis the expectation is built from"""
CARD = {
    'id': 'q_table',
    'name': 'the reinsurer q table',
    'plain': 'q rates per benefit, gender and attained age — the basis Expected rests on',
    'stage': 'inputs',
    'band': 3,
    'measures': ['q_table'],
}

USES = []


def measure(ctx):
    df = ctx["q_table"]
    return {
        "name": "the reinsurer q table", "badge": "ok",
        "stats": [{"k": "rate cells", "v": f"{len(df):,}"}],
        "preview": {"title": "first rates",
                    "data": {"cols": ["benefit", "gender", "age", "q"],
                             "rows": df.head(3).astype(str).values.tolist()}},
        "checks": [{"label": "a rate for every benefit",
                    "passed": set(df["benefit"]) == {"Death", "CI", "TPD", "IP"},
                    "detail": f"{len(df)} rate cells read"}],
        "sheets": ["q_table.csv"],
    }
