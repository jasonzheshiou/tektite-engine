"""The engine folder: one card per file, four stages, `.py` only.

    engine/inputs/*.py        what the study reads in
    engine/definitions/*.py   what a quantity means (basis + calculation, no invented data)
    engine/calculations/*.py  what is computed
    engine/outputs/*.py       what gets drawn

Every file defines a ``CARD`` dictionary and may define ``compute(ctx)``. The folder is the
registry: the Engine page lists what these files say exists, so saving a new file and letting
the rebuild run is the whole of adding a card — nothing has to be appended to a python list in
an exporter. A file that is not `.py` is refused and named; so is one whose ``CARD`` is
missing, whose id does not match its own filename, or whose two‑argument import explodes.

``compute(ctx)`` is called with the figures the run already exported (``control.facts``) plus
``ctx["stage"]`` and ``ctx["card"]``; it may import any engine module it likes. Its result is
published on the card and in the bundle, and a failure is published as a refusal in the
engine's own words — never a traceback, never a silent omission.
"""
from __future__ import annotations

import hashlib
import json
import ast
import sys
import datetime
import traceback
from pathlib import Path

from py_mortality import confine

STAGES = ("libraries", "inputs", "definitions", "calculations", "inference", "pivots", "outputs")
# a study without an inference chapter or a pivot bench is a complete study — an absent optional
# stage is absence, published, not a problem (the cashflow swap proves the engine reads it that way)
OPTIONAL_STAGES = {"inference", "pivots"}
REQUIRED_KEYS = ("id", "name")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def lib_path(root, rid: str) -> Path:
    """Where a libraries card lives — one place that knows, so callers do no path arithmetic."""
    return Path(root) / "engine" / "libraries" / f"{rid}.py"


def lib_record(path: Path):
    """A libraries card's CARD literal, read as a literal — reading a card never runs it (A12)."""
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and getattr(node.targets[0], "id", None) == "CARD"):
            val = ast.literal_eval(node.value)
            if isinstance(val, dict):
                return val
    return None


def lib_write(path: Path, card: dict, changes: dict) -> dict:
    """Rewrite only the CARD literal of a libraries card; the card's code is untouched.

    The band editor (serve_control /api/libraries) edits WORDS — purpose and used_by — and a
    version it RECORDED from the running machine. That edit lands here, on the card file,
    because the card is where those words live; the write is validated by re-reading the
    literal back before the bytes are kept (owner 2026-12-17, plan D)."""
    path = Path(path)
    src = path.read_text(encoding="utf-8")
    i = src.index("CARD = {")
    depth = 0
    end = None
    for k in range(i + len("CARD = "), len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                end = k + 1
                break
    if end is None:
        raise ValueError("the CARD block is unbalanced")
    new = {**card, **changes}
    lit = "{\n" + "".join(f"    {k!r}: {v!r},\n" for k, v in new.items()) + "}"
    out = src[:i] + "CARD = " + lit + src[end:]
    tree = ast.parse(out)
    check = None
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and getattr(node.targets[0], "id", None) == "CARD"):
            check = ast.literal_eval(node.value)
    if check != new:
        raise ValueError("the rewritten card does not read back the same")
    tmp = path.with_suffix(".py.tmp")
    tmp.write_text(out, encoding="utf-8")
    tmp.replace(path)
    return new


def lib_stages() -> list:
    """The stages a library may name in used_by — derived from the engine's own stage list."""
    return [s for s in STAGES if s != "libraries"]


_LIB_TEMPLATE = '''"""{rid} — declared from the engine Libraries band on {day}."""
CARD = {{
{lines}
}}

USES = []


def measure(ctx):
    from importlib import metadata
    try:
        installed = metadata.version(CARD["library"])
    except Exception:
        installed = "not installed here"
    return {{
        "name": CARD["name"], "library": CARD["library"], "version": CARD["version"],
        "installed": installed, "purpose": CARD["purpose"], "used_by": CARD["used_by"],
        "badge": "ok" if installed == CARD["version"] else "warn",
        "stats": [{{"k": "version", "v": installed}}],
    }}
'''


def lib_create(root, rid: str, card: dict) -> Path:
    """Write a NEW libraries card, shaped exactly like the ones the study ships.

    The Libraries band is the one place libraries are declared (library_check), so a library
    added from the engine page must become a real card file here — the same bytes a human
    would hand-write — not a browser-side note. The caller validates the words; this writes
    the literal, re-reads it back, and refuses a file that does not parse the same. The card's
    ORDER slot is computed here, because ordering the band is arithmetic and arithmetic stays
    in the kernel, never in the HTTP layer (calculation_containment).
    (owner 2026-12-28: “the libraries card should be able to add new libraries and remove”.)"""
    path = lib_path(root, rid)
    if path.exists():
        raise ValueError("a library card by that name already exists")
    if "order" not in card:
        highest = 0
        for p in (Path(root) / "engine" / "libraries").glob("*.py"):
            try:
                c = lib_record(p) or {}
                highest = max(highest, int(c.get("order") or 0))
            except Exception:
                pass
        card = {**card, "order": highest + 1}
    lines = "".join(f"    {k!r}: {v!r},\n" for k, v in card.items())
    src = _LIB_TEMPLATE.format(rid=rid, day=datetime.date.today().isoformat(), lines=lines)
    ast.parse(src)                       # never write a card that cannot be read back
    check = ast.literal_eval(next(n.value for n in ast.parse(src).body
                                  if isinstance(n, ast.Assign)
                                  and getattr(n.targets[0], "id", "") == "CARD"))
    if check != card:
        raise ValueError("the new card does not read back the same")
    tmp = path.with_suffix(".py.tmp")
    tmp.write_text(src, encoding="utf-8")
    tmp.replace(path)
    return path


def lib_importers(root, lib: str) -> list:
    """Engine files that import this library by name — the honest guard for removing a card.

    A library whose card is removed while engine code still imports it would make the next
    build fail library_check with a confusing error; refusing here names the files instead."""
    hits = []
    for d in ("engine", "py_mortality", "scripts"):
        for p in (Path(root) / d).rglob("*.py"):
            if "libraries" in p.parts:
                continue
            try:
                tree = ast.parse(p.read_text(encoding="utf-8"))
            except (SyntaxError, UnicodeDecodeError):
                continue
            for node in ast.walk(tree):
                mods = []
                if isinstance(node, ast.Import):
                    mods = [a.name.split(".")[0] for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    mods = [node.module.split(".")[0]]
                if lib in mods:
                    hits.append(str(p.relative_to(root)))
                    break
    return sorted(set(hits))


def card_mirror_write(root, cid: str, name: str, plain: str, uses: list) -> Path:
    """The registry-presence file for a card saved from the Control page.

    The code of an inbox-saved card runs from Source_inbox/calcs.json in the gated sandbox;
    this file is what makes the card an engine-folder card — its name, words and consumes —
    so "saved means picked up" holds and the folder check finds every published card. It
    deliberately defines no run(ctx): the code must have exactly one source. (owner
    2026-12-17, plan E: drafts and hand-written cards both land through this one path.)"""
    target = Path(root) / "engine" / "calculations" / f"{cid}.py"
    card = {"id": cid, "name": name, "plain": plain or name, "stage": "calculations",
            "saved": True, "calculates": bool(uses)}  # no parents declared = inert, and dag_check holds it to that
    lit = "{\n" + "".join(f"    {k!r}: {v!r},\n" for k, v in card.items()) + "}"
    text = ('"""saved from the Control page - its code runs from Source_inbox/calcs.json '
            'in the sandbox that gates the save.\n\n'
            'This file is the card\u2019s registry presence: its name, its words, and what it consumes.\n'
            'It defines no run(ctx) on purpose: one code, one home.\n"""\n'
            "CARD = " + lit + "\n\n"
            "# cards this one consumes, by id \u2014 the engine draws its diagram from these\n"
            f"USES = {uses!r}\n")
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".py.tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(target)
    return target


def card_mirror_remove(root, cid: str) -> bool:
    """Let go of a saved card's registry presence — only ever the files the save path wrote."""
    target = Path(root) / "engine" / "calculations" / f"{cid}.py"
    if not target.is_file():
        return False
    facts = module_facts(target)
    if not facts.get("card") or facts["card"].get("saved") is not True:
        return False   # a hand-authored or migrated card is not the save path's to delete
    target.unlink()
    return True


def module_facts(path: Path) -> dict:
    """A card file's declarations read WITHOUT running it (A12, runtime confinement).

    Importing a card executes whatever its top level does — that is an ambient capability no
    audit can take back. The registry only ever needs literals: the CARD dict, the USES list,
    and which entry points the file defines. A CARD that is not a literal is refused: a card
    that must run to be read is not declaring anything, it is executing (owner 2026-12-17).
    """
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    out = {"card": None, "uses": [], "declares_uses": False,
           "compute": False, "run": False, "measure": False, "describe": False}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            nm = node.targets[0].id
            if nm == "CARD":
                try:
                    val = ast.literal_eval(node.value)
                except Exception as exc:
                    raise ValueError(f"CARD is not a literal the scanner can read without running it: {exc}") from None
                out["card"] = val if isinstance(val, dict) else None
            elif nm == "USES":
                try:
                    out["uses"] = list(ast.literal_eval(node.value) or [])
                except Exception:
                    out["uses"] = []
                out["declares_uses"] = True
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in out:
            out[node.name] = True
    return out





_FM_RE = None  # compiled lazily below

def front_matter(text: str) -> dict | None:
    """Parse a card front-matter block from a non-python card file (.js):

        /* --card--
        { "name": "the question router", "plain": "one line", "uses": ["cube"], "boot": 20 }
        --card-- */

    Strict JSON, one object: a value may then contain any colon, comma or quote an author
    needs, and every editor on earth validates it (D-926). Returns None when the file carries
    no block; a malformed block raises, and the scan names the file that raised it.
    """
    global _FM_RE
    if _FM_RE is None:
        import re as _re
        _FM_RE = _re.compile(r"/\*\s*--card--\s*\n(.*?)\n\s*--card--\s*\*/", _re.S)
    m = _FM_RE.search(text or "")
    if not m:
        return None
    try:
        raw = json.loads(m.group(1))
    except ValueError as exc:
        raise ValueError(f"card front matter is not valid JSON ({exc})") from exc
    if not isinstance(raw, dict):
        raise ValueError("card front matter must be one JSON object")
    out: dict[str, object] = {str(k).lower(): v for k, v in raw.items()}
    if "boot" in out:
        try:
            out["boot"] = int(out["boot"])
        except (TypeError, ValueError):
            raise ValueError("front matter `boot` must be a whole number")
    if isinstance(out.get("uses"), str):
        out["uses"] = [str(out["uses"])]
    return out

def scan(root: Path) -> dict:
    """Read the folder and return {"cards": [...], "problems": [...], "stages": {...}}.

    Nothing here raises: a bad file is a named problem, because the export still has to run and
    the page still has to say what was refused rather than pretend the folder is clean.
    """
    cards: list[dict] = []
    problems: list[dict] = []
    seen: dict[str, str] = {}
    for stage in STAGES:
        d = Path(root) / stage
        if not d.is_dir():
            if stage in OPTIONAL_STAGES:
                continue
            problems.append({"stage": stage, "problem": "the stage folder is missing"})
            continue
        for p in sorted(d.iterdir()):
            if p.name == "__pycache__":        # python's own artefact, never a card
                continue
            if p.is_dir():
                problems.append({"stage": stage, "file": p.name, "problem": "folders inside a stage are not read"})
                continue
            if p.suffix in (".js", ".jsx") and not p.name.startswith("_"):
                # a study engine part that runs in the browser: the folder reads its front-matter
                # and its bytes — it never executes code written for another language (VS Code law:
                # the manifest is uniform, the language of the code is the author's).
                text = p.read_text(encoding="utf-8", errors="replace")
                try:
                    fm_card = front_matter(text)
                except ValueError as exc:
                    problems.append({"stage": stage, "file": p.name, "problem": str(exc)})
                    continue
                if fm_card is None:
                    problems.append({"stage": stage, "file": p.name,
                                     "problem": "a .js/.jsx card must open with a /* --card-- front-matter block naming its name and plain"})
                    continue
            if p.suffix != ".py":
                if p.suffix not in (".js", ".jsx") or p.name.startswith("_"):
                    problems.append({"stage": stage, "file": p.name, "problem": "only .py, .js and .jsx files are read; this one was skipped"})
                    continue
                js_id = p.stem
                missing = [k for k in ("name", "plain", "exempt") if not fm_card.get(k)]
                if missing:
                    problems.append({"stage": stage, "file": p.name,
                                     "problem": f"front-matter is missing {', '.join(missing)}"})
                    continue
                if js_id in seen:
                    problems.append({"stage": stage, "file": p.name,
                                     "problem": f"id {js_id!r} is already used by {seen[js_id]}"})
                    continue
                seen[js_id] = f"{stage}/{p.name}"
                cards.append({"id": js_id, "name": str(fm_card["name"]), "plain": str(fm_card["plain"]),
                              "exempt_reason": str(fm_card["exempt"]),
                              "stage": stage, "src": f"engine/{stage}/{p.name}", "migrated": False,
                              "calculates": False, "runs": "browser", "boot": fm_card.get("boot"),
                              "lane": str(fm_card["lane"]) if fm_card.get("lane") else None,
                              "file": f"{stage}/{p.name}", "uses": [str(u) for u in fm_card.get("uses") or []],
                              "produces": None, "produces_mirror": False, "reports": False,
                              "sha": _sha(p), "computes": False, "describe": False})
                continue
            if p.name.startswith("_"):          # a shared helper, not a card
                continue
            try:
                facts = module_facts(p)
            except Exception as exc:            # noqa: BLE001 — a broken card is reported, not fatal
                problems.append({"stage": stage, "file": p.name,
                                 "problem": f"does not import: {type(exc).__name__}: {str(exc)[:160]}"})
                continue
            card = facts["card"]
            if not isinstance(card, dict):
                problems.append({"stage": stage, "file": p.name, "problem": "defines no CARD = {...}"})
                continue
            missing = [k for k in REQUIRED_KEYS if not card.get(k)]
            if missing:
                problems.append({"stage": stage, "file": p.name, "problem": f"CARD is missing {', '.join(missing)}"})
                continue
            if card["id"] != p.stem:
                problems.append({"stage": stage, "file": p.name,
                                 "problem": f"CARD id {card['id']!r} must be the file's own name {p.stem!r}"})
                continue
            if card["id"] in seen:
                problems.append({"stage": stage, "file": p.name,
                                 "problem": f"id {card['id']!r} is already used by {seen[card['id']]}"})
                continue
            seen[card["id"]] = f"{stage}/{p.name}"
            cards.append({**card, "stage": stage, "file": f"{stage}/{p.name}", "uses": [str(u) for u in facts["uses"]],
                           "produces": ("compute" if facts["compute"] else
                                        "run" if facts["run"] else None),
                           "produces_mirror": facts["run"],
                           "reports": facts["measure"],
                           "sha": _sha(p),
                          "computes": facts["compute"],
                          "describe": facts["describe"]})
    counts = {s: sum(1 for c in cards if c["stage"] == s) for s in STAGES}
    return {"cards": cards, "problems": problems, "stages": counts,
            "files": sum(counts.values())}


def figure_shims(cards: list[dict], deck_order: list[str] | None = None) -> list[dict]:
    """Turn the cards that declare `draws` into runnable figure definitions.

    A figure card says which function in `py_mortality/figures.py` it draws and which
    calculations it needs; this builds the shim that calls it, in the order the study's
    report card puts its printed pages. No list of figures exists anywhere else, so adding a
    card adds a figure and deleting one takes the drawing with it (D-782).
    """
    order = [str(b) for b in (deck_order or [])]
    shims: list[dict] = []
    for c in cards:
        d = c.get("draws")
        if not isinstance(d, dict) or not d.get("fn"):
            continue
        fn, args = str(d["fn"]), [a for a in (d.get("args") or [])]
        shims.append({
            "id": c["id"], "name": c.get("name", c["id"]), "note": c.get("plain", ""),
            "fn": fn, "args": args, "generated": True,
            "view": c.get("view"), "tone": c.get("tone"),
            "inputs": ["calc:" + str(n) for n in (c.get("drawInputs") or [])],
            "code": "def run(ctx):\n    return ctx[\"figures\"].card("
                    + ", ".join([repr(fn)] + [repr(a) for a in args]) + ")",
        })
    shims.sort(key=lambda c: (order.index(c["id"]) if c["id"] in order else len(order), c["id"]))
    return shims


def figure_registry(cards: list[dict], first_party: list[dict]) -> list[dict]:
    """The study's runnable cards: what the exporter already carried, plus every figure its
    own cards declare, ordered by the study's report card (D-782)."""
    rep = report_arrangement(cards) or {}
    order = [str(r.get("block")) for r in (rep.get("deck") or [])]
    kept = [c for c in first_party if not str(c.get("id", "")).startswith("fig-")]
    return kept + figure_shims(cards, order)


def assumption_store(cards: list[dict], root=None) -> Path:
    """Where this study keeps its editable assumptions, as its own name card declares it.

    The store's path used to be typed into the exporter and the save endpoint, so a second study had to
    take this study's file. The card that names the study may now name its store; the default is this
    folder's `defs/definitions.json`, and a path that tries to leave the project is refused (D-796).
    """
    card = declarer(cards, "name_shown", "the study's own name")
    rel = str((card or {}).get("assumption_store") or "defs/definitions.json")
    base = Path(root) if root else Path(__file__).resolve().parents[1]
    target = (base / rel).resolve()
    if rel.startswith("/") or ".." in Path(rel).parts or base.resolve() not in target.parents:
        raise RuntimeError(f"the study declares its assumption store outside the project: {rel!r}")
    return target


def assumption_store_for(root=None) -> Path:
    """`assumption_store` for the study's own engine folder, so no script has to spell a path."""
    base = Path(root) if root else Path(__file__).resolve().parents[1]
    return assumption_store(scan(base / "engine")["cards"], base)


def declarer(cards: list[dict], key: str, what: str):
    """The one card that declares `key` — found by what it declares, never by a reserved id.

    The engine used to look up cards by the names `report`, `ask`, `causes` and `study`, which meant a
    study could not call its line items anything else: a cashflow projection has accounts, not causes,
    and its author should not have to name a card `causes` to have it read. Now the declaration is the
    handle — the card that declares `frames` is the ask guide, whoever it is called — and two cards
    claiming the same role is refused rather than resolved by alphabetical order (D-796).
    """
    hits = [c for c in cards if c.get(key) is not None]
    if not hits:
        return None
    if len(hits) > 1:
        raise RuntimeError(what + " is declared by two cards — "
                           + ", ".join(f"engine/{c.get('stage')}/{c.get('id')}.py" for c in hits)
                           + f" — one card owns `#{key}`")
    return hits[0]


def undeclared_uses(cards: list[dict]) -> list[str]:
    """Names every card that leans on another card this folder no longer holds.

    A card is not a leaf (D-842): when one is deleted, the cards that named it are left pointing at
    nothing, and a study that reads a missing card is worse than one that refuses to run. This is the
    generic version of what the export discovered the hard way in the live app, so the reader says it
    up front rather than leaving it to a downstream figure or a page that prints blanks.
    """
    have = {str(c.get("id")) for c in cards}
    out: list[str] = []
    for c in cards:
        for ref in (c.get("uses") or []):
            ref = str(ref)
            if ref and ref not in have:
                out.append(f"{where(c)} uses '{ref}', which this study no longer has — "
                           "delete the use or restore the card")
    return out


def contract_conflicts(cards: list[dict]) -> list[str]:
    """Name any card that produces its figures two ways.

    A card may produce figures one way and report on them separately — `measure(ctx)` is a report, not a
    second producer. But a card that is both a folder computation and a mirror calculation could answer
    two different questions with two different numbers, and nothing in the bundle would say which printed.
    The census in round 385 found every card today declares at most one producer, so this refuses a hazard
    rather than describing one (D-796).
    """
    out: list[str] = []
    for c in cards:
        if c.get("produces") == "compute" and c.get("produces_mirror"):
            out.append(f"{where(c)} produces figures two ways — it declares both `compute(ctx)` and "
                       "`run(ctx)`; a card picks one producer and `measure(ctx)` to report on it")
    return out


def where(card: dict) -> str:
    return "engine/" + str(card.get("file") or f"{card.get('stage')}/{card.get('id')}.py")


def report_arrangement(cards: list[dict]) -> dict | None:
    """Publish the study's own arrangement of its output, as the `report` card declares it.

    Which block answers which printed page, which questions the story asks, and which printed
    graphs this study never draws is study content, so the page is handed it rather than keeping a
    copy. No card, nothing: a study that deletes its report card gets no default report, which is
    the point of putting it on a card (D-779).
    """
    rep = declarer(cards, "deck", "the study's printed arrangement")
    if not rep:
        return None
    return {
        "card": "engine/" + str(rep.get("file") or "outputs/report.py"),
        "sha": rep.get("sha"),
        "questions": [str(q) for q in (rep.get("questions") or [])],
        "deck": [dict(r) for r in (rep.get("deck") or []) if isinstance(r, dict)],
        "notDrawn": [str(x) for x in (rep.get("notDrawn") or [])],
        "blocks": block_names(rep),
    }


def block_names(rep: dict) -> list[dict]:
    """Name every block the report arrangement can show, from the report card alone.

    The card names its blocks; a block that only appears as a printed deck row is named by what that
    row prints. Nothing here invents a study's words: a block with neither is left unnamed so the
    gate can refuse it, and the page falls back to the bare id rather than a caption of its own.
    """
    named = {str(b.get("id")): {"id": str(b.get("id")), "name": str(b.get("name") or ""),
                                "kind": str(b.get("kind") or "")}
             for b in (rep.get("blocks") or []) if isinstance(b, dict) and b.get("id")}
    out: list[dict] = [named[str(q)] for q in (rep.get("questions") or []) if str(q) in named]
    for row in (rep.get("deck") or []):
        if not isinstance(row, dict):
            continue
        bid = str(row.get("block") or "")
        if not bid or bid in {o["id"] for o in out}:
            continue
        out.append(named.get(bid) or {"id": bid, "name": str(row.get("prints") or ""), "kind": "figure"})
    for bid, row in named.items():
        if bid not in {o["id"] for o in out}:
            out.append(row)
    return out


def story_arrangement(cards: list[dict], ctx: dict, engine_dir=None) -> dict | None:
    """The study's own story content, per frame, as its `story_blocks` card declares it.

    The story flow's frame *list* has been card data since D-796 (the ask card names each frame); the
    frame *bodies* were still typed views keyed to one study's frame keys, so a second study's frames
    fell through to "this page has no view for it". A study now publishes its story content here: a
    card declaring `story_blocks` returns, from its own `measure(ctx)`, a map of frame key -> the
    generic blocks (h2/md/metrics/table/linechart/figure…) that frame renders. The figures come from
    the compute chain in `ctx`, so the page draws them and never calculates one. No card, nothing: a
    study that publishes no story content keeps the specialized views it routes to, or says it has none.
    """
    card = declarer(cards, "story_blocks", "the study's story content")
    if not card:
        return None
    static = card.get("story_blocks")
    if callable(static):
        return static(ctx) or {}
    root = Path(engine_dir) if engine_dir else Path(__file__).resolve().parents[1] / "engine"
    path = root / str(card.get("file") or "outputs/story.py")
    if path.is_file():
        src = path.read_text(encoding="utf-8")
        if "def measure(ctx)" in src:
            env = confine.run_card_file(path, "measure", dict(ctx), extra_roots=[root])
            if env.get("kind") != "ok":
                raise RuntimeError(f"engine/{card.get('file') or 'outputs/story.py'}: {env.get('msg')}")
            measured = env.get("value")
            if isinstance(measured, dict):
                return measured
    return dict(static) if isinstance(static, dict) else {}


def guide_frames(card: dict) -> list[dict]:
    """The study's frames as the story and the dock both need them: a route key, a name, an icon.

    The story's navigation used to keep its own list of frame names beside the dock's, so the two
    could disagree and a study with five frames still showed seven tabs. The card declares each frame
    once; this refuses a frame that cannot be navigated to — no name, no route key, a key already
    taken, or an icon the story has nothing to draw (D-796).
    """
    out: list[dict] = []
    seen: dict[str, str] = {}
    for i, f in enumerate(card.get("frames") or [], start=1):
        if not isinstance(f, dict):
            raise RuntimeError(f"{where(card)} frame {i} is not a frame — declare name, key and icon")
        name = str(f.get("name") or "").strip()
        key = str(f.get("key") or "").strip()
        if not name:
            raise RuntimeError(f"{where(card)} frame {i} has no `name` — the story prints it in the "
                               "tab and the dock prints it in every answer")
        if not key:
            raise RuntimeError(f"{where(card)} frame {i} ({name}) has no `key` — the story routes to "
                               "it, so it needs one")
        if key in seen:
            raise RuntimeError(f"story frame key {key} is claimed by {seen[key]} and {name} — "
                               "one frame per key")
        seen[key] = name
        if not str(f.get("icon") or "").strip():
            raise RuntimeError(f"{where(card)} frame {i} ({name}) declares no `icon` — the story "
                               "draws one per frame")
        out.append({"frame": int(f.get("frame") or i), "key": key, "name": name,
                    "icon": str(f["icon"]).strip(), "describes": str(f.get("describes") or ""),
                    # a frame may offer the questions it can actually answer, in the study's own words
                    "suggests": [str(q).strip() for q in (f.get("suggests") or []) if str(q).strip()],
                "tagline": str(f.get("tagline") or ""),
                "addable": bool(f.get("addable")),
                # a frame may declare that it shows a run's results: the story keeps those frames
                # empty until a run has finished in the tab or a saved run is opened (owner 2026-12-14)
                "needsRun": bool(f.get("needsRun")),
                # a frame may declare which nav line it belongs to: the story groups its tabs by
                # this word, so "the pipeline" and "the advance line" are the study's vocabulary,
                # not the page's (owner 2026-12-19). Empty means the main line.
                "line": str(f.get("line") or "").strip(),
                "hint": str(f.get("hint") or ""),
                "lead": str(f.get("lead") or "")})
    return out


def year_words(latest_year) -> dict:
    # What this build means by "last year" and "the year before", so no page has to do sums.
    #
    # The dock turned a reader's English into a year by subtracting from a year literal typed
    # into `ask.jsx`, and the value it meant to read was never published, so every study this
    # page served was answered about one fixed calendar year (D-796).
    y = int(latest_year)
    return {"latest": str(y), "prior": str(y - 1), "before": str(y - 2)}


def _published_findings(cards):
    # The story's findings, as the study declares them: words, icon and the figure
    # each one points at. The page binds each key to a measurement; it no longer
    # writes the questions, so a second study's card rewrites them on its own.
    out, seen = [], set()
    for c in cards or []:
        for f in (c.get("findings") or []):
            key = str((f or {}).get("key") or "").strip()
            q = str((f or {}).get("q") or "").strip()
            if not key or not q or key in seen:
                continue
            seen.add(key)
            out.append({"key": key, "q": q, "icon": str((f or {}).get("icon") or ""),
                        "fig": str((f or {}).get("fig") or ""),
                        "drill": str((f or {}).get("drill") or "")})
    return out


def ask_guide(cards: list[dict]) -> dict | None:
    """Publish what the ask dock may say about this study, as its `ask` card declares it.

    Which frame is which and what kind of app this is are the study's words, so the dock is handed
    them rather than carrying mortality vocabulary in a javascript file. No card, nothing: a study
    that deletes the card gets a dock that says it has no guide, which is the point (D-707).
    """
    card = declarer(cards, "frames", "the study's frame guide")
    if not card:
        return None
    return {
        "stage_blurbs": dict(((declarer(cards, "stage_blurbs", "the study's stage blurbs") or {}) .get("stage_blurbs") or {})),
        "name_rule": dict(((declarer(cards, "name_rule", "how this study names its files") or {}).get("name_rule") or {})),
        "findings": _published_findings(cards),
        "greeting": str(((declarer(cards, "greeting", "how this study greets") or {}).get("greeting") or "")),
        "knows": [str(k).strip() for k in ((declarer(cards, "knows", "what this study can answer") or {}).get("knows") or []) if str(k).strip()],
        "knows_chips": [str(k).strip() for k in ((declarer(cards, "knows_chips", "the chips this study offers") or {}).get("knows_chips") or []) if str(k).strip()],
        "card": "engine/" + str(card.get("file") or "outputs/ask.py"),
        "sha": card.get("sha"),
        "identity": (study_words(cards) or {}).get("identity") or str(card.get("identity") or ""),
        "frames": guide_frames(card),
        # the question table and the dock's own voice ride the same rail: found by what a card
        # declares, never by a reserved id; absence is published (the dock says it has no table).
        "intents": [i for i in (((declarer(cards, "intents", "the study's ask question table") or {}).get("intents")) or []) if isinstance(i, dict) and i.get("id")],
        "voice": dict(((declarer(cards, "voice", "how the ask dock talks about itself") or {}).get("voice") or {})),
    }


def cause_aggregates(cards: list[dict]) -> tuple[list[str], list[str]]:
    """Which rows of the published cause table are whole totals, and what a total's label starts with.

    The study's own tables mark totals in their own words — "TOTAL - all causes", a respiratory
    subtotal — and a page that spots them by testing label spellings against a regular expression
    quietly counts a total as a cause the moment the wording changes. The card names the totals it
    expects and the beginnings that mean a total, so a renamed total is *refused* rather than guessed
    (D-796). Returns `(labels, hints)`, both empty when no card declares them.
    """
    card = declarer(cards, "aggregate_labels", "which published rows are whole totals")
    if not card:
        return [], []
    return ([str(x) for x in (card.get("aggregate_labels") or [])],
            [str(x).lower() for x in (card.get("aggregate_hints") or [])])


def cause_words(cards: list[dict]) -> tuple[list[str], dict[str, str]]:
    """The causes a study publishes, and how its source spells them.

    Which causes exist is the study's, not the exporter's: a cashflow study has accounts, not
    "Flu Only". The cause card names its columns and any rename its source needs, so retargeting the
    engine means editing that card and nothing else (D-796). Returns `(columns, renames)`.
    """
    card = declarer(cards, "fact_columns", "the study's published columns")
    if card is None:
        raise RuntimeError("the study publishes its row columns nowhere — declare `fact_columns` on the "
                           "card that owns that table")
    cols = [str(c) for c in (card.get("fact_columns") or [])]
    if not cols:
        raise RuntimeError(f"{where(card)} declares a table with no columns — `fact_columns` is empty")
    totals = {str(x) for x in (card.get("aggregate_labels") or [])}
    both = [c for c in cols if c in totals]
    if both:
        raise RuntimeError("the column list includes a whole total: " + ", ".join(both)
                           + " — a total is not one of the things it totals; the card names its totals "
                           "under `aggregate_labels`")
    renames = card.get("column_renames") or {}
    if not isinstance(renames, dict) or any(not isinstance(k, str) or not isinstance(v, str)
                                            for k, v in renames.items()):
        raise RuntimeError(f"{where(card)}: `column_renames` must map one spelling to another")
    return cols, {str(k): str(v) for k, v in renames.items()}


def cause_words_for(engine_dir=None) -> tuple[list[str], dict[str, str]]:
    """`cause_words` for the study's own engine folder, so no script has to spell a path."""
    root = Path(engine_dir) if engine_dir else Path(__file__).resolve().parents[1] / "engine"
    return cause_words(scan(root)["cards"])


def word_band(cards: list[dict], engine_dir, ui_text: str | None = None) -> list[dict]:
    """The AI-assistance band: cards that publish WORDS, not answers.

    A card here declares `calculates: False` and claims no answer place, so the answer band
    cannot list it; the engine page must still show it, or a reader cannot find where the
    assistant's words live. Each entry carries the card's own python, so the code on screen
    is the file's bytes — same promise every calculation card makes (owner 2026-12-16).
    """
    meta = {"id", "name", "plain", "stage", "src", "migrated", "calculates", "exempt_reason",
            "USES", "answer",
            # the folder scan's own stamps — bookkeeping, not what the card declares
            "computes", "describe", "produces", "produces_mirror", "reports", "sha", "uses", "file",
            "runs", "boot"}
    words: list[dict] = []
    for card in cards:
        if (card.get("stage") not in ("outputs", "inference", "pivots")
                or card.get("calculates") is not False or card.get("answer") is not None):
            continue
        cid = str(card.get("id"))
        rel = str(card.get("file") or f"outputs/{cid}.py")
        path = engine_dir / rel
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        entry = {"id": cid, "name": str(card.get("name") or cid),
                 "plain": str(card.get("plain") or ""),
                 # the card's own honesty, carried into the published band and the graph node:
                 "calculates": False,
                 "declares": sorted(k for k in card if k not in meta),
                 "file": f"engine/{rel}"}
        entry["lane"] = str(card.get("lane") or "assistant")
        if rel.endswith((".js", ".jsx")):
            # the card IS its code: the browser ships these exact bytes — dock-booted or bundled
            entry["lang"] = "jsx" if rel.endswith(".jsx") else "js"
            entry["js"] = text
            if card.get("boot") is not None:
                entry["boot"] = int(card["boot"])
        else:
            entry["lang"] = "py"
            entry["code"] = text
        words.append(entry)
    words.sort(key=lambda w: w["id"])
    return words


def stage_band(outputs: list[dict], stage: str) -> list[dict]:
    """One lens on the answer entries: the cards that belong to a named engine stage.

    The bands stay views over one answer list — the frames, the record store and the door all
    read the same entries; a section only asks which stage registered each card.
    """
    return [e for e in outputs if e.get("stage") == stage]


def ai_boot(words: list[dict]) -> list[dict]:
    """The assistant code the app must execute to assist: every .js card's bytes, in boot order.

    A study that ships none gets an empty list — the dock then answers with the honest shrug,
    which is the same absence rule every other card kind follows.
    """
    return [{"id": w["id"], "boot": int(w.get("boot") or 0), "code": w["js"]}
            for w in sorted((w for w in words if w.get("lang") == "js"),
                            key=lambda w: (int(w.get("boot") or 0), w["id"]))]


def answer_band(cards: list[dict], measured: dict | None = None) -> list[dict]:
    """The Output band, assembled from the cards that are answers.

    Order, name, description, which view opens, what colour the card is, which assumptions it rests on:
    all of it was a literal inside `scripts/export_control.py`, typed a second time next to the card that
    already said the same words. A card declares `answer` for its place, plus `view`/`tone` (and a
    `dataset` for a re-cut table), and may say which of its lines the run should fill in with what this
    build measured — `plain_measured: "checks"` means the run's `checks` string replaces the card's
    standing description. Nothing here calculates; a card that claims a place without saying where it
    opens stops the run by name (D-796).
    """
    measured = measured or {}
    out: list[dict] = []
    seen: dict[str, str] = {}
    for card in sorted((c for c in cards if c.get("answer") is not None), key=lambda c: int(c["answer"])):
        cid = str(card.get("id"))
        place = str(card["answer"])
        if place in seen:
            raise RuntimeError(f"answer place {place} is claimed by {seen[place]} and {cid} — "
                               "one output per place")
        seen[place] = cid
        if not card.get("view"):
            raise RuntimeError(f"{card.get('file') or cid} is in an answer band but declares no "
                               "`view` — the page would not know what to open")
        entry = {"id": cid, "stage": str(card.get("stage") or "outputs"),
                 "name": str(card.get("name") or cid),
                 "plain": str(measured.get(str(card.get("plain_measured") or ""), card.get("plain")) or ""),
                 "view": str(card["view"])}
        if card.get("dataset"):
            entry["dataset"] = str(card["dataset"])
        entry["tone"] = str(card.get("tone") or "plain")
        if card.get("defs"):
            entry["defs"] = [str(d) for d in card["defs"]]
        out.append(entry)
    return out


MEASURED_FIELDS = ("badge", "stats", "preview", "checks", "sheets")


def measure_stage(cards: list[dict], ctx: dict, order_key: str, required: tuple[str, ...],
                  stage_dir: str, front: tuple[str, ...] = (), dedupe: bool = False,
                  engine_dir=None, mem_mb=None) -> list[dict]:
    """Ask every card placed in a band to produce its own description of itself.

    Which cards a band shows, and in what order, is the card's declaration (`order_key`); how each one
    is measured was a literal inside `scripts/export_control.py`, so retargeting the engine meant
    editing the pipeline that exports it. A card declares the loaded data it needs under `measures` and
    returns the entry its band renders. Three failures stop the run and name the card: a card placed in
    a band that measures nothing, a card asking for data this study never loaded, and a measurement
    missing a part the page renders (D-796).
    """
    root = Path(engine_dir) if engine_dir else Path(__file__).resolve().parents[1] / "engine"
    out: list[dict] = []
    seen: dict[str, str] = {}
    for card in sorted((c for c in cards if c.get(order_key) is not None),
                       key=lambda c: int(c[order_key])):
        cid = str(card.get("id"))
        if dedupe:
            place = str(card[order_key])
            if place in seen:
                raise RuntimeError(f"{order_key} place {place} is claimed by {seen[place]} and {cid}"
                                   " — one card per place")
            seen[place] = cid
        missing_data = [str(k) for k in (card.get("measures") or []) if k not in ctx]
        if missing_data:
            raise RuntimeError(f"engine/{stage_dir}/{cid}.py measures on "
                               + ", ".join(missing_data) + " — this study never loaded that data")
        path = root / str(card.get("file") or f"{stage_dir}/{cid}.py")
        if not path.is_file():
            raise RuntimeError(f"engine/{stage_dir}/{cid}.py is in the registry but its file is not "
                               f"under {root} — a card whose bytes cannot be read measures nothing, "
                               "so the run stops here instead of printing an empty entry")
        src = path.read_text(encoding="utf-8")
        if "def measure(ctx)" not in src:
            raise RuntimeError(f"engine/{stage_dir}/{cid}.py sits in the band but measures nothing — "
                               "add `def measure(ctx)` to the card")
        # measured in the confined child too (A12): a measure card gets the same wall as a
        # compute card — no writes, no network, its declared slice of the loaded study only.
        env = confine.run_card_file(path, "measure", dict(ctx), extra_roots=[root],
                                    **({"mem_mb": mem_mb} if mem_mb else {}))
        kind = str(env.get("kind"))
        if kind == "syntax":
            raise RuntimeError(f"engine/{stage_dir}/{cid}.py does not import: {env.get('msg')}")
        if kind != "ok":
            raise RuntimeError(f"engine/{stage_dir}/{cid}.py: {env.get('msg')}")
        measured = env.get("value")
        if not isinstance(measured, dict):
            raise RuntimeError(f"engine/{stage_dir}/{cid}.py: measure(ctx) returned "
                               f"{type(measured).__name__}, not a measurement")
        absent = [f for f in required if f not in measured]
        if absent:
            raise RuntimeError(f"engine/{stage_dir}/{cid}.py: its measurement has no "
                               + ", ".join(absent) + " — the page renders each of them")
        if card.get("defs") and "defs" not in measured:
            # a card also names the assumptions its entry rests on, when it says so
            measured = dict(measured, defs=[str(d) for d in card["defs"]])
        if front:
            # the published order of a calculate entry leads with id, name and plain
            head = {"id": cid}
            for key in front:
                head[key] = str(measured.pop(key, None) or card.get(key) or "")
            head.update(measured)
            out.append(head)
        else:
            out.append(dict(measured, id=cid))
    return out


LIB_FIELDS = ("name", "library", "version", "installed", "purpose")


def measure_libraries(cards: list[dict], ctx: dict, engine_dir=None) -> list[dict]:
    """The Libraries band — the ONE place the study declares every Python library it uses.

    Ordered before the inputs: a study must say what it stands on before it says what it reads.
    Each library card records its version, purpose and what uses it; the band also stamps the
    actually-installed version so a drift between the record and the environment is visible, not
    hidden. This band is the import allowlist — `library_check` refuses any third-party import the
    study has not declared here (the one place, nowhere else).
    """
    return measure_stage(cards, ctx, "order", LIB_FIELDS, "libraries", engine_dir=engine_dir)


def measure_inputs(cards: list[dict], ctx: dict, engine_dir=None, mem_mb=None) -> list[dict]:
    """Ask every input card in the band to produce its own measurement.

    Which inputs a study has, and in what order, has been the cards' decision since round 359; *how*
    each one is measured was still a literal list inside `scripts/export_control.py`, so retargeting
    the engine at another study meant editing the pipeline that exports it. Each card now declares the
    pieces of loaded data it needs under `measures` and returns its badge, stats, preview, checks and
    sheets. Three failures stop the run and name the card: a card in the band that measures nothing, a
    card asking for data this study never loaded, and a measurement missing a part the page renders.
    """
    return measure_stage(cards, ctx, "band", MEASURED_FIELDS, "inputs", engine_dir=engine_dir,
                         mem_mb=mem_mb)


JOB_FIELDS = ("status", "ego", "preview", "view")


def measure_jobs(cards: list[dict], ctx: dict, engine_dir=None, mem_mb=None) -> list[dict]:
    """The Calculate band, from the cards that do the calculating (D-796)."""
    return measure_stage(cards, ctx, "job", JOB_FIELDS, "calculations", ("name", "plain"),
                         dedupe=True, engine_dir=engine_dir, mem_mb=mem_mb)


def study_words(cards: list[dict]) -> dict | None:
    """The study's own name, and the sentences that carry it, from the `study` card.

    The header brand, the browser tab, the engine page's heading, the exported file's name and the words
    a model is told about the study were four strings typed into the reader's files — one of them into a
    build template that the bundle cannot reach at all. They are the study's words, so a study swap edits
    one card (D-796). `None` when no card declares them, which the page renders as "this study".
    """
    card = declarer(cards, "name_shown", "the study's own name")
    if not card:
        return None
    return {
        "name": str(card.get("name_shown") or ""),
        "tabTitle": str(card.get("tab_title") or ""),
        "engineHeading": str(card.get("engine_heading") or ""),
        "identity": str(card.get("identity") or ""),
        "reportStem": str(card.get("report_stem") or ""),
    }


def study_words_for() -> dict | None:
    """`study_words` for the engine's own folder, so no caller has to spell a path."""
    return study_words(scan(Path(__file__).resolve().parents[1] / "engine")["cards"])


def cause_rows_for(frame) -> list[dict]:
    """`cause_rows` for the engine's own folder, so no caller has to spell a path."""
    return cause_rows(scan(Path(__file__).resolve().parents[1] / "engine")["cards"], frame)


def cause_rows(cards: list[dict], frame) -> list[dict]:
    """Publish the deck's cause table with each row stamped: its number, and whether it is a total.

    The script that writes the bundle must not be a calculator (D-079), and the page must not classify
    rows by label (D-796), so the rounding agreement and the aggregate decision are done here, from the
    `causes` card's declaration. A card that names a total the table does not print, or leaves a total
    unnamed, stops the run: a table whose totals quietly changed spelling would otherwise start listing
    a subtotal as a cause of death.
    """
    import pandas as pd

    labels, hints = cause_aggregates(cards)
    if not labels:
        raise RuntimeError("no card declares which cause rows are whole totals — add "
                           "'aggregate_labels' to engine/outputs/causes.py")
    named = set(labels)
    printed = {str(r.cause) for r in frame.itertuples()}
    unnamed = [str(r.cause) for r in frame.itertuples()
               if str(r.cause).strip().lower().startswith(tuple(hints)) and r.cause not in named]
    if unnamed:
        raise RuntimeError("the cause table has totals no card names: " + "; ".join(unnamed)
                           + " — add them to aggregate_labels on engine/outputs/causes.py")
    absent = [x for x in labels if x not in printed]
    if absent:
        raise RuntimeError("engine/outputs/causes.py names totals this table does not print: "
                           + "; ".join(absent))
    rows: list[dict] = []
    for r in frame.itertuples():
        text = "–" if pd.isna(r.excess) else f"{r.excess:+,.0f}"
        stamped = None if pd.isna(r.excess) else int(round(r.excess))
        if text != "–" and int(text.replace(",", "").replace("+", "")) != stamped:
            raise RuntimeError(f"{r.cause}: the stamped excess {stamped} is not the {text} this "
                               "table prints — one of the two is a second calculator")
        rows.append({"Cause of death": r.cause, "Excess deaths": text,
                     "excessValue": stamped, "aggregate": bool(r.cause in named),
                     "% vs baseline": "–" if pd.isna(r.pct_excess) else f"{r.pct_excess:+.1%}"})
    return rows


def executable(cards: list, engine_dir=None) -> dict:
    """The code a card file itself runs, keyed by the bare card id a mirror card is listed under.

    A calculation may live in exactly one place. `defs/cards.json` used to be the only place a
    first-party card's code could sit, which meant the file a reader opened in `engine/` was a
    description of a calculation rather than the calculation (D-787). A card file that defines
    `run(ctx)` is now the executable, and the JSON entry carries only its name, note and edges.
    """
    import ast
    out: dict = {}
    root = Path(engine_dir) if engine_dir else Path(__file__).resolve().parents[1] / "engine"
    for card in cards:
        path = root / str(card["file"])
        try:
            text = path.read_text(encoding="utf-8")
            tree = ast.parse(text)
        except (OSError, SyntaxError):
            continue
        fn = next((n for n in tree.body
                   if isinstance(n, ast.FunctionDef) and n.name == "run"), None)
        if fn is None:
            continue
        lines = text.splitlines()
        # a file may stand for a card it does not name — the study's story cards are files called
        # `weekly-baseline.py` running a card called `weekly_sdr` — so the binding is declared, not
        # inferred from a filename a reader would have to guess
        key = str(card.get("runs") or str(card["id"]).removeprefix("fp-"))
        out[key] = "\n".join(lines[fn.lineno - 1:getattr(fn, "end_lineno", fn.lineno)])
    return out


def input_conflicts(cards: list, published: list) -> list:
    """Ways this study's inputs are written down in only one place.

    An input card in `engine/inputs/` says where a figure's data arrives from; the run publishes the
    band the reader sees, with what it measured. A band entry with no card is an input nothing
    declares the provenance of, and a `landing`/`assumption` card the band never shows is a claim
    about a source the study does not actually read. Plain-language problems, empty when they agree.
    """
    issues: list = []
    shown = {str(i.get("id")) for i in published}
    cards_by = {str(c["id"]): c for c in cards if c.get("stage") == "inputs"}
    for i in published:
        iid = str(i.get("id"))
        # a reader's uploaded file is an input too, and no engine card is expected to register it
        if str(i.get("kind")) in ("landing", "assumption") and iid not in cards_by:
            issues.append(f"{iid}: the inputs band shows an input no card registers — add "
                          f"engine/inputs/{iid}.py or take it out of the band")
    for cid, card in sorted(cards_by.items()):
        if str(card.get("kind")) in ("landing", "assumption") and cid not in shown:
            issues.append(f"engine/inputs/{cid}.py declares itself a {card.get('kind')} but the study "
                          "never publishes it as an input")
    return issues


def band_conflicts(band_cards: list, measured: list) -> list:
    """Ways the inputs band and the cards disagree about what the study reads.

    Which inputs exist, and in what order, is declared on the cards (`'band': 1`); the run only knows
    how to measure each one. A measurement with no card, a card with nothing loaded for it, or two
    cards claiming one place all mean the study's own list of sources has stopped agreeing with
    itself. Plain-language problems, empty when the two agree.
    """
    issues: list = []
    places: dict = {}
    for c in band_cards:
        pos = str(c.get("band"))
        if not pos.isdigit():
            issues.append(f"engine/inputs/{c.get('id')}.py declares band {c.get('band')!r}; a place in "
                          "the band is a whole number")
            continue
        places.setdefault(pos, []).append(str(c["id"]))
    for pos, ids in sorted(places.items()):
        if len(ids) > 1:
            issues.append(f"band place {pos} is claimed by {' and '.join(sorted(ids))} — one input "
                          "per place")
    declared = {str(c["id"]) for c in band_cards}
    have = set(measured)
    for mid in sorted(have.difference(declared)):
        issues.append(f"{mid}: the study measures an input no card puts in the band — add "
                      f"engine/inputs/{mid}.py with a 'band' place, or stop measuring it")
    for cid in sorted(declared.difference(have)):
        issues.append(f"engine/inputs/{cid}.py claims a place in the band, but nothing is loaded for it")
    return issues


def definition_conflicts(cards: list, store: dict) -> list:
    """Ways this study's assumptions are written down in only one place.

    `defs/definitions.json` is the store the app edits; a card in `engine/definitions/` registers
    that the study has the assumption at all. Either side alone is a study that contradicts itself,
    and a card and the store disagreeing on a name is two assumptions wearing one id. Plain-language
    problems, empty when the study agrees with itself (D-796).
    """
    issues: list = []
    registered = {str(c["id"]) for c in cards if c.get("stage") == "definitions"}
    stated = {str(k) for k in store}
    for cid in sorted(registered.difference(stated)):
        issues.append(f"{cid}: the study registers this assumption but defs/definitions.json "
                      "states nothing about it")
    for cid in sorted(stated.difference(registered)):
        issues.append(f"{cid}: defs/definitions.json states this assumption but no card in "
                      "engine/definitions/ registers it")
    for c in cards:
        if c.get("stage") != "definitions":
            continue
        entry = store.get(c["id"]) or {}
        if entry and str(c.get("name") or "") != str(entry.get("name") or ""):
            issues.append(f"{c['id']}: the card is named {c.get('name')!r} while the study states it "
                          "under another name — an assumption has one name")
    return issues


def definition_conformance(cards: list, store: dict) -> list:
    """The physical guarantee that the SAME definition is the one actually used.

    `definition_conflicts` proves a concept is *stated* once; this proves it is *computed* once.
    A definition binds the one thing that computes it, in whichever protocol the study uses:

      * `source_fn` — the mirror protocol: a calculation runs a named function, and a card claiming
        the definition (`defs: [id]`) must execute that exact function and wire it in `USES`.
      * `computed_by` — the closed-world compute protocol: the definition is computed by one card's
        `compute(ctx)`, and only that card may claim to implement it; everyone else consumes its
        value through `USES` rather than re-computing the concept.

    Either way a second, divergent implementation of the same concept cannot pass. A definition a
    calculation implements but never binds is refused too — absence is published, not assumed.
    Plain-language problems, empty when every use is physically the definition's own (D-875, D-876).
    """
    issues: list = []
    for c in cards:
        if c.get("stage") != "calculations":
            continue
        for did in (c.get("defs") or []):
            entry = store.get(str(did)) or {}
            canonical_fn = entry.get("source_fn")
            canonical_card = entry.get("computed_by")
            if canonical_fn:
                ran = c.get("source_fn") or c.get("runs")
                if ran != canonical_fn:
                    issues.append(f"{c['id']} claims definition {did!r} but executes {ran!r}, not the "
                                  f"definition's own function {canonical_fn!r} — the same definition must be "
                                  f"the function actually run, not a second implementation")
                if str(did) not in (c.get("uses") or []):
                    issues.append(f"{c['id']} claims definition {did!r} but never declares it in USES — "
                                  f"the graph must wire the use it says it implements")
            elif canonical_card:
                if str(c["id"]) != str(canonical_card):
                    issues.append(f"{c['id']} claims definition {did!r}, but that definition is computed by "
                                  f"{canonical_card!r} — only the bound card implements it; consume its value "
                                  f"through USES instead of re-computing the concept")
                elif not c.get("computes"):
                    issues.append(f"{c['id']} is bound to definition {did!r} but defines no compute(ctx) — "
                                  f"the bound card must actually compute the concept")
            else:
                issues.append(f"{c['id']} implements definition {did!r}, but that definition declares no "
                              f"physical binding (source_fn or computed_by) — bind the one function or card "
                              f"that computes it so the same definition is physically used")
    return issues


def evaluate_invariants(invariants: list, values: dict) -> list:
    """Check a definition's declared rules against the figures this run actually published.

    Each invariant is a relationship a wrong number must break, so no answer key is needed: a rate
    is never negative, a rate is not a count, excess is observed minus expected. `values` holds the
    published scalars and arrays the rules name. A rule with no data publishes `no_data` rather than
    a silent pass; a `declared` rule is one a human signs off that is not yet a numeric check. The
    result carries the witness (the min/max/gap) so the sign-off page can show WHY a rule held or
    broke, not just a colour (D-875).
    """
    out: list = []
    for inv in (invariants or []):
        kind = str(inv.get("kind"))
        stmt = str(inv.get("statement", ""))
        res = {"id": inv.get("id"), "kind": kind, "statement": stmt}
        if kind == "declared":
            res.update(state="declared", detail="a rule a person signs off; not a numeric check yet")
        elif kind in ("non_negative", "bounds"):
            vals = values.get(str(inv.get("field")))
            if not vals:
                res.update(state="no_data", detail=f"nothing published for {inv.get('field')!r}")
            else:
                lo_v, hi_v = min(vals), max(vals)
                if kind == "non_negative":
                    ok = lo_v >= 0
                    res.update(state="pass" if ok else "fail",
                               detail=f"min {lo_v:,.3f} · {len(vals):,} values", minimum=lo_v)
                else:
                    lo, hi = float(inv.get("lo", 0)), float(inv.get("hi", 1e12))
                    ok = lo_v >= lo and hi_v <= hi
                    res.update(state="pass" if ok else "fail",
                               detail=f"range {lo_v:,.3f}–{hi_v:,.3f} · bounds {lo:,.0f}–{hi:,.0f}",
                               minimum=lo_v, maximum=hi_v)
        elif kind == "difference":
            tol = float(inv.get("tol", 2))
            try:
                r, a, b = (float(values[str(inv[k])]) for k in ("result", "a", "b"))
                gap = r - (a - b)
                res.update(state="pass" if abs(gap) <= tol else "fail",
                           detail=f"{r:,.1f} vs {a:,.1f} − {b:,.1f} · gap {gap:+,.2f}", gap=gap)
            except (KeyError, TypeError, ValueError):
                res.update(state="no_data", detail="a named figure was not published")
        elif kind == "ratio":
            tol = float(inv.get("tol", 0.5))
            try:
                r = float(values[str(inv["result"])])
                num, den = float(values[str(inv["num"])]), float(values[str(inv["den"])])
                scale = float(inv.get("scale", 1))
                want = num / den * scale if den else float("nan")
                gap = r - want
                res.update(state="pass" if abs(gap) <= tol else "fail",
                           detail=f"{r:,.2f} vs {num:,.1f}/{den:,.1f}×{scale:,.0f} · gap {gap:+,.3f}",
                           gap=gap)
            except (KeyError, TypeError, ValueError, ZeroDivisionError):
                res.update(state="no_data", detail="a named figure was not published")
        else:
            res.update(state="no_data", detail=f"unknown invariant kind {kind!r}")
        out.append(res)
    return out


def resolve_invariant_sources(defs_list: list, card_values: dict) -> dict:
    """Resolve each invariant's declared data source into the flat values the checker reads.

    A definition says where its rule's data lives (`from: {card, path}`), so the general exporter
    extracts it from the study's own computed values without typing a study noun. A pandas column
    or series becomes a list of numbers; a scalar stays a scalar. Card-driven, like everything else
    (D-876).
    """
    values: dict = {}
    for d in (defs_list or []):
        for inv in (d.get("invariants") or []):
            src = inv.get("from")
            field = inv.get("field") or inv.get("result")
            if not src or not field:
                continue
            obj = card_values.get(str(src.get("card")))
            for part in str(src.get("path", "")).split("."):
                if not part:
                    continue
                if isinstance(obj, dict):
                    obj = obj.get(part)
                elif obj is not None and hasattr(obj, "columns") and part in getattr(obj, "columns", []):
                    obj = obj[part]                      # a dataframe column
                else:
                    obj = getattr(obj, part, None)
            if obj is None:
                continue
            if hasattr(obj, "tolist"):
                obj = obj.tolist()
            values[str(field)] = obj
    return values


def executable_files(cards: list, engine_dir=None) -> dict:
    """Which file runs each card, so the page can point at it: {card id: engine/... path}."""
    root = Path(engine_dir) if engine_dir else Path(__file__).resolve().parents[1] / "engine"
    out: dict = {}
    for card in cards:
        try:
            text = (root / str(card["file"])).read_text(encoding="utf-8")
        except OSError:
            continue
        if "def run(ctx)" in text:
            out[str(card.get("runs") or str(card["id"]).removeprefix("fp-"))] = "engine/" + str(card["file"])
    return out


def compute(card: dict, ctx: dict) -> dict:
    """Run one folder card's own calculation in a closed world.

    The card's function sees `ctx["card"]` and `ctx["inputs"]` and nothing else. Every value in
    `inputs` was declared by that card: each name in `CARD["reads"]` is a figure group the run
    published, and each `USES` id is the value of the card it names. A card that could reach the
    whole export is not a node in a graph, it is the pipeline wearing a card's coat — so a card
    that asks for what it never declared refuses in its own words, and the page prints that (D-788).
    """
    engine_root = Path(ctx.get("engineRoot") or (Path(ctx["root"]) / "engine"))
    card_path = engine_root / str(card["file"])
    try:
        facts = module_facts(card_path)
    except Exception as exc:                    # noqa: BLE001
        return {"state": "error", "note": f"engine/{card['file']} does not import: {str(exc)[:160]}"}
    if not facts["compute"]:
        return {"state": "defined", "note": "this card defines what it means but no calculation of its own yet"}
    inputs: dict = {}
    reasons: list[str] = []
    for name in (card.get("reads") or []):
        value = (ctx.get("facts") or {}).get(str(name))
        if value is None:
            reasons.append(f"it declares reads {str(name)!r}, which this run published nothing for")
        else:
            inputs[str(name)] = value
    for ref in (facts["uses"] or []):
        value = (ctx.get("values") or {}).get(str(ref))
        if value is not None:
            inputs.setdefault(str(ref), value)
        elif str(ref) in (ctx.get("failed") or ()):
            # the card upstream ran and produced nothing: this one cannot invent its place, and a
            # figure built on a refusal would be a figure with no reason behind it (D-790)
            reasons.append(f"the card it declares ({ref}) refused or failed, so this figure would "
                           "have been worked out from nothing")
    if reasons:
        return {"state": "refused", "note": f"{card['id']} refused: " + "; ".join(reasons)}
    if not inputs:
        return {"state": "refused",
                "note": f"{card['id']} refused: it declares nothing it reads, so anything it "
                        "printed could only have been invented"}
    # the card runs in the confined child (py_mortality/confine.py): no writes, no network,
    # no imports beyond the study's own world, no second life past its wall clock (A12).
    env = confine.run_card_file(card_path, "compute", {"card": card, "inputs": inputs},
                                extra_roots=[engine_root])
    kind = str(env.get("kind"))
    if kind != "ok":
        note = str(env.get("msg") or "the confined child answered nothing")
        if kind == "syntax":
            return {"state": "error", "note": f"engine/{card['file']} does not import: {note[:150]}"}
        return {"state": "refused", "note": f"{card['id']} refused: {note[:160]}"}
    out = env.get("value")
    if isinstance(out, dict) and "value" in out:
        return {"state": "computed", "value": out["value"], "note": str(out.get("note", ""))[:200],
                "rows": out.get("rows"), "basis": str(out.get("basis", ""))[:400]}
    return {"state": "computed", "value": None, "note": "computed but returned no value the page can print",
            "rows": None, "basis": ""}


def fingerprint(root: Path) -> dict:
    """(path → size·mtime) for every .py in the folder, so a watcher can spot a save."""
    root = Path(root)
    out = {}
    for stage in STAGES:
        d = root / stage
        if not d.is_dir():
            continue
        for p in d.iterdir():
            if p.suffix in (".py", ".js", ".jsx") and not p.name.startswith("_"):
                st = p.stat()
                out[f"{stage}/{p.name}"] = f"{st.st_size}:{int(st.st_mtime)}"
    return out


def tree_stamp(root: Path) -> dict:
    """(path → size·mtime) for every .py under a folder, however deep. `fingerprint` looks at the
    four stage folders of cards; this is what lets a watcher notice an edit to the engine's own
    modules too — the code that lays out the graph matters as much as the card that uses it."""
    root = Path(root)
    if not root.is_dir():
        raise FileNotFoundError(f"nothing to watch at {root}")   # a watcher watching nothing is silent
    out = {}
    for path in sorted(root.rglob("*.py")):
        if path.name.startswith("_") or "venv" in path.parts:
            continue
        st = path.stat()
        out[str(path.relative_to(root))] = f"{st.st_size}:{int(st.st_mtime)}"
    return out


def diff_fp(before: dict, after: dict) -> str:
    """A one-line description of what changed between two fingerprints."""
    added = [k for k in after if k not in before]
    gone = [k for k in before if k not in after]
    changed = [k for k in after if k in before and after[k] != before[k]]
    bits = []
    if added:
        bits.append("+ " + ", ".join(added))
    if changed:
        bits.append("~ " + ", ".join(changed))
    if gone:
        bits.append("- " + ", ".join(gone))
    return "; ".join(bits)
