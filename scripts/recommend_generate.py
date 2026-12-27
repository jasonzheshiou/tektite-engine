#!/usr/bin/env python
"""recommend_generate.py — ask the model to read the screen's findings (operator's lane).

The engine card cannot touch the network — the confinement gate refuses it, on purpose.
This script is the sanctioned outside: it builds the prompts from the engine's own
bytes (py_ae.recommend.prompts), calls an OpenAI-compatible endpoint, validates every
reply back against the fact sheet (py_ae.recommend.collect), and PINS the generation in
benchmarks/recommendations.json under the digest of the facts and prompts that produced it.
Re-export the study and the Recommendation frame renders exactly these bytes.

Env: AE_RECO_BASE_URL (required), AE_RECO_MODEL (default auto), AE_RECO_API_KEY,
     AE_RECO_TIMEOUT (240 s), AE_RECO_MAX_TOKENS (16384), AE_RECO_ANALYSTS (reading),
     AE_RECO_FINDINGS (material+watch).

Run: .venv/bin/python scripts/recommend_generate.py
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from py_ae import recommend as R  # noqa: E402


def _v1(u: str) -> str:
    t = u.rstrip("/")
    return t if re.search(r"/v\d+$", t) else t + "/v1"


def call(cfg: dict, system: str, user: str) -> tuple[str, str]:
    body = json.dumps({"model": cfg["model"], "temperature": 0.0,
                       "max_tokens": cfg["max_tokens"],
                       "messages": [{"role": "system", "content": system},
                                    {"role": "user", "content": user}]}).encode()
    headers = {"content-type": "application/json"}
    if cfg["key"]:
        headers["authorization"] = f"Bearer {cfg['key']}"
    req = urllib.request.Request(_v1(cfg["base"]) + "/chat/completions", data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=cfg["timeout"]) as res:
        j = json.loads(res.read().decode("utf-8", "replace"))
    text = (((j.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
    if not text:
        raise RuntimeError("empty reply")
    return text, (j.get("model") or cfg["model"])


def main() -> int:
    base = (os.environ.get("AE_RECO_BASE_URL") or "").strip()
    if not base:
        print("AE_RECO_BASE_URL is not set — point it at an OpenAI-compatible endpoint; nothing sent.")
        return 1
    cfg = {"base": base, "model": (os.environ.get("AE_RECO_MODEL") or "auto").strip(),
           "key": (os.environ.get("AE_RECO_API_KEY") or "").strip(),
           "timeout": int(os.environ.get("AE_RECO_TIMEOUT") or "240"),
           "max_tokens": int(os.environ.get("AE_RECO_MAX_TOKENS") or "16384")}
    ps, digest, findings_text = R.prompts()
    raw: dict[str, dict] = {}
    for aid, p in ps.items():
        at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        text, model, err = "", cfg["model"], None
        for attempt in (1, 2):
            # temperature 0 gives no dice to re-roll; the failure that bites in practice
            # is a truncated or malformed reply, and asking the same question again is
            # exactly what a careful operator would do — nothing is billed silently twice
            # that the operator did not just watch fail.
            try:
                text, model = call(cfg, p["system"], p["user"])
                R.parse_reply(text)
                err = None
                break
            except Exception as exc:  # noqa: BLE001 — one failed pass must not lose the others
                err = exc
                print(f"{aid}: attempt {attempt} failed — {exc}")
        if err is not None:
            raw[aid] = {"text": "", "model": model, "sha": p["sha"], "at": at}
            print(f"{aid}: FAILED — {err}")
        else:
            raw[aid] = {"text": text, "model": model, "sha": p["sha"], "at": at}
            print(f"{aid}: answered ({len(text)} chars) by {model}")
    out = R.collect(raw, digest, findings_text)
    if out["status"] != "failed":
        R.pin_generation(out)
    print(f"status: {out['status']} · digest {digest} · {len(out['recommendations'])} "
          f"recommendations · {out['n_unsourced']} unsourced figures")
    return 0 if out["status"] in ("ready", "partial") else 1


if __name__ == "__main__":
    raise SystemExit(main())
