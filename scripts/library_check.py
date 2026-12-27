#!/usr/bin/env python
"""library_check.py — the Libraries band is the ONE place Python libraries are declared.

Every third-party import anywhere in the engine (engine/ cards, py_mortality/ kernel, scripts/
pipeline) must resolve to a library card in engine/libraries/. An undeclared import is a study
standing on something it never declared — refused, naming the file and the library. The recorded
version must also match what is installed, so the band cannot quietly drift from the environment.

Stdlib and the repo's own modules are not third-party and need no declaration.

Run: .venv/bin/python scripts/library_check.py
"""
from __future__ import annotations

import ast
import importlib.metadata as md
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from py_mortality import enginefolder as ef  # noqa: E402

STDLIB = set(sys.stdlib_module_names)
SCAN_DIRS = ["engine", "py_mortality"]


def declared_libraries():
    cards = ef.scan(ROOT / "engine")["cards"]
    libs = {}
    for c in cards:
        if c.get("stage") == "libraries" and c.get("library") and c["library"] != "stdlib":
            libs[str(c["library"])] = c
    return libs


def local_roots():
    names = {"py_mortality", "__future__"}
    for d in SCAN_DIRS:
        for p in (ROOT / d).rglob("*.py"):
            if "libraries" in p.parts:      # a library card's filename is not a local module
                continue
            names.add(p.stem)
    return names


def imports_of(path: Path):
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError:
        return []
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                out.append((a.name.split(".")[0], node.lineno))
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                out.append((node.module.split(".")[0], node.lineno))
    return out


def main():
    libs = declared_libraries()
    local = local_roots()
    fails, notes = [], []
    seen_used = set()
    for d in SCAN_DIRS:
        for p in sorted((ROOT / d).rglob("*.py")):
            if "__pycache__" in p.parts:
                continue
            for mod, line in imports_of(p):
                if mod in STDLIB:
                    continue
                if mod in libs:
                    seen_used.add(mod)
                    continue
                if mod in local:
                    continue
                fails.append(f"{p.relative_to(ROOT)}:{line} imports '{mod}', which no card in "
                             f"engine/libraries/ declares — declare it there (the one place) or remove it")
    # version drift: the recorded version must be what is installed
    for name, card in sorted(libs.items()):
        try:
            installed = md.version(name)
        except md.PackageNotFoundError:
            fails.append(f"engine/libraries/{card['id']}.py declares '{name}', which is not installed")
            continue
        if str(card.get("version")) != installed:
            fails.append(f"engine/libraries/{card['id']}.py records {name} {card.get('version')} "
                         f"but {installed} is installed — update the record")
    unused = sorted(set(libs) - seen_used)
    for u in unused:
        notes.append(f"  note: '{u}' is declared but nothing in the engine imports it")
    print("library_check — the Libraries band is the one place libraries are declared")
    print(f"  declared libraries: {', '.join(sorted(libs))}")
    for n in notes:
        print(n)
    for f in fails:
        print(f"  FAIL {f}")
    print(f"{len(fails)} failed · {len(libs)} libraries declared")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
