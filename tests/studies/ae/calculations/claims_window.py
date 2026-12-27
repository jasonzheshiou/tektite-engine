"""claims in the window — the actual side of A/E, counted by onset year"""
CARD = {
    'id': 'claims_window',
    'name': 'claims in window',
    'plain': 'claims whose onset falls in 2015-2024, counted by benefit and every rating cut',
    'stage': 'calculations',
    'job': 4,
    'measures': ['values'],
    'reads': ['claims', 'exposure'],
}

USES = []

YEARS = list(range(2015, 2025))
BANDS = [("18-29", 18, 29), ("30-39", 30, 39), ("40-44", 40, 44), ("45-49", 45, 49),
         ("50-54", 50, 54), ("55-59", 55, 59), ("60-64", 60, 64), ("65-69", 65, 69),
         ("70-up", 70, 150)]


def _band(age):
    for lab, lo, hi in BANDS:
        if lo <= age <= hi:
            return lab
    return "?"


def compute(ctx):
    import pandas as pd

    claims = ctx["inputs"]["claims"]
    pol = ctx["inputs"]["exposure"]
    pol_small = pol[["policy_id", "occupation_class", "smoker_status", "state",
                     "distribution_channel", "premium_type", "inside_super"]]
    cl = claims.merge(pol_small, on="policy_id", how="left")
    cl["year"] = cl["onset"].dt.year
    cl["band"] = cl["age_at_onset"].map(_band)
    cl = cl[cl["year"].isin(YEARS)].copy()
    cl["gband"] = cl["gender"] + " " + cl["band"]

    cuts = [("Gender", "gender"), ("AgeBand", "band"), ("GenderBand", "gband"),
            ("CalendarYear", "year"), ("OccClass", "occupation_class"),
            ("Smoker", "smoker_status"), ("State", "state"),
            ("Channel", "distribution_channel"), ("PremType", "premium_type"),
            ("InsideSuper", "inside_super")]
    frames = []
    for cut, col in cuts:
        keys = ["benefit", "year"] if col == "year" else ["benefit", col, "year"]
        g = cl.groupby(keys, as_index=False).size().rename(columns={"size": "actual"})
        if col == "year":
            g["level"] = g["year"].astype(str)
        else:
            g = g.rename(columns={col: "level"})
            g["level"] = g["level"].astype(str)
        g["cut"] = cut
        frames.append(g[["benefit", "cut", "level", "year", "actual"]])
    act = pd.concat(frames, ignore_index=True)
    return {"value": act,
            "note": f"{int(act['actual'].sum()):,} claim-counts across cuts (onset in window)",
            "basis": "Actual = claim rows with onset year in 2015-2024, all outcomes"}

def measure(ctx):
    v = ctx.get("values", {}).get("claims_window")
    if v is None:
        rows, note, state = [], "not yet computed", "refused"
    else:
        g = v[v["cut"] == "Gender"].groupby("benefit", as_index=False)["actual"].sum()
        rows = [[r.benefit, int(r.actual)] for r in g.itertuples()]
        note, state = f"{int(v['actual'].sum()):,} claim-counts", "fresh"
    preview = {"title": "actual claims by benefit (Gender cut)", "data": {"cols": ["benefit", "Actual"], "rows": rows}}
    ego_in = [{"name": "claims", "refs": 1}, {"name": "exposure", "refs": 1}]
    out_name = "claims in window"
    return {
        "status": {"state": state, "note": note},
        "ego": {"in": ego_in, "does": CARD["plain"], "out": [{"name": out_name}], "rules": []},
        "preview": preview,
        "view": "pivot",
    }

