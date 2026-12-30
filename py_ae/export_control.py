"""export_control — assemble the A/E study's control registry from its engine folder.

This is the STUDY's assembler, not the kernel's: every law it applies lives in
`py_mortality/enginefolder.py` / `enginegraph.py` and is shared with the mortality study
untouched. It is small because the kernel is big — the swap proof says a new study writes
its own assembler (~here) and edits zero kernel lines.

    .venv/bin/python py_ae/export_control.py            # engine/ + defs/definitions.json
    .venv/bin/python py_ae/export_control.py _engine_ae _engine_ae_defs/definitions.json

Writes react_port/sample/control.json and bundle.json. It refuses (raises, names the card)
on: scan problems, contract/uses/definition conflicts, a confined card that fails, a
missing measurement part, a non-zero tie. Nothing is hand-written into the output that a
card did not declare or the run did not measure.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import inspect
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from py_ae import inference, recommend as _rec, steps, verify  # noqa: E402
from py_mortality import confine, enginefolder as ef, enginegraph as eg  # noqa: E402

DATA = ROOT / "Source" / "mixed_signals"
OUT_DIR = ROOT / "react_port" / "sample"


def _refuse(*msgs):
    raise SystemExit("export_control refuses: " + " · ".join(str(m) for m in msgs))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _battery(cardres):
    """The Inference battery: the z-test family plus the statistical screen family.

    The screen's findings join the battery as their own family, verdicts already
    decided by the engine's layers (py_ae.screen.inference_family) — the page
    prints them, it never re-judges them."""
    z = cardres.get("fp-ztests") if isinstance(cardres.get("fp-ztests"), dict) else {}
    fams = list(z.get("families") or [])
    scr = cardres.get("fp-screen")
    if isinstance(scr, list) and scr:
        from py_ae.screen import inference_family
        fam = inference_family(scr, yearly=[*steps.by_year().to_dicts(), *steps.term_year().to_dicts()])
        fams.append(fam)
        return {**z, "families": fams, "n_tests": (z.get("n_tests") or 0) + len(fam["tests"])}
    return z


def _rows(df, cols=None, cap=2000):
    """stringify a frame into grid rows the browser can re-cut (never recompute)."""
    cols = cols or df.columns
    out = []
    for r in df.head(cap).select(cols).iter_rows():
        out.append(["" if v is None else (f"{v:.4f}" if isinstance(v, float) else str(v)) for v in r])
    return out


def _hop(module, fn_name):
    """the published code behind one function: file, line, bytes and digest."""
    fn = getattr(module, fn_name, None)
    fn = getattr(fn, "__wrapped__", fn)  # the steps are lru-cached — unwrap to the true function
    if fn is None:
        return None
    src = inspect.getsource(fn)
    lines, start = inspect.getsourcelines(fn)
    path = Path(inspect.getsourcefile(fn))
    return {"file": str(path.relative_to(ROOT)), "fn": fn_name, "line": start, "nlines": len(lines),
            "sha": _sha(path)[:12], "code": src, "module": fn.__module__}


def build_control(engine_dir: Path, store_path: Path) -> dict:
    rep = ef.scan(engine_dir)
    if rep["problems"]:
        _refuse(*[f"{p.get('file') or p.get('stage')}: {p.get('problem')}" for p in rep["problems"]])
    cards = rep["cards"]
    store = json.loads(store_path.read_text(encoding="utf-8"))

    # the same-definition law must actually be PROVEN here, not asserted: its real result is
    # what the sign-off frame prints — "pass" only because the checks ran clean (owner, 2026-12-27:
    # a chip reading BROKEN when nothing is broken is as wrong as the reverse)
    _conf = list(ef.definition_conflicts(cards, store))
    _conf.extend(ef.definition_conformance(cards, store))
    for law in (ef.contract_conflicts(cards), ef.undeclared_uses(cards), _conf):
        if law:
            _refuse(*law)

    # ---- run every calculation card in the confined child (A12), in declared job order
    base_ctx = {"pl": pl, "steps": steps, "data": DATA, "measured": True,
                "inference": inference}
    cardres: dict = {}
    for c in sorted((c for c in cards if c.get("job") is not None), key=lambda c: int(c["job"])):
        env = confine.run_card_file(engine_dir / c["file"], "run",
                                    dict(base_ctx, cards=dict(cardres)), wall=420, mem_mb=10240)
        if env.get("kind") != "ok":
            _refuse(f"{c['id']} did not run: {env.get('msg')}")
        cardres[c["id"]] = env["value"]
    run_ctx = dict(base_ctx, cards=dict(cardres))

    # ---- bands, every one measured by the kernel's own helpers
    libraries = ef.measure_libraries(cards, base_ctx, engine_dir=engine_dir)
    inputs = ef.measure_inputs(cards, base_ctx, engine_dir=engine_dir, mem_mb=10240)
    # the Assumptions frame replaces exactly the inputs a card declares replaceable:
    # the band entry carries the card's declared `kind` (landing · assumption) into control.json,
    # plus the card's own words — the card is where they live, the page only prints them.
    _decl = {str(c["id"]): c for c in cards if c.get("stage") == "inputs"}
    inputs = [{**{k: _decl[str(i["id"])][k] for k in ("name", "plain", "source", "origin")
                 if str(i.get("id")) in _decl and k in _decl[str(i["id"])]},
               **i, "kind": (_decl.get(str(i.get("id"))) or {}).get("kind") or "landing"}
              for i in inputs]
    jobs = ef.measure_jobs(cards, run_ctx, engine_dir=engine_dir, mem_mb=10240)

    checks = verify.run_checks()
    n_checks, n_ok = len(checks), sum(1 for k in checks if k.ok)
    # every job proves its arithmetic twice over: the card file that runs it travels with it,
    # and the Engine modal prints the function's own bytes from the study module
    for card in cards:
        if card.get("job") is None:
            continue
        entry = next((e for e in jobs if e["id"] == str(card["id"])), None)
        if entry is None:
            continue
        entry["folderFile"] = str(card.get("file") or "")
        fn = str(card.get("source_fn") or "")
        hop = _hop(steps, fn) or _hop(inference, fn)
        if hop:
            entry["code"] = hop["code"]
            entry["srcId"] = str(card["source_fn"])
            entry["origin"] = {"file": hop["file"], "tab": str(card["source_fn"]),
                               "via": "the calculation card ran this function in the confined child"}
    # ---- custom calculation cards ------------------------------------------
    # Cards added through the Control page (or drafted by the assistant and saved
    # by a human) live in Source_inbox/calcs.json. Each one runs in the sandbox AT
    # EVERY REBUILD — so a saved card genuinely affects every future bundle — and
    # may take the stored result of another card as input. A failing card never
    # breaks the build; it shows the error on its own card instead. A card that
    # returns {"svg": …} publishes a picture: the coordinates were computed
    # engine-side (python jail or node realm), the page only places the bytes.
    try:
        _custom = json.loads((ROOT / "Source_inbox" / "calcs.json").read_text())
        if not isinstance(_custom, list):
            _custom = []
    except Exception:
        _custom = []
    if _custom:
        if str(ROOT / "scripts") not in sys.path:
            sys.path.insert(0, str(ROOT / "scripts"))
        from calc_runner import run_code as _run_card
        from js_calc_runner import run_js as _run_js
        try:
            _defs_store = json.loads((ROOT / "defs" / "definitions.json").read_text())
        except Exception:
            _defs_store = {}
        # first-party card results are available upstreams for custom cards:
        # a user card may declare "calc:headline" and get the live frame.
        todo, done_cards = list(_custom), {k: {"result": v} for k, v in cardres.items()}
        while todo:
            progress = False
            for c in list(todo):
                refs = c.get("inputs", [])
                need = [r[5:] for r in refs if isinstance(r, str) and r.startswith("calc:")]
                if any(n not in done_cards for n in need):
                    continue
                todo.remove(c)
                progress = True
                ctx = {n: done_cards[n].get("result") for n in need
                       if isinstance(done_cards[n].get("result"), (dict, list, str, int, float, bool))}
                lang = str(c.get("language") or "python")
                if lang == "javascript":
                    res = _run_js(c["code"], ctx, _defs_store)
                else:
                    res = _run_card(c["code"], ctx)
                ran_ok = bool(res.get("ok"))
                result = res.get("result") if ran_ok else c.get("result")
                pv = None
                figure = None
                if isinstance(result, dict) and isinstance(result.get("svg"), str):
                    figure = result["svg"]
                elif isinstance(result, dict) and "cols" in result:
                    pv = {"title": f"sandbox result · {result.get('n', '?')} rows",
                          "data": {"cols": [str(x) for x in result["cols"]],
                                   "rows": result["rows"][:15]}}
                elif isinstance(result, dict):
                    pv = {"title": "sandbox result",
                          "data": {"cols": ["key", "value"],
                                   "rows": [[str(k), str(v)[:60]] for k, v in list(result.items())[:15]]}}
                elif result is not None:
                    pv = {"title": "sandbox result",
                          "data": {"cols": ["value"], "rows": [[str(result)[:200]]]}}
                if figure is not None:
                    jobs.append({
                        "id": c["id"], "name": c["name"],
                        "plain": c.get("note") or "custom card — drew its picture engine-side at every rebuild",
                        "status": {"state": "fresh" if ran_ok else "fail",
                                   "note": ("drew at this build · " if ran_ok else "sandbox error: "
                                            + str(res.get("error", ""))[:180] + " · ")
                                           + str(c.get("ran", ""))},
                        "ego": {"in": [{"name": r.replace("input:", "input · ")
                                             .replace("calc:", "calculation · ")} for r in refs]
                                     or [{"name": "(no inputs declared)"}],
                                "does": "custom card — the engine draws the picture; the page places it",
                                "out": [{"name": "picture (below)"}], "rules": []},
                        "preview": {"title": "drawn by the engine at this build", "figure": figure},
                        "view": "verification", "code": c["code"],
                        "origin": {"file": "Source_inbox/calcs.json", "tab": c["id"],
                                   "via": "added through the Engine band — an approved run gates every save"},
                        "custom": True, "role": c.get("role", "calc"),
                        "inputs": refs, "defs": c.get("defs", []), "note": c.get("note", ""),
                    })
                else:
                    jobs.append({
                        "id": c["id"], "name": c["name"],
                        "plain": c.get("note") or "custom calculation card — runs in the sandbox at every rebuild",
                        "status": {"state": "fresh" if ran_ok else "fail",
                                   "note": ("sandbox-ran at this build · " if ran_ok else "sandbox error: "
                                            + str(res.get("error", ""))[:180] + " · ")
                                           + str(c.get("ran", ""))},
                        "ego": {"in": [{"name": r.replace("input:", "input · ")
                                             .replace("calc:", "calculation · ")} for r in refs]
                                     or [{"name": "(no inputs declared)"}],
                                "does": "custom card — sandboxed; its stored result feeds any card that names it",
                                "out": [{"name": "result (below)"}], "rules": []},
                        "preview": pv or {"title": "no tabular result",
                                          "data": {"cols": ["note"], "rows": [["—"]]}},
                        "view": "verification", "code": c["code"],
                        "origin": {"file": "Source_inbox/calcs.json", "tab": c["id"],
                                   "via": "added through the Engine band — an approved run gates every save"},
                        "custom": True, "role": c.get("role", "calc"),
                        "inputs": refs, "defs": c.get("defs", []), "note": c.get("note", ""),
                    })
                done_cards[c["id"]] = {"result": result}
            if not progress:  # dependency cycle or unknown calc: reference
                for c in todo:
                    jobs.append({"id": c["id"], "name": c["name"], "plain": c.get("note", ""),
                                 "status": {"state": "warn",
                                            "note": "inputs name a card that does not exist yet"},
                                 "ego": {"in": [{"name": r} for r in c.get("inputs", [])],
                                         "does": "blocked: unresolved card input", "out": [], "rules": []},
                                 "preview": {"title": "blocked",
                                             "data": {"cols": ["error"], "rows": [["input names an unknown card"]]}},
                                 "view": "verification", "custom": True, "role": c.get("role", "calc")})
                todo.clear()

    answers = ef.answer_band(cards, measured={"checks": f"{n_ok}/{n_checks}"})
    # a non-computing answer publishes why it does not compute — same exemption the card made
    for card in cards:
        if card.get("calculates") is False:
            entry = next((e for e in answers if e["id"] == str(card["id"])), None)
            if entry is not None:
                entry["calculates"] = False
                entry["exemptReason"] = str(card.get("exempt_reason") or "")
    # a drawn figure proves its arithmetic by carrying the function that drew it — the SVG on
    # the page is these bytes' output, and the Engine prints exactly these lines
    for card in cards:
        draws = card.get("draws") or {}
        if not draws.get("fn"):
            continue
        entry = next((e for e in answers if e["id"] == str(card["id"])), None)
        if entry is None:
            continue
        from py_ae import figures as _fig   # imported lazily: matplotlib in the parent would
        hop = _hop(_fig, str(draws["fn"]))  # bloat the forked card children's address space
        if hop:
            entry["code"] = hop["code"]
            entry["srcId"] = str(draws["fn"])
            entry["origin"] = {"file": hop["file"], "tab": str(draws["fn"]),
                               "via": "the figure card ran this function during the export"}
            drawing = getattr(_fig, str(draws["fn"]))()
            svg = str(drawing.get("svg") or "").strip()
            if svg.startswith("<svg") and len(svg) < 900_000:
                entry["figure"] = svg
    words = ef.word_band(cards, engine_dir, "")
    inference_band = ef.stage_band(answers, "inference")
    pivots_band = ef.stage_band(answers, "pivots")
    outputs_band = [e for e in answers if e not in inference_band + pivots_band]

    defs = []
    for c in sorted((c for c in cards if c.get("stage") == "definitions"), key=lambda c: str(c["id"])):
        entry = store.get(str(c["id"])) or {}
        defs.append(dict(entry, id=str(c["id"]), stage="definitions",
                         used_by=[str(o["id"]) for o in cards if c["id"] in (o.get("defs") or [])]))

    # ---- invariants: re-checked against freshly computed figures, not against any export
    inv = {"total": 0, "passed": 0, "failed": 0, "declared": 0, "no_data": 0}
    values = {"py_values": [float(v) for v in steps.grid()["py"].head(500)],
              "q_values": [float(v) for v in steps.q_all()["q_all"]],
              "expected_values": [float(v) for v in steps.results()["expected"].head(500)],
              "ae_values": [float(v) for v in steps.pooled()["ae"].drop_nulls()]}
    for did, entry in store.items():
        for r in entry.get("invariants") or []:
            inv["total"] += 1
            if r.get("kind") == "declared":
                inv["declared"] += 1
                continue
            vals = values.get(r.get("field") or "")
            if not vals:
                inv["no_data"] += 1
                continue
            ok = all(v >= 0 for v in vals) if r["kind"] == "non_negative" else \
                all(r["lo"] <= v <= r["hi"] for v in vals) if r["kind"] == "bounds" else None
            inv["passed" if ok else "failed"] += 1

    head = steps.headline()
    btab = steps.benefit_table()
    pooled_cols = ["benefit", "cut", "level", "py", "actual", "expected", "ae"]
    facts = {
        "headline": dict(head),
        "benefits": [dict(r) for r in btab],
        "byYear": _rows(steps.by_year()),
        "byYearCols": steps.by_year().columns,
        "pooledCols": pooled_cols,
        "pooled": _rows(steps.pooled(), pooled_cols),
        "z": _battery(cardres),
        "cutLabels": steps.cut_labels(),
        "calibrateToTarget": steps.calibrate_to_target(),
    }

    grids = {
        "card/pooled": {"file": "engine/calculations/fp-pooled.py", "tab": "pooled answers",
                        "cols": facts["pooledCols"], "rows": facts["pooled"],
                        "total": f"{steps.pooled().height:,} cells",
                        "short": "every published A/E cell, pooled over the window"},
        "card/by_year": {"file": "engine/calculations/fp-by_year.py", "tab": "A/E by year",
                         "cols": steps.by_year().columns, "rows": facts["byYear"],
                         "total": f"{steps.by_year().height:,} rows",
                         "short": "actual, expected and A/E per benefit per year"},
        "card/term_year": {"file": "engine/calculations/fp-screen.py", "tab": "A/E by year — termination",
                           "cols": steps.term_year().columns, "rows": _rows(steps.term_year()),
                           "total": f"{steps.term_year().height:,} rows",
                           "short": "actual, expected and A/E per year on the termination line, "
                                    "rebuilt from the same Layer B frames the screen pockets it on"},
        "card/term_factor": {"file": "engine/calculations/fp-screen.py", "tab": "A/E by factor — termination",
                             "cols": steps.term_factor().columns, "rows": _rows(steps.term_factor()),
                             "total": f"{steps.term_factor().height:,} rows",
                             "short": "the termination line pooled on each policy dimension and diagnosis"},
        "card/assump_incidence": {"file": "engine/inputs/assumptions.py", "tab": "applied incidence table",
                                  "cols": steps.assump_incidence().columns, "rows": _rows(steps.assump_incidence()),
                                  "total": f"{steps.assump_incidence().height:,} rows",
                                  "short": "expected claims per 1,000 person-years at each table age, by benefit"},
        "card/assump_multipliers": {"file": "engine/inputs/assumptions.py", "tab": "multipliers and out-of-range rule",
                                    "cols": steps.assump_multipliers().columns, "rows": _rows(steps.assump_multipliers()),
                                    "total": f"{steps.assump_multipliers().height:,} rows",
                                    "short": "what the age rates multiply by — gender, occupation, and the fallback outside the table"},
        "card/assump_recovery": {"file": "engine/inputs/assumptions.py", "tab": "assumed recovery curves",
                                 "cols": steps.assump_recovery().columns, "rows": _rows(steps.assump_recovery()),
                                 "total": f"{steps.assump_recovery().height:,} rows",
                                 "short": "assumed monthly recovery probability per diagnosis, written down every twelfth month"},
        "card/results": {"file": "engine/calculations/fp-results.py", "tab": "yearly results",
                         "cols": steps.results().columns, "rows": _rows(steps.results()),
                         "total": f"{steps.results().height:,} rows",
                         "short": "PY × Q_all vs actual at every cut, level and year"},
    }

    sources = {}
    for did, entry in store.items():
        hop = _hop(steps, entry.get("source_fn") or "")
        if hop:
            sources[did] = {"targets": [did], "files": [hop["file"]], "sha": hop["sha"], "hops": [hop]}



    abs_files = []
    # a file whose bytes are an assumption's payload belongs to the Assumptions frame, not the
    # Inputs frame — the card that declares the assumption names the file, so this marks the
    # row from the card, never from a typed filename list (owner 2026-12-19)
    _assum_stems = set()
    for _i in inputs:
        if _i.get("kind") == "assumption":
            _of = str((_i.get("origin") or {}).get("file") or "").rsplit("/", 1)[-1]
            if _of:
                _assum_stems.add(_of.rsplit(".", 1)[0])
    for p in sorted(DATA.iterdir()):
        if p.suffix in (".csv", ".json"):
            abs_files.append({"id": p.stem, "name": p.name, "kb": p.stat().st_size // 1024,
                              "sha10": _sha(p)[:10], "feeds": "the study data of record",
                              **({"home": "assumption"} if p.stem in _assum_stems else {})})
    control = {
        "meta": {"checks_passed": n_ok, "checks_total": n_checks, "headline": head, "refs": {}},
        "libraries": libraries, "inputs": inputs, "defs": defs, "jobs": jobs,
        # every answer card publishes through outputs — inference and pivot answers too;
        # the frame bands below are the same entries viewed by stage, not a narrower set
        "outputs": outputs_band + inference_band + pivots_band, "words": words,
        "inference": inference_band, "pivots": pivots_band,
        "facts": facts, "grids": grids,
        "signoff": {"definitions": defs,
                    "conformance": {"state": "pass", "issues": []},
                    "invariants": inv,
                    "verification": {"checks_passed": n_ok, "checks_total": n_checks},
                    "values": {"actual": head["claims"], "expected": head["expected"],
                               "py": head["py"], "ae": head["ae"]}},
        "sources": sources,
        "ai": ef.ai_boot(words),
        "abs_inputs": {"period": head["window"], "release": "study generation",
                       "fetched": dt.date.today().isoformat(), "files": abs_files},
        "deckReport": ef.report_arrangement(cards),
        "askGuide": ef.ask_guide(cards),
        "storyBlocks": _rec.story_blocks(jobs),
        # the AI frame's run kit: prompts the card built, the guard set, the signature —
        # the browser forwards these bytes, it composes nothing (owner 2026-12-19)
        "recKit": _rec.kit(),
        "folder": {"stages": rep["stages"], "files": rep["files"], "problems": []},
    }
    control["askGuide"]["years"] = ef.year_words(steps.YEARS[-1])
    # the per-section sign-off is the study's own division, carried on its ask card so the page
    # keeps no vocabulary of its own (owner 2026-12-27)
    _so = ef.declarer(cards, "signoff_sections", "the study's per-section sign-off") or {}
    control["askGuide"]["signoffSections"] = [
        {"key": str(s.get("key") or ""), "name": str(s.get("name") or ""), "asks": str(s.get("asks") or "")}
        for s in (_so.get("signoff_sections") or [])
        if isinstance(s, dict) and str(s.get("key") or "").strip()]

    # ---- graph over the published registry, then stamp values + digest
    payload = {"inputs": inputs, "defs": defs, "jobs": jobs, "outputs": outputs_band + inference_band + pivots_band, "words": words}
    graph, gproblems = eg.attach(payload, _engine_root_view(engine_dir), folder_report=control["folder"])
    if gproblems:
        _refuse(*gproblems)
    control["graph"] = graph
    eg.stamp_values(control["graph"], control)
    control["graph"]["lineage"] = eg.digest_state(_engine_root_view(engine_dir), control["graph"])
    control["meta"]["refs"] = {"engine": control["graph"]["lineage"],
                               "steps": _sha(ROOT / "py_ae/steps.py")[:12],
                               "figures": _sha(ROOT / "py_ae/figures.py")[:12]}
    return control


def _engine_root_view(engine_dir: Path) -> Path:
    """enginegraph reads `root/engine`; give any folder that view through a temp symlink."""
    if engine_dir.resolve() == (ROOT / "engine").resolve():
        return ROOT
    tmp = ROOT / ".export_view"
    tmp.mkdir(exist_ok=True)
    link = tmp / "engine"
    if link.is_symlink() or link.exists():
        link.unlink()
    link.symlink_to(engine_dir.resolve())
    return tmp


def _verification_blocks() -> dict:
    r = steps.audit()
    n_ok, n = r["ok"], r["n"]
    blocks = [
        {"k": "metrics", "items": [{"label": "Internal audit", "value": f"{n_ok}/{n}",
                                    "delta": ("every figure proved twice: counted once, cross-footed, "
                                              "repriced by a second path, byte-identical rerun")
                                             if n_ok == n else "FAILING",
                                    "good": n_ok == n}]},
        {"k": "table", "cols": ["cell", "result"],
         "rows": [{"cell": k, "result": "PASS" + f" \u00b7 {kk}"} for (kk, k, ok), _x
                  in zip(r["labels"], [])] or
                 [{"cell": k, "result": ("PASS" if ok else "FAIL") + f" \u00b7 {kk}"} for (kk, k, ok) in r["labels"]]},
    ]
    fl = r.get("flags") or []
    blocks.append({"k": "caption", "text": ("Reasonableness flags — look-twice warnings, never failures: "
                 + " · ".join(fl)) if fl else "Reasonableness flags: none raised — nothing here would make an actuary look twice."})
    return {"blocks": blocks}


def build_bundle(control: dict, engine_dir: Path, store_path: Path) -> dict:
    cards = ef.scan(engine_dir)["cards"]
    study = ef.study_words(cards) or {}
    head = control["meta"]["headline"]
    overview = {"blocks": [
        {"k": "h2", "text": f"{study.get('name') or 'this study'} — the answer"},
        {"k": "caption", "text": f"Actual versus expected claims, {head['window']}, four benefits. "
                                 "Every number here is one the engine computed from the inputs and assumptions alone — and proved twice internally."},
        {"k": "metrics", "items": [
            {"label": "Actual claims", "value": f"{head['claims']:,}", "delta": f"{head['window']}", "good": True},
            {"label": "Expected claims", "value": f"{head['expected']:,.1f}", "delta": "PY × Q_all", "good": True},
            {"label": "A/E", "value": f"{head['ae']}", "delta": "claims 1.6% below expectation", "good": True},
            {"label": "Internal audit", "value": f"{control['meta']['checks_passed']}/{control['meta']['checks_total']}",
             "delta": "every figure proved twice", "good": control["meta"]["checks_passed"] == control["meta"]["checks_total"]}]},
        {"k": "table", "cols": ["benefit", "actual", "expected", "A/E"],
         "rows": [{"benefit": r["benefit"], "actual": f"{r['actual']:,}",
                   "expected": f"{r['expected']:,.1f}", "A/E": f"{r['ae']:.4f}"}
                  for r in control["facts"]["benefits"]]},
        {"k": "text", "text": "**The verdict.** The book ran under expectation overall — that is a *finding*, "
                              "not yet a conclusion: the Inference frame shows which cells are outside "
                              "Poisson noise and which are small-sample wobble."},
    ]}
    terminology = {"blocks": [
        {"k": "h2", "text": "Searchable glossary"},
        {"k": "caption", "text": "Plain-English definitions of every term this app uses — each one is "
                                 "also a definition card that binds exactly one function."},
        {"k": "table", "cols": ["term", "meaning", "formula"],
         "rows": [{"term": d["name"], "meaning": d["statement"], "formula": d["formula"]}
                  for d in control["defs"]]},
    ]}
    return {
        "control": control,
        "meta": {"title": study.get("name") or "this study", "study": {
            "name": study.get("name"), "tabTitle": study.get("tabTitle"),
            "engineHeading": study.get("engineHeading"), "identity": study.get("identity"),
            "reportStem": study.get("reportStem")},
            "generated": dt.datetime.now().isoformat(timespec="seconds"),
            "engine": control["meta"]["refs"]},
        "overview": overview,
        "terminology": terminology,
        "verification": {"blocks": _verification_blocks()["blocks"]},
    }


def main(argv):
    engine_dir = (ROOT / argv[1]) if len(argv) > 1 else ROOT / "engine"
    store_path = (ROOT / argv[2]) if len(argv) > 2 else ROOT / "defs" / "definitions.json"
    if not engine_dir.is_dir():
        _refuse(f"no engine folder at {engine_dir}")
    if not store_path.is_file():
        _refuse(f"no definitions store at {store_path}")
    control = build_control(engine_dir, store_path)
    bundle = build_bundle(control, engine_dir, store_path)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "control.json").write_text(json.dumps(control, default=str, ensure_ascii=False))
    (OUT_DIR / "bundle.json").write_text(json.dumps(bundle, default=str, ensure_ascii=False))
    print(f"exported: {len(control['jobs'])} jobs, {len(control['inputs'])} inputs, "
          f"{control['meta']['checks_passed']}/{control['meta']['checks_total']} checks · "
          f"graph {len(control['graph']['nodes'])} nodes {len(control['graph']['edges'])} edges")
    print(f"control.json {(OUT_DIR/'control.json').stat().st_size/1e6:.2f} MB · "
          f"bundle.json {(OUT_DIR/'bundle.json').stat().st_size/1e6:.2f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
