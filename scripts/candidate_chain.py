"""candidate_chain — draft → validate → approve-and-run-once → promote, bound by bytes.

Adopted from the governance chain proven in HICHAM-RK/TEXT-TO-SQL (owner 2026-12-18):
every drafted card is a CANDIDATE whose exact bytes are fingerprinted; validation must
pass BEFORE an approval can exist; a run CONSUMES its approval (it cannot be replayed);
any byte edit changes the fingerprint and retires the old approval and its shown output;
and promotion (save) is refused until this exact fingerprint has run successfully once.

Language is a property of the candidate, not of the law: `python` runs in the confined
fork jail (calc_runner), `javascript` runs in a scrubbed node realm (js_calc_runner).
Either way the figure a human judges is produced by the engine side, never by the
browser (law 1 keeps its teeth: the browser still computes nothing).

This module is pure and importable so the gate can prove every refusal against fresh
artefacts (a refusal never tamper-proved is a refusal nobody can trust, D-816).
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# the gate proves refusals against a throwaway ledger, never the live one
STORE = Path(os.environ.get("OM_CANDIDATE_STORE") or (ROOT / "data" / "candidate_approvals.json"))
POLICY_VERSION = "cc-1"
MAX_APPROVALS = 200          # rolling ledger: newest wins, old consumed rows age out
LANGUAGES = ("python", "javascript")


def _sha(*chunks: bytes) -> str:
    h = hashlib.sha256()
    for c in chunks:
        h.update(c)
        h.update(b"\x00")
    return h.hexdigest()


def engine_version() -> str:
    """The versions this candidate's binding stands on: the card registry and the
    definition store as they sit right now. Change what the engine publishes and every
    older approval's binding stops matching — validation cannot outlive its inputs."""
    parts = []
    for rel in ("defs/cards.json", "defs/definitions.json"):
        p = ROOT / rel
        parts.append(p.read_bytes() if p.is_file() else b"")
    return _sha(*parts)[:16]


def fingerprint(language: str, code: str, inputs: list[str], defs: list[str]) -> str:
    """One hash over exactly what will run: language + code bytes + declared uses +
    definitions + policy + engine versions. Any edit — one character — moves it."""
    if language not in LANGUAGES:
        raise ValueError(f"language must be one of {LANGUAGES}")
    payload = json.dumps(
        {"language": language, "code": code, "inputs": sorted(map(str, inputs or [])),
         "defs": sorted(map(str, defs or [])), "policy": POLICY_VERSION,
         "engine": engine_version()},
        sort_keys=True, separators=(",", ":")).encode("utf-8")
    return _sha(payload)


def short(fp: str) -> str:
    """Display form: abc123…def456 — a human can eyeball that it changed."""
    return f"{fp[:6]}…{fp[-6:]}" if len(fp) > 12 else fp


def _load() -> dict:
    try:
        d = json.loads(STORE.read_text())
        if isinstance(d, dict) and isinstance(d.get("approvals"), dict):
            return d
    except (OSError, ValueError):
        pass
    return {"approvals": {}}


def _save(doc: dict) -> None:
    rows = sorted(doc["approvals"].values(), key=lambda a: a.get("granted_at", ""))
    doc["approvals"] = {a["id"]: a for a in rows[-MAX_APPROVALS:]}
    STORE.parent.mkdir(exist_ok=True)
    tmp = STORE.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, indent=1))
    tmp.replace(STORE)  # atomic — readers never see a half-write


def grant(fingerprint_hex: str, language: str) -> dict:
    """Record an approval for one EXACT validated candidate. The caller must have run
    the checker first: only a passed validation may be approved (409 refused upstream)."""
    doc = _load()
    ap = {"id": _sha(fingerprint_hex.encode(), str(time.time()).encode(),
                     str(len(doc["approvals"])).encode())[:20],
          "fingerprint": fingerprint_hex, "language": language,
          "granted_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
          "consumed_at": None, "ran_ok": None}
    doc["approvals"][ap["id"]] = ap
    _save(doc)
    return ap


def consume(approval_id: str, fingerprint_hex: str, ran_ok: bool) -> tuple[dict | None, str]:
    """Attach the execution to its approval and consume it. Returns (approval, "") on
    success, else (None, honest reason). Every refusal here is a law rendered in words."""
    doc = _load()
    ap = doc["approvals"].get(str(approval_id))
    if ap is None:
        return None, "no approval with that id exists — nothing was run"
    if ap["fingerprint"] != fingerprint_hex:
        return None, ("this approval was granted for different bytes — your edit "
                      "invalidated it; validate and approve the current fingerprint")
    if ap["consumed_at"] is not None:
        return None, ("this approval is already consumed — a run cannot be replayed; "
                      "approve the current bytes for one fresh bounded run")
    ap["consumed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    ap["ran_ok"] = bool(ran_ok)
    _save(doc)
    return ap, ""


def ran_ok_once(fingerprint_hex: str) -> bool:
    """True only when THIS exact fingerprint already completed a successful run.
    Promotion (saving the card) opens on nothing less — output before keep."""
    return any(a.get("fingerprint") == fingerprint_hex and a.get("consumed_at")
               and a.get("ran_ok") for a in _load()["approvals"].values())
