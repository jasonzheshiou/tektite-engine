"""A/E per book — actual over expected, pooled and by year, tied to the workbook answer key"""
CARD = {
    'id': 'ae_result',
    'name': 'A/E result',
    'plain': 'Expected = PY x Q_all; Actual = claims in window; A/E = Actual/Expected, per book and cut',
    'stage': 'calculations',
    'job': 5,
    'measures': ['values'],
    'reads': ['answer_key'],
}

USES = ['py_factor', 'claims_window', 'grid_qall']


def compute(ctx):
    import numpy as np
    import pandas as pd

    py_factor = ctx["inputs"]["py_factor"]
    act = ctx["inputs"]["claims_window"]
    q_all = ctx["inputs"]["grid_qall"]["q_all"]
    key = ctx["inputs"]["answer_key"]

    res = py_factor.merge(act, on=["benefit", "cut", "level", "year"], how="outer")
    res["py"] = res["py"].fillna(0.0)
    res["actual"] = res["actual"].fillna(0).astype("int64")
    res = res.merge(q_all, on="benefit", how="left")
    res["expected"] = res["py"] * res["q_all"]
    res["ae"] = np.where(res["expected"] > 0, res["actual"] / res["expected"], np.nan)

    pooled = res.groupby(["benefit", "cut", "level"], as_index=False).agg(
        py=("py", "sum"), actual=("actual", "sum"), expected=("expected", "sum"))
    pooled["ae"] = np.where(pooled["expected"] > 0, pooled["actual"] / pooled["expected"], np.nan)

    # tie to the external answer key (the workbook's own proved cells), never fabricated
    k = key[key["cut"] != "_Qall"].copy()
    base = k.merge(pooled, on=["benefit", "cut", "level"], how="left", suffixes=("", "_got"))
    for c in ["py", "actual", "expected"]:
        base[c] = base[c].fillna(0)
    py_ok = np.isclose(base["PY"], base["py"], rtol=0, atol=1e-6)
    act_ok = base["Actual"] == base["actual"]
    exp_ok = np.isclose(base["Expected"], base["expected"], rtol=0, atol=1e-8)
    ok = py_ok & act_ok & exp_ok
    n_ok, n_total = int(ok.sum()), len(base)

    g = pooled[pooled["cut"] == "Gender"].groupby("benefit", as_index=False).agg(
        actual=("actual", "sum"), expected=("expected", "sum"))
    g["ae"] = g["actual"] / g["expected"]
    per_book = {r.benefit: {"actual": int(r.actual), "expected": float(r.expected),
                            "ae": float(r.ae)} for r in g.itertuples()}
    ta = int(g["actual"].sum()); te = float(g["expected"].sum())
    headlines = {"total_actual": ta, "total_expected": te,
                 "a_minus_e": ta - te, "ae": ta / te, "per_book": per_book}

    if n_ok != n_total:
        bad = base[~ok]
        return {"state": "refused",
                "note": f"answer-key tie failed on {n_total - n_ok} of {n_total} cells: "
                        + bad[["benefit", "cut", "level"]].head(5).to_dict("records").__str__()}
    return {"value": {"pooled": pooled, "res": res, "headlines": headlines,
                      "n_checks": n_ok, "n_total": n_total},
            "note": f"answer key tie {n_ok}/{n_total}; total A/E {ta/te:.4f} ({ta} vs {te:.1f})",
            "basis": "Expected = PY x Q_all; Actual = claims with onset in window; A/E = Actual/Expected"}

def measure(ctx):
    v = ctx.get("values", {}).get("ae_result")
    if v is None:
        rows, note, state = [], "not yet computed", "refused"
    else:
        h = v["headlines"]
        rows = [[b, h["per_book"][b]["actual"], round(h["per_book"][b]["expected"], 1),
                 round(h["per_book"][b]["ae"], 4)] for b in ["Death", "CI", "TPD", "IP"]]
        rows.append(["Total", h["total_actual"], round(h["total_expected"], 1), round(h["ae"], 4)])
        note, state = f"answer key tie {v['n_checks']}/{v['n_total']}", "fresh"
    preview = {"title": "A/E by book", "data": {"cols": ["book", "Actual", "Expected", "A/E"], "rows": rows}}
    ego_in = [{"name": "PY by cut", "refs": 1}, {"name": "claims in window", "refs": 1},
              {"name": "grid and Q_all", "refs": 1}, {"name": "answer key", "refs": 1}]
    out_name = "A/E result"
    return {
        "status": {"state": state, "note": note},
        "ego": {"in": ego_in, "does": CARD["plain"], "out": [{"name": out_name}], "rules": []},
        "preview": preview,
        "view": "pivot",
    }

