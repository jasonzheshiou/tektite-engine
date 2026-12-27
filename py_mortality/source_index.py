"""Point every Engine card at the code that actually does its arithmetic.

A card in `defs/cards.json` is usually a one-line pointer —

    def run(ctx):
        return ctx["load"].weekly_actual_counts()

which names a calculation without showing it. This module walks that pointer to
the function that computes the number, and reports the real source: the file in
the repo, the line span it occupies, a hash of its bytes, and the text itself.
The Engine shows that text, and saving it writes it back to the same span, so
what a reader sees on screen is the code the run executes (D-079: the engine is
the only calculator — so the engine must also show its own arithmetic).

Two uses:
  build_index(cards)      → every card's resolved chain, shipped inside the bundle
  read_target / write_target → live read and guarded write of one function span
"""
from __future__ import annotations

import ast
import hashlib
import importlib
import inspect
import os
import re
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_HOPS = 4
#: where hand-edited engine code is allowed to live (nothing outside it is writable)
WRITABLE = ("py_mortality/", "engine/", "defs/")


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _repo_rel(path: str) -> str:
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


#: the names a card may reach through ctx, mapped to their py_mortality module
CTX_MODULES = {"load": "load", "analysis": "analysis", "extras": "extras",
               "figures": "figures", "wb": "workbook_charts", "verify": "verify",
               "ibnr": "ibnr", "inference": "inference", "tables": "tables",
               "insights": "insights", "mirror": "mirror"}


def _targets_from_code(code: str) -> list[tuple[str, str]]:
    """Every `ctx["mod"].fn(...)` / `ctx["mod"].card("fig06")` a card body reaches."""
    out: list[tuple[str, str]] = []
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return out
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        f = node.func
        if not (isinstance(f, ast.Attribute) and isinstance(f.value, ast.Subscript)):
            continue
        base = f.value
        # ctx["load"]  →  module name "load"
        if not (isinstance(base.value, ast.Name) and base.value.id == "ctx"):
            continue
        key = base.slice
        mod = key.value if isinstance(key, ast.Constant) and isinstance(key.value, str) else None
        if not mod:
            continue
        if f.attr == "card" and node.args and isinstance(node.args[0], ast.Constant):
            out.append((mod, str(node.args[0].value)))      # ctx["figures"].card("fig06")
        else:
            out.append((mod, f.attr))
    # keep order, drop repeats
    seen: set[tuple[str, str]] = set()
    uniq = []
    for t in out:
        if t not in seen:
            seen.add(t)
            uniq.append(t)
    return uniq


def _one_forward(src: str, module: str) -> tuple[str, str] | None:
    """If a function body only forwards somewhere else, return that next hop."""
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return None
    body = getattr(tree.body[0], "body", [])
    body = [n for n in body if not (isinstance(n, ast.Expr) and isinstance(getattr(n, "value", None), ast.Constant))]
    if len(body) != 1 or not isinstance(body[0], ast.Return):
        return None
    r = body[0].value
    if not isinstance(r, ast.Call):
        return None
    f = r.func
    if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Subscript):
        base = f.value
        if isinstance(base.value, ast.Name) and base.value.id == "ctx":
            key = base.slice
            mod = key.value if isinstance(key, ast.Constant) else None
            if mod:
                if f.attr == "card" and r.args and isinstance(r.args[0], ast.Constant):
                    return (str(mod.value), str(r.args[0].value))
                return (str(mod.value), f.attr)
    if isinstance(f, ast.Name):                       # return _figs101112(...) — same module
        return (module, f.id)
    if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) \
            and f.value.id in CTX_MODULES:            # return load.annual_sdr()
        return (CTX_MODULES[f.value.id], f.attr)
    return None


def describe(module: str, fn: str) -> dict | None:
    """The function itself: file, line span, hash and source. None if it cannot be found."""
    mod_name = CTX_MODULES.get(module, module)
    try:
        mod = importlib.import_module(f"py_mortality.{mod_name}")
        obj = getattr(mod, fn, None)
        if obj is None and hasattr(mod, "FIGS"):                      # figures.py registry
            obj = getattr(mod, "FIGS", {}).get(fn)
        if obj is None or not callable(obj):
            return None
        obj = inspect.unwrap(obj)          # @lru_cache and friends hide the real function
        src = inspect.getsource(obj)
        line = inspect.getsourcelines(obj)[1]
    except (OSError, TypeError, ImportError, AttributeError):
        return None
    rel = _repo_rel(inspect.getfile(obj))
    hop = {"file": rel, "fn": getattr(obj, "__name__", fn), "line": line,
           "nlines": len(src.splitlines()), "sha": _sha(src), "code": src,
           "module": module}
    hop["imports"] = sorted({n for n in re.findall(r"^\s*(?:from|import)\s+([\w.]+)", src, re.M)})
    return hop


def chain(code: str) -> list[dict]:
    """Follow a card's pointers until the arithmetic is in view."""
    hops: list[dict] = []
    queue = _targets_from_code(code)
    seen: set[tuple[str, str]] = set()
    while queue and len(hops) < MAX_HOPS:
        mod, fn = queue.pop(0)
        if (mod, fn) in seen:
            continue
        seen.add((mod, fn))
        hop = describe(mod, fn)
        if not hop:
            continue
        hops.append(hop)
        nxt = _one_forward(hop["code"], hop["module"])
        if nxt:                                        # a thin wrapper: keep walking
            queue.append(nxt)
    return hops


def build_index(cards: list[dict]) -> dict:
    """card id → the functions that actually compute it, with their live hashes."""
    idx: dict[str, dict] = {}
    for c in cards:
        hops = chain(c.get("code", ""))
        if not hops:
            continue
        idx[c["id"]] = {
            "targets": [f"{h['file']}::{h['fn']}" for h in hops],
            "files": sorted({h["file"] for h in hops}),
            "sha": _sha("".join(h["code"] for h in hops)),
            "hops": hops,
        }
    return idx


def card_entry(card_file: str, fn: str = "compute") -> dict | None:
    """A folder card's own arithmetic, with the same provenance a mirror card gets.

    The hop is the card's own `compute` function — its file, its line span, its live hash —
    followed by every engine function it hands work to. A card that computes a figure and shows
    no code is a card hiding its arithmetic, which is the rule every other card is already held
    to (D-724). Returns None when the file defines no `compute`.
    """
    rel_file = "engine/" + card_file            # the join lives here, not in the exporter
    path = ROOT / rel_file
    try:
        text = path.read_text(encoding="utf-8")
        tree = ast.parse(text)
    except (OSError, SyntaxError):
        return None
    entry_fn = next((n for n in tree.body
                     if isinstance(n, ast.FunctionDef) and n.name == fn), None)
    if entry_fn is None:
        return None
    fn = entry_fn
    lines = text.splitlines()
    start, end = fn.lineno - 1, getattr(fn, "end_lineno", fn.lineno)
    src = "\n".join(lines[start:end])
    hops = [{"file": rel_file, "fn": fn.name, "line": fn.lineno, "nlines": end - start,
             "sha": _sha(src), "code": src, "module": None, "writable": False}]
    # a card reaches the engine either by name (`analysis.headline()`) or through the context the
    # mirror cards are written with (`ctx["extras"].covid_comortality()`); both are named here so
    # the provenance always ends at the function that did the arithmetic
    calls = set(re.findall(r"\b(analysis|load|extras|workbook_charts|figures)\.(\w+)\s*\(", src))
    calls |= set(re.findall(r"""ctx\[["'](analysis|load|extras|workbook_charts|figures)["']\]\.(\w+)\s*\(""", src))
    for mod, name in sorted(calls):
        hop = describe(mod, name)
        if hop:
            hops.append(hop)
    return {"targets": [f"{h['file']}::{h['fn']}" for h in hops],
            "files": sorted({h["file"] for h in hops}),
            "sha": _sha("".join(h["code"] for h in hops)),
            "hops": hops}


def target_sha(module: str, fn: str) -> str | None:
    hop = describe(module, fn)
    return hop["sha"] if hop else None


def read_target(module: str, fn: str) -> dict | None:
    """Live read for the Engine: the file's current function text, not the bundle's copy."""
    return describe(module, fn)


def write_target(module: str, fn: str, new_code: str, expected_sha: str) -> dict:
    """Replace one function's span in its own file, only if it is safe to do so.

    Guards, in order: the file must be inside the repo's engine folders; the copy
    on disk must still be the bytes the editor was opened against; the replacement
    must compile; the function name must survive. The write is atomic (temp file in
    the same directory, then os.replace) and refuses rather than half-write.
    """
    cur = describe(module, fn)
    if not cur:
        return {"ok": False, "error": f"no engine function py_mortality.{module}.{fn}()"}
    rel = cur["file"]
    if not rel.startswith(WRITABLE):
        return {"ok": False, "error": f"{rel} is not a hand-editable engine file"}
    if cur["sha"] != expected_sha:
        return {"ok": False, "error": f"{rel} ▸ {fn}() changed since it was opened "
                                      f"(was {expected_sha}, now {cur['sha']}) — reload and try again"}
    new_code = new_code.rstrip("\n") + "\n"
    try:
        tree = ast.parse(new_code)
    except SyntaxError as e:
        return {"ok": False, "error": f"your version does not compile: line {e.lineno}: {e.msg}"}
    names = {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    if fn not in names:
        return {"ok": False, "error": f"the saved text no longer defines {fn}() — keep the function name"}
    path = ROOT / rel
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines(keepends=True)
    head = cur["line"] - 1                      # the `def` line
    end = head + cur["nlines"]                  # one past the last line of the body
    start = head
    while start > 0 and lines[start - 1].lstrip().startswith("@"):
        start -= 1                              # a decorator stack belongs to the function too
    merged = "".join(lines[:start]) + new_code + "".join(lines[end:])
    try:
        compile(merged, rel, "exec")
    except SyntaxError as e:
        return {"ok": False, "error": f"the file would not compile after your edit: line {e.lineno}: {e.msg}"}
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(merged)
        os.replace(tmp, path)
    except OSError as e:
        Path(tmp).unlink(missing_ok=True)
        return {"ok": False, "error": f"could not write {rel}: {e}"}
    after = describe(module, fn)
    return {"ok": True, "file": rel, "fn": fn, "shaBefore": expected_sha,
            "sha": after["sha"] if after else None, "nlines": after["nlines"] if after else None,
            "code": after["code"] if after else new_code, "line": after["line"] if after else None}
