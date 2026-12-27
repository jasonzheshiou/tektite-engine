#!/usr/bin/env python3
"""pipeline_serve.py — this study's own engine server (A/E), optional companion.

    .venv/bin/python scripts/pipeline_serve.py        # serves 127.0.0.1:8731

The app server (scripts/serve_control.py) answers every engine route itself,
so nothing needs to run here to use the app. This file exists for developers
who want the engine endpoints on their own port, and as the home of the
source-editor helpers, which the app server imports from here.

Endpoints (read-only; nothing leaves this machine):
  GET  /health          → {"ok": true, "engine": "py_ae", "roles": [...]}
  GET  /api/run_pipeline → py_ae re-ties every published figure on the pinned
                        bytes — the study's own battery, never another study's.
  POST /api/run_pipeline → the SAME checks re-run on bytes the reader supplied:
                        body {"files": {"<role>": {"name", "sha256", "data_b64"}}},
                        role one of py_ae.staged.ROLES (the study's assumption
                        block). The bytes land in memory only — nothing under
                        data/ is written — and the answer adds "against",
                        "inputs" and "moved" (which published A/E figures moved).
  GET  /api/source?mod=&fn=
                     → the function ITSELF rather than its name: the file it lives in, the
                       line span it occupies, a hash of its bytes and the text, read live
                       off this repo instead of from the shipped bundle.
  POST /api/source/save
                     → {"module","fn","code","sha"} writes that text back over that function
                       in its own file. Refuses unless the file on disk still holds the
                       bytes the editor was opened against, the new text compiles, and it
                       still defines the same function name. The bytes it replaced are
                       kept under data/engine_edits/ and listed in that folder's log.jsonl.

This app runs no ABS releases and no other study's pipeline: the old mortality
routes (run_abs, story_test, fresh_release) left with the 2026-12-20 scoping
sweep — they belonged to the sibling study's companion, not to this one.
"""
from __future__ import annotations
import json
import sys
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from py_ae.staged import ROLES, Refused, pinned_run, staged_run  # noqa: E402
from py_mortality import source_index  # the shared kernel: it resolves this repo's cards

ROOT = Path(__file__).resolve().parents[1]
EDITS = ROOT / "data" / "engine_edits"
PORT = 8731


def save_source(body: dict) -> dict:
    """Write one engine function back to its own file, and keep what it replaced.

    The write itself is guarded inside `source_index.write_target` (same file the
    editor was opened against, compiles, keeps its name, atomic replace). The
    bytes it overwrote are kept under data/engine_edits/ and listed in log.jsonl,
    so any edit made from the app can be put back by hand.
    """
    mod = str(body.get("module") or "")
    fn = str(body.get("fn") or "")
    if not mod or not fn:
        raise ValueError("say which engine function you are saving — module and fn")
    before = source_index.describe(mod, fn)
    r = source_index.write_target(mod, fn, str(body.get("code") or ""), str(body.get("sha") or ""))
    if not r.get("ok"):
        return r
    stamp = time.strftime("%Y%m%d-%H%M%S")
    keep = f"{stamp}-{mod}-{fn}.py"
    EDITS.mkdir(parents=True, exist_ok=True)
    (EDITS / keep).write_text(before["code"], encoding="utf-8")
    with (EDITS / "log.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"at": stamp, "file": r["file"], "fn": fn, "shaBefore": r["shaBefore"],
                             "shaAfter": r["sha"], "keptAs": keep}) + "\n")
    return {**r, "keptAs": f"data/engine_edits/{keep}",
            "next": "the app server rebuilds every published figure from the saved card"}


def _body(r: BaseHTTPRequestHandler) -> bytes:
    try:
        n = int(r.headers.get("Content-Length") or 0)
    except ValueError:
        raise ValueError("bad content-length") from None
    if n <= 0:
        raise ValueError("post a body")
    if n > 400_000_000:
        raise ValueError(f"{n:,} bytes in one request is over the 400 MB cap here")
    return r.rfile.read(n)


def run_staged(body: bytes) -> dict:
    """POST run_pipeline: check the roles, then hand the bytes to py_ae."""
    files = (json.loads(body) or {}).get("files")
    if not isinstance(files, dict) or not files:
        raise Refused("post {files: {role: {name, sha256, data_b64}}} — nothing to run on")
    bad = sorted(r for r in files if r not in ROLES)
    if bad:
        raise Refused("unknown input(s): " + ", ".join(bad) + " — this study reads: " + ", ".join(ROLES))
    return staged_run(files)


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):  # quiet
        pass

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Max-Age", "600")
        self.end_headers()

    def do_POST(self):
        if self.path.startswith("/api/run_pipeline"):
            try:
                return self._json(200, run_staged(_body(self)))
            except Refused as e:
                return self._json(400, {"error": str(e)})
            except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as e:
                return self._json(400, {"error": f"the staged files could not be read - {e}"})
            except Exception as e:  # never half-answer
                return self._json(500, {"error": f"staged pipeline run failed: {type(e).__name__}: {e}"})
        if self.path.startswith("/api/source/save"):
            try:
                r = save_source(json.loads(_body(self)))
                return self._json(200 if r.get("ok") else 422, r)
            except (ValueError, json.JSONDecodeError, UnicodeDecodeError) as e:
                return self._json(400, {"error": str(e)})
        return self._json(404, {"error": "the A/E engine has no such route — the run route is /api/run_pipeline"})

    def do_GET(self):
        if self.path == "/health":
            self._json(200, {"ok": True, "engine": "py_ae", "roles": list(ROLES)})
        elif self.path.startswith("/api/run_pipeline"):
            try:
                self._json(200, pinned_run())
            except Exception as e:  # never half-answer
                self._json(500, {"error": f"pipeline run failed: {type(e).__name__}: {e}"})
        elif self.path.startswith("/api/source"):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            mod, fn = (q.get("mod") or [""])[0], (q.get("fn") or [""])[0]
            hop = source_index.read_target(mod, fn)
            if hop:
                self._json(200, hop)
            else:
                self._json(404, {"error": f"nothing called {fn}() is there to read in {mod}"})
        else:
            self._json(404, {"error": "unknown path"})


if __name__ == "__main__":
    print(f"A/E engine server on http://127.0.0.1:{PORT}  (health + /api/run_pipeline + source)")
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
