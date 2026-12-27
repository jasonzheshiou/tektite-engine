"""person-years by every rating cut — the exposure side of A/E"""
CARD = {
    'id': 'py_factor',
    'name': 'PY by cut',
    'plain': 'person-years summed by gender, age band, gender-band, calendar year and each rating factor',
    'stage': 'calculations',
    'job': 3,
    'measures': ['values'],
    'reads': [],
}

USES = ['grid_qall', 'py_strips']

BANDS = [("18-29", 18, 29), ("30-39", 30, 39), ("40-44", 40, 44), ("45-49", 45, 49),
         ("50-54", 50, 54), ("55-59", 55, 59), ("60-64", 60, 64), ("65-69", 65, 69),
         ("70-up", 70, 150)]
FACTOR_DIMS = {"OccClass": "occupation_class", "Smoker": "smoker_status", "State": "state",
               "Channel": "distribution_channel", "PremType": "premium_type",
               "InsideSuper": "inside_super"}


def _band(age):
    for lab, lo, hi in BANDS:
        if lo <= age <= hi:
            return lab
    return "?"


def compute(ctx):
    import pandas as pd

    grid = ctx["inputs"]["grid_qall"]["grid"].copy()
    strips = ctx["inputs"]["py_strips"].copy()
    grid["band"] = grid["age"].map(_band)
    grid["gband"] = grid["gender"] + " " + grid["band"]
    strips["band"] = strips["age"].map(_band)

    frames = []
    for cut, col in [("Gender", "gender"), ("AgeBand", "band"),
                     ("GenderBand", "gband"), ("CalendarYear", "year")]:
        keys = ["benefit", "year"] if col == "year" else ["benefit", col, "year"]
        g = grid.groupby(keys, as_index=False)["py"].sum()
        if col == "year":
            g["level"] = g["year"].astype(str)
        else:
            g = g.rename(columns={col: "level"})
            g["level"] = g["level"].astype(str)
        g["cut"] = cut
        frames.append(g[["benefit", "cut", "level", "year", "py"]])
    for cut, col in FACTOR_DIMS.items():
        g = strips.groupby(["benefit", col, "year"], as_index=False)["py"].sum()
        g = g.rename(columns={col: "level"})
        g["cut"] = cut
        g["level"] = g["level"].astype(str)
        frames.append(g[["benefit", "cut", "level", "year", "py"]])
    py_factor = pd.concat(frames, ignore_index=True)
    return {"value": py_factor,
            "note": f"{len(py_factor):,} (benefit, cut, level, year) exposure rows",
            "basis": "PY summed per cut; age bands 18-29 ... 70-up"}

def measure(ctx):
    v = ctx.get("values", {}).get("py_factor")
    if v is None:
        rows, note, state = [], "not yet computed", "refused"
    else:
        g = v[v["cut"] == "Gender"].groupby("benefit", as_index=False)["py"].sum()
        rows = [[r.benefit, round(float(r.py), 1)] for r in g.itertuples()]
        note, state = f"{len(v):,} exposure rows by cut", "fresh"
    preview = {"title": "PY by benefit (Gender cut)", "data": {"cols": ["benefit", "PY"], "rows": rows}}
    ego_in = [{"name": "grid and Q_all", "refs": 1}, {"name": "policy-year strips", "refs": 1}]
    out_name = "PY by cut"
    return {
        "status": {"state": state, "note": note},
        "ego": {"in": ego_in, "does": CARD["plain"], "out": [{"name": out_name}], "rules": []},
        "preview": preview,
        "view": "pivot",
    }

