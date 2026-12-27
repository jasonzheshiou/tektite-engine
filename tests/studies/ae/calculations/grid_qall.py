"""the exposure grid and the book-weighted q basis — Q_all per benefit"""
CARD = {
    'id': 'grid_qall',
    'name': 'grid and Q_all',
    'plain': 'person-years by age/gender/year, and the book-weighted rate Q_all = sum(PY*q)/sum(PY)',
    'stage': 'calculations',
    'job': 2,
    'measures': ['values'],
    'reads': ['q_table'],
    'defs': ['q_basis'],
}

USES = ['py_strips']


def compute(ctx):
    strips = ctx["inputs"]["py_strips"]
    qtab = ctx["inputs"]["q_table"]

    grid = (strips.groupby(["benefit", "age", "gender", "year"], as_index=False)["py"].sum())
    gq = grid.merge(qtab, on=["benefit", "gender", "age"], how="left")
    gq["pq"] = gq["py"] * gq["q"]
    agg = gq.groupby("benefit", as_index=False).agg(pq=("pq", "sum"), py=("py", "sum"))
    agg["q_all"] = agg["pq"] / agg["py"]
    q_all = agg[["benefit", "q_all"]]
    return {"value": {"grid": grid, "q_all": q_all},
            "note": "Q_all per benefit: " + ", ".join(f"{r.benefit}={r.q_all:.6f}" for r in q_all.itertuples()),
            "basis": "Q_all(benefit) = SUM(PY*q)/SUM(PY), book-weighted over the exposure grid"}

def measure(ctx):
    v = ctx.get("values", {}).get("grid_qall")
    if v is None:
        rows, note, state = [], "not yet computed", "refused"
    else:
        qa = v["q_all"]
        rows = [[r.benefit, round(float(r.q_all), 6)] for r in qa.itertuples()]
        note, state = "Q_all per benefit", "fresh"
    preview = {"title": "book-weighted Q_all", "data": {"cols": ["benefit", "Q_all"], "rows": rows}}
    ego_in = [{"name": "policy-year strips", "refs": 1}, {"name": "q table", "refs": 1}]
    out_name = "grid and Q_all"
    return {
        "status": {"state": state, "note": note},
        "ego": {"in": ego_in, "does": CARD["plain"], "out": [{"name": out_name}], "rules": []},
        "preview": preview,
        "view": "pivot",
    }

