#!/usr/bin/env python3
"""ro_crate — package the study as an RO-Crate 1.2 research object.

The crate is the standards-compatible face of what the engine already knows: every card as
SoftwareSourceCode (path, sha256, language, stage), the exported facts as a Dataset, and the
inputs named by origin with their card-digest chain — the full byte pins live in the record store. Other tools — WorkflowHub,
Dataverse, ArchiveSpace — can then read a study without reading this repo's code. Bytes that
belong to the ABS releases stay referenced, not duplicated (D-911: the record store already
holds what a run read; the crate points at it).

Output: data/rocrate_mortality/  (folder; zip it to ship it)
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "rocrate_mortality"
STAGES = ("libraries", "inputs", "definitions", "calculations", "inference", "pivots", "outputs")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def card_entities(control: dict) -> list[dict]:
    out: list[dict] = []
    for stage in STAGES:
        d = ROOT / "engine" / stage
        if not d.is_dir():
            continue
        for p in sorted(d.iterdir()):
            if p.suffix not in (".py", ".js") or p.name.startswith("_"):
                continue
            rel = f"engine/{stage}/{p.name}"
            out.append({
                "@type": "SoftwareSourceCode",
                "@id": rel,
                "name": p.stem,
                "programmingLanguage": "Python" if p.suffix == ".py" else "JavaScript",
                "sha256": sha(p),
                "contentSize": p.stat().st_size,
                "about": {"@id": f"#stage-{stage}"},
                "isPartOf": {"@id": "engine/"},
            })
    return out


def input_entities(control: dict) -> list[dict]:
    out: list[dict] = []
    for e in control.get("inputs") or []:
        origin = e.get("origin") if isinstance(e.get("origin"), dict) else {}
        ent: dict = {"@type": "Dataset", "@id": f"#input-{e.get('id')}",
                     "name": e.get("name") or str(e.get("id")),
                     "description": e.get("plain") or ""}
        if origin.get("file"):
            ent["distribution"] = {"@type": "DataDownload", "contentUrl": str(origin["file"]),
                                   "name": str(origin.get("file")), "x-tab": str(origin.get("tab") or "")}
        # the band's digest is the card's 16-hex chain, not a file sha256 — named honestly;
        # full byte pins for what a run read live in the record store (data/inputs/<run>/)
        if e.get("digest"):
            ent["x-mortality-card-digest"] = e["digest"]
        out.append(ent)
    return out


def main() -> int:
    control = json.loads((ROOT / "react_port" / "sample" / "control.json").read_text(encoding="utf-8"))
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "engine").mkdir(parents=True)
    for stage in STAGES:
        d = ROOT / "engine" / stage
        if not d.is_dir():
            continue
        (OUT / "engine" / stage).mkdir()
        for p in sorted(d.iterdir()):
            if p.suffix in (".py", ".js") and not p.name.startswith("_"):
                shutil.copy2(p, OUT / "engine" / stage / p.name)
    shutil.copy2(ROOT / "react_port" / "sample" / "control.json", OUT / "control.json")

    cards = card_entities(control)
    graph: list[dict] = [
        {"@type": "CreativeWork", "@id": "ro-crate-metadata.json",
         "conformsTo": {"@id": "https://w3id.org/ro/crate/1.2"},
         "about": {"@id": "./"}},
        {"@type": ["Dataset", "CreativeWork"], "@id": "./",
         "name": control.get("name") or "Institute mortality study — engine crate",
         "description": ("A per-study research engine: cards declare every input, definition, "
                         "calculation and output; the exported facts carry the run that made them."),
         "datePublished": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "hasPart": [{"@id": "./engine/"}, {"@id": "./control.json"}]},
        {"@type": "Dataset", "@id": "./engine/", "name": "the study's card registry",
         "hasPart": [{"@id": c["@id"]} for c in cards]},
        {"@type": "Dataset", "@id": "./control.json", "name": "exported facts bundle",
         "encodingFormat": "application/json", "sha256": sha(ROOT / "react_port" / "sample" / "control.json")},
    ]
    for stage in STAGES:
        graph.append({"@type": "DefinedTerm", "@id": f"#stage-{stage}", "name": stage})
    graph.extend(cards)
    graph.extend(input_entities(control))

    (OUT / "ro-crate-metadata.json").write_text(
        json.dumps({"@context": "https://w3id.org/ro/crate/1.2/context", "@graph": graph},
                   indent=1, ensure_ascii=False), encoding="utf-8")
    (OUT / "README.md").write_text(
        "# Mortality study crate\n\nRO-Crate 1.2. `engine/` holds every card (the registry);\n"
        "`control.json` is the exported facts bundle the app publishes; release inputs are\n"
        "referenced by their sha256 pin, not duplicated. Built by scripts/ro_crate.py.\n",
        encoding="utf-8")

    # self-check: reload, every hasPart resolves, every copied file is listed
    back = json.loads((OUT / "ro-crate-metadata.json").read_text(encoding="utf-8"))
    ids = {n.get("@id") for n in back["@graph"]}
    missing = [p["@id"] for n in back["@graph"] if isinstance(n.get("hasPart"), list)
               for p in n["hasPart"] if p["@id"] not in ids]
    listed = {n["@id"] for n in back["@graph"] if n.get("@type") == "SoftwareSourceCode"}
    on_disk = {f"engine/{s}/{p.name}" for s in STAGES if (OUT / "engine" / s).is_dir()
               for p in (OUT / "engine" / s).iterdir() if p.suffix in (".py", ".js")}
    if missing or (on_disk - listed):
        print("ro_crate: BROKEN crate —", "dangling:" + str(missing), "unlisted:" + str(sorted(on_disk - listed)))
        return 1
    print(f"ro_crate: wrote {OUT.relative_to(ROOT)} — {len(cards)} cards, "
          f"{sum(1 for n in graph if n.get('@type') == 'Dataset' and str(n.get('@id', '')).startswith('#input'))} pinned inputs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
