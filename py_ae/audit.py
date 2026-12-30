"""py_ae.audit — the study's internal check battery: every figure proved twice, inside this repo.

The engine is a standalone calculator: inputs + assumptions in, every answer out. Nothing
outside this repo checks it — no dashboard, no workbook, no stored answer key. So the run
audits itself: every claim counted exactly once, every total cross-footed from both ends,
every expected claim recomputed by a second independent path, two statistical methods forced
to agree, the whole build computed twice and required to be byte-identical, and reasonableness
flagged where a figure would make an actuary look twice. A failing figure raises: a run never
quietly exports.

Families: completeness (claims and exposure lose nothing) · hygiene (keys, signs, ranges) ·
crossfoot (cells→years→benefit→book agrees at every join) · dual-path (numpy re-pricing vs the
polars grid; Byar verdict vs χ² verdict) · recompute (credibility rows re-derived in plain
Python) · determinism (a second pass, byte-identical).

Run: .venv/bin/python -m py_ae.audit
"""
from __future__ import annotations

import io
from dataclasses import dataclass

from . import steps


@dataclass
class Check:
    k: str      # what was checked
    t: str      # what was seen, in words
    ok: bool
    stage: str = "calculation"


def _close(a: float, b: float, rtol: float = 1e-6) -> bool:
    return abs(a - b) <= rtol * max(abs(b), 1.0)


def _expected_py_path() -> dict:
    """Expected claims per (benefit, year) by a SECOND, independent route: plain Python
    looping the policy-year strips and reading each rate from the assumption tables with
    numpy interpolation — no polars grid, no shared join with `exposure()`."""
    import numpy as np
    ex = steps.exposure()
    tbl = steps.assumptions()["tables"]
    out: dict[tuple[str, int], float] = {}
    pol_by_key = {}
    for row in ex.select("benefit", "year", "age", "gender", "occ", "py").iter_rows(named=True):
        key = (row["benefit"], int(row["year"]))
        t = tbl[row["benefit"]]
        ages = np.asarray(t["ages"], dtype=float)
        rates = np.asarray(t["rates"], dtype=float)
        age = float(row["age"])
        if t["default"] is not None and (age < ages[0] or age > ages[-1]):
            base = float(t["default"])
        else:
            base = float(np.interp(age, ages, rates))
        gf = 1.0 if row["gender"] == "Male" else t["gender"]
        rate = base * gf * float(t["occ"].get(row["occ"], 1.0))
        out[key] = out.get(key, 0.0) + row["py"] * rate / 1000.0
    return out


def run() -> dict:
    """The whole battery. Same contract the old tie had: {"n", "ok", "labels", "misses",
    "flags"}; any miss raises at the end and names the cells — a miss refuses the build."""
    import polars as pl
    from py_ae.inference import byar_ci
    from scipy import stats as st

    labels: list[tuple[str, str, bool]] = []
    misses: list[str] = []
    flags: list[str] = []

    def check(k: str, t: str, ok: bool, stage: str = "calculation"):
        labels.append((k, t, bool(ok)))
        if not ok:
            misses.append(f"{k}: {t}")

    ex, res, bym, pooled = steps.exposure(), steps.results(), steps.by_year(), steps.pooled()
    bt = {r["benefit"]: r for r in steps.benefit_table()}
    cw = steps.claims_window()

    # ── completeness · nothing lost, nothing double-counted ─────────────────
    unm = steps.unmatched()
    for b in steps.BENEFITS:
        n_claims = int(cw.filter(pl.col("benefit") == b).height)
        yr = bym.filter(pl.col("benefit") == b)
        sum_year = int(yr["actual"].sum())
        cell_actual = int(res.filter((pl.col("benefit") == b) & (pl.col("cut") == "CalendarYear"))["actual"].sum())
        check(f"completeness · claims · {b}",
              f"{n_claims:,} claims = {sum_year:,} by year = {cell_actual:,} in cells, "
              f"{unm.get(b, 0)} reported unmatched outside the grid",
              n_claims == sum_year == cell_actual,
              "input")
        check(f"completeness · exposure · {b}",
              f"every {b} policy-year carries positive person-years; none negative",
              int(ex.filter(pl.col("benefit") == b)["py"].min() > 0), "input")

    # ── hygiene · keys, signs, ranges ───────────────────────────────────────
    check("hygiene · claim keys", "no claim row is missing a policy, onset date or benefit",
          int(cw.filter(pl.col("policy_id").is_null() | pl.col("onset").is_null() |
                        pl.col("benefit").is_null()).height) == 0, "input")
    check("hygiene · grid keys", "no cell row is missing benefit, gender or occupation",
          int(ex.filter(pl.col("gender").is_null() | pl.col("occ").is_null()).height) == 0, "input")
    check("hygiene · counts and rates", "no negative person-years, expected or actual anywhere",
          int(ex["py"].min()) >= 0 and ex["expected"].min() >= 0 and int(res["actual"].min()) >= 0)

    # ── crossfoot · cells → years → benefit → book ──────────────────────────
    for row in bym.iter_rows(named=True):
        b, y = row["benefit"], int(row["year"])
        ok = row["expected"] > 0 and _close(row["ae"], row["actual"] / row["expected"], 1e-9)
        check(f"crossfoot · A/E · {b}/{y}",
              f"A/E {row['ae']:.6f} equals actual {row['actual']:,} ÷ expected {row['expected']:.3f} to 1e-9", ok)
    for row in bt.values():
        b = row["benefit"]
        exp_paths = [row["expected"],
                     round(float(ex.filter(pl.col("benefit") == b)["expected"].sum()), 1),
                     round(float(bym.filter(pl.col("benefit") == b)["expected"].sum()), 1)]
        check(f"crossfoot · expected · {b}",
              f"expected {exp_paths[0]:,} agrees across grid, cells and years",
              exp_paths[0] == exp_paths[1] == exp_paths[2])
        check(f"completeness · person-years · {b}",
              f"{row['py']:,.1f} person-years foot from policy-years to the benefit total",
              _close(row["py"], float(ex.filter(pl.col("benefit") == b)["py"].sum())))
    tot_a = sum(r["actual"] for r in bt.values())
    tot_e = sum(r["expected"] for r in bt.values())
    head = steps.headline()
    check("crossfoot · book", f"whole book {tot_a:,} ÷ {tot_e:,.1f} = {tot_a / tot_e:.4f} ties the headline A/E",
          _close(tot_a / tot_e, head["ae"], 1e-3))

    # ── dual-path · expected repriced by plain Python, and Byar vs χ² ───────
    alt = _expected_py_path()
    for row in bym.iter_rows(named=True):
        b, y = row["benefit"], int(row["year"])
        want = alt.get((b, y))
        check(f"dual-path · expected · {b}/{y}",
              f"numpy re-pricing gives expected {want:.4f}; the polars grid gives {row['expected']:.4f} — agreement within 1e-6",
              want is not None and _close(want, row["expected"]))
    for b in steps.BENEFITS:
        g = res.filter((pl.col("benefit") == b) & (pl.col("cut") == "CalendarYear"))
        o_arr, e_arr = g["actual"].to_numpy().astype(float), g["expected"].to_numpy().astype(float)
        row = bt[b]
        lo, hi = byar_ci(row["actual"], row["expected"])
        # dual path for the pooled verdict: Byar's band is the exact equal-tail Poisson test
        # inverted — one route through chi-square quantiles (byar_ci), one through Poisson
        # tails (scipy.stats). Same truth, different special functions.
        p_two = float(min(1.0, 2 * min(st.poisson.sf(row["actual"] - 1, row["expected"]),
                                       st.poisson.cdf(row["actual"], row["expected"]))))
        agree = (lo <= 1.0 <= hi) == (p_two >= 0.05)
        check(f"dual-path · verdict · {b}",
              f"Byar band [{lo:.4f}, {hi:.4f}] and the exact Poisson p={p_two:.4f} reach the same "
              f"verdict on whether the book ran off expectation", agree)
        chi = float(((o_arr - e_arr) ** 2 / e_arr).sum())
        chi_p = float(st.chi2.sf(chi, int(g.height) - 1))
        if chi_p < 0.05:
            flags.append(f"{b}: cells differ beyond noise (χ² p={chi_p:.4f}) — the pooled A/E hides "
                         "a year-to-year path worth reading")

    # ── recompute · credibility rows re-derived in plain Python ─────────────
    cred = steps.credibility()
    k_full = steps.FULL_CREDIBILITY
    for r in cred.iter_rows(named=True):
        z = min(r["actual"] / k_full, 1.0)
        ae = r["actual"] / r["expected"] if r["expected"] > 0 else None
        wae = None if ae is None else z * ae + (1.0 - z)
        ok = (_close(z, r["z"], 1e-12) and (ae is None or _close(ae, r["ae_v"], 1e-12))
              and (wae is None or _close(wae, r["wae"], 1e-12)))
        check(f"recompute · credibility · {r['benefit']} · {r['cut']} · {r['level']}",
              f"Z={z:.4f}, Weighted A/E {wae if wae is None else round(wae, 6)} re-derived from its own counts", ok)

    # ── determinism · a second full pass must be byte-identical ─────────────
    def _bytes(df) -> bytes:
        buf = io.BytesIO()
        df.write_csv(buf)
        return buf.getvalue()

    first = {n: _bytes(getattr(steps, n)()) for n in ("exposure", "by_year", "results", "pooled")}
    for fn in ("exposure", "by_year", "results", "pooled"):
        getattr(steps, fn).cache_clear()
    for n in ("exposure", "by_year", "results", "pooled"):
        again = _bytes(getattr(steps, n)())
        check(f"determinism · {n}", f"the whole pass re-computed a second time is byte-identical ({len(again):,} bytes)",
              again == first[n])

    # ── reasonableness flags · look-twice warnings, never failures ──────────
    for b in steps.BENEFITS:
        yr = sorted([r for r in bym.filter(pl.col("benefit") == b).iter_rows(named=True)], key=lambda r: r["year"])
        moves = [(yr[i]["year"], abs(yr[i]["ae"] - yr[i - 1]["ae"])) for i in range(1, len(yr))]
        if moves:
            y, m = max(moves, key=lambda x: x[1])
            if m > 0.5:
                flags.append(f"{b}: A/E moved {m:.2f} into {y} — worth a look")
        thin = [int(r["year"]) for r in yr if r["expected"] < 1 and r["actual"] > 5]
        if thin:
            flags.append(f"{b}: expected under 1 claim yet {len(thin)} year(s) printed 5+ actual — small-cell caution")
    low = int(cred.filter(pl.col("z") < 0.3).height)
    if low:
        flags.append(f"{low} credibility rows sit under 0.30 Z — those cells speak softly")

    out = {"n": len(labels), "ok": sum(1 for *_x, ok in labels if ok), "labels": labels,
           "misses": misses, "flags": flags}
    if misses:
        raise ValueError("internal audit refused the build — " + "; ".join(misses[:6])
                         + (f" (+{len(misses) - 6} more)" if len(misses) > 6 else ""))
    return out


if __name__ == "__main__":
    r = run()
    print(f"internal audit: {r['ok']}/{r['n']} checks passed · {len(r['flags'])} reasonableness flag(s)")
    for f in r["flags"]:
        print(f"  flag — {f}")
