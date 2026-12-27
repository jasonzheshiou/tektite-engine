"""run_checks.py — the pipeline's own self-checks, run when a reader presses Run.

These are the checks that do NOT depend on the Excel baseline: they inspect the
release files themselves, the one assumption, and the workbook the run writes.
The Excel tie-out (`from_abs.check`) stays where it is — it only applies to the
shipped reference build, and nothing here pretends otherwise.

    .venv/bin/python -m py_mortality.run_checks          # print the verdict
    from py_mortality import run_checks; run_checks.run() # returns the record

Every check returns {k, ok, t, stage} where stage is input | assumption |
calculation | output, so the UI can group them the way the pipeline runs them.

`run()` also takes supplied bytes — see `run(write=..., staged=...)` below. A
staged run reads ITS OWN files out of a temporary folder and never writes inside
data/abs or data/runs; with no `staged` argument it behaves exactly as it always
has (pinned release on disk, workbook into data/runs).
"""
from __future__ import annotations

def plain_error(e) -> str:
    """A reader's mistake, in the reader's own words - never a python class name.

    An exception label is not a diagnosis: 'BadZipFile' tells someone holding notes.xlsx
    nothing about what to change, and it is the kind of internal vocabulary this app
    keeps out of every frame a reader looks at.
    """
    name = type(e).__name__
    msg = str(e).strip()
    if name == "BadZipFile" or "not a zip file" in msg:
        return ("this file is not an Excel workbook (.xlsx) - it looks like a text file with a "
                "workbook name, or a download that stopped partway")
    if name in ("EmptyDataError", "ParserError", "UnicodeDecodeError", "XMLSyntaxError"):
        return "this file could not be read as a table - check it is a real CSV or workbook"
    if name == "KeyError" and "worksheet" in msg.lower():
        return ("this workbook is missing a sheet this study reads - it is not a release workbook "
                "of the shape the engine expects")
    if name in ("FileNotFoundError", "PermissionError", "IsADirectoryError", "NotADirectoryError"):
        return f"this file could not be opened - {msg}"
    return msg or "this file could not be read"


import csv
import hashlib
import io
import json
import re
import shutil
import tempfile
from datetime import datetime, timezone, date as _date
from pathlib import Path

import openpyxl

from . import from_abs, run_workbook

def period_words(period) -> str:
    """A release key like "jan-aug-2026" is a store key, not a reader's words.

    Renders it the way the app does ("Jan – Aug 2026") so an engine sentence and the
    frame quoting it never show two spellings of one period. Anything it cannot
    parse is handed back unchanged - a check message never invents a period.
    """
    s = str(period or "").strip()
    parts = s.replace("\u2013", "-").replace("\u2014", "-").split("-")
    if len(parts) == 3 and all(x.isalpha() for x in parts[:2]) and parts[2].isdigit():
        return " \u2013 ".join([parts[0].capitalize(), parts[1].capitalize()]) + " " + parts[2]
    if len(parts) == 2 and parts[0].isalpha() and parts[1].isdigit():
        return parts[0].capitalize() + " " + parts[1]
    return s


ROOT = Path(__file__).resolve().parents[1]
ABS = ROOT / "data" / "abs"
BUNDLE = ROOT / "react_port" / "sample" / "bundle.json"
RUNS = ROOT / "data" / "runs"
# Roles the app stages files under (control.abs_inputs ids + the assumption id).
ROLE_TABLES = {"abs_dash_weekly": "Weekly Dashboard", "abs_dash_monthly": "Monthly Dashboard",
               "abs_weekly_hist": "Deaths by week", "abs_monthly_hist": "Deaths by month"}
ASSUMPTION_ROLES = ("ext_ctx", "assumption")
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
SEXES = {"Males", "Females", "Persons"}
AGE_RE = re.compile(r"^(\d+-\d+|\d+ and over)$")


def rank(period: str) -> tuple:
    """Order release periods: jan-aug-2026 sorts after jan-dec-2025."""
    _, mon, year = period.split("-")
    return (int(year), MONTHS.index(mon) if mon in MONTHS else -1)


def newest_release() -> Path:
    dirs = [p for p in ABS.glob("*") if (p / "manifest.json").exists()]
    if not dirs:
        raise RuntimeError("no pinned ABS release — run scripts/abs_fetch.py first")
    return max(dirs, key=lambda p: rank(p.name))


def kind(name: str) -> str:
    """A row is named for what it is, never for the period it covers."""
    n = name.replace("Provisional Mortality Statistics, ", "").replace(".xlsx", "")
    k = n.lower()
    if "weekly dashboard" in k:
        return "Weekly Dashboard"
    if "monthly dashboard" in k:
        return "Monthly Dashboard"
    if k.startswith("deaths by week"):
        return "Deaths by week of occurrence"
    if k.startswith("deaths by month"):
        return "Deaths by month of occurrence"
    return n


def sha(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def parse_release(release: Path) -> dict:
    """Read every cell the release publishes, once, so all checks share one parse.

    A file that cannot be parsed does not abort the run: it comes back with 0 cells
    and an `error` note, so the input checks fail on it and say why.
    """
    man = json.loads((release / "manifest.json").read_text())
    out = {"period": man["period"], "release": man["release"], "fetched": man["fetched_utc"],
           "dir": release, "files": []}
    for f in man["files"]:
        p = release / f["name"]
        row = {"name": f["name"], "bytes": f["bytes"], "sha_manifest": f["sha256"], "sha_now": sha(p),
               "staged": bool(f.get("staged")), "supplied": f.get("supplied"),
               "cells": 0, "columns": [], "sexes": set(), "ages": set(), "min": None, "neg": 0, "empty_cols": []}
        try:
            _parse_file(row, p)
        except Exception as e:
            row["error"] = plain_error(e)
        row["sexes"] = sorted(row["sexes"]) if isinstance(row["sexes"], set) else row["sexes"]
        row["ages"] = sorted(row["ages"]) if isinstance(row["ages"], set) else row["ages"]
        out["files"].append(row)
    # A run on bytes the reader supplied is still filed under the pinned manifest, so the record says
    # both honestly: the pin the checks ran against, and the release the supplied names actually name
    # (round 159: a jan-nov-2025 upload stamped jan-aug-2026 and nothing said so).
    yours = [r.get("supplied") or r["name"] for r in out["files"] if r.get("staged")]
    out["bytesFrom"] = yours
    named = {m.group(1) for r in out["files"] if r.get("staged")
             for m in [re.search(r"(?i)(jan\s*-\s*\w+\s+\d{4})", r.get("supplied") or r["name"])] if m}
    out["bytesPeriod"] = sorted(named)[0] if len(named) == 1 else None
    return out


def _parse_file(row: dict, p: Path) -> None:
    """Fill one manifest row with what the file actually holds (raises if unreadable).

    A reader renames files. Which table a file is gets decided from its name
    case-insensitively, so «weekly_dashboard_renamed.xlsx» is still the weekly table."""
    key = row["name"].lower()
    if "dashboard" in key:
        table = "Table 1.1" if "weekly" in key else "Table 2.1"
        cubes, probe = from_abs.dash_cube(p, table)
        year = sorted(cubes)[-1]
        cells = cubes[year]
        row["cells"] = len(cells)
        row["year"] = year
        row["columns"] = sorted({k[2] for k in cells})
        # The workbook's own header row is what was published; a column with no deaths in it is
        # still a published column, and a date printed twice is not one column that got skipped.
        try:
            hdr = list(openpyxl.load_workbook(p, read_only=True, data_only=True)[table].iter_rows(values_only=True))[probe]
            published = [str(v)[:10] for j, v in enumerate(hdr)
                         if j >= 2 and v is not None and _is_period(str(v)[:10])]
        except Exception:
            published = []
        row["published"] = sorted(set(published))
        row["published_dupes"] = sorted({c for c in published if published.count(c) > 1})
        have = {k[2] for k in cells}
        ordered = order_periods(sorted(set(published)))
        last_i = max((i for i, c in enumerate(ordered) if c in have), default=None)
        row["blank_cols"] = [c for i, c in enumerate(ordered) if c not in have and last_i is not None and i < last_i]
        row["ahead_cols"] = [c for i, c in enumerate(ordered) if c not in have and last_i is not None and i > last_i]
        wp: dict = {}
        for (sex, _age, col), v in cells.items():
            if sex == "Persons":
                wp[col] = wp.get(col, 0) + v
        row["week_persons"] = wp
        if "weekly" in key:                                   # columns are ISO week-ending dates
            days = sorted({_date.fromisoformat(c) for c in row["columns"]
                           if re.fullmatch(r"\d{4}-\d\d-\d\d", c)})
            row["week_span"] = [days[0].isoformat(), days[-1].isoformat()] if days else []
            row["week_gaps"] = [f"{a.isoformat()} → {b.isoformat()}" for a, b in zip(days, days[1:])
                                if (b - a).days != 7]
        else:                    # columns are month names, alphabetised; MONTHS holds 3-letter codes
            found = sorted((c for c in row["columns"] if c.lower()[:3] in MONTHS),
                           key=lambda c: MONTHS.index(c.lower()[:3]))
            row["month_span"] = found
            idx = [MONTHS.index(c.lower()[:3]) for c in found]
            row["month_gaps"] = [MONTHS[i].capitalize() for i in range(idx[0], idx[-1] + 1)
                                 if i not in idx] if idx else []
        row["sexes"] = {k[0] for k in cells}
        row["ages"] = {k[1] for k in cells}
        vals = list(cells.values())
        row["min"] = min(vals) if vals else None
        row["neg"] = sum(1 for v in vals if v < 0)
        by_col = {}
        for (sex, age, col), v in cells.items():
            by_col.setdefault(col, 0)
            by_col[col] += v if sex != "Persons" else 0
        row["empty_cols"] = sorted(c for c, tot in by_col.items() if tot <= 0)
        row["subtotal_delta"] = sum(v for k, v in cells.items() if k[0] == "Males") \
            + sum(v for k, v in cells.items() if k[0] == "Females") \
            - sum(v for k, v in cells.items() if k[0] == "Persons")
        row["persons"] = sum(v for k, v in cells.items() if k[0] == "Persons")
        row["sum"] = sum(vals)
    elif key.startswith("deaths by week"):
        cells = from_abs.compute(p)
        row["cells"] = len(cells)
        row["sum"] = sum(cells.values())
        row["causes"] = sorted({k[2] for k in cells})
        # Scan the cells the law actually reads as death counts — cause label × year row × week
        # column — not every number on the sheet. The sheet also carries age-standardised rates,
        # which are legitimately decimal, and scanning them called 29,982 clean cells "fractional".
        raw = {}
        for sh in ("Table 3.1", "Table 3.3"):
            try:
                raw.update(from_abs.week_grid(p, sh))
            except Exception:
                pass
        row["count_cells"] = len(raw)
        row["law_neg"] = sum(1 for v in cells.values() if v < 0)
        row["neg"] = sum(1 for v in raw.values() if v < 0)
        row["frac"] = sum(1 for v in raw.values() if v != int(v))
        row["min"] = min(raw.values()) if raw else None
        wt: dict = {}
        for (yy, ww, _cc), v in cells.items():
            wt[(yy, ww)] = wt.get((yy, ww), 0) + v
        row["week_totals"] = wt
        cy: dict[str, set] = {}
        for (yy, _ww, cc) in cells:
            cy.setdefault(cc, set()).add(yy)
        row["cause_years"] = cy
        ys = sorted({y for yrs in cy.values() for y in yrs})
        row["years"] = [ys[0], ys[-1]] if ys else []
    elif key.startswith("deaths by month"):
        rows = run_workbook.monthly_hist_rows(p)
        vals = [v for _, _, _, v in rows]
        row["count_cells"] = len(vals)
        row["neg"] = sum(1 for v in vals if v < 0)
        row["frac"] = sum(1 for v in vals if v != int(v))
        row["min"] = min(vals) if vals else None
        m = from_abs.monthly_hist_cells(p)
        row["cells"] = m["cells"]
        row["covers"] = m["covers"]
        row["sum"] = sum(v for _, _, _, v in rows)
        row["causes"] = sorted({c for _, _, c, _ in rows})


def factors(bundle: dict) -> dict:
    """The study's one assumption, as the build exports it (the same table the UI
    hands over as a CSV, so the workbook, the app and this check read one thing)."""
    for i in bundle.get("control", {}).get("inputs", []):
        if i.get("id") == "ext_ctx" or i.get("kind") == "assumption":
            d = (i.get("preview") or {}).get("data") or {}
            return {"cols": d.get("cols") or [], "rows": d.get("rows") or []}
    return {"cols": [], "rows": []}


def _is_period(label: str) -> bool:
    """A real week or month column, not a stray number or note left in the header row."""
    return bool(re.fullmatch(r"\d{4}-\d\d-\d\d", label)) or label.lower()[:3] in MONTHS


def order_periods(cols: list) -> list:
    """Put published periods in calendar order. Week columns are ISO dates and sort as text;
    month columns are names, and alphabetically December comes before September."""
    cs = [c for c in cols if c]
    if cs and all(re.fullmatch(r"\d{4}-\d\d-\d\d", c) for c in cs):
        return sorted(cs)
    keyed = [(MONTHS.index(c.lower()[:3]), c) for c in cs if c.lower()[:3] in MONTHS]
    return [c for _, c in sorted(keyed)] if keyed else sorted(cs)


def read_factor_bytes(data: bytes, name: str = "") -> dict:
    """Read a factor file a reader supplied, in the shape `factors()` returns.

    The UI hands this over as the CSV it generated from the build (dev_week,
    doctor_factor, coroner_factor — one row per development week); a JSON list of
    those keys is accepted too. Anything else comes back with no rows and a `why`,
    so the assumption check can fail on the stated reason instead of guessing.
    """
    need = ["dev_week", "doctor_factor", "coroner_factor"]
    if data[:4] in (b"\x89PNG", b"GIF8", b"PK\x03\x04", b"%PDF") or b"\x00" in data[:512]:
        return {"cols": [], "rows": [], "why": "this is not a csv file — it starts with the bytes of an image or archive"}
    text = data.decode("utf-8-sig", errors="replace")
    rows: list = []
    cols: list = []
    try:
        if text.lstrip()[:1] in ("[", "{"):
            j = json.loads(text)
            recs = j if isinstance(j, list) else (j.get("rows") or [])
            if recs and isinstance(recs[0], dict):
                cols = need
                for r in recs:
                    if all(isinstance(r.get(c), (int, float)) for c in need):
                        rows.append([float(r[c]) for c in need])
                return {"cols": cols, "rows": rows, "why": "" if rows else "no numeric rows in the JSON"}
            return {"cols": [], "rows": [], "why": "JSON is not a list of factor rows"}
        table = [r for r in csv.reader(io.StringIO(text)) if any(str(c).strip() for c in r)]
        if not table:
            return {"cols": [], "rows": [], "why": "the file is empty"}
        # The app's own download header reads "doctor factor"; the study's field names read
        # "doctor_factor". Both spellings are the same column — rejecting one's own export was
        # the round-trip failure, so spaces are folded to underscores here.
        head = [re.sub(r"\s+", "_", c.strip().lower()) for c in table[0]]
        missing = [c for c in need if c not in head]
        if missing:
            return {"cols": head, "rows": [],
                    "why": "missing columns: " + ", ".join(missing) + " · found: " + ", ".join(table[0][:6])}
        ix = [head.index(c) for c in need]
        dropped: list = []
        for n, r in enumerate(table[1:], start=2):      # row 1 is the header
            try:
                vals = [float(r[i]) for i in ix]
                # A development week is a whole number of weeks. A 8.5 used to parse happily and
                # then never line up with an integer reporting week, so its add-back quietly
                # disappeared - a missing factor is worse than a refused file.
                if vals[0] != int(vals[0]):
                    raise ValueError("development week is not a whole number of weeks")
                rows.append(vals)
            except (ValueError, IndexError):
                dropped.append(f"line {n} (“{' | '.join(str(x).strip() for x in r[:3])}”)")
        if not rows:
            return {"cols": head, "rows": [], "why": "no numeric factor rows below the header"}
        # A row that fails to parse used to vanish, so a 45-row curve with one broken cell read
        # as a clean 44-week curve and passed. Half a curve is not a valid assumption.
        return {"cols": need, "rows": rows, "why": "", "dropped": dropped}
    except Exception as e:
        return {"cols": cols, "rows": [], "why": f"could not be read - {plain_error(e)}"}


def safe_name(name: str) -> str:
    """A supplied file keeps a readable name; a path in it does not survive."""
    n = re.sub(r"[^\w. (),+-]+", "_", str(name or "file")).strip()[:120]
    return n or "file"


def stage_inputs(pinned: Path, staged: dict) -> dict:
    """Copy the pinned release into a temp folder and swap the supplied bytes in.

    Nothing under data/abs is written: files nobody replaced are copied byte for
    byte, a replaced file is written from the bytes that arrived and re-hashed, and
    the manifest in the temp folder pins what actually arrived. Returns
    {dir, inputs, assumption, unknown} for `run()` to report and check against.
    """
    tmp = Path(tempfile.mkdtemp(prefix="om-staged-run-"))
    man = json.loads((pinned / "manifest.json").read_text())
    staged = dict(staged or {})
    assumption = None
    lies: list = []
    for role in list(staged):
        if role in ASSUMPTION_ROLES:
            p = staged.pop(role)
            fac = read_factor_bytes(p["bytes"], p.get("name") or "")
            fac["name"] = safe_name(p.get("name") or role)
            fac["supplied"] = str(p.get("name") or role)   # the reader's own spelling, kept for the trail
            fac["sha"] = hashlib.sha256(p["bytes"]).hexdigest()
            fac["claimed"] = str(p.get("sha") or "")
            fac["agrees"] = (not fac["claimed"]) or fac["claimed"].lower() in (fac["sha"], fac["sha"][:len(fac["claimed"])])
            if not fac["agrees"]:
                lies.append(fac["name"])
            assumption = fac
    unknown = [r for r in staged if r not in ROLE_TABLES]
    for r in unknown:
        staged.pop(r)

    inputs: list = []
    entries: list = []
    used: set = set()
    for f in man["files"]:
        role = next((r for r, m in ROLE_TABLES.items() if m.lower() in f["name"].lower()), None)
        payload = staged.get(role) if role else None
        if payload is None:
            shutil.copy2(pinned / f["name"], tmp / f["name"])
            entries.append(dict(f))
            inputs.append({"name": f["name"], "sha256": f["sha256"],
                           "source": "pinned release on this machine"})
            continue
        used.add(role)
        data = payload["bytes"]
        supplied = safe_name(payload.get("name") or f["name"])
        # A supplied file is read as the table the reader placed it in, whatever it is
        # called: the engine identifies release tables by name, so a file named
        # something of the reader's own used to land in the slot, be announced as used,
        # and then contribute zero cells for every check to measure around.
        name = supplied if ROLE_TABLES.get(role, "").lower() in supplied.lower() else f["name"]
        (tmp / name).write_bytes(data)
        arrived = hashlib.sha256(data).hexdigest()
        claim = str(payload.get("sha") or "").lower()
        agrees = (not claim) or claim == arrived or arrived.startswith(claim)
        if not agrees:
            lies.append(supplied)
        e = dict(f)
        e.update({"name": name, "bytes": len(data), "sha256": arrived, "staged": True,
                  **({} if name == supplied else {"supplied": supplied})})
        entries.append(e)
        inputs.append({"name": supplied, "sha256": arrived, "source": "staged (you supplied)",
                       "replaces": f["name"], "hashedAsClaimed": agrees,
                       "sameAsPinned": arrived == f["sha256"],
                       **({} if name == supplied else {"readAs": name})})
    for role, payload in ((r, p) for r, p in staged.items() if r not in used):   # a role this release does not carry
        data = payload["bytes"]
        supplied = safe_name(payload.get("name") or role)
        name = supplied if ROLE_TABLES.get(r, "").lower() in supplied.lower() else safe_name(f"{ROLE_TABLES.get(r, role)} of this release.xlsx")
        (tmp / name).write_bytes(data)
        arrived = hashlib.sha256(data).hexdigest()
        entries.append({"name": name, "bytes": len(data), "sha256": arrived, "staged": True})
        inputs.append({"name": supplied, "sha256": arrived, "source": "staged (you supplied)",
                       "replaces": f"a {role} table this release does not publish",
                       **({} if name == supplied else {"readAs": name})})
    if assumption:
        inputs.append({"name": assumption.get("supplied") or assumption["name"], "sha256": assumption["sha"],
                       "source": "staged (you supplied)", "replaces": "the assumption this build ships with",
                       "hashedAsClaimed": assumption["agrees"],
                       **({} if assumption.get("supplied") == assumption["name"] else {"readAs": assumption["name"]})})
    manifest = dict(man)
    manifest["files"] = entries
    manifest["staged"] = True
    (tmp / "manifest.json").write_text(json.dumps(manifest, indent=1))
    return {"dir": tmp, "inputs": inputs, "assumption": assumption, "unknown": unknown, "lies": lies}


_BASELINE: dict = {}


def baseline_headline(pinned: Path, bundle: dict, figures: list) -> dict:
    """The pinned release's own headline numbers, parsed once per process, so a
    staged run can say which figures moved against it."""
    if pinned.name not in _BASELINE:
        _BASELINE[pinned.name] = headline(parse_release(pinned), factors(bundle), figures)
    return _BASELINE[pinned.name]


def headline(parsed: dict, fac: dict, figures: list) -> dict:
    """The engine's own numbers for a parsed release plus one assumption table —
    the same dict the run workbook's own formulas are judged against."""
    dashw = next((f for f in parsed["files"] if "weekly dashboard" in f["name"].lower()), None)
    dashm = next((f for f in parsed["files"] if "monthly dashboard" in f["name"].lower()), None)
    hists = [f for f in parsed["files"] if f["name"].lower().startswith("deaths by")]
    mins = [f["min"] for f in (dashw, dashm) if f and f.get("min") is not None]
    frows = [r for r in fac["rows"] if all(isinstance(v, (int, float)) for v in r[:3])]
    # keyed on dev_week, never on row position: the workbook's own formulas look the
    # factor up by dev_week, and a supplied curve that is short or out of order would
    # otherwise report some other week's factor as "latest dev week" (round 26).
    dev_lo = min(frows, key=lambda r: r[0]) if frows else None
    dev_hi = max(frows, key=lambda r: r[0]) if frows else None
    return {
        "cells read": sum(f["cells"] for f in parsed["files"]),
        "lowest cell": min(mins) if mins else 0,
        "negative cells": sum(f["neg"] for f in parsed["files"]),
        # A table that parsed to nothing still has a row - it just has no columns, no Persons
        # total and no subtotal. Reading those keys outright used to raise KeyError and kill the
        # run, so a reader who handed over a file that is not a workbook at all got an HTTP
        # error instead of a described failed check (round 57). Ask, do not index.
        "weeks published": len(dashw.get("columns") or []) if dashw else 0,
        "months published": len(dashm.get("columns") or []) if dashm else 0,
        "deaths release year, Persons": (dashw.get("persons") or 0) if dashw else 0,
        "subtotal delta": (dashw.get("subtotal_delta") or 0) if dashw else 0,
        "cause history deaths": sum(f.get("sum", 0) for f in hists),
        "causes in histories": len(next(iter([f.get("causes", []) for f in parsed["files"]
                                              if f["name"].lower().startswith("deaths by week")]), [])),
        "doctor add-back at oldest dev week": (dev_lo[1] - 1) * 100 if dev_lo else 0,
        "doctor factor at latest dev week": dev_hi[1] if dev_hi else 0,
        "coroner factor at latest dev week": dev_hi[2] if dev_hi else 0,
        "__app__": figures,
    }


def run(write: bool = True, staged: dict | None = None) -> dict:
    """Run every check, write the run workbook, and return the record.

    `staged` is {role: {"name", "bytes", "sha"}} for files a reader handed over in
    their browser (roles: the four `abs_*` release tables and `ext_ctx`). When it is
    absent this is the pinned-release run, exactly as before. When it is present the
    engine reads the supplied bytes out of a temporary folder, the workbook it builds
    is written THERE (never into data/runs, which is left untouched), and the record
    carries `against`, `inputs` and `moved` so nobody can mistake it for the pinned run.
    """
    t0 = datetime.now(timezone.utc)
    pinned = newest_release()
    staging = stage_inputs(pinned, staged) if staged else None
    release = staging["dir"] if staging else pinned
    bundle = json.loads(BUNDLE.read_text())
    parsed = parse_release(release)
    checks: list[dict] = []

    def add(k, ok, t, stage, rep=False):
        checks.append({"k": k, "ok": bool(ok), "t": t, "stage": stage, **({"rep": True} if rep else {})})

    dashes = [f for f in parsed["files"] if "dashboard" in f["name"].lower()]
    hist = [f for f in parsed["files"] if f["name"].lower().startswith("deaths by")]

    # ── input ───────────────────────────────────────────────────────────────
    unpinned = [f["name"] for f in parsed["files"] if f["sha_now"] != f["sha_manifest"]]
    if staging is None:
        add("Files pinned", not unpinned,
            f"{len(parsed['files'])} files, every sha256 matches its manifest" +
            (f" — changed since pinning: {', '.join(unpinned)}" if unpinned else ""), "input")
    else:
        tables_mine = [f["name"] for f in parsed["files"] if f.get("staged")]
        lies = staging["lies"]
        asm_in = staging["assumption"]
        add("Files pinned", not unpinned and not lies,
            f"{len(parsed['files'])} tables, every sha256 matches what the engine hashed as it arrived — "
            + (f"{len(tables_mine)} replaced by files you handed over ({', '.join(tables_mine)}), " if tables_mine else "")
            + f"{len(parsed['files']) - len(tables_mine)} read untouched from the release pinned on this machine"
            + (f"; the assumption came from «{asm_in['name']}»" if asm_in else "")
            + (f" — hashed differently from what the browser recorded: {', '.join(lies)}" if lies else
               (f" — changed since pinning: {', '.join(unpinned)}" if unpinned else "")), "input")

    tables_ok = all(f["cells"] > 0 for f in parsed["files"])
    broken = [f for f in parsed["files"] if f.get("error")]
    unnamed = [f["name"] for f in parsed["files"] if f["cells"] == 0 and not f.get("error")]
    add("Column contract", tables_ok,
        "every release table parsed into cells: " + ", ".join(f"{kind(f['name'])} {f['cells']:,}" for f in parsed["files"])
        + (f" — could not be read: " + "; ".join(f"{f['name']} ({f['error']})" for f in broken) if broken else "")
        + (f" — not recognisable as a release table by name, so nothing was read out of: " + ", ".join(unnamed) if unnamed else ""),
        "input")

    vintages = [(kind(f["name"]), f["year"]) for f in dashes if f.get("year")]
    # The pinned period is part of the comparison. Two staged dashboards that agree with each
    # other but belong to an older release used to pass this check while every figure on screen
    # was still labelled with the pinned period (proved: Jan-Nov 2025 dashboards, 16/16, period
    # reported jan-aug-2026). One run cannot mix two releases, so the release this build pins
    # has to be in the set that agrees.
    pinned_year = str(int(str(parsed["period"]).split("-")[-1]))   # release years are text here
    years = sorted({y for _, y in vintages} | ({pinned_year} if vintages else set()))
    sup_years = sorted({y for _, y in vintages})
    # Readers rename downloads, so a supplied set can be a complete release whose names say nothing.
    # The release the bytes belong to is then read from the bytes - the same evidence this check judges
    # (round 266: a whole Jan-Nov 2025 set renamed to *_nov2025.xlsx reported no period at all).
    if len(sup_years) == 1:
        parsed["bytesYear"] = sup_years[0]
        _dm = next((f for f in dashes if "monthly dashboard" in str(f.get("name", "")).lower()), None)
        if _dm is not None and _dm.get("staged"):
            _mc = len(_dm.get("columns") or [])
            if 1 <= _mc <= 12:
                parsed["bytesContentPeriod"] = "jan-%s-%s" % (
                    ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")[_mc - 1],
                    sup_years[0])
    add("One vintage", len(years) < 2,
        (f"weekly and monthly tables both publish up to {years[0]}, matching the {period_words(parsed['period'])} release this build pins — one release, one vintage"
         if len(years) == 1 else
         # A supplied set that agrees with itself is not a mix: when every dated table says the same
         # year, the honest statement is that the reader ran a different release than the one this
         # build pins, not that their own files contradict each other (proved with a full Jan-Nov 2025
         # set, whose two occurrence tables are byte-identical in both releases and so date nothing).
         (f"every table you supplied that carries a period publishes up to {sup_years[0]} "
          f"({', '.join(sorted({k for k, yy in vintages if yy == sup_years[0]}))}) — that is a complete release, "
          f"but not the one this build pins ({period_words(parsed['period'])}), so every figure here was calculated from your "
          f"release and none of it describes {period_words(parsed['period'])}")
         if len(sup_years) == 1 and sup_years[0] != pinned_year else
         # group by the year each table publishes up to, so the reader can see which table sits on
         # which release: two staged dashboards that agree with each other but not with this build
         # used to print as a contradiction ("up to 2025, up to 2025") with no second term named
         "the tables read come from more than one release — "
         + " · ".join(f"{y}: " + ", ".join(sorted({k for k, yy in vintages if yy == y})) for y in sorted({y for _, y in vintages}))
         + f" — while this build pins {period_words(parsed['period'])} (release year {pinned_year}); one run cannot mix two releases, so nothing on this page describes a single period"),
        "input")

    negs = sum(f.get("neg", 0) for f in dashes)      # histories are added separately below
    mins = [f["min"] for f in dashes if f["min"] is not None]
    hist_neg = sum(f.get("neg", 0) for f in hist)
    hist_mins = [f["min"] for f in hist if f.get("min") is not None]
    neg_total = negs + hist_neg
    neg_where = [f["name"] + (f" (the file you supplied as {f['supplied']})" if f.get("supplied") else "")
                 for f in dashes + hist if f.get("neg")]
    scanned = sum(f.get("count_cells", 0) for f in hist)
    unread = [f["name"] + (f" (supplied as {f['supplied']})" if f.get("supplied") else "")
              for f in parsed["files"] if f["cells"] == 0 and not f.get("error")]
    add("Non-negative counts", neg_total == 0 and not unread,
        ((f"lowest cell {min(mins + hist_mins):,.0f} deaths, {neg_total} negative, across {scanned:,} published count cells (the dashboards in this run are read for their week and month coverage, not their count cells)"
          + (f" — but {len(unread)} file(s) in this run were never read, so nothing here vouches for their cells: " + ", ".join(unread) if unread else ""))
         if not neg_total else
         f"{neg_total} negative cell(s) in {', '.join(neg_where)} — deaths cannot be fewer than none"
         + (f"; the cause law then carries it into {sum(f.get('law_neg', 0) for f in hist)} more cells it derives by subtraction"
            if sum(f.get("law_neg", 0) for f in hist) > neg_total else ""))
        if (mins or hist_mins) else "no numeric cells found", "input")

    bad_sex = [f["name"] for f in dashes if set(f["sexes"]) != SEXES]
    bad_age = [f["name"] for f in dashes if not f["ages"] or any(not AGE_RE.match(a) for a in f["ages"])]
    # One file can break both rules at once; naming it twice reads like two files broke (round 264).
    frac_where = [f["name"] for f in dashes + hist if f.get("frac")]
    add("Value domains", not bad_sex and not bad_age and not frac_where,
        f"sex limited to Males, Females, Persons; age labels inside the published bands; every count a whole number of deaths"
        + (f" — off-domain in {', '.join(dict.fromkeys(bad_sex + bad_age))}" if bad_sex or bad_age else "")
        + (f"; {sum(f.get('frac', 0) for f in dashes + hist)} fractional count(s) in {', '.join(dict.fromkeys(frac_where))}" if frac_where else ""), "input")

    deltas = [(f["name"], f.get("subtotal_delta")) for f in dashes if f.get("subtotal_delta") is not None]
    add("Subtotals hold", all(abs(d) < 0.5 for _, d in deltas),
        "Males + Females equals Persons in every published column, zero tolerance"
        if all(abs(d) < 0.5 for _, d in deltas)
        else "subtotal drift in " + ", ".join(f"{n} ({d:+,.0f})" for n, d in deltas if abs(d) >= 0.5), "input")

    empties = [(f["name"], sorted(set(f["empty_cols"]) | set(f.get("blank_cols") or [])))
               for f in dashes if f["empty_cols"] or f.get("blank_cols")]
    total_cells = sum(f["cells"] for f in parsed["files"])
    add("Records do not drop", not empties and total_cells > 0,
        f"{total_cells:,} cells read, every published week and month column holds deaths"
        if not empties else f"published with nothing in them: " + "; ".join(f"{n} — {', '.join(map(str, c))}" for n, c in empties), "input")

    dupes = [(f["name"], f["published_dupes"]) for f in dashes if f.get("published_dupes")]
    add("One column per period", not dupes,
        "each week and month is published once, no column overwrites another"
        if not dupes else "; ".join(f"{n} prints the same period twice: {', '.join(c)} — the second silently replaces the first"
                                    for n, c in dupes), "input")

    big, basis = [], []
    for f in dashes:
        tots = sorted((f.get("week_persons") or {}).values())
        if len(tots) < 5:
            continue
        med = tots[len(tots) // 2]
        if med <= 0:
            continue
        # Named for what the table is (or the reader's own spelling), never truncated at a comma:
        # both dashboards used to print as "Provisional Mortality Statistics median …", two
        # identical labels that told a reader nothing about which median was which.
        who = str(f.get("supplied") or kind(f["name"]))
        basis.append(f"{who} median {med:,.0f}")
        for col, tot in sorted((f.get("week_persons") or {}).items()):
            if tot > 8 * med:
                big.append(f"{who} {col}: {tot:,.0f} deaths, {tot / med:,.0f}× the median week of this same release ({med:,.0f})"
                           + (f" — in «{f['name']}»" if f.get("supplied") else ""))
    add("Plausible magnitude", not big,
        ("no period reports more than 8× the release's own median week (" + "; ".join(basis) + ")"
         if basis else "too few published periods to measure a week against")
        + (f" — {big[0]}" if big else ""), "input")

    causes_ok = any(f["cells"] > 0 for f in hist)
    add("Referential integrity", causes_ok,
        "cause × week and cause × month histories parsed against the study's cause set"
        + (f" ({', '.join(str(f['cells']) for f in hist)} cells)" if causes_ok else " — a history table came back empty"), "input")

    # ── assumption ──────────────────────────────────────────────────────────
    fac = factors(bundle)
    supplied_fac = staging["assumption"] if staging else None
    if supplied_fac:
        # a supplied assumption is judged as itself: if it holds no usable rows the
        # check fails on that, it does not silently fall back to the shipped curve
        fac = {"cols": supplied_fac["cols"], "rows": supplied_fac["rows"]}
    dropped_rows = (supplied_fac.get("dropped") or []) if supplied_fac else []
    frows = [r for r in fac["rows"] if all(isinstance(v, (int, float)) for v in r[:3])]
    # A curve is judged by its development weeks, never by the order the rows arrived in:
    # a reader exporting the same curve bottom-up is not supplying a broken curve (D-524).
    frows = sorted(frows, key=lambda r: r[0])
    weeks_ok = all(frows[i][0] < frows[i + 1][0] for i in range(len(frows) - 1)) if len(frows) > 1 else False
    ones = bool(frows) and all(r[1] >= 1 and r[2] >= 1 for r in frows)
    wiggle = 5e-4  # ABS refits the curve in place; a 1-in-20,000 rise between rows is noise, not a broken curve
    calm = all(frows[i + 1][1] - frows[i][1] <= wiggle and frows[i + 1][2] - frows[i][2] <= wiggle
               for i in range(len(frows) - 1)) if len(frows) > 1 else False
    tail = bool(frows) and frows[-1][1] <= 1.01 and frows[-1][2] <= 1.01
    ok_fac = frows and weeks_ok and ones and calm and tail
    # A refusal has to say what it saw, not just that it disapproves (D-104).
    if not frows:
        why = "no row in it could be read as a factor"
    elif not weeks_ok:
        _wk = lambda v: ("%d" % v) if float(v).is_integer() else ("%g" % v)  # week 0, not week 0.0 (D-528)
        dup = next((_wk(frows[i][0]) for i in range(len(frows) - 1) if frows[i][0] == frows[i + 1][0]), None)
        why = (f"development week {dup} appears more than once with different factors - one week cannot mean two things"
               if dup is not None else "the development weeks do not run in one ascending order")
    elif not ones:
        why = (f"{sum(1 for r in frows if r[1] < 1 or r[2] < 1)} factor(s) sit below 1 - late reporting cannot "
               "subtract deaths")
    elif not calm:
        why = "the add-back rises somewhere along the curve, which an IBNR curve never does"
    else:
        why = (f"it has not settled by the last week listed (doctor {frows[-1][1]}, coroner {frows[-1][2]})")
    add("Assumption valid", ok_fac and not dropped_rows,
        (f"{len(frows)} development weeks, every factor ≥ 1, settling to ≈1 as reporting closes"
         if ok_fac else f"factor table does not behave like an IBNR curve ({len(frows)} rows) — {why}")
        + (f" — but {len(dropped_rows)} row(s) in it could not be read as factors and were left out"
           f" ({'; '.join(dropped_rows[:2])}): a curve with a hole in it is not a curve"
           if dropped_rows else ""), "assumption")
    if supplied_fac:
        checks[-1]["t"] += (f" — read from «{supplied_fac.get('supplied') or supplied_fac['name']}», the file you supplied"
                            + (f": {supplied_fac['why']}" if supplied_fac["why"] else "")
                            + (f" — its development weeks run {min(r[0] for r in frows):g} to {max(r[0] for r in frows):g},"
                               f" and the add-back and latest-week figures are read at those weeks, not at the release's"
                               if frows else ""))
    no_fac = bool(supplied_fac) and not frows

    # ── calculation ─────────────────────────────────────────────────────────
    wk_hist = next((f for f in parsed["files"] if f["name"].lower().startswith("deaths by week")), None)
    cause_years = (wk_hist or {}).get("cause_years") or {}
    span = (wk_hist or {}).get("years") or []
    thin = {c: len(y) for c, y in cause_years.items() if len(y) < 5}
    add("Trend window adequate", bool(cause_years) and not thin,
        (f"{len(cause_years)} causes in the weekly counts each carry at least 5 reported years "
         f"({span[0]}–{span[-1]}) — measured from the file this run read"
         if cause_years and not thin else
         (f"too few years to fit a trend: {', '.join(sorted(thin)) or 'none'}" if cause_years
          else "no weekly cause-history table in this release, so no trend window exists")), "calculation")

    dashw_in = next((f for f in parsed["files"] if "weekly dashboard" in f["name"].lower()), None)
    dashm_in = next((f for f in parsed["files"] if "monthly dashboard" in f["name"].lower()), None)
    wcols = (dashw_in or {}).get("week_span") or []
    wgaps = (dashw_in or {}).get("week_gaps") or []
    mcols = (dashm_in or {}).get("month_span") or []
    mgaps = (dashm_in or {}).get("month_gaps") or []
    whole = bool(wcols) and bool(mcols) and not wgaps and not mgaps
    if whole:
        cov_t = (f"this release publishes {len((dashw_in or {}).get('columns') or [])} week columns "
                 f"{wcols[0]} → {wcols[1]} and {len(mcols)} month columns ({mcols[0]}–{mcols[-1]} "
                 f"{dashm_in['year']}), no gap in either — counted from the bytes in this run")
    elif wgaps:
        cov_t = "the published weeks skip a week: " + "; ".join(wgaps[:3])
    elif mgaps:
        cov_t = "the published months skip a month: " + ", ".join(mgaps[:3])
    else:
        # Saying "no dashboard in this release" when the reader's dashboards are sitting in the run
        # describes their file as absent, which it is not: name what was actually found (D-114).
        cov_t = ("the dashboards in this run carried no week or month columns to count coverage over, "
                 "so this run cannot say the published weeks and months are complete") if (dashw_in or dashm_in) \
            else "no weekly or monthly dashboard arrived in this run, so coverage cannot be counted"
    add("Coverage complete", whole, cov_t, "calculation")

    # ── output ──────────────────────────────────────────────────────────────
    figures = []
    for b in bundle.get("overview", {}).get("blocks", []):
        if b.get("k") == "metrics":
            figures = [[i.get("label"), str(i.get("value"))] for i in b.get("items", [])]
    workbook = None
    repl = None
    spec = None
    got = None
    expect = headline(parsed, fac, figures)
    moved: list = []
    if staging is not None:
        base = baseline_headline(pinned, bundle, figures)
        moved = [{"k": k, "pinned": base[k], "staged": v, "delta": round(v - base[k], 6)}
                 for k, v in expect.items()
                 if k in base and isinstance(v, (int, float)) and isinstance(base[k], (int, float))
                 and abs(v - base[k]) > 1e-9]
    if no_fac:
        write = False   # nothing usable to land: say so instead of writing a workbook that contradicts the check

    if write:
        if staging is not None:
            workbook = staging["dir"] / f"staged-run-{t0.strftime('%Y%m%d-%H%M%S')}.xlsx"
        else:
            RUNS.mkdir(parents=True, exist_ok=True)
            workbook = RUNS / f"run-{t0.strftime('%Y%m%d-%H%M%S')}.xlsx"
        try:
            spec = run_workbook.build(parsed, [(r[0], r[1], r[2]) for r in frows], workbook, expect)
        except Exception as e:
            workbook = None
            add("Run workbook calculates its outputs", False,
                f"the run workbook could not be built from these bytes: {plain_error(e)}", "output")
    if spec is not None:
        try:
            got = run_workbook.recalculate(workbook, root=ROOT)
        except Exception as e:
            got = None
            add("Run workbook calculates its outputs", False,
                f"workbook written with {spec['formulas']} live formulas but nothing recalculated it: {e}", "output")
        if got:
            nums = [k for k, v in got["values"].items() if isinstance(v, (int, float))]
            add("Run workbook calculates its outputs", len(nums) == len(got["values"]) and got["formulas"] > 0,
                f"{got['formulas']} live formulas in the file; LibreOffice recalculated {len(nums)} output figures "
                f"from the landed rows and the assumption sheet, nothing pre-written", "output")
            bad = {k: (got["values"].get(k), expect.get(k)) for k, v in got["verdicts"].items() if v != "passed"}
            pairs = [[k, got["values"].get(k), expect.get(k), v] for k, v in got["verdicts"].items()]
            # record every figure that was compared. Showing 6 rows under a "12 of 12" heading
            # asked a reader to take six numbers on trust for twelve (D-098: a check's scope is
            # part of its claim)
            repl = {"count": len(pairs), "passed": sum(1 for p in pairs if p[3] == "passed"),
                    "pairs": [[p[0], p[1], p[2]] for p in pairs]}
            add("Python vs Excel replication", not bad and got["verdicts"],
                f"every figure the workbook calculated with its own formulas equals the number Python computed "
                f"for the same cells — {len(pairs)} figures, {len(pairs) - len(bad)} agreeing"
                if not bad else
                f"{len(bad)} figure(s) the workbook calculated disagree with Python: "
                + "; ".join(f"{k} excel {a} vs python {b}" for k, (a, b) in list(bad.items())[:3]),
                "output", rep = True)
            diffs = [f"{lab}: page says {want}, workbook reads {got['app'].get(lab)}"
                     for lab, want in figures if str(got["app"].get(lab)) != str(want)]
            add("Run workbook agrees with the app", not diffs and len(got["app"]) == len(figures),
                f"{len(figures)} figures this page shows are carried into the workbook and read back identical"
                if not diffs else "; ".join(diffs[:3]), "output")
        rec_extra = got
    else:
        add("Run workbook calculates its outputs", False,
            ("no workbook written — the factor file you supplied has no usable factor rows"
             + (f" ({supplied_fac['why']})" if supplied_fac and supplied_fac["why"] else ""))
            if no_fac else "no workbook written, nothing recalculated", "output")
        rec_extra = None

    passed = sum(1 for c in checks if c["ok"])
    wb_path = None
    stage_checks = None
    if workbook is not None:
        wb_path = (f"{workbook.name} — written from your files into a temporary folder; "
                   f"data/runs was not written to" if staging else str(workbook.relative_to(ROOT)))
        try:
            stage_checks = run_workbook.add_run_checks(workbook, checks)
        except Exception as exc:  # a workbook nicety must never sink a run
            stage_checks = {"rows": 0, "note": "stage verdicts could not be written into the workbook"}
    rec = {"ok": passed == len(checks), "runAt": t0.isoformat(timespec="seconds"),
           "seconds": round((datetime.now(timezone.utc) - t0).total_seconds(), 1),
           "period": parsed["period"], "release": parsed["release"], "fetched": parsed["fetched"],
           "bytesFrom": parsed.get("bytesFrom", []), "bytesPeriod": parsed.get("bytesPeriod"),
           "bytesYear": parsed.get("bytesYear"), "bytesContentPeriod": parsed.get("bytesContentPeriod"),
           "checksPassed": passed, "checksTotal": len(checks), "checks": checks,
           "replication": repl,
           # The whole hash, not the display prefix: the saved run's input folder is packed by
           # matching these hashes to files on disk, and a 10-hex preview cannot certify a byte.
           "files": [{"name": f["name"], "kb": round(f["bytes"] / 1024), "sha10": f["sha_now"][:10],
                      "sha256": f["sha_now"], "cells": f["cells"]} for f in parsed["files"]],
           "workbook": None if not workbook else {"path": wb_path,
                                                  "kb": round(workbook.stat().st_size / 1024),
                                                  "sha10": sha(workbook)[:10],
                                                  "formulas": (rec_extra or {}).get("formulas"),
                                                  "stageChecks": (stage_checks or {}).get("rows"),
                                                  "stageChecksSheet": (stage_checks or {}).get("sheet"),
                                                  "recalculated": (rec_extra or {}).get("recalculated")}}
    if staging is not None:
        rec["staged"] = True
        # Say what the reader actually handed over, and say it from measured hashes only.
        # `hashedAsClaimed` proves a declared hash matches the bytes that arrived - nothing about the
        # release - so identity is taken from sameAsPinned, and an untouched table is named untouched
        # (D-057: nothing may display as a change that was not, and nothing may claim an identity
        # that was never measured).
        asm = [i for i in staging["inputs"] if str(i.get("replaces", "")).startswith("the assumption")]
        rel = [i for i in staging["inputs"] if i not in asm]
        yours = [i for i in rel if str(i.get("source", "")).startswith("staged")]
        same = [i for i in yours if i.get("sameAsPinned")]
        noun = f"{len(yours)} release table" + ("s" if len(yours) != 1 else "")
        if not yours:
            # one clause, not two: the browser used to add its own "the other N tables came from
            # the release pinned on this machine", so the same fact was printed twice
            relphrase = f"all {len(rel)} release tables read untouched from the pinned release"
        elif len(same) == len(yours):
            relphrase = noun + " byte-for-byte the pinned release"
        elif same:
            relphrase = f"{len(same)} of {noun} byte-for-byte the pinned release, the rest not"
        else:
            relphrase = noun + " not the pinned release"
        extra = "" if (not yours or len(yours) == len(rel)) else f", the other {len(rel) - len(yours)} straight from the pinned release"
        curve = " — with your own factor curve" if asm else ""   # the phrase already ran on; give it a breath
        rec["against"] = "staged bytes — " + relphrase + extra + curve
        rec["inputs"] = staging["inputs"]
        rec["moved"] = moved
        rec["pinnedPeriod"] = pinned.name
        if staging["unknown"]:
            rec["unknownRoles"] = staging["unknown"]
    # The assumption curve this run actually read, so a saved record can show what was used — not
    # this tab's current selection (owner 2026-12-14). A staged run names the supplied curve and its
    # rows; a pinned run names the baseline the build ships with. Reporting only — nothing is computed
    # here that the checks did not already read.
    if staging is not None and staging["assumption"]:
        a = staging["assumption"]
        rec["assumptionUsed"] = {"name": a.get("supplied") or a["name"], "readAs": a["name"],
                                 "sha256": a["sha"], "cols": a.get("cols") or [], "rows": a.get("rows") or [],
                                 "source": "staged (you supplied)"}
    else:
        fac = factors(bundle)
        asm_card = next((i for i in bundle.get("control", {}).get("inputs", [])
                         if i.get("id") == "ext_ctx" or i.get("kind") == "assumption"), {})
        rec["assumptionUsed"] = {"name": asm_card.get("name") or "the assumption this build ships with",
                                 "sha256": None, "cols": fac.get("cols") or [], "rows": fac.get("rows") or [],
                                 "source": "the baseline this build ships with"}
    return rec


if __name__ == "__main__":
    rec = run()
    for c in rec["checks"]:
        print(f"[{'PASS' if c['ok'] else 'FAIL'}] {c['stage']:<12} {c['k']} — {c['t']}")
    print(f"\n{rec['checksPassed']}/{rec['checksTotal']} checks passed · release {period_words(rec['period'])}")
    if rec["workbook"]:
        print(f"run workbook → {rec['workbook']['path']} ({rec['workbook']['kb']} KB, sha {rec['workbook']['sha10']})")
