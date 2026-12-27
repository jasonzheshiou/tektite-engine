#!/usr/bin/env python3
"""Publish the built app to https://jasonzheshiou.com/tektite-engine .

Run after every study build that changes react_port/dist/index.html, once the
gates are green. This copies the freshly built single file into the profile-site
repo (jasonzheshiou.com source), restamps the page head (title, canonical,
description), commits, pushes and deploys to Cloudflare Pages, then verifies
the live URL. Refuses with an exact reason if any head substitution does not
match — never a silent partial edit.

    .venv/bin/python scripts/publish_site.py
"""
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "react_port" / "dist" / "index.html"
SITE = Path("/run/media/jason/New Volume/GitHub_Projects/Github_Web/profile_site")
DEST = SITE / "tektite-engine.html"
URL = "https://jasonzheshiou.com/tektite-engine"

DESCRIPTION = (
    "Tektite Engine — the open-source calculation engine that proves its own "
    "numbers: an A/E experience study where every figure traces to the card "
    "that produced it."
)


def refuse(msg: str) -> "None":
    sys.exit(f"publish_site: refuse — {msg}")


def run(cmd: list[str], cwd: Path) -> str:
    print("$", " ".join(cmd))
    out = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if out.stdout.strip():
        print(out.stdout.strip())
    if out.returncode != 0:
        refuse(f"{cmd[0]} exit {out.returncode}: {out.stderr.strip()[:400]}")
    return out.stdout


def main() -> int:
    if not SRC.exists():
        refuse(f"no built app at {SRC} — run the build first")
    html = SRC.read_text(encoding="utf-8")

    subs = [
        ("<title>study</title>", "<title>Tektite Engine · Jason Ou</title>"),
        (
            '<meta name="viewport" content="width=device-width,initial-scale=1">',
            '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
            '<link rel="canonical" href="https://jasonzheshiou.com/tektite-engine">',
        ),
    ]
    for old, new in subs:
        if old not in html:
            refuse(f"head string not found in fresh build: {old[:60]!r}")
        html = html.replace(old, new, 1)

    desc = re.search(r'<meta name="description" content="[^"]*"', html)
    if not desc:
        refuse("no description meta in fresh build")
    html = html.replace(
        desc.group(0), f'<meta name="description" content="{DESCRIPTION}"', 1
    )

    if DEST.exists() and DEST.read_text(encoding="utf-8") == html:
        print("site already carries this exact build — nothing to deploy")
    else:
        DEST.write_text(html, encoding="utf-8")
        run(["git", "add", DEST.name], SITE)
        status = run(["git", "status", "--porcelain"], SITE)
        if DEST.name in status:
            run(
                ["git", "commit", "-m",
                 "tektite-engine: republish built app from the engine"],
                SITE,
            )
            run(["git", "push", "-q", "origin", "main"], SITE)
            run(
                ["npx", "-y", "wrangler@4", "pages", "deploy", ".",
                 "--project-name=jasonzheshiou-site", "--commit-dirty=true"],
                SITE,
            )
        else:
            print("no staged change after restamp — skipping deploy")

    req = urllib.request.Request(URL, headers={"User-Agent": "publish-site-check"})
    with urllib.request.urlopen(req, timeout=20) as r:
        body = r.read(65536).decode("utf-8", "replace")
        if r.status != 200 or "tektite-engine" not in body:
            refuse(f"live check failed: HTTP {r.status}, canonical not found")
    print(f"OK — {URL} serves the current build.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
