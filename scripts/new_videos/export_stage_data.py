#!/usr/bin/env python3
"""export_stage_data — the real bytes the build-with-AI film's stage page places.

Nothing here is invented: stage counts, card names and digests come from the engine's own
control.json; code excerpts are sliced from the real py_ae sources (file + line window
recorded beside each one, with its sha). The fake part of the film is only the chat prose,
which lives in the stage page — this file ships nothing the engine did not already publish.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTROL = ROOT / "react_port" / "sample" / "control.json"
OUT = ROOT / "docs" / "ae_app_guide" / "build-stage" / "build-data.json"

# (excerpt id, py_ae-relative file, 1-based start, length) — real lines, cited so
EXCERPTS = [
    ("py-a-e-ratio", "py_ae/frames2.py", 50, 9),
    ("py-exposure", "py_ae/steps.py", 195, 8),
    ("py-byar", "py_ae/inference.py", 36, 10),
    ("py-calibration", "py_ae/screen.py", 119, 6),
]


def main() -> None:
    control = json.loads(CONTROL.read_text())
    graph = control.get("graph") or {}
    folder = (control.get("folder") or {})
    meta = (control.get("meta") or {})

    by_stage: dict[str, list[dict]] = {}
    for n in graph.get("nodes") or []:
        by_stage.setdefault(n.get("stage") or "?", []).append(
            {"id": n["id"], "name": n["name"], "digest": n.get("digest"),
             "value": n.get("value"), "figures": n.get("figures") or []})

    excerpts = []
    for eid, rel, start, length in EXCERPTS:
        lines = (ROOT / rel).read_text().splitlines()[start - 1:start - 1 + length]
        body = "\n".join(lines)
        excerpts.append({"id": eid, "file": rel, "lines": f"L{start}–L{start + length - 1}",
                         "sha16": hashlib.sha256(body.encode()).hexdigest()[:16], "code": body})

    data = {
        "stages": folder.get("stages") or {},
        "graph": folder.get("graph") or {},
        "cards": by_stage,
        "excerpts": {e["id"]: e for e in excerpts},
        "run": {"checks_passed": meta.get("checks_passed"), "checks_total": meta.get("checks_total"),
                "digest": meta.get("build_sha") or meta.get("digest")},
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False))
    print(f"{OUT.relative_to(ROOT)}: stages={ {k: len(v) for k, v in by_stage.items()} } "
          f"excerpts={len(excerpts)} run={data['run']['checks_passed']}/{data['run']['checks_total']}")


if __name__ == "__main__":
    main()
