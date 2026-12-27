#!/usr/bin/env python3
"""
md_page.py — turn the parity sheets into standalone HTML, no dependencies.

    .venv/bin/python scripts/md_page.py

Reads the markdown in ``docs/figure_parity`` and writes a sibling ``.html`` for
each file, plus ``index.html`` (the main sheet, retitled). Markdown links to a
``.md`` file are rewritten to the generated ``.html`` so the two pages cross-link.
The page is deliberately plain: system fonts, one column, images at natural
width up to the column, so a screenshot pair reads the same on a phone as on a
desktop. Styles come from the app's Ocean palette variables, copied here rather
than imported, because this page is read outside the app.
"""
from __future__ import annotations

import html
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs" / "figure_parity"
PAGES = [("APP_FIGURES_VS_PDF.md", "index.html", "App figures vs the printed deck"),
         ("DECK_VS_APP.md", "deck-vs-app.html", "Printed deck against the app, page by page"),
         ("FAMILY_B_CHARTS.md", "family-b.html", "The app's own charts"),
         ("ENGINE_FOLDERS.md", "engine-folders.html", "The engine's own code, and who calculates what"),
         ("OUTPUT_VS_PDF.md", "output-vs-pdf.html", "The printed deck against the Output frame, graph by graph")]

CSS = """
:root{--ink:#12283d;--soft:#5b7288;--hair:#d9e4ef;--accent:#2e6fb7;--bg:#f4f8fc;--card:#fff}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
 font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1080px;margin:0 auto;padding:28px 20px 90px}
h1{font-size:1.85rem;line-height:1.2;margin:.2em 0 .6em}
h2{font-size:1.3rem;margin:2.1em 0 .5em;padding-top:.9em;border-top:1px solid var(--hair)}
h3{font-size:1.05rem;margin:1.4em 0 .4em;color:var(--soft)}
p{margin:.6em 0}
a{color:var(--accent)}
code{background:#e8f0f8;padding:.1em .35em;border-radius:4px;font:.88em ui-monospace,SFMono-Regular,Menlo,monospace}
img{display:block;max-width:100%;height:auto;border:1px solid var(--hair);border-radius:8px;
 background:var(--card);margin:.5em 0 1em}
ul,ol{margin:.5em 0 1em;padding-left:1.35em}
li{margin:.35em 0}
hr{border:0;border-top:1px solid var(--hair);margin:2.2em 0}
table{border-collapse:collapse;width:100%;margin:1em 0;font-size:.9rem}
th,td{border:1px solid var(--hair);padding:.45em .6em;text-align:left;vertical-align:top}
th{background:#e9f1f9}
tr:nth-child(even) td{background:#fafcff}
strong{font-weight:650}
nav{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--hair);
 padding:.6em 0;margin-bottom:1.4em;font-size:.9rem}
nav a{margin-right:1.1em;text-decoration:none;font-weight:600}
.kicker{color:var(--soft);text-transform:uppercase;letter-spacing:.09em;font-size:.72rem;margin:0}
@media (max-width:660px){main{padding:18px 14px 60px}h1{font-size:1.5rem}
 table{display:block;overflow-x:auto;-webkit-overflow-scrolling:touch;font-size:.8rem}
 code{overflow-wrap:anywhere}}
td,th{overflow-wrap:anywhere}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:1em 0 .4em;align-items:start}
.pair.thirds{grid-template-columns:1fr 1fr 1fr}
.pair figure{margin:0}
.pair img{margin:0}
.pair figcaption{font-size:.8rem;color:var(--soft);margin-top:.35em;line-height:1.35}
@media (max-width:660px){.pair,.pair.thirds{grid-template-columns:1fr}}
pre.code{background:#0f2233;color:#dce9f5;border:1px solid #24405a;border-radius:10px;
 padding:.85em 1em;font:13px/1.55 ui-monospace,SFMono-Regular,Menlo,monospace;
 overflow-x:auto;white-space:pre;margin:1em 0}
h4{margin:1.4em 0 .4em}
"""


def inline(text: str) -> str:
    out = html.escape(text, quote=False)
    out = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)",
                 lambda m: f'<img alt="{m.group(1)}" src="{m.group(2)}" loading="lazy">', out)
    out = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", _link, out)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)
    return out


IMG_MD = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")


def pair_html(line: str) -> str:
    """A line of ``![a](x.png) || ![b](y.png)`` becomes two figures side by side:
    the printed page on the left, the app's own answer on the right, each captioned
    with its alt text. On a phone the grid collapses to one column."""
    figs = []
    for part in line.split("||"):
        m = IMG_MD.search(part)
        if not m:
            continue
        alt, src = m.group(1).strip(), m.group(2).strip()
        cap = f"<figcaption>{html.escape(alt)}</figcaption>" if alt else ""
        figs.append(f'<figure><img alt="{html.escape(alt, quote=True)}" '
                    f'src="{html.escape(src, quote=False)}" loading="lazy">{cap}</figure>')
    if len(figs) < 2:
        return ""
    cls = "pair thirds" if len(figs) == 3 else "pair"
    return f'<div class="{cls}">' + "".join(figs) + "</div>"


def _link(m: re.Match) -> str:
    label, href = m.group(1), m.group(2)
    if href.endswith(".md"):
        href = dict((s[0], s[1]) for s in PAGES).get(href, href[:-3] + ".html")
    return f'<a href="{href}">{label}</a>'


def md_to_body(md: str) -> str:
    out: list[str] = []
    table: list[list[str]] = []
    list_kind = None
    para: list[str] = []
    # A fenced block is evidence, not prose: a doc about code that drops its code
    # example prints a claim with nothing to check. Stash each block, emit it whole.
    code: list[str] = []

    def _stash(m):
        code.append(m.group(1))
        return f"\x00CODE{len(code) - 1}\x00"

    md = re.sub(r"```[a-zA-Z0-9]*\n(.*?)```", _stash, md, flags=re.S)

    def flush_para():
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>")
            para.clear()

    def flush_list():
        nonlocal list_kind
        if list_kind:
            out.append(f"</{list_kind}>")
            list_kind = None

    def flush_table():
        nonlocal table
        if not table:
            return
        head, rows = table[0], [r for r in table[1:] if not all(re.fullmatch(r":?-{2,}:?", c) for c in r)]
        body = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rows)
        out.append("<table><thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head)
                   + f"</tr></thead><tbody>{body}</tbody></table>")
        table = []

    for raw in md.splitlines():
        line = raw.rstrip()
        if line.strip().startswith("|") and line.strip().endswith("|"):
            flush_para(); flush_list()
            table.append([c.strip() for c in line.strip().strip("|").split("|")])
            continue
        flush_table()
        if not line.strip():
            flush_para(); flush_list(); continue
        if line.lstrip().startswith("![") and "||" in line:
            flush_para(); flush_list()
            blk = pair_html(line.strip())
            if blk:
                out.append(blk); continue
        m = re.fullmatch(r"\x00CODE(\d+)\x00", line.strip())
        if m:
            flush_para(); flush_list()
            out.append('<pre class="code">' + html.escape(code[int(m.group(1))], quote=False) + "</pre>")
            continue
        if line.strip() == "---":
            flush_para(); flush_list(); out.append("<hr>"); continue
        m = re.match(r"^(#{1,4})\s+(.*)$", line)
        if m:
            flush_para(); flush_list()
            lvl = len(m.group(1))
            out.append(f"<h{lvl}>{inline(m.group(2))}</h{lvl}>")
            continue
        m = re.match(r"^(\s*)[*]\s+(.*)$", line)
        if not m:
            m = re.match(r"^(\s*)(\d+)[.]\s+(.*)$", line)
            if m:
                flush_para()
                if list_kind != "ol":
                    flush_list(); out.append("<ol>"); list_kind = "ol"
                out.append(f"<li>{inline(m.group(3))}</li>")
                continue
        if m:
            flush_para()
            indent, text = len(m.group(1)), m.group(2)
            kind = "ul"
            if indent >= 2 and list_kind == kind and out and out[-1].endswith("</li>"):
                out[-1] = out[-1][:-5] + " " + inline(text) + "</li>"
                continue
            if list_kind != kind:
                flush_list(); out.append(f"<{kind}>"); list_kind = kind
            out.append(f"<li>{inline(text)}</li>")
            continue
        if list_kind and re.match(r"^\s{2,}\S", line):
            out[-1] = out[-1][:-5] + " " + inline(line.strip()) + "</li>"
            continue
        flush_list()
        para.append(line.strip())
    flush_para(); flush_list(); flush_table()
    return "\n".join(out)


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>{css}</style></head>
<body><main>
<nav><a href="index.html">Deck vs app</a><a href="deck-vs-app.html">Side by side</a><a href="output-vs-pdf.html">Output frame vs the deck</a><a href="family-b.html">App's own charts</a><a href="engine-folders.html">Engine code</a>
<a href="/#/control">⚙ Engine</a><a href="/#/story?f=4">Story</a></nav>
<p class="kicker">Mortality study · every image is a screenshot from the running app</p>
{body}
</main></body></html>
"""


def main() -> None:
    for src, dst, title in PAGES:
        path = DOCS / src
        if not path.exists():
            print(f"skip {src} (missing)")
            continue
        body = md_to_body(path.read_text(encoding="utf-8"))
        (DOCS / dst).write_text(PAGE.format(title=title, css=CSS, body=body), encoding="utf-8")
        print(f"{src} → {dst} ({len(body) // 1024} KiB body)")


if __name__ == "__main__":
    main()
