"""py_ae.steps — every A/E calculation as one cached step, one step per engine card.

The engine law: a calculation runs in exactly one place and every card that
touches it names it. Each function below is that one place for one card;
`functools.cache` means the exporter running twelve cards computes one study,
not twelve. The methodology is the Experience Investigation Dashboard's own
(`Source/mixed_signals/` — the same 250,000-policy bundle, fingerprint
eb4122913c2c5339 — inputs are actual claims and exposure; the assumption curves
under `benchmarks/` are the expected side):

  * person-years per policy-year strip:
        py = MAX(0, MIN(expiry, lapse|expiry, 31-Dec) - MAX(issue, 1-Jan) + 1) / 365.25
    per benefit coverage flag; attained age at 31 Dec = (31-Dec - dob).days // 365.
  * assumption curve (Age x Gender x year, per 1,000 policy-years) per benefit;
    expected at each (policy, benefit, calendar-year) cell = py x rate / 1000,
    summed up to whatever cut the study asks for. Q_all(benefit) is the resulting
    book-weighted realised rate, SUM(PY*q)/SUM(PY).
  * Actual = claim rows whose policy held the cover, onset year in window (all
    outcomes); A/E = Actual/Expected. Claims match exposure by policy_id.
"""
from __future__ import annotations

import datetime
import functools
import json
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "Source" / "mixed_signals"
BENCH = DATA / "benchmarks"

YEARS = list(range(2015, 2025))
BENEFITS = ["Death", "CI", "TPD", "IP"]
BANDS = [("18-29", 18, 29), ("30-39", 30, 39), ("40-44", 40, 44), ("45-49", 45, 49),
         ("50-54", 50, 54), ("55-59", 55, 59), ("60-64", 60, 64), ("65-69", 65, 69),
         ("70-up", 70, 150)]
FACTOR_DIMS = {
    "OccClass": "occupation_class",
    "Smoker": "smoker_status",
    "State": "state",
    "Channel": "distribution_channel",
    "PremType": "premium_type",
    "InsideSuper": "inside_super",
}
LAPSE_COL = {"Death": "death_lapse_date", "CI": "ci_lapse_date",
             "TPD": "tpd_lapse_date", "IP": "ip_lapse_date"}
COV_COL = {"Death": "has_death", "CI": "has_ci", "TPD": "has_tpd", "IP": "has_ip"}
CLAIM_FILE = {"Death": "death_claims.csv", "CI": "ci_claims.csv",
              "TPD": "tpd_claims.csv", "IP": "ip_claims.csv"}


def band_expr(col: str) -> pl.Expr:
    expr = pl.lit("?")
    for lab, lo, hi in reversed(BANDS):
        expr = pl.when((pl.col(col) >= lo) & (pl.col(col) <= hi)).then(pl.lit(lab)).otherwise(expr)
    return expr


def dim_expr(col: str) -> pl.Expr:
    """Factor level as the dashboard labels it: text, inside-super written Yes/No as
    its frames publish it, and nulls reported as <Unmatched>."""
    expr = (pl.col(col).cast(pl.Utf8).replace_strict({"true": "Yes", "false": "No"})
            if col == "inside_super" else pl.col(col).cast(pl.Utf8))
    return expr.fill_null("<Unmatched>").alias(col)


# ── inputs ──────────────────────────────────────────────────────────────────

@functools.cache
def policies() -> pl.DataFrame:
    return pl.read_csv(DATA / "exposure.csv", try_parse_dates=True)


# A staged assumption patch: py_ae.staged sets this to replace keys of the Layer-B block for
# ONE in-memory run — the reader's own assumption files, priced through these same cards
# (owner 2026-12-20). It is unset the moment the comparison finishes; nothing writes to disk.
STAGED = None


def _block(a: dict) -> dict:
    """The assumption block as it stands for this process: shipped bytes, patched if staged."""
    if not STAGED:
        return a
    import copy
    b = copy.deepcopy(a)
    b.update(STAGED)
    return b


@functools.cache
def assumptions() -> dict:
    """The bundle's Layer-B assumption set: age tables (per 1,000), gender factors,
    occupation multipliers — the assumption curves this study prices expected from."""
    a = _block(metrics()["assumptions"]["actuarial_assumptions"])
    tables = {}
    for b in BENEFITS:
        pairs = sorted((int(k), float(v)) for k, v in a["expected_incidence_age_tables"][b].items())
        tables[b] = {
            "ages": [p[0] for p in pairs],
            "rates": [p[1] for p in pairs],
            "default": a["expected_incidence_default_rates"].get(b),
            "gender": float(a["gender_factors"].get(b, 1.0)),
            "occ": {occ: float((per or {}).get(b, 1.0)) for occ, per in a["occupation_multipliers"].items()},
        }
    return {"tables": tables, "calibrate_to_target": a.get("calibrate_to_target", True)}


@functools.cache
def rate_grid() -> pl.DataFrame:
    """Assumption priced to every (benefit, age 0..120, gender, occupation) the book can hold:
    rate per 1,000 = interp(age on the benefit table, clamped) x female factor x occupation
    multiplier — exactly how the dashboard prices each policy-year cell."""
    import numpy as np
    tbl = assumptions()["tables"]
    ages = pl.int_range(0, 121, dtype=pl.Int64).alias("age")
    occs = sorted(set(next(iter(tbl.values()))["occ"].keys()) | {"<Unmatched>"})
    frames = []
    for b in BENEFITS:
        t = tbl[b]
        interp = np.interp(np.arange(0, 121, dtype=float),
                           np.array(t["ages"], dtype=float), np.array(t["rates"], dtype=float))
        outside = (np.arange(121) < t["ages"][0]) | (np.arange(121) > t["ages"][-1])
        if t["default"] is not None:  # non-clamping benefits fall to their default outside
            interp = np.where(outside, float(t["default"]), interp)
        base = pl.DataFrame({"age": np.arange(0, 121, dtype=np.int64), "r": interp})
        for g, gf in (("Male", 1.0), ("Female", t["gender"])):
            for occ in occs:
                frames.append(base.with_columns(
                    pl.lit(b).alias("benefit"), pl.lit(g).alias("gender"), pl.lit(occ).alias("occ"),
                    (pl.col("r") * gf * t["occ"].get(occ, 1.0)).alias("rate_per_1000"),
                ).select("benefit", "age", "gender", "occ", "rate_per_1000"))
    return pl.concat(frames)


@functools.cache
def metrics() -> dict:
    return json.loads((DATA / "metadata.json").read_text())


@functools.cache
def claims() -> pl.DataFrame:
    frames = []
    for b in BENEFITS:
        c = pl.read_csv(DATA / CLAIM_FILE[b], try_parse_dates=True)
        c = c.rename({"claim_onset_date": "onset", "claim_outcome": "outcome",
                      "attained_age_at_onset": "age_at_onset"})
        if "specific_diagnosis" not in c.columns:
            c = c.with_columns(pl.lit("").alias("specific_diagnosis"))
        frames.append(c.select("policy_id", "onset", "age_at_onset", "gender",
                               "outcome", "specific_diagnosis").with_columns(pl.lit(b).alias("benefit")))
    return pl.concat(frames)


# ── steps, in dependency order ──────────────────────────────────────────────

@functools.cache
def strips() -> pl.DataFrame:
    """Long (policy, benefit, year, py) date-math exposure — the grid build_cells() builds."""
    pol = policies()
    frames = []
    for b in BENEFITS:
        lap = pl.col(LAPSE_COL[b])
        for y in YEARS:
            dec31 = pl.lit(datetime.date(y, 12, 31))
            jan1 = pl.lit(datetime.date(y, 1, 1))
            end = pl.when(lap.is_null()).then(pl.col("policy_expiry_date")).otherwise(
                pl.min_horizontal(pl.col("policy_expiry_date"), lap))
            hi = pl.min_horizontal(end, dec31)
            lo = pl.max_horizontal(pl.col("policy_issue_date"), jan1)
            overlap = ((hi - lo).dt.total_days() + 1).clip(lower_bound=0)
            py = (pl.when(pl.col(COV_COL[b]).cast(pl.Boolean)).then(overlap / 365.25).otherwise(0.0))
            frames.append(
                pol.select(
                    "policy_id", "date_of_birth", "gender",
                    *[dim_expr(c) for c in FACTOR_DIMS.values()],
                    pl.lit(b).alias("benefit"), pl.lit(y).alias("year"),
                    py.alias("py"),
                    # attained age struck at the calendar-year start, days // 365 — the
                    # dashboard's own rule, so a policy issued mid-year is not rated a
                    # year older than its peers
                    ((jan1 - pl.col("date_of_birth")).dt.total_days() // 365).alias("age"),
                )
            )
    return (pl.concat(frames).filter(pl.col("py") > 0)
            .rename({"occupation_class": "occ"})
            .with_columns(pl.col("occ").cast(pl.Utf8)))


@functools.cache
def exposure() -> pl.DataFrame:
    """The priced grid: every in-force policy-year cell with its assumption rate and expected."""
    return (strips()
            .join(rate_grid().select("benefit", "age", "gender", "occ", "rate_per_1000"),
                  on=["benefit", "age", "gender", "occ"], how="left")
            .with_columns((pl.col("py") * pl.col("rate_per_1000") / 1000.0).alias("expected")))


@functools.cache
def grid() -> pl.DataFrame:
    """exposure grid: person-years and expected by benefit x age x gender x year."""
    return (exposure().group_by(["benefit", "age", "gender", "year"], maintain_order=True)
            .agg(pl.col("py").sum(), pl.col("expected").sum())
            .sort(["benefit", "gender", "age", "year"]))


@functools.cache
def q_all() -> pl.DataFrame:
    """book-weighted realised Q per benefit: SUM(expected) / SUM(PY) — the realised
    assumption rate the whole book is priced at (a read-out, never an upward average)."""
    return (exposure().group_by("benefit", maintain_order=True)
            .agg((pl.col("expected").sum() / pl.col("py").sum()).alias("q_all")))


@functools.cache
def py_factor() -> pl.DataFrame:
    """PY and expected by (benefit, cut, level, year) — every cut at once, cell-priced."""
    s = exposure()
    gb = s.with_columns(band_expr("age").alias("band"))
    agg = [pl.col("py").sum(), pl.col("expected").sum()]
    py_frames = [
        gb.group_by(["benefit", "gender", "year"], maintain_order=True).agg(agg)
          .rename({"gender": "level"}).with_columns(pl.lit("Gender").alias("cut")),
        gb.group_by(["benefit", "band", "year"], maintain_order=True).agg(agg)
          .rename({"band": "level"}).with_columns(pl.lit("AgeBand").alias("cut")),
        gb.group_by(["benefit", "gender", "band", "year"], maintain_order=True).agg(agg)
          .with_columns((pl.col("gender") + pl.lit("|") + pl.col("band")).alias("level"))
          .with_columns(pl.lit("GenderBand").alias("cut")),
        gb.group_by(["benefit", "year"], maintain_order=True).agg(agg)
          .with_columns(pl.col("year").cast(pl.Utf8).alias("level"))
          .with_columns(pl.lit("CalendarYear").alias("cut")),
    ]
    for cut, col in FACTOR_DIMS.items():
        src = s if col != "OccClass" else s  # occ was renamed; FACTOR_DIMS values stay source names
        col_use = "occ" if col == "occupation_class" else col
        py_frames.append(
            src.group_by(["benefit", col_use, "year"], maintain_order=True).agg(agg)
              .rename({col_use: "level"}).with_columns(pl.lit(cut).alias("cut"))
        )
    cols6 = ["benefit", "cut", "level", "year", "py", "expected"]
    return pl.concat([f.select(cols6).with_columns(pl.col("level").cast(pl.Utf8))
                      for f in py_frames])


@functools.cache
def claims_window() -> pl.DataFrame:
    """claims whose onset year falls in the window and whose policy held the cover in
    force that year — the dashboard's cell match; anything else is unmatched, reported."""
    cl = claims().with_columns(pl.col("onset").dt.year().alias("year"))
    cells = exposure().select("policy_id", "benefit", "year").unique()
    # polars returns join rows in whatever order the parallel build produced — the full
    # column sort makes the frame a function of the bytes, not of thread timing
    # (2026-12-28: claims previews shuffled rows between two exports of identical inputs).
    return cl.join(cells, on=["policy_id", "benefit", "year"], how="inner").sort(cl.columns)


@functools.cache
def unmatched() -> dict:
    """claims counted out by the cell match — published, never hidden (EID's UnmatchedClaims)."""
    have = set(zip(claims_window()["policy_id"], claims_window()["benefit"],
                   claims_window()["year"]))
    cl = claims().with_columns(pl.col("onset").dt.year().alias("year"))
    out = {}
    for b in BENEFITS:
        cb = cl.filter(pl.col("benefit") == b)
        out[b] = sum(1 for p, y in zip(cb["policy_id"], cb["year"]) if (p, b, y) not in have)
    return out


@functools.cache
def claims_factor() -> pl.DataFrame:
    """Actual claim counts by (benefit, cut, level, year) — grouped at the claim's
    CELL attributes (the dashboard's rule: a claim lives in its policy-year cell, so
    its age is the cell's start-of-year age, never its own onset age)."""
    pol = policies().select("policy_id", "gender",
                            *[dim_expr(c) for c in FACTOR_DIMS.values()])
    cell_age = (exposure().select("policy_id", "benefit", "year", "age").unique())
    cl = (claims_window().join(pol, on="policy_id", how="left")
          .join(cell_age, on=["policy_id", "benefit", "year"], how="left")
          .with_columns(band_expr("age").alias("band")))
    act_frames = [
        cl.group_by(["benefit", "year", "gender"], maintain_order=True).agg(pl.len().alias("actual"))
          .rename({"gender": "level"}).with_columns(pl.lit("Gender").alias("cut")),
        cl.group_by(["benefit", "year", "band"], maintain_order=True).agg(pl.len().alias("actual"))
          .rename({"band": "level"}).with_columns(pl.lit("AgeBand").alias("cut")),
        cl.group_by(["benefit", "year"], maintain_order=True).agg(pl.len().alias("actual"))
          .with_columns(pl.col("year").cast(pl.Utf8).alias("level"), pl.lit("CalendarYear").alias("cut")),
    ]
    clgb = cl.with_columns((pl.col("gender") + pl.lit("|") + pl.col("band")).alias("level"))
    act_frames.append(clgb.group_by(["benefit", "year", "level"], maintain_order=True).agg(pl.len().alias("actual"))
                      .with_columns(pl.lit("GenderBand").alias("cut")))
    for cut, col in FACTOR_DIMS.items():
        act_frames.append(
            cl.group_by(["benefit", "year", col], maintain_order=True).agg(pl.len().alias("actual"))
              .rename({col: "level"}).with_columns(pl.lit(cut).alias("cut"))
        )
    cols4 = ["benefit", "cut", "level", "year", "actual"]
    return pl.concat([f.select(cols4).with_columns(pl.col("level").cast(pl.Utf8)) for f in act_frames])


@functools.cache
def results() -> pl.DataFrame:
    """year-level results: cell-priced expected vs actual; A/E where Expected > 0."""
    return (py_factor().join(claims_factor(), on=["benefit", "cut", "level", "year"], how="full")
            .with_columns(pl.col("py").fill_null(0.0), pl.col("expected").fill_null(0.0),
                          pl.col("actual").fill_null(0))
            .with_columns(pl.when(pl.col("expected") > 0).then(pl.col("actual") / pl.col("expected"))
                          .alias("ae")))


@functools.cache
def pooled() -> pl.DataFrame:
    """the pooled answer grid — one row per (benefit, cut, level), the answer unit."""
    res = results()
    return (res.group_by(["benefit", "cut", "level"], maintain_order=True)
            .agg(pl.col("py").sum(), pl.col("actual").sum(), pl.col("expected").sum())
            .with_columns(pl.when(pl.col("expected") > 0)
                          .then(pl.col("actual") / pl.col("expected")).alias("ae"))
            .sort(["benefit", "cut", "level"]))


CUT_LABELS = {"AgeBand": "Age band", "CalendarYear": "Claim year", "Channel": "Distribution channel",
                "Gender": "Gender", "GenderBand": "Gender × age", "InsideSuper": "Inside super",
                "OccClass": "Occupation class", "PremType": "Premium type", "Smoker": "Smoker status",
                "State": "State"}


def cut_labels() -> dict:
    """What a reader calls each pooled cut — the pooled grid keeps the cube's own keys,
    this is the printed word, and it lives here rather than in a component."""
    return dict(CUT_LABELS)


@functools.cache
def term_year() -> pl.DataFrame:
    """A/E of the IP Termination line by claim year, in by_year's own columns so one
    frame reads the four benefits and the termination line with the same code. The
    line is rebuilt from the Layer B recovery frames the screen pockets it on
    (py_ae/frames2) — the same parity-checked monthly rebuild behind D-035."""
    from py_ae import frames2
    rf = frames2.recovery_frames()["recovery_by_year"].sort("Year")
    return pl.DataFrame({
        "benefit": rf["Benefit"], "year": rf["Year"].cast(pl.Utf8), "py": rf["PersonYears"],
        "actual": rf["ClaimCount"].cast(pl.Float64), "expected": rf["ExpectedClaims"],
        "ae": rf["AERatio"]})


@functools.cache
def term_factor() -> pl.DataFrame:
    """A/E of the IP Termination line by each policy dimension and diagnosis, in
    pooled's columns — the deeper rows of a termination card have the same shape as
    a benefit's, so the frame branches on data, never on layout code."""
    from py_ae import frames2
    rf = frames2.recovery_frames()["recovery_by_factor"].sort(["Dimension", "Level"])
    return pl.DataFrame({
        "benefit": rf["Benefit"], "cut": rf["Dimension"], "level": rf["Level"],
        "py": rf["PersonYears"], "actual": rf["ClaimCount"].cast(pl.Float64),
        "expected": rf["ExpectedClaims"], "ae": rf["AERatio"]})


def _layer_b() -> dict:
    """The bundle’s actuarial_assumptions block, read once — the expected side’s inputs."""
    return _block(json.loads((DATA / "metadata.json").read_text())["assumptions"]["actuarial_assumptions"])


@functools.cache
def assump_incidence() -> pl.DataFrame:
    """The Layer-B incidence table as stored: expected claims per 1,000 person-years at each
    table age, one column per benefit — the cell every expected figure on this study prices from."""
    tab = _layer_b()["expected_incidence_age_tables"]
    ages = sorted({int(a) for v in tab.values() for a in v})
    rows = [{"age": str(a), **{b: (f"{float(tab[b][str(a)]):.4f}" if str(a) in tab[b] else "—")
                               for b in ("Death", "CI", "TPD", "IP")}} for a in ages]
    return pl.DataFrame(rows)


@functools.cache
def assump_multipliers() -> pl.DataFrame:
    """What the age rates get multiplied by — the gender factor, the seven occupation
    multipliers — and the fallback a life outside the table ages falls back on."""
    aa = _layer_b()
    g = aa["gender_factors"]
    rows = [{"factor": "Gender — female (male is the 1.00 base)",
             **{b: f"{g[b]:.2f}" for b in ("Death", "CI", "TPD", "IP")}}]
    for occ, m in aa["occupation_multipliers"].items():
        rows.append({"factor": f"Occupation — {occ}",
                     **{b: f"{m[b]:.2f}" for b in ("Death", "CI", "TPD", "IP")}})
    d = aa["expected_incidence_default_rates"]
    rows.append({"factor": "Outside the table ages — fallback rate per 1,000",
                 "Death": "interpolated in table, clamped at the ends",
                 "CI": f"{d['CI']:.4f}", "TPD": f"{d['TPD']:.4f}", "IP": f"{d['IP']:.4f}"})
    return pl.DataFrame(rows)


@functools.cache
def assump_recovery() -> pl.DataFrame:
    """The assumed monthly recovery probability behind IP termination, per diagnosis — the
    whole curve lives in the bundle; this writes it down at every twelfth month so it reads."""
    curves = _layer_b()["assumed_recovery_curves"]["IP"]
    rows = []
    for diag, arr in curves.items():
        idx = list(range(0, len(arr), 12))
        if idx[-1] != len(arr) - 1:
            idx.append(len(arr) - 1)
        rows.extend({"diagnosis": diag, "month": str(i + 1), "rate": f"{arr[i]:.5f}"} for i in idx)
    return pl.DataFrame(rows)


def calibrate_to_target() -> bool:
    """Whether expected totals were anchored onto claim targets by a scalar after pricing."""
    return bool(_layer_b().get("calibrate_to_target", False))


@functools.cache
def by_year() -> pl.DataFrame:
    # one partition only — summing every cut would count the book once per cut
    res = results().filter(pl.col("cut") == "CalendarYear")
    return (res.group_by(["benefit", "year"], maintain_order=True)
            .agg(pl.col("py").sum(), pl.col("actual").sum(), pl.col("expected").sum())
            .with_columns(pl.when(pl.col("expected") > 0)
                          .then(pl.col("actual") / pl.col("expected")).alias("ae"))
            .sort(["benefit", "year"]))


@functools.cache
def spine() -> pl.DataFrame:
    """the χ² spine: every (benefit, age, gender, occupation, year) cell with its PY,
    expected and actual — the finest grain the dashboard tests the book at."""
    cells = (exposure().group_by(["benefit", "age", "gender", "occ", "year"], maintain_order=True)
             .agg(pl.col("py").sum(), pl.col("expected").sum()))
    cell_key = exposure().select("policy_id", "benefit", "year", "age", "gender", "occ").unique()
    acts = (claims_window().join(cell_key, on=["policy_id", "benefit", "year"], how="inner")
            .group_by(["benefit", "age", "gender", "occ", "year"], maintain_order=True)
            .agg(pl.len().alias("actual")))
    return (cells.join(acts, on=["benefit", "age", "gender", "occ", "year"], how="left")
            .with_columns(pl.col("actual").fill_null(0))
            .sort(["benefit", "year", "age", "gender", "occ"]))


# how the dashboard labels each rate dimension in its published frames
DIM_LABEL = {"Gender": "Gender", "OccClass": "Occupation Class", "Smoker": "Smoker Status",
             "State": "State", "Channel": "Distribution Channel", "PremType": "Premium Type",
             "InsideSuper": "Inside Super"}
FULL_CREDIBILITY = 1082.41  # (1.96/0.05)² claims for full credibility


@functools.cache
def credibility() -> pl.DataFrame:
    """credibility rows over the seven rate dimensions: Z = min(claims/1082.41, 1),
    Weighted A/E = Z·A/E + (1−Z) — the full-credibility blend, computed here."""
    r = (results().filter(pl.col("cut").is_in(list(DIM_LABEL)))
         .with_columns(
             (pl.col("actual") / FULL_CREDIBILITY).clip(upper_bound=1.0).alias("z"),
             (pl.when(pl.col("expected") > 0).then(pl.col("actual") / pl.col("expected"))
              .alias("ae_v"))))
    return (r.with_columns((pl.col("z") * pl.col("ae_v") + (1.0 - pl.col("z"))).alias("wae"))
            .select("benefit", "cut", "level", "year", "py", "actual", "expected",
                    "ae_v", "z", "wae"))


# ── answers ─────────────────────────────────────────────────────────────────

@functools.cache
def audit() -> dict:
    """the study's answer proof: the internal audit battery (py_ae/audit.py).

    The standalone law (owner 2026-12-30): inputs + assumptions in, every answer out,
    and the proof is internal — claims counted once, totals cross-footed both ways,
    expected claims repriced by a second independent path, two statistical methods
    forced to agree, and a byte-identical second pass. A miss raises and names the
    cells; a run never quietly exports. No external answer key is read, was ever read.
    """
    from . import audit as _audit
    return _audit.run()



@functools.cache
def headline() -> dict:
    by = by_year()
    act = int(by["actual"].sum())
    exp = float(by["expected"].sum())
    py = float(by["py"].sum())
    return {"window": f"{YEARS[0]}–{YEARS[-1]}", "benefits": BENEFITS,
            "claims": act, "expected": round(exp, 1), "py": round(py, 1),
            "ae": round(act / exp, 4)}


@functools.cache
def benefit_table() -> list[dict]:
    p = pooled().filter(pl.col("cut") == "Gender")
    out = []
    for b in BENEFITS:
        rows = p.filter(pl.col("benefit") == b)
        act, exp, py = int(rows["actual"].sum()), float(rows["expected"].sum()), float(rows["py"].sum())
        out.append({"benefit": b, "py": round(py, 1), "actual": act,
                    "expected": round(exp, 1), "ae": round(act / exp, 4) if exp else None})
    return out


# ── gate witness ────────────────────────────────────────────────────────────

def invariant_values() -> dict:
    """The fresh numeric figures the definition gate re-checks its numeric rules against.

    Recomputed here, from the input files, not read from any export — so a rule checked
    against these is a witness in its own right, not the export agreeing with itself
    (D-875). The study names where they live by declaring `invariant_values` on its study
    card; the kernel gate imports this module and calls this function.
    """
    return {
        "py_values": [float(v) for v in grid()["py"].head(5000)],
        "q_values": [float(v) for v in q_all()["q_all"]],
        "expected_values": [float(v) for v in results()["expected"].head(5000)],
        "ae_values": [float(v) for v in pooled()["ae"].drop_nulls()],
    }


def screen() -> list[dict]:
    """The statistical screen as one card answer: every finding the eleven detectors
    raise on this book, after the ownership and materiality layers have spoken.

    This is the whole-book inference the dashboard publishes — rebuilt here through
    the same card kernel as every other number, so each finding is an engine output
    with a card behind it, not a report the app echoes.
    """
    from py_ae.screen import Screen, run
    return [f.to_dict() for f in run(Screen())]


def recommend() -> dict:
    """The LLM recommendation step as one card answer: the model's reading of the
    screen's findings, read back from the bytes the generator pinned for this build —
    the card never touches the network (confinement); the transport lives in
    scripts/recommend_generate.py."""
    from py_ae.recommend import render
    return render()


def recommend_blocks(r: dict) -> list:
    """The Recommendation frame's block bytes, hopped through steps so cards stay
    within the libraries they declare."""
    from py_ae.recommend import frame_blocks
    return frame_blocks(r)
