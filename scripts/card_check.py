"""One-hop uses checker — the study's version of two proven ideas:

- **Bazel strict deps**: a target may only use what it declares; an undeclared
  dependency is a build error, not a runtime surprise.
  https://bazel.build/concepts/dependencies
- **dbt ref()/source()**: lineage is built from DECLARED references, so the
  graph can prove where every number comes from in exactly one hop.
- **flake8 F821 / the stdlib ast module**: read the code as a tree and list
  what it names — no execution needed to find what a card touches.

Rule: a card's code may only reach a registered computation (another card's
mirror function or a calc: result) that the card DECLARES in its `inputs`.
Anything else is a library detail and merely listed, never trusted as lineage.
"""
import ast
import re

_MODS = ("load", "analysis", "extras", "wb")


def mirror_map(cards):
    """map 'analysis.weekly_2025' -> card id. Only PURE wrappers claim a
    mirror function — a card whose code is just `return ctx["load"].x()` IS
    that computation; a card that also does other things merely uses it."""
    m = {}
    for c in cards:
        code = c.get("code", "")
        mods, _, _ = scan_refs(code)
        if len(mods) == 1 and _is_wrapper(code, next(iter(mods))):
            m.setdefault(next(iter(mods)), c["id"])
        if c.get("fn"):
            m.setdefault(f"figures.{c['fn']}", c["id"])
    return m


def _is_wrapper(code, mod_fn):
    """code body is exactly `return ctx["mod"].fn(...)` — nothing else."""
    mods, calcs, defs = scan_refs(code)
    if mods != {mod_fn} or calcs or defs:
        return False
    mod, fn = mod_fn.split(".")
    return f'return ctx["{mod}"].{fn}(' in code


def scan_refs(code):
    """What does this code touch? Returns (mod_fn set, calc set, def set)."""
    mods, calcs, defs = set(), set(), set()
    try:
        tree = ast.parse(code)
    except SyntaxError:
        tree = None
    if tree is not None:
        for node in ast.walk(tree):
            # analysis.X / load.X / extras.X / wb.X  (bare module attribute)
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) \
                    and node.value.id in _MODS:
                mods.add(f"{node.value.id}.{node.attr}")
            # ctx["load"].X(...)
            elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Subscript) \
                    and isinstance(node.value.value, ast.Name) and node.value.value.id == "ctx" \
                    and isinstance(node.value.slice, ast.Constant) \
                    and node.value.slice.value in _MODS:
                mods.add(f"{node.value.slice.value}.{node.attr}")
            # ctx["cards"]["x"] and ctx["defs"]["d"]
            elif isinstance(node, ast.Subscript) and isinstance(node.value, ast.Subscript) \
                    and isinstance(node.value.value, ast.Name) and node.value.value.id == "ctx" \
                    and isinstance(node.value.slice, ast.Constant) \
                    and isinstance(node.slice, ast.Constant) \
                    and isinstance(node.slice.value, str):
                which = node.value.slice.value
                if which == "cards":
                    calcs.add(node.slice.value)
                elif which == "defs":
                    defs.add(node.slice.value)
    # regex sweep as a safety net
    mods |= {f"{m}.{f}" for m, f in re.findall(rf'ctx\["({"|".join(_MODS)})"\]\.(\w+)', code)}
    mods |= {f"{m}.{f}" for m, f in re.findall(rf'(?<![\w."])({"|".join(_MODS)})\.(\w+)\s*\(', code)}
    calcs |= set(re.findall(r'ctx\["cards"\]\["([\w-]+)"\]', code))
    defs |= set(re.findall(r'ctx\["defs"\]\["([\w-]+)"\]', code))
    return mods, calcs, defs


def uses_of(code, mmap):
    """Display list for the modal: every touched name, one hop from a card."""
    mods, calcs, defs = scan_refs(code)
    out = []
    for ref in sorted(calcs):
        out.append({"kind": "calc", "ref": ref})
    for ref in sorted(mods):
        target = mmap.get(ref)
        out.append({"kind": "calc" if target else "lib", "ref": target or ref})
    for d in sorted(defs):
        out.append({"kind": "def", "ref": d})
    seen, uniq = set(), []
    for u in out:
        key = (u["kind"], u["ref"])
        if key not in seen:
            seen.add(key)
            uniq.append(u)
    return uniq


def check(code, declared_inputs, declared_defs, mmap, self_id=None):
    """Returns error strings — empty means the card is honest about what it
    touches. declared_inputs look like ["input:cube", "calc:weekly_2025"]."""
    mods, calcs, defs = scan_refs(code)
    declared_calc = {r[5:] for r in declared_inputs
                     if isinstance(r, str) and r.startswith("calc:")}
    errs = []
    for ref in sorted(calcs):
        if ref != self_id and ref not in declared_calc:
            errs.append(f'code reads ctx["cards"]["{ref}"] but does not declare it — '
                        f'add "calc:{ref}" to inputs')
    for ref in sorted(mods):
        target = mmap.get(ref)
        if target and target != self_id and target not in declared_calc:
            errs.append(f"code calls {ref}() — that IS card '{target}', so declare it: "
                        f'"calc:{target}" in inputs')
    for d in sorted(defs):
        if d not in (declared_defs or []):
            errs.append(f'code reads ctx["defs"]["{d}"] but the card does not list "{d}" '
                        f"in its definitions")
    return errs
