"""policy-year strips — person-years of exposure per policy, benefit and calendar year"""
CARD = {
    'id': 'py_strips',
    'name': 'policy-year strips',
    'plain': 'person-years per policy per year: the overlap of cover with the calendar year, /365.25',
    'stage': 'calculations',
    'job': 1,
    'measures': ['values'],
    'reads': ['exposure'],
}

USES = []

YEARS = list(range(2015, 2025))
BENEFITS = ["Death", "CI", "TPD", "IP"]
LAPSE_COL = {"Death": "death_lapse_date", "CI": "ci_lapse_date",
             "TPD": "tpd_lapse_date", "IP": "ip_lapse_date"}
COV_COL = {"Death": "has_death", "CI": "has_ci", "TPD": "has_tpd", "IP": "has_ip"}
FACTOR_COLS = ["occupation_class", "smoker_status", "state",
               "distribution_channel", "premium_type", "inside_super"]


def compute(ctx):
    import datetime
    import pandas as pd

    pol = ctx["inputs"]["exposure"]
    frames = []
    for b in BENEFITS:
        lap = pol[LAPSE_COL[b]]
        expiry = pol["policy_expiry_date"]
        issue = pol["policy_issue_date"]
        cov = pol[COV_COL[b]]
        for y in YEARS:
            dec31 = pd.Timestamp(datetime.date(y, 12, 31))
            jan1 = pd.Timestamp(datetime.date(y, 1, 1))
            # end = min(expiry, lapse) where a lapse exists, else expiry
            end = expiry.copy()
            m = lap.notna() & (lap < expiry)
            end[m] = lap[m]
            hi = end.clip(upper=dec31)
            lo = issue.clip(lower=jan1)
            overlap = ((hi - lo).dt.days + 1).clip(lower=0)
            py = (overlap / 365.25).where(cov == 1, 0.0)
            f = pol[["policy_id", "date_of_birth", "gender"] + FACTOR_COLS].copy()
            f["benefit"] = b
            f["year"] = y
            f["py"] = py.values
            frames.append(f)
    strips = pd.concat(frames, ignore_index=True)
    strips = strips[strips["py"] > 0].copy()
    strips["age"] = strips["year"] - strips["date_of_birth"].dt.year
    return {"value": strips,
            "note": f"{len(strips):,} policy-year strips with positive exposure",
            "basis": "py = max(0, min(expiry, lapse, 31-Dec) - max(issue, 1-Jan) + 1) / 365.25, per cover flag"}

def measure(ctx):
    v = ctx.get("values", {}).get("py_strips")
    if v is None:
        rows, note, state = [], "not yet computed", "refused"
    else:
        by = v.groupby("benefit", as_index=False)["py"].sum()
        rows = [[r.benefit, round(float(r.py), 1)] for r in by.itertuples()]
        note, state = f"{len(v):,} policy-year strips", "fresh"
    preview = {"title": "person-years by benefit", "data": {"cols": ["benefit", "PY"], "rows": rows}}
    ego_in = [{"name": "exposure", "refs": 1}]
    out_name = "policy-year strips"
    return {
        "status": {"state": state, "note": note},
        "ego": {"in": ego_in, "does": CARD["plain"], "out": [{"name": out_name}], "rules": []},
        "preview": preview,
        "view": "pivot",
    }

