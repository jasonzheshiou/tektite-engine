"""JS one-hop uses checker — the JavaScript twin of card_check.py.

Same law, same teeth, one language later: a JS card may only reach card results and
definitions it DECLARES. The realm already hides every module (no require, no process,
no fetch — js_calc_runner proves that with probes); this checker closes the lineage
hole inside what the card is given: ctx["cards"] and ctx["defs"] keys must be declared.
"""
from __future__ import annotations

import re

# ctx.cards.x / ctx["cards"]["x"] / ctx.cards["x"] / ctx["cards"].x
_CARD_RE = re.compile(
    r"""ctx\s*(?:\.|\[\s*["'])cards["']?\s*\]?\s*(?:\.|\[\s*["'])\s*([\w-]+)""")
_DEF_RE = re.compile(
    r"""ctx\s*(?:\.|\[\s*["'])defs["']?\s*\]?\s*(?:\.|\[\s*["'])\s*([\w-]+)""")
_RUN_RE = re.compile(r"(?:function\s+run\s*\(\s*ctx\s*\)|\b(?:const|let|var)\s+run\s*=\s*(?:async\s*)?(?:\(\s*ctx\s*\)|ctx)\s*=>|\breturn\s+function\s*\(\s*ctx\s*\))")


def scan_refs(code: str) -> tuple[set[str], set[str]]:
    """(card refs, definition refs) the code touches through ctx."""
    return set(_CARD_RE.findall(code)), set(_DEF_RE.findall(code))


def uses_of(code: str) -> list[dict]:
    calcs, defs = scan_refs(code)
    return ([{"kind": "calc", "ref": r} for r in sorted(calcs)]
            + [{"kind": "def", "ref": r} for r in sorted(defs)])


def check(code: str, declared_inputs: list[str], declared_defs: list[str],
          mmap=None, self_id: str | None = None) -> list[str]:
    """Error strings; empty means the JS card is honest about what it touches."""
    errs: list[str] = []
    if not code or len(code.encode("utf-8")) > 64 * 1024:
        return [f"code must be 1–{64 * 1024} bytes"]
    if not _RUN_RE.search(code):
        errs.append("javascript cards must define run(ctx) "
                    '(function run(ctx) { ... } or const run = (ctx) => { ... })')
    calcs, defs = scan_refs(code)
    declared_calc = {r[5:] for r in declared_inputs or []
                     if isinstance(r, str) and r.startswith("calc:")}
    for ref in sorted(calcs):
        if ref != self_id and ref not in declared_calc:
            errs.append(f'code reads ctx["cards"]["{ref}"] but does not declare it — '
                        f'add "calc:{ref}" to inputs')
    for ref in sorted(defs):
        if ref not in (declared_defs or []):
            errs.append(f'code reads ctx["defs"]["{ref}"] but the card does not list '
                        f'"{ref}" in its definitions')
    return errs
