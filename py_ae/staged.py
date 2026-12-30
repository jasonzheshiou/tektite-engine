"""A staged assumption run: the reader's own assumption files repriced through THIS study's
own cards. No second implementation — the shipped chain (assumptions → rate_grid → exposure
→ results → by_year, and frames2 for termination) runs again with the input block patched
in memory, exactly as it ran at export. Files override row by row; nothing they do not
name stays exactly as shipped. The data of record is never touched: bytes live here only,
for one run, and the baseline patch comes off the moment the figures are compared.
(owner 2026-12-20: the six assumption inputs and the Layer-B block all accept a file.)"""
from __future__ import annotations

import base64
import copy
import csv
import functools
import time

from . import steps

# the ids this study's Run frame may hand over — the input cards' own ids
ROLES = ("assump_incidence", "assump_gender", "assump_occupation", "assump_defaults",
         "assump_recovery", "assump_calibration", "assumptions")

BENEFITS = ("Death", "CI", "TPD", "IP")


class Refused(ValueError):
    """A staged file the engine will not price with — the message is for the reader."""


def _table(text: str, name: str) -> list[dict]:
    """Parse a small csv/tsv into dicts keyed by a folded header — the same folding the
    Run frame's own probe uses, so a download re-uploads clean."""
    txt = text.lstrip("\ufeff")
    lines = [ln for ln in txt.splitlines() if ln.strip()]
    if len(lines) < 2:
        raise Refused(f"«{name}» has no rows in it — header alone is nothing to price from")
    sep = "\t" if "\t" in lines[0] else ","
    rows = list(csv.reader(lines, delimiter=sep))
    head = [h.strip().lower().replace(" ", "_") for h in rows[0]]
    return [dict(zip(head, (c.strip() for c in r))) for r in rows[1:]]


def _num(v, where: str, name: str) -> float:
    try:
        return float(v.replace(",", ""))
    except (ValueError, AttributeError):
        raise Refused(f"«{name}» has «{v}» in {where} — the engine reads plain decimals there") from None


def _base():
    """The shipped assumption block as the engine itself reads it — the merge base."""
    t = steps.assumptions()["tables"]
    inc = {b: {str(a): r for a, r in zip(t[b]["ages"], t[b]["rates"])} for b in t}
    gen = {b: t[b]["gender"] for b in t}
    occ: dict = {}
    for b in t:
        for o, v in t[b]["occ"].items():
            occ.setdefault(o, {})[b] = v
    defs = {b: t[b]["default"] for b in t}
    curves = copy.deepcopy(steps._layer_b()["assumed_recovery_curves"]["IP"])
    return inc, gen, occ, defs, curves


def _occ_key(v: str) -> str:
    v = v.strip()
    for sep in ("\u2014", "-"):
        if sep in v:
            v = v.split(sep, 1)[1]
    return v.strip()


def parse(role: str, data: bytes, name: str):
    """One staged file -> (patch keys, reader-facing verdict). Raises Refused plainly."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Refused(f"«{name}» is not a text file — a csv of the table is what goes here") from None
    rows = _table(text, name)
    inc, gen, occ, defs, curves = _base()

    if role == "assump_incidence":
        need = ["age", *BENEFITS]
        merged = copy.deepcopy(inc)
        n = 0
        for r in rows:
            try:
                age = str(int(float(r.get("age", ""))))
            except ValueError:
                raise Refused(f"«{name}» row «{r.get('age', '')}» is not an attained age") from None
            for b in BENEFITS:
                v = (r.get(b.lower()) or "").strip()
                if v in ("", "\u2014", "-"):
                    continue
                merged.setdefault(b, {})[age] = _num(v, f"column {b}", name)
                n += 1
        return ({"expected_incidence_age_tables": merged},
                f"{len(rows)} table ages read from \u00ab{name}\u00bb \u2014 {n} rates now stand in for "
                "the shipped curve at the ages your file names; the rest is as shipped")

    if role == "assumptions":
        merged = copy.deepcopy(inc)
        n = 0
        for r in rows:
            try:
                age = str(int(float(r.get("age", ""))))
            except ValueError:
                raise Refused(f"«{name}» row \u00ab{r.get('age', '')}\u00bb is not an attained age") from None
            v = (r.get("rate_per_1000") or "").strip()
            if v in ("", "\u2014", "-"):
                continue
            merged["Death"][age] = _num(v, "rate per 1,000", name)
            n += 1
        return ({"expected_incidence_age_tables": merged},
                f"{len(rows)} published points read from \u00ab{name}\u00bb \u2014 the Death age curve now "
                "carries your {0} rates; CI, TPD and IP keep the shipped curves".format(n))

    if role == "assump_gender":
        g = copy.deepcopy(gen)
        for r in rows:
            b = (r.get("benefit") or "").strip()
            if b not in g:
                raise Refused(f"«{name}» names benefit \u00ab{b}\u00bb \u2014 this study prices {', '.join(BENEFITS)}")
            g[b] = _num(r.get("factor", ""), "column factor", name)
        return ({"gender_factors": g},
                f"female factors repriced for {', '.join(sorted({(r.get('benefit') or '').strip() for r in rows}))} \u2014 male stays the 1.00 base")

    if role == "assump_occupation":
        o = copy.deepcopy(occ)
        for r in rows:
            klass = _occ_key(r.get("class") or r.get("factor") or "")
            if not klass:
                raise Refused(f"«{name}» has a row with no occupation class in it")
            slot = o.setdefault(klass, {})
            for b in BENEFITS:
                v = (r.get(b.lower()) or "").strip()
                if v in ("", "\u2014", "-"):
                    continue
                slot[b] = _num(v, f"column {b}", name)
        return ({"occupation_multipliers": o},
                f"{len(rows)} occupation classes repriced from \u00ab{name}\u00bb \u2014 every life is multiplied by its class from here")

    if role == "assump_defaults":
        d = copy.deepcopy(defs)
        for r in rows:
            b = (r.get("benefit") or "").strip()
            if b not in d:
                raise Refused(f"«{name}» names benefit \u00ab{b}\u00bb \u2014 this study prices {', '.join(BENEFITS)}")
            v = (r.get("default_rate") or "").strip()
            if v in ("", "\u2014", "-") or v.lower().startswith("interp"):
                d[b] = None
            else:
                d[b] = _num(v, "column default rate", name)
        named = sum(1 for v in d.values() if v is not None)
        return ({"expected_incidence_default_rates": d},
                f"the out-of-range rule now holds a fallback rate for {named} of {len(d)} benefits \u2014 the rest interpolate and clamp inside the table")

    if role == "assump_recovery":
        c = copy.deepcopy(curves)
        n = 0
        for r in rows:
            dia = (r.get("diagnosis") or "").strip()
            if dia not in c:
                c[dia] = [0.0] * len(next(iter(curves.values())))
            m = r.get("month", "")
            try:
                mi = int(float(m))
            except ValueError:
                raise Refused(f"«{name}» row \u00ab{dia} / {m}\u00bb \u2014 month must be a whole number, 1 first") from None
            if not 1 <= mi <= len(c[dia]):
                raise Refused(f"«{name}» row \u00ab{dia} / {mi}\u00bb is outside months 1\u2013{len(c[dia])}")
            c[dia][mi - 1] = _num(r.get("rate", ""), "column rate", name)
            n += 1
        return ({"assumed_recovery_curves": {"IP": c}},
                f"{n} month-cells of the recovery curves restated from \u00ab{name}\u00bb \u2014 "
                f"{len(c)} diagnoses; the termination expected reprices from these months")

    if role == "assump_calibration":
        first = rows[0]
        flag = str(next(iter(first.values()), "")).strip().lower().startswith("true")
        return ({"calibrate_to_target": flag},
                "the flag now reads " + ("true" if flag else "false")
                + " \u2014 this build prices from the tables as stored, so the flag alone moves no figure; "
                "change the rates themselves and it says what the scalar would have meant")

    raise Refused(f"unknown input \u00ab{role}\u00bb \u2014 this study reads: {', '.join(ROLES)}")


def _clear_caches():
    import py_ae.frames2 as frames2
    for m in (steps, frames2):
        for v in vars(m).values():
            if isinstance(v, functools._lru_cache_wrapper):
                v.cache_clear()


def _disp(x) -> str:
    return "n/a" if x is None else f"{float(x):.4f}"


def _moved(base_df, new_df, key: list[str], what: str):
    out = []
    b = {tuple(r[k] for k in key): r["ae"] for r in base_df.to_dicts()}
    for r in new_df.to_dicts():
        k = tuple(r[k] for k in key)
        if k not in b:
            continue
        old, new = b[k], r["ae"]
        if old is None and new is None:
            continue
        if _disp(old) != _disp(new):
            out.append({"k": " \u00b7 ".join(str(x) for x in k) + f" {what}",
                        "pinned": _disp(old), "staged": _disp(new)})
    return out


def pinned_run() -> dict:
    """The shipped build's own engine answer: py_ae runs its internal audit on the
    pinned bytes — every figure proved twice, inside this repo — in the same shape a
    staged run returns. The app asks for this when nothing was swapped (GET
    run_pipeline); it is the study's battery, never another study's."""
    t0 = time.time()
    from . import verify
    cs = verify.run_checks()
    checks = [{"k": c.k, "t": c.t, "ok": bool(c.ok), "stage": c.stage} for c in cs]
    passed = sum(1 for c in checks if c["ok"])
    # The record stamp and the sign-off guard read checksPassed/checksTotal/period and the
    # file list the run read (legacy wire shape the whole record path is built on — the old
    # companion supplied them; the local engine must answer in the same contract or a
    # signed run cannot be published). inputs/files name the bytes THIS battery read.
    try:
        period = steps.headline().get("window") or "?"
    except Exception:
        period = "?"
    read_files = [{"name": p.name, "bytes": p.stat().st_size, "source": "pinned release"}
                  for p in sorted(steps.DATA.iterdir()) if p.is_file()]
    return {
        "checks": checks,
        "passed": passed,
        "checksPassed": passed,
        "total": len(checks),
        "checksTotal": len(checks),
        "staged": False,
        "period": period,
        "against": "this build's own bytes — every figure proved twice, internally",
        "inputs": read_files, "files": read_files, "moved": [],
        "runAt": int(time.time() * 1000),
        "seconds": round(time.time() - t0, 1),
    }


def staged_run(files: dict) -> dict:
    """files: {role: {name, sha256, data_b64}} — every role is one of ROLES.
    Returns the shape the Run frame and the record already know: checks, against,
    inputs, moved, passed/total."""
    if not isinstance(files, dict) or not files:
        raise Refused("post the staged files as {role: {name, sha256, data_b64}} \u2014 nothing to run on")
    t0 = time.time()
    checks, inputs, merged = [], [], {}
    for role, p in files.items():
        if role not in ROLES:
            raise Refused(f"unknown input \u00ab{role}\u00bb \u2014 this study reads: {', '.join(ROLES)}")
        name = str((p or {}).get("name") or role)
        raw = base64.b64decode(str((p or {}).get("data_b64") or ""))
        if not raw:
            raise Refused(f"the {role} file \u00ab{name}\u00bb arrived with no bytes in it")
        patch, verdict = parse(role, raw, name)
        merged.update(patch)
        sha256 = str((p or {}).get("sha256") or "?")
        inputs.append({"name": name, "sha256": sha256,
                       "source": f"staged \u00b7 {role} \u00b7 sha {sha256[:10]}"})
        checks.append({"k": f"staged \u00b7 {role}", "t": verdict, "ok": True, "stage": "assumption"})

    checks.insert(0, {"k": "staged \u00b7 receipt",
                      "t": f"{len(files)} file{'' if len(files) == 1 else 's'} hashed and read; the shipped block on disk was not touched \u2014 the patch lives only in this run",
                      "ok": True, "stage": "input"})

    base_year, base_term = steps.by_year(), steps.term_year()
    steps.STAGED = merged
    _clear_caches()
    try:
        new_year, new_term = steps.by_year(), steps.term_year()
    finally:
        steps.STAGED = None
        _clear_caches()

    moved = (_moved(base_year, new_year, ["benefit", "year"], "A/E")
             + _moved(base_term, new_term, ["benefit", "year"], "termination A/E"))
    cells = len(base_year) + len(base_term)
    shown = moved[:60]
    checks.append({"k": "staged \u00b7 reprice",
                   "t": f"the book repriced through the study's own cards \u2014 "
                        + (f"{len(moved)} of {cells} published A/E figures moved beyond display rounding"
                           if moved else f"none of the {cells} published A/E figures moved \u2014 your file restates what this build already ships"),
                   "ok": True, "stage": "calculation"})
    if len(moved) > len(shown):
        shown.append({"k": f"\u2026 {len(moved) - len(shown)} more figures moved", "pinned": "\u2014", "staged": "\u2014"})
    try:
        period = steps.headline().get("window") or "?"
    except Exception:
        period = "?"
    return {
        "checks": checks,
        "passed": sum(1 for c in checks if c["ok"]),
        "checksPassed": sum(1 for c in checks if c["ok"]),
        "total": len(checks),
        "checksTotal": len(checks),
        "staged": True,
        "period": period,
        "against": "the assumption block this build ships",
        "inputs": inputs, "files": inputs,
        "moved": shown,
        "runAt": int(time.time() * 1000),
        "seconds": round(time.time() - t0, 1),
    }
