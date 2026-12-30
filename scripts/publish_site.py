#!/usr/bin/env python3
"""Publish the built app to https://jasonzheshiou.com/tektite-engine .

Run after every study build that changes react_port/dist/index.html, once the
gates are green. This copies the freshly built single file into the profile-site
repo (jasonzheshiou.com source), restamps the page head (title, canonical,
description), mirrors the offline guide and every film into the site's /guide/
folder (the app's in-app walkthrough links point there root-relative), commits,
pushes and deploys to Cloudflare Pages, then verifies the live URLs. Cloudflare
caps a single file at 25 MiB: a bigger film gets a re-encoded web proxy for the
demo only — the repos keep the original bytes. Refuses with an exact reason if
any head substitution does not match — never a silent partial edit.

    .venv/bin/python scripts/publish_site.py
"""
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "react_port" / "dist" / "index.html"
GUIDE_SRC = REPO / "docs" / "ae_app_guide"
SITE = Path("/run/media/jason/New Volume/GitHub_Projects/Github_Web/profile_site")
DEST = SITE / "tektite-engine.html"
GUIDE_DEST = SITE / "guide"
PAGES_FILE_MAX = 25 * 1024 * 1024  # Cloudflare Pages per-file cap
URL = "https://jasonzheshiou.com/tektite-engine"
BASE = "https://jasonzheshiou.com"  # the guide serves at site root — the app's links are root-relative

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


# the shipped guide bundle: what a downloader sees — never the study's
# production workspace that happens to live in the same folder
SHIP_FILES = [
    "index.html", "films.html", "README.md", "posters-full2.jpg",
    "engine-promotion-full.mp4", "engine-promotion-full-en.srt",
    "engine-promotion-full-en.vtt",
]
SHIP_DIRS = ["tabs", "reviews"]


def guide_mirror() -> bool:
    """Rebuild the site's /guide/ from the shipped bundle; True if content moved."""
    if not GUIDE_SRC.is_dir():
        refuse(f"no guide at {GUIDE_SRC}")
    for f in SHIP_FILES:
        if not (GUIDE_SRC / f).is_file():
            refuse(f"shipped guide bundle is missing {f}")
    shutil.rmtree(GUIDE_DEST, ignore_errors=True)
    GUIDE_DEST.mkdir(parents=True)
    for f in SHIP_FILES:
        shutil.copy2(GUIDE_SRC / f, GUIDE_DEST / f)
    for d in SHIP_DIRS:
        run(["rsync", "-a", "--exclude", "proofs/", str(GUIDE_SRC / d), str(GUIDE_DEST)], SITE)
    for f in sorted(GUIDE_DEST.rglob("*")):
        if f.is_file() and f.stat().st_size > PAGES_FILE_MAX:
            # demo-only web proxy; the repos keep the original bytes untouched
            ff = shutil.which("ffmpeg")
            if not ff:
                refuse("ffmpeg missing — cannot fit an oversized film under the Pages cap")
            tmp = f.parent / ("proxy-" + f.name)
            run([ff, "-y", "-loglevel", "error", "-i", str(f), "-c:v", "libx264",
                 "-crf", "23", "-preset", "veryfast", "-c:a", "copy", str(tmp)], SITE)
            if tmp.stat().st_size > PAGES_FILE_MAX:
                refuse(f"proxy for {f.name} still exceeds the 25 MiB cap")
            print(f"demo proxy: {f.name} {f.stat().st_size} → {tmp.stat().st_size} bytes")
            tmp.replace(f)
    run(["git", "add", "-A", "guide"], SITE)
    return "guide/" in run(["git", "status", "--porcelain"], SITE)


def check(url: str, needle: bytes, label: str) -> None:
    # Pages takes up to a minute to serve a fresh deployment — retry, then refuse.
    last = ""
    for _ in range(12):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "publish-site-check"})
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read(2 * 1024 * 1024)
                if r.status == 200 and needle in body:
                    print(f"live OK — {label}")
                    return
                last = f"HTTP {r.status}"
        except Exception as exc:  # 404 during propagation counts too
            last = str(exc)
        time.sleep(6)
    refuse(f"live check failed for {label} at {url}: {last}")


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

    changes = []
    if DEST.exists() and DEST.read_text(encoding="utf-8") == html:
        print("site already carries this exact build")
    else:
        DEST.write_text(html, encoding="utf-8")
        run(["git", "add", DEST.name], SITE)
        if DEST.name in run(["git", "status", "--porcelain"], SITE):
            changes.append("the built app")

    if guide_mirror():
        changes.append("the /guide mirror")

    if changes:
        run(["git", "commit", "-m",
             f"tektite-engine: republish {' and '.join(changes)} from the engine"], SITE)
        run(["git", "push", "-q", "origin", "main"], SITE)
        run(
            ["npx", "-y", "wrangler@4", "pages", "deploy", ".",
             "--project-name=jasonzheshiou-site", "--commit-dirty=true"],
            SITE,
        )
    else:
        print("nothing to deploy — site already current")

    check(URL, b"tektite-engine", "the app page")
    check(BASE + "/guide/films.html", b"films", "the guide films page")
    check(BASE + "/guide/tabs/01-inputs.mp4", b"\x00", "a guide film stream")
    print(f"OK — {URL} serves the current build and the current guide.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
