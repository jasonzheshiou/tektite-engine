"""
term_check.py — the check that keeps the 📖 Terminology glossary honest.

The glossary's promise (export_react_screens.py) is: *plain-English definitions of
every term used in this app*. Two ways that promise silently rots, and this script
catches both:

    A term defined but never used anywhere else — a dead definition, usually left
    behind when the tab that used it is retired (six tabs were retired on
    2026-12-06; a glossary that still leans on them is lying about coverage).

    A term used heavily in the app but missing from the glossary — the reader hits
    an undefined word, which is exactly what the page exists to prevent.

    .venv/bin/python scripts/term_check.py            # coverage both ways
    .venv/bin/python scripts/term_check.py --terms    # print the glossary

Exit 0 means the glossary and the app agree on the vocabulary. Run it after
editing ``GLOSSARY`` in ``scripts/export_react_screens.py``, after retiring a
tab, or after rewording a headline that introduced a term.

What counts as "the app" is BOTH halves of what a reader can actually see: the
exported block data AND the React source that ships. The source half is found
through main.jsx's import closure — retired files (detaillevel, lab, midlevel)
are excluded on purpose, so dead code can never prop up a dead definition, the
exact lie the retired blocks used to tell from inside bundle.json.

Matching is deliberately forgiving — it splits "SDR (standardised death rate)"
into "SDR" and "standardised death rate" and searches anywhere in that body. It
is not word-boundary aware, so a short alias can match inside a longer word;
that is the safe direction (over-counts usage, never under).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from export_react_screens import GLOSSARY  # noqa: E402

BUNDLE = ROOT / "react_port" / "sample" / "bundle.json"
SRC = ROOT / "react_port" / "src"


def shipped_jsx() -> str:
    """Text of every .jsx file reachable from main.jsx — the source that SHIPS.

    Following the import closure (not rglob) is the whole point: a file no live
    screen imports is dead the same way a retired bundle block was, and must
    not count as usage."""
    entry = (SRC / "main.jsx").resolve()
    live, stack = set(), [entry]
    while stack:
        p = stack.pop()
        if p in live or not p.exists():
            continue
        live.add(p)
        for imp in re.findall(r'from\s+"\./([^"]+)"', p.read_text(encoding="utf-8")):
            stack.append((p.parent / imp).resolve())
    return "\n".join(p.read_text(encoding="utf-8") for p in live)

# Terms a reader must never meet undefined, whatever else the glossary covers.
REQUIRED_TERMS = [
    "actual deaths", "predicted deaths", "excess deaths", "IBNR",
    "95% likely range", "SDR", "trend line", "IBNR", "ISO week",
    "9-week moving average", "H1 / H2", "cumulative SDR",
]

STOP = {
    "the", "and", "for", "with", "that", "this", "from", "they", "have", "were",
    "when", "which", "into", "over", "than", "then", "there", "their", "about",
    "its", "per", "not", "one", "two", "all", "any", "are", "was", "has", "who",
    "how", "why", "what", "who", "out", "she", "his", "our", "you", "but", "can",
    "will", "only", "just", "more", "most", "some", "such", "each", "both", "own",
    "same", "so", "if", "or", "of", "to", "in", "on", "by", "is", "it", "as", "at",
    "be", "we", "do", "no", "an", "a", "vs",
}


def aliases(term: str) -> list[str]:
    """Every spelling a glossary entry can be referred to by, in priority order."""
    t = re.sub(r"[“”\"]", "", term.lower()).strip()
    out: list[str] = [t]
    for outer, inner in re.findall(r"([^(“”\"]+?)\s*\(([^)]+)\)", t):
        out += [outer.strip(), inner.strip()]
    for part in list(out):
        out += [p.strip(" .·—") for p in re.split(r"\s*(?:/| vs )\s*", part)]
    return [a for a in dict.fromkeys(out) if len(a) >= 2]


def key_words(term: str) -> list[str]:
    """Distinctive words left after punctuation is dropped — the last-resort check."""
    return [w for w in re.findall(r"[a-z][a-z0-9%\-]{2,}", term.lower()) if w not in STOP]


def used_terms(*bodies: str) -> set[str]:
    """A term counts as used when an alias OR a distinctive keyword appears in
    a body — matched per body, never across a joined string."""
    return {t for t, _ in GLOSSARY
            if any(any(a in b for a in aliases(t)) or any(w in b for w in key_words(t))
                   for b in bodies)}


def main(argv: list[str]) -> int:
    if "--terms" in argv:
        for t, d in GLOSSARY:
            print(f"{t}\n    {d[:150]}")
        return 0
    if not BUNDLE.exists():
        print(f"missing {BUNDLE} — run scripts/export_react_snapshot.py first")
        return 1

    bundle = json.loads(BUNDLE.read_text(encoding="utf-8"))
    body = json.dumps({k: v for k, v in bundle.items() if k != "terminology"},
                      ensure_ascii=False).lower()

    defined = {t for t, _ in GLOSSARY}
    used = used_terms(body, shipped_jsx().lower())
    alias_str = " ".join(a for t in defined for a in aliases(t))
    undefined = sorted(dict.fromkeys(
        w for w in REQUIRED_TERMS
        if w.lower() not in alias_str
        and not (key_words(w) and all(k in alias_str for k in key_words(w)))))
    dead = sorted(t for t, _ in GLOSSARY if t not in used)

    for line in [f"glossary terms: {len(defined)}",
                 f"terms used elsewhere in the app: {len(used)}",
                 f"required-but-undefined: {len(undefined)}",
                 f"defined-but-unused: {len(dead)}"] + \
                [f"  UNDEFINED  {t}" for t in undefined] + \
                [f"  DEAD       {t}" for t in dead]:
        print(line)
    if undefined or dead:
        print("FAIL — the glossary and the app disagree (fix GLOSSARY in "
              "scripts/export_react_screens.py, or the copy that dropped the term)")
        return 1
    print("OK — every glossary term is used somewhere in the app, and every "
          "load-bearing term is defined")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
