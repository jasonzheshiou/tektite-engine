"""Control-page server: serves the single-file React app AND a deterministic
upload API — no model call of the server's own, ever. An upload is validated with
openpyxl/csv, saved to Source_inbox/, registered in user_inputs.json, and the
snapshot is rebuilt by the SAME exporter the terminal command runs. The browser
polls /api/job and reloads itself when the new bundle is live.
Every /engine/ route is answered here by py_ae — the app runs its own engine, always.
One transport exception (2026-12-19, the AI frame): POST /api/llm forwards the
reader's OWN chat request to the reader's OWN configured endpoint — the server
composes no prompt, reads no figure, runs nothing of its own. It exists because
browsers cannot POST to a model gateway that does not answer the CORS preflight.

    .venv/bin/python scripts/serve_control.py            # port 8734 (PORT env overrides)

Endpoints
    GET  /            the app (react_port/dist)
    GET  /api/job     build-job state {state, message, log}
    POST /api/upload  multipart fields: file (xlsx/xlsm/csv), name (optional)
    POST /api/llm     relay one chat request to the reader's configured endpoint
"""
from __future__ import annotations

import base64
import hashlib
import gzip
import io
import os
import json
import re
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "react_port" / "dist"
INBOX = ROOT / "Source_inbox"
REG = INBOX / "user_inputs.json"
MAX_BODY = 120 * 1024 * 1024
REPORTS = ROOT / "data" / "reports"
LATEST = REPORTS / "latest.json"   # the one run Door A opens (M2: publish moves this pointer)
REPORT_MAX = 12
# The page used to hard-code http://127.0.0.1:8731 for the engine, which from a phone on the
# tailnet is the phone itself. The app server answers every engine route itself, same-origin
# under /engine/, by importing py_ae in-process. Nothing is relayed to another study's server:
# since the 2026-12-20 scoping sweep this app runs only its own engine (owner ruling).
_SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
LAYOUT = ROOT.joinpath("data", "engine_positions.json")   # joinpath, not `/`: the ceiling counts operators
BUNDLE = ROOT.joinpath("react_port", "sample", "bundle.json")


# --- saved reports: ONE shared store on this machine -----------------------------
# Reports used to live in each browser's own storage, so a phone and a laptop showed
# different lists and the owner could never compare the same two runs from two devices.
# These endpoints keep every report as one file under data/reports/ plus a small index,
# so any browser that can open the app reads and writes the same set. Nothing is sent
# anywhere off this machine.
def _graph_ids():
    """The card ids the engine publishes in its current build — a layout may only name those."""
    try:
        b = json.loads(BUNDLE.read_text())
        return {str(n.get("id")) for n in b["control"]["graph"]["nodes"]}
    except Exception:
        return set()


def _report_index():
    try:
        idx = json.loads((REPORTS / "index.json").read_text())
        return idx if isinstance(idx, list) else []
    except Exception:
        return []


def _report_write(idx):
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "index.json").write_text(json.dumps(idx, indent=1))


def _report_put(rec):
    rid = str(rec.get("id") or "")
    if not _SAFE_ID.fullmatch(rid):
        return None, "that report id is not usable"
    if not isinstance(rec.get("b64"), str) or not rec["b64"]:
        return None, "that report has no data in it"
    idx = [r for r in _report_index() if r.get("id") != rid]
    if len(idx) >= REPORT_MAX:
        return None, f"the shared store holds {len(idx)} reports — delete one first"
    meta = {"id": rid, "name": str(rec.get("name") or rid)[:200], "generated": str(rec.get("generated") or "?")[:80],
            "saved_at": str(rec.get("saved_at") or "")[:60], "kb": rec.get("kb"), "run": rec.get("run"),
            "headline": (str(rec.get("headline"))[:600] if rec.get("headline") else None),
            "store": "machine"}
    # Every record is a STATIC engine: the bytes it carries are the engine as it ran, and the
    # store hashes them at save time (server-derived — the client cannot choose its own stamp).
    # The frozen view refuses bytes that no longer match (owner 2026-12-17, plan F).
    meta["engine"] = {"bundleSha": hashlib.sha256(str(rec["b64"]).encode()).hexdigest()}
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"{rid}.json").write_text(json.dumps({"b64": rec["b64"]}))
    (idx.insert(0, meta) if rid == "baseline" else idx.append(meta))
    _report_write(idx)
    return idx, None


SIGNOFF_SECTIONS = ("inputs", "assumptions", "calculation", "output")
# owner 2026-12-28: the Run approval was retired — what ran is proved by the checks the
# record already carries, not by a fifth signature. Records stamped under the old four
# keep their bytes untouched; a new stamp can only name these four.


def _report_stamp(rid, signoff):
    """D-877: a sign-off counts when it travels on the run record.

    The approval itself used to live in one browser's session storage, where no second person
    could verify it. This moves it onto the saved run's own stamp — beside the checks it
    vouches for — so any browser that opens the run sees who approved what version, when.
    Only the index is rewritten; the stored bundle bytes are already immutable.

    Per section (owner 2026-12-27): a body may carry {"sections": {key: {by, at, note}}} for any
    of inputs / assumptions / run / calculation. Every kept section needs a name and a time —
    the old whole-record law, once per section — and a change from ANY open record is allowed,
    including a withdrawal: withdraw every section and the record honestly reads unsigned again.
    The top-level by/at mirror keeps older readers (the report list, Output) telling the truth:
    they read the Run section's stamp."""
    idx = _report_index()
    for r in idx:
        if r.get("id") != str(rid or ""):
            continue
        if not isinstance(signoff, dict):
            return None, "a sign-off needs a name and a time"
        run = r.get("run") if isinstance(r.get("run"), dict) else None
        if run is None:
            return None, "that record carries no engine run to sign off"
        # A person may sign ANY saved run — including one opened from read the report (owner
        # 2026-12-17) — but never one that failed its checks: the publish law mirrored here,
        # so the refusal exists where nobody can click past it.
        p_, t_ = run.get("passed"), run.get("total")
        if isinstance(p_, int) and isinstance(t_, int) and t_ > 0 and p_ < t_:
            return None, f"that run failed {t_ - p_} of its {t_} checks — a run with failed checks cannot be signed off"
        old = run.get("signoff") if isinstance(run.get("signoff"), dict) else {}
        if "sections" in signoff:
            raw = signoff.get("sections")
            if raw is not None and not isinstance(raw, dict):
                return None, "the section sign-offs must arrive as a list of sections"
            clean: dict = {}
            for k in SIGNOFF_SECTIONS:
                v = (raw or {}).get(k)
                if v is None:
                    continue
                if not isinstance(v, dict) or not str(v.get("by") or "").strip() or not v.get("at"):
                    return None, f"the {k} sign-off needs a name and a time"
                clean[k] = {"by": str(v["by"]).strip()[:80], "at": str(v["at"])[:60],
                            "note": str(v.get("note") or "")[:2000]}
            # a retired section's stamp (the Run approval, retired 2026-12-28) stays on the
            # record as history when the client still carries it — rewriting the live
            # sections must never erase who signed under the study's earlier division
            _hist = (raw or {}).get("run")
            if "run" not in clean and isinstance(_hist, dict) and str(_hist.get("by") or "").strip():
                clean["run"] = {"by": str(_hist["by"]).strip()[:80], "at": str(_hist["at"])[:60],
                                "note": str(_hist.get("note") or "")[:2000]}
            cur = {k: clean[k] for k in SIGNOFF_SECTIONS if k in clean}
            if not cur:
                run.pop("signoff", None)     # every live approval withdrawn — publish is gated again
            else:
                mirror = cur.get(next(iter(cur)))
                r["run"] = {**run, "signoff": {
                    "sections": clean,
                    "by": mirror["by"], "at": mirror["at"],
                    "definitions": old.get("definitions") or []}}
            _report_write(idx)
            return idx, None
        # a whole-record approval from before the sections (or any caller that still sends one):
        # the old law, unchanged
        if not str(signoff.get("by") or "").strip() or not signoff.get("at"):
            return None, "a sign-off needs a name and a time"
        r["run"] = {**run, "signoff": {
            "by": str(signoff["by"]).strip()[:80] or "unnamed",
            "at": str(signoff["at"])[:60],
            "definitions": [
                {"name": str(d.get("name") or "")[:160], "version": d.get("version")}
                for d in (signoff.get("definitions") or [])[:64] if isinstance(d, dict)]}}
        _report_write(idx)
        return idx, None
    return None, "that run is not in the shared store"


def _report_publish(rid):
    """Publish makes one run the one Door A opens — and refuses anything unproved (M2).

    Publishing is the only action that changes what readers see first, so the store itself,
    not just the button, refuses a run without a sign-off stamp or with failed checks:
    the refusal must exist where a caller cannot click past it."""
    idx = _report_index()
    rec = next((r for r in idx if r.get("id") == str(rid or "")), None)
    if rec is None:
        return None, "that run is not in the shared store"
    run = rec.get("run") if isinstance(rec.get("run"), dict) else {}
    if not isinstance(run.get("signoff"), dict):
        return None, "that run has no sign-off yet — a person must approve it first"
    passed, total = run.get("passed"), run.get("total")
    if not isinstance(passed, int) or not isinstance(total, int) or total <= 0 or passed < total:
        return None, "that run did not pass all its checks — nothing failed-checks gets published"
    LATEST.parent.mkdir(parents=True, exist_ok=True)
    LATEST.write_text(json.dumps({"id": str(rid)}))
    return str(rid), None


def _report_drop(rid):
    if not _SAFE_ID.fullmatch(str(rid or "")):
        return None, "that report id is not usable"
    # Removal is a reader-facing action now (owner 2026-12-28: EVERY record can be
    # removed — the shipped baseline included, superseding the 2026-12-17 refusals).
    # Removing the published run does not refuse: the store unpublishes itself and the
    # app honestly reads "nothing has been published yet" until a run is published again.
    try:
        published = json.loads(LATEST.read_text()).get("id")
    except Exception:
        published = None
    if published is not None and str(published) == str(rid):
        try:
            LATEST.unlink()
        except FileNotFoundError:
            pass
    idx = [r for r in _report_index() if r.get("id") != rid]
    try:
        (REPORTS / f"{rid}.json").unlink()
    except Exception:
        pass
    shutil.rmtree(_inputs_dir(rid), ignore_errors=True)   # the run's input folder retires with it
    _report_write(idx)
    return idx, None


# --- the run's own input bytes: one folder per saved run, one shared parent -------
# (owner 2026-12-15: every new saved run keeps the bytes it read, in a folder of its
# own under one shared parent). Naming a file is not keeping it: ABS revises past
# weeks, so a future re-download of the "same" release proves nothing. When a record
# saves, every byte that run read is copied into data/inputs/<run id>/ once, files
# are written read-only, and every later read re-verifies the hash: stored bytes that
# no longer match the record's pin are refused, never displayed. The pin is what
# makes a byte trustworthy — not the folder name, and not git.
IN_FILE_MAX = 60 * 1024 * 1024         # one input file
IN_STORE_MAX = 400 * 1024 * 1024       # the whole shared parent — backing it up is restic's job


def _inputs_root():
    return ROOT / "data" / "inputs"


def _inputs_dir(rid):
    return _inputs_root() / str(rid or "")


def _safe_in_name(n):
    return re.sub(r"[^A-Za-z0-9 .()%_-]", "_", str(n or "file"))[:120].strip() or "file"


def _sha_file(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def _inputs_manifest(rid):
    try:
        m = json.loads((_inputs_dir(rid) / "manifest.json").read_text())
        return m if isinstance(m, list) else []
    except Exception:
        return []


def _inputs_manifest_write(rid, entries):
    d = _inputs_dir(rid)
    d.mkdir(parents=True, exist_ok=True)
    (d / "manifest.json").write_text(json.dumps(entries, indent=1))


def _inputs_total():
    try:
        return sum(f.stat().st_size for f in _inputs_root().rglob("*") if f.is_file())
    except OSError:
        return 0


def _inputs_store(rid, name, data, sha, origin):
    """Keep one byte-block in the run's folder — only if it IS the bytes the pin names.

    The record's hash is the contract: bytes that do not hash to it are refused here,
    so nothing mislabelled can ever be served back as this run's input."""
    sha = str(sha or "").lower()
    if len(data) > IN_FILE_MAX:
        return None, "file too big for the input store"
    if len(sha) != 64 or _sha_bytes(data) != sha:
        return None, "bytes did not match the hash the record names"
    entries = _inputs_manifest(rid)
    for e in entries:
        if str(e.get("sha256")) == sha:
            return e, None                      # already kept for this run
    if _inputs_total() + len(data) > IN_STORE_MAX:
        return None, "the input store is full — delete a saved run first"
    d = _inputs_dir(rid)
    d.mkdir(parents=True, exist_ok=True)
    fp = d / _safe_in_name(name)
    fp.write_bytes(data)
    fp.chmod(0o444)                              # read-only: casual edits bounce off
    entry = {"name": fp.name, "sha256": sha, "bytes": len(data), "kept_from": origin}
    entries.append(entry)
    _inputs_manifest_write(rid, entries)
    return entry, None


def _inputs_find_on_disk(name, sha):
    """Bytes the engine read are often still on this machine (release folders, staged
    uploads). Find them by name first, then by hash — and only after the hash matches."""
    sha = str(sha or "").lower()
    if not sha:
        return None
    want_full = len(sha) == 64
    # Since the 2026-12-20 scoping sweep the searchable bytes on this machine are the study's
    # OWN pinned inputs (Source/mixed_signals) plus earlier harvests — the release folders that
    # lived in data/abs belonged to the sibling study and are gone with it (D-085).
    roots = [ROOT / "Source" / "mixed_signals", ROOT / "data" / "inputs"]
    try:
        cands = sorted(p for r in roots if r.is_dir() for p in r.rglob("*")
                       if p.is_file() and not p.name.startswith("."))
    except OSError:
        return None
    named = [p for p in cands if p.name == str(name or "")]
    for p in named + [p for p in cands if p not in named]:
        try:
            if p.stat().st_size > IN_FILE_MAX:
                continue
            h = _sha_file(p)
        except OSError:
            continue
        if (want_full and h == sha) or (not want_full and h.startswith(sha)):
            return p
    return None


def _inputs_harvest(rid, rec):
    """Right after a record saves: pack every byte that run read into its own folder.

    Two sources, both hash-verified: bytes this browser still holds (the reader's own
    files and curve), and anything on this machine whose hash matches what the run
    recorded. Bytes that cannot be found are reported as missing, never skipped."""
    if not _SAFE_ID.fullmatch(str(rid or "")) or not isinstance(rec.get("b64"), str):
        return {"kept": 0, "missing": []}
    try:
        bundle = json.loads(gzip.decompress(base64.b64decode(rec["b64"])))
    except Exception:
        return {"kept": 0, "missing": []}
    used = bundle.get("runUsed") or {}
    kept = [e["sha256"] for e in _inputs_manifest(rid)]
    missing = []
    mine = [i for i in (rec.get("inputs") or []) if isinstance(i, dict)]
    for item in mine:
        try:
            data = base64.b64decode(str(item.get("b64") or ""), validate=True)
        except Exception:
            data = b""
        e, err = _inputs_store(rid, item.get("name"), data, item.get("sha256"), "your bytes")
        if e:
            kept.append(e["sha256"])
        elif err:
            missing.append(f"{item.get('name')}: {err}")
    want = list(used.get("files") or []) + list(used.get("inputs") or [])
    asm = used.get("assumption") or {}
    if asm.get("sha256"):
        want.append({"name": asm.get("name"), "sha256": asm["sha256"], "source": "staged curve"})
    for f in want:
        sha = str(f.get("sha256") or f.get("sha10") or "").lower()
        if not sha or sha in kept or any(str(x.get("sha256") or "").lower() == sha for x in mine):
            continue
        src = _inputs_find_on_disk(f.get("name"), sha)
        if src is None:
            missing.append(str(f.get("name") or "a file"))
            continue
        e, err = _inputs_store(rid, f.get("name"), src.read_bytes(), sha,
                               "your bytes" if str(f.get("source", "")).startswith("staged") else "pinned release")
        if e:
            kept.append(e["sha256"])
        elif err:
            missing.append(f"{f.get('name')}: {err}")
    return {"kept": len(kept), "missing": missing[:5]}


_lock = threading.Lock()
_job = {"state": "idle", "message": "", "started": 0.0, "log": ""}


def _set(state, message, log=""):
    _job.update(state=state, message=message, log=log)


def _slug(name):
    name = Path(name or "file").name
    return re.sub(r"[^A-Za-z0-9._-]", "_", name)[:80]


def _parse_multipart(body, boundary):
    """Tiny deterministic multipart parser -> {field: (filename|None, bytes)}."""
    delim = b"--" + boundary.strip('"').encode()
    out = {}
    for part in body.split(delim)[1:]:
        if part.startswith(b"--"):
            break
        if part.startswith(b"\r\n"):
            part = part[2:]
        head, sep, data = part.partition(b"\r\n\r\n")
        if not sep:
            continue
        if data.endswith(b"\r\n"):
            data = data[:-2]
        hd = head.decode("utf-8", "replace")
        nm = re.search(r'name="([^"]*)"', hd)
        fn = re.search(r'filename="([^"]*)"', hd)
        if nm:
            out[nm.group(1)] = (fn.group(1) if fn else None, data)
    return out


def _validate(fname, blob):
    """Fail fast, deterministically. Returns (ok, error_or_kind)."""
    if not blob:
        return False, "file is empty"
    ext = Path(fname).suffix.lower()
    if ext in (".xlsx", ".xlsm"):
        try:
            from openpyxl import load_workbook
            wb = load_workbook(io.BytesIO(blob), read_only=True, data_only=True)
            tabs = wb.sheetnames[:10]
            wb.close()
            return True, f"workbook · {len(tabs)} tabs readable"
        except Exception as e:  # noqa: BLE001 - report whatever openpyxl says
            return False, f"openpyxl could not open it: {e}"
    if ext == ".csv":
        try:
            blob.decode("utf-8", errors="replace")
            return True, "csv · utf-8 readable"
        except Exception as e:  # noqa: BLE001
            return False, str(e)
    return False, "only .xlsx, .xlsm and .csv are accepted"


def _rebuild():
    """Re-export the bundle (picks up Source_inbox registry) + rebuild the
    single-file app. Same two commands an actuary runs by hand."""
    cmds = [[".venv/bin/python", "scripts/export_control.py"],
            # the promise above is "re-export the bundle": the custom-card band lives in
            # export_control — without this first step the store was picked up but never
            # sent (a curation slip caught 2026-12-18 the day the first custom card saved)
            [".venv/bin/python", "scripts/calculation_containment.py", "--before"],
            # nothing may compute a published figure off the books: a file outside engine/ and
            # py_mortality/ that does study arithmetic stops the run BEFORE any number is
            # derived, so a stray calculation cannot reach the bundle at all
            [".venv/bin/python", "scripts/export_react_snapshot.py"],
            [".venv/bin/python", "scripts/calculation_containment.py", "--after"],
            # and every card that reached the bundle must say where its arithmetic lives — a
            # card that names nothing, and declares nothing, is refused before the app is built
            ["node", "react_port/build.mjs"],
            # (v3_parity, map_check and behaviour_check stepped this pipeline in the
            # mortality study; they bind to artefacts THIS study's bundle never
            # publishes — a band chart, a defs/cards.json map, the deck's pair sheet —
            # so the curated suite (docs/MIGRATION.md R4) dropped them, and the
            # rebuild mirrors the curated law, nothing more and nothing less.)
            # the engine folder is the registry: one card per file, .py only, ids unique.
            # a drift from what the app publishes stops the build rather than shipping two
            # different lists of what the study contains
            [".venv/bin/python", "scripts/engine_folder_check.py"],
            [".venv/bin/python", "scripts/dag_check.py"]]
    log = ""
    for cmd in cmds:
        _set("running", f"rebuilding snapshot — {cmd[1].split('/')[-1]}", log)
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=600)
        log += f"$ {' '.join(cmd)}\nexit {p.returncode}\n{(p.stdout or '')[-400:]}\n"
        if p.returncode != 0:
            _set("error", f"{cmd[1]} failed: {(p.stderr or p.stdout)[-300:]}", log)
            return
    _set("done", "new snapshot live — reload picks it up", log)


def _start_rebuild(msg):
    """Kick the same rebuild pipeline in the background (shared with uploads)."""
    with _lock:
        if _job["state"] == "running":
            return False
        _job.update(state="running", message=msg, started=time.time(), log="")
    threading.Thread(target=_rebuild, daemon=True).start()
    return True


# ---- the engine folder watches itself ---------------------------------------
# A saved .py under engine/ is a new or edited card, and nothing else has to be told: the same
# rebuild the ⚙ page runs fires by itself, so the study comes back recomputed with the card in
# it. A change landing mid-rebuild is noted in the job log and folded into the next one.
_ENGINE_DIR = ROOT / "engine"
# Cards are not the only thing worth recomputing for: the engine's own modules sit beside them.
_WATCH = ((_ENGINE_DIR, "engine/"), (_ENGINE_DIR.parent.joinpath("py_mortality"), "py_mortality/"))


def _folder_watch():
    import sys
    if str(ROOT) not in sys.path:              # this server runs without the repo on the path;
        sys.path.insert(0, str(ROOT))          # the folder scanner lives in the engine package
    from py_mortality import enginefolder

    def _stamped():
        return tuple(enginefolder.tree_stamp(directory) for directory, _ in _WATCH)

    def _changed(was, now):
        bits = []
        for (_, label), before, after in zip(_WATCH, was, now):
            one = enginefolder.diff_fp(before, after)
            if one:
                bits.append(" ".join((label, one)))
        return "; ".join(bits)

    last = _stamped()
    while True:
        time.sleep(15)
        try:
            now = _stamped()
            if now == last:
                continue
            change = _changed(last, now)
            last = now
            if _start_rebuild(f"engine folder: {change}"):
                continue
            with _lock:
                _job["log"] = (_job.get("log") or "") + f"\nengine folder changed ({change}) during a rebuild — picked up on the next one"
        except Exception as exc:                # a watcher that dies quietly is worse than none
            with _lock:
                _job["log"] = (_job.get("log") or "") + f"\nengine folder watcher error: {type(exc).__name__}: {str(exc)[:160]}"


def _load_calcs():
    try:
        v = json.loads((INBOX / "calcs.json").read_text())
        return v if isinstance(v, list) else []
    except Exception:
        return []


import sys as _sys                          # this server runs without the repo on the path
if str(ROOT) not in _sys.path:
    _sys.path.insert(0, str(ROOT))
from py_mortality import enginefolder as _store_ef

DEFS_FILE = _store_ef.assumption_store_for(ROOT)   # declared by the study's own name card (D-796)


def _load_defs():
    try:
        v = json.loads(DEFS_FILE.read_text())
        return v if isinstance(v, dict) else {}
    except Exception:
        return {}


def _save_calcs(cards):
    INBOX.mkdir(exist_ok=True)
    tmp = INBOX / "calcs.json.tmp"
    tmp.write_text(json.dumps(cards, indent=1))
    tmp.replace(INBOX / "calcs.json")  # atomic


class Handler(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(DIST), **kw)

    def log_message(self, fmt, *args):
        pass

    def _engine(self, method):
        """The study's own engine routes, answered in-process. py_ae is the engine:
        this app never runs another study's pipeline, and no endpoint here touches
        an ABS release (owner ruling 2026-12-20 — the mortality companion bridge
        that used to sit behind /engine/ was the sibling study's server)."""
        rest = self.path[len("/engine"):]
        route = rest.split("?")[0]
        body = None
        if method == "POST":
            try:
                n = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return self._json({"error": "bad content-length"}, 400)
            if n > MAX_BODY:
                return self._json({"error": "that upload is larger than this server accepts"}, 400)
            body = self.rfile.read(n) if n > 0 else None
        if route == "/api/run_pipeline":
            if method != "POST":
                try:
                    from py_ae.staged import pinned_run
                    return self._json(pinned_run(), 200)
                except Exception as e:  # never half-answer
                    return self._json({"error": f"the engine refused this run: {str(e)[:160]}"}, 500)
            try:
                from pipeline_serve import run_staged
                from py_ae.staged import Refused
                return self._json(run_staged(body or b"{}"), 200)
            except Refused as e:
                return self._json({"error": str(e)}, 400)
            except (ValueError, UnicodeDecodeError) as e:
                return self._json({"error": f"the staged files could not be read - {str(e)[:160]}"}, 400)
            except Exception as e:
                return self._json({"error": f"staged run failed: {type(e).__name__}: {str(e)[:160]}"}, 500)
        if route == "/api/source" and method == "GET":
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            mod, fn = (q.get("mod") or [""])[0], (q.get("fn") or [""])[0]
            from py_mortality import source_index
            hop = source_index.read_target(mod, fn)
            if hop:
                return self._json(hop, 200)
            return self._json({"error": f"nothing called {fn}() is there to read in {mod}"}, 404)
        if route == "/api/source/save" and method == "POST":
            try:
                from pipeline_serve import save_source
                r = save_source(json.loads((body or b"{}").decode("utf-8")))
                return self._json(r, 200 if r.get("ok") else 422)
            except (ValueError, UnicodeDecodeError) as e:
                return self._json({"error": str(e)}, 400)
        if route == "/health":
            return self._json({"ok": True, "engine": "py_ae"}, 200)
        return self._json({"error": "the A/E engine has no endpoint here — this study runs no ABS "
                                    "releases; the run route is /api/run_pipeline"}, 404)

    def _llm(self):
        """Relay one chat request, verbatim, to the endpoint the reader configured.
        The bytes this accepts are the browser's: url, key, model, messages — the
        server adds nothing and interprets nothing; the model's reply travels back
        as it arrived. The AI frame's card (engine/outputs/ai-rec.js) is where the
        prompt comes from and where every answer is parsed, guarded and stamped."""
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._json({"error": "bad content-length"}, 400)
        if n <= 0 or n > MAX_BODY:
            return self._json({"error": "post a chat request between 1 byte and this server's limit"}, 400)
        try:
            req = json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return self._json({"error": "that request did not arrive as readable data"}, 400)
        url = str(req.get("url") or "").rstrip("/")
        if not url.startswith(("http://", "https://")):
            return self._json({"error": "the request must name an http(s) endpoint"}, 400)
        if not isinstance(req.get("messages"), list) or not req["messages"]:
            return self._json({"error": "the request carries no messages"}, 400)
        payload = {k: req[k] for k in ("model", "messages", "temperature", "max_tokens", "stream", "reasoning_effort")
                   if k in req}
        headers = {"Content-Type": "application/json"}
        if req.get("key"):
            headers["Authorization"] = "Bearer " + str(req["key"])
        target = url if url.endswith("/chat/completions") else url + "/chat/completions"
        try:
            r = urllib.request.urlopen(
                urllib.request.Request(target, data=json.dumps(payload).encode(),
                                       headers=headers, method="POST"), timeout=1200)
            raw, code = r.read(), r.status
        except urllib.error.HTTPError as e:
            raw, code = e.read(), e.code      # the gateway's own answer travels back untouched
        except Exception as e:
            return self._json({"error": "the endpoint did not answer: " + str(e)[:160]}, 502)
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _json(self, obj, code=200):
        raw = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        path = self.path.split("?")[0]
        if self.path.startswith("/engine/"):
            return self._engine("GET")
        if path == "/api/job":
            return self._json(_job)
        if path == "/api/version":
            # the page polls this; when the live dist differs from the one it
            # booted with, an "engine changed — reload" pill appears anywhere
            try:
                st = (DIST / "index.html").stat()
                return self._json({"size": st.st_size, "mtime": int(st.st_mtime)})
            except Exception:
                return self._json({"error": "no build yet"}, 500)
        if path == "/api/notes":
            try:
                return self._json(json.loads((INBOX / "notes.json").read_text()))
            except Exception:
                return self._json({})
        if path == "/api/layout":
            try:
                return self._json({"positions": json.loads(LAYOUT.read_text()),
                                   "where": "data/engine_positions.json"})
            except FileNotFoundError:
                return self._json({"positions": {}, "where": "data/engine_positions.json"})
            except Exception:
                return self._json({"error": "the saved layout is not readable JSON"}, 500)
        if path == "/api/calcs":
            return self._json(_load_calcs())
        if path == "/api/defs":
            return self._json(_load_defs())
        if path == "/api/reports":
            try:
                latest = json.loads(LATEST.read_text()).get("id")
            except Exception:
                latest = None
            return self._json({"reports": _report_index(), "where": "data/reports on this machine",
                               "cap": REPORT_MAX, "latest": latest})
        if path == "/api/report":
            q = self.path.split("?")[1] if "?" in self.path else ""
            rid = dict(kv.split("=", 1) for kv in q.split("&") if "=" in kv).get("id", "")
            if not _SAFE_ID.fullmatch(rid or ""):
                return self._json({"error": "that report id is not usable"}, 400)
            try:
                return self._json(json.loads((REPORTS / f"{rid}.json").read_text()))
            except Exception:
                return self._json({"error": "no report with that id in the shared store"}, 404)
        if path == "/api/inputs":
            # which bytes this run's folder holds; an honest 404 when it kept none
            q = self.path.split("?")[1] if "?" in self.path else ""
            rid = dict(kv.split("=", 1) for kv in q.split("&") if "=" in kv).get("run", "")
            if not _SAFE_ID.fullmatch(rid or ""):
                return self._json({"error": "that run id is not usable"}, 400)
            entries = _inputs_manifest(rid)
            if not entries:
                return self._json({"error": "no input folder for that run — it saved before "
                                             "runs kept their bytes, or nothing was there to keep"}, 404)
            return self._json({"run": rid, "where": f"data/inputs/{rid} on this machine",
                               "files": entries})
        if path == "/api/input":
            # one stored input file, refused unless its hash still matches its pin
            q = self.path.split("?")[1] if "?" in self.path else ""
            kv = dict(x.split("=", 1) for x in q.split("&") if "=" in x)
            rid, want = kv.get("run", ""), urllib.parse.unquote(kv.get("name", ""))
            if not _SAFE_ID.fullmatch(rid or ""):
                return self._json({"error": "that run id is not usable"}, 400)
            entry = next((e for e in _inputs_manifest(rid) if e.get("name") == want), None)
            if entry is None:
                return self._json({"error": "that file is not in this run's input folder"}, 404)
            fp = _inputs_dir(rid) / want          # the name comes back from the manifest verbatim
            if not fp.is_file() or fp.is_symlink():
                return self._json({"error": "the stored file is not readable"}, 410)
            try:
                data = fp.read_bytes()
            except OSError:
                return self._json({"error": "the stored file is not readable"}, 410)
            if _sha_bytes(data) != str(entry.get("sha256")):
                # tamper-evident, not tamper-fooled: a changed file is a loud refusal (D-031's law)
                return self._json({"error": "these are NOT the bytes this record named — the stored "
                                            "file no longer hashes to its pin. Refused."}, 423)
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Input-Sha256", str(entry.get("sha256")))
            self.send_header("Content-Disposition",
                             "attachment; filename*=UTF-8''" + urllib.parse.quote(str(entry.get("name"))))
            self.end_headers()
            self.wfile.write(data)
            return None
        from py_mortality.guide import serve_static
        return serve_static(self, path)

    def _defs(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self._json({"error": "bad content-length"}, 400)
        if n <= 0 or n > MAX_BODY:
            return self._json({"error": "body too big"}, 400)
        try:
            data = json.loads(self.rfile.read(n))
        except Exception:
            return self._json({"error": "expected JSON"}, 400)
        d = data.get("def") or {}
        did = re.sub(r"[^a-z0-9_]", "", str(d.get("id", "")))
        if not did:
            return self._json({"error": "definition id must be lowercase word chars"}, 400)
        if not (1 <= len(str(d.get("name", "")).strip()) <= 100):
            return self._json({"error": "name must be 1–100 chars"}, 400)
        entry = {"id": did, "name": str(d["name"]).strip(),
                 "statement": str(d.get("statement", ""))[:2000],
                 "formula": str(d.get("formula", ""))[:2000],
                 "where": str(d.get("where", ""))[:300],
                 "version": int(d.get("version", 0)) + 1}
        defs = _load_defs()
        defs[did] = entry
        tmp = DEFS_FILE.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(defs, indent=2) + "\n")
        tmp.replace(DEFS_FILE)  # atomic — the git-tracked registry is the truth
        return self._json({"ok": True, "def": entry})

    def _libraries(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self._json({"error": "bad content-length"}, 400)
        if n <= 0 or n > MAX_BODY:
            return self._json({"error": "body too big"}, 400)
        try:
            data = json.loads(self.rfile.read(n))
        except Exception:
            return self._json({"error": "expected JSON"}, 400)
        rid = str(data.get("id") or "")
        if not re.fullmatch(r"[a-z][a-z0-9_-]{0,30}", rid):
            return self._json({"error": "library id must be lowercase word chars"}, 400)
        from py_mortality import enginefolder
        path = enginefolder.lib_path(ROOT, rid)
        if data.get("add"):
            # (owner 2026-12-28, C-016): the Libraries card may ADD a library — but the only
            # honest version is the one this machine actually runs, so the library must be
            # installed here first; nothing is declared on faith. The card becomes a real
            # engine file and the gates re-run on the rebuild that follows.
            lib = str(data.get("library") or rid)
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,40}", lib):
                return self._json({"error": "that is not a usable library name"}, 400)
            if path.exists():
                return self._json({"error": "a library card by that name already exists"}, 409)
            purpose = str(data.get("purpose") or "").strip()
            if not (1 <= len(purpose) <= 300):
                return self._json({"error": "a library's purpose is 1-300 characters"}, 400)
            stages = data.get("used_by")
            if not isinstance(stages, list) or not stages:
                return self._json({"error": "used_by must name at least one stage of the engine"}, 400)
            bad = [str(s) for s in stages if str(s) not in enginefolder.lib_stages()]
            if bad:
                return self._json({"error": f"used_by names stages the engine does not have: {', '.join(bad)}"}, 400)
            from importlib import metadata
            try:
                inst = metadata.version(lib)
            except Exception:
                inst = None
            if not inst:
                return self._json({"error": f"{lib!r} is not installed in the engine's own environment — "
                                            "install it there first; the engine will not declare what it cannot run"}, 400)
            card = {"id": rid, "name": lib, "stage": "libraries", "library": lib,
                    "version": inst, "purpose": purpose,
                    "used_by": [str(s) for s in stages]}
            try:
                enginefolder.lib_create(ROOT, rid, card)
            except Exception as exc:
                return self._json({"error": f"the card was not written: {exc}"}, 500)
            _start_rebuild(f"library added: {lib}")
            return self._json({"ok": True, "card": card})
        if data.get("remove"):
            # …and REMOVE one — refused while engine code still imports it, naming the files.
            if not path.is_file():
                return self._json({"error": "no library card by that name in the engine"}, 404)
            try:
                card = enginefolder.lib_record(path) or {}
            except Exception as exc:
                return self._json({"error": f"the card cannot be read: {exc}"}, 500)
            lib = str(card.get("library") or rid)
            if lib == "stdlib":
                return self._json({"error": "the study's own Python is not a removable declaration"}, 400)
            hits = enginefolder.lib_importers(ROOT, lib)
            if hits:
                more = "…" if len(hits) > 6 else ""
                return self._json({"error": f"{lib} is still imported by: {', '.join(hits[:6])}{more}"
                                            " — remove those uses first"}, 409)
            path.unlink()
            _start_rebuild(f"library removed: {lib}")
            return self._json({"ok": True, "removed": rid})
        if not path.is_file():
            return self._json({"error": "no library card by that name in the engine"}, 404)
        try:
            card = enginefolder.lib_record(path)
        except Exception as exc:
            return self._json({"error": f"the card cannot be read: {exc}"}, 500)
        if card is None:
            return self._json({"error": "the library card carries no CARD literal to edit"}, 500)
        changes = {}
        if "purpose" in data:
            purpose = str(data.get("purpose") or "").strip()
            if not (1 <= len(purpose) <= 300):
                return self._json({"error": "a library's purpose is 1-300 characters"}, 400)
            changes["purpose"] = purpose
        if "used_by" in data:
            stages = data.get("used_by")
            if not isinstance(stages, list) or not stages:
                return self._json({"error": "used_by must name at least one stage of the engine"}, 400)
            bad = [str(s) for s in stages if str(s) not in enginefolder.lib_stages()]
            if bad:
                return self._json({"error": f"used_by names stages the engine does not have: {', '.join(bad)}"}, 400)
            changes["used_by"] = [str(s) for s in stages]
        if data.get("record_version"):
            lib = str(card.get("library") or rid)
            from importlib import metadata
            try:
                inst = metadata.version(lib)
            except Exception:
                inst = None
            if not inst:
                return self._json({"error": f"{lib!r} is not installed here - nothing to record"}, 400)
            changes["version"] = inst   # a version is only ever RECORDED from the machine, never typed
        if not changes:
            return self._json({"error": "nothing to change"}, 400)
        try:
            new = enginefolder.lib_write(path, card, changes)
        except Exception as exc:
            return self._json({"error": f"the card was not rewritten: {exc}"}, 500)
        _start_rebuild(f"libraries band edited: {rid}")
        return self._json({"ok": True, "card": new})

    def _calcs(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self._json({"error": "bad content-length"}, 400)
        if n <= 0 or n > MAX_BODY:
            return self._json({"error": "body too big"}, 400)
        try:
            data = json.loads(self.rfile.read(n))
        except Exception:
            return self._json({"error": "expected JSON"}, 400)
        op = data.get("op")
        cards = _load_calcs()
        try:
            _reg = json.loads((ROOT / "defs" / "cards.json").read_text())
        except Exception:
            _reg = []
        import card_check
        import card_check_js
        import candidate_chain as cc
        mmap = card_check.mirror_map(list(_reg) + [{"id": c["id"], "code": c.get("code", "")}
                                                   for c in cards])
        # the engine speaks two card languages now (owner 2026-12-18): python in the confined
        # fork jail, javascript in a scrubbed node realm — never the reader's browser
        lang = str(data.get("language") or "python")
        if lang not in cc.LANGUAGES:
            return self._json({"error": f"unknown card language {lang!r} — the engine "
                                        "executes python and javascript, nothing else"}, 400)

        def _checks(code, inputs, refs):
            if lang == "javascript":
                return card_check_js.check(code, inputs, refs, mmap)
            return card_check.check(code, inputs, refs, mmap)

        def _jail_run(code, ctx_cards):
            if lang == "javascript":
                from js_calc_runner import run_js
                return run_js(code, ctx_cards, _load_defs())
            from calc_runner import run_code
            return run_code(code, ctx_cards)

        def _ctx_cards(cids):
            ctx = {}
            for cid in cids:
                c = next((c for c in cards if c["id"] == cid), None)
                if c and c.get("result") is not None:
                    ctx[cid] = c["result"]
            return ctx

        if op == "run":  # checker + preview BEFORE anything is approved — no registry touch
            code = str(data.get("code", ""))
            inputs = [str(x) for x in data.get("inputs", [])]
            refs = [re.sub(r"[^a-z0-9_]", "", str(x)) for x in data.get("defs", [])]
            res = _jail_run(code, _ctx_cards(data.get("ctx", [])))
            res["check"] = _checks(code, inputs, refs)
            res["fingerprint"] = cc.fingerprint(lang, code, inputs, refs)
            res["fingerprint_short"] = cc.short(res["fingerprint"])
            return self._json(res)
        if op == "approve_run":
            # The human press, bound by bytes: validate the exact candidate → grant an
            # approval → run ONCE inside the jail → consume the approval. A replay of the
            # same bytes needs a fresh press; an edit retires the old approval outright.
            code = str(data.get("code", ""))
            inputs = [str(x) for x in data.get("inputs", [])]
            refs = [re.sub(r"[^a-z0-9_]", "", str(x)) for x in data.get("defs", [])]
            known = _load_defs()
            missing = [r for r in refs if r not in known]
            fp = cc.fingerprint(lang, code, inputs, refs)
            if missing:
                return self._json({"ok": False,
                                    "error": f"definitions not in the registry: {', '.join(missing)} — nothing was run",
                                    "fingerprint": fp, "stages": ["validation refused"]})
            errs = _checks(code, inputs, refs)
            if errs:  # only a passed validation can ever be approved
                return self._json({"ok": False, "error": "validation refused — fix these first",
                                   "check": errs, "fingerprint": fp,
                                   "fingerprint_short": cc.short(fp),
                                   "stages": ["validation refused", "nothing was run"]})
            ap = cc.grant(fp, lang)
            res = _jail_run(code, _ctx_cards(data.get("ctx", [])))
            ok = bool(res.get("ok"))
            ap2, _why = cc.consume(ap["id"], fp, ok)
            res["check"] = []
            res["fingerprint"] = fp
            res["fingerprint_short"] = cc.short(fp)
            res["approval"] = {"id": ap["id"], "status": "consumed" if ap2 else "refused"}
            # server-approved stages only — no raw trace, no hidden reasoning on screen
            res["stages"] = (["validated", f"approved for {cc.short(fp)}",
                              "ran once inside the jail", "approval consumed"] if ok
                             else ["validated", f"approved for {cc.short(fp)}",
                                   "execution failed safely — the approval is spent, nothing was saved"])
            return self._json(res)
        if op == "save":
            card = data.get("card") or {}
            name = str(card.get("name", "")).strip()
            code = str(card.get("code", ""))
            inputs = [str(x) for x in card.get("inputs", []) if isinstance(x, str)]
            refs = [re.sub(r"[^a-z0-9_]", "", str(x)) for x in card.get("defs", []) if isinstance(x, str)]
            known = _load_defs()
            missing = [r for r in refs if r not in known]
            if missing:
                return self._json({"error": "definitions not in the registry: " + ", ".join(missing)
                                   + " — add or fix them in the Definitions band first"}, 400)
            if not (1 <= len(name) <= 100):
                return self._json({"error": "name must be 1–100 chars"}, 400)
            if not code or len(code) > 64 * 1024:
                return self._json({"error": "code must be 1–64 KB"}, 400)
            fp = cc.fingerprint(lang, code, inputs, refs)
            echo = str(data.get("fingerprint") or "")
            if echo and echo != fp:  # the output you saw was for other bytes — A, server-side
                return self._json({"error": "these bytes changed since the run you saw — that "
                                            "run retired with the edit. Run the current fingerprint "
                                            "once before saving."}, 422)
            if not cc.ran_ok_once(fp):  # D: output before keep — no approved run, no card
                return self._json({"error": "no output, no card — this exact code has not "
                                            "completed an approved run yet. Press approve & run "
                                            "once, look at the output, then save."}, 422)
            errs = _checks(code, inputs, refs)
            if errs:  # the one-hop rule: undeclared uses refuse the save
                return self._json({"error": "undeclared uses:\n" + "\n".join(errs)}, 422)
            ctx = {}
            for ref in inputs:
                if ref.startswith("calc:"):
                    c = next((c for c in cards if c["id"] == ref[5:]), None)
                    if c and c.get("result") is not None:
                        ctx[c["id"]] = c["result"]
            res = _jail_run(code, ctx)  # sandbox run gates the save — no run, no save
            if not res.get("ok"):
                return self._json({"error": "sandbox run failed — fix the code first",
                                   "run": res}, 422)
            cid = str(card.get("id") or "")
            if not re.fullmatch(r"c[a-z0-9]{3,12}", cid):
                cid = "c" + datetime.now().strftime("%H%M%S")
            entry = {"id": cid, "name": name, "inputs": inputs, "defs": refs, "code": code,
                     "note": str(card.get("note", "")),
                     "role": "output" if card.get("role") == "output" else "calc",
                     "language": lang, "fingerprint": fp,
                     "ran": datetime.now().isoformat(timespec="seconds"),
                     "result": res["result"]}
            if card.get("drafted_by"):
                entry["drafted_by"] = str(card["drafted_by"])[:80]
            cards[:] = [c for c in cards if c["id"] != cid] + [entry]
            _save_calcs(cards)
            # saved means picked up: the card file appears in the engine folder beside its
            # words (the code still runs from the inbox store — one code, one home)
            uses = [re.sub(r"^(input|calc):", "", str(x)) for x in inputs] + refs
            _store_ef.card_mirror_write(ROOT, cid, name, str(card.get("note", "")), uses)
            _start_rebuild(f"saved calculation card {name}")
            return self._json({"ok": True, "card": entry, "run": res})
        if op == "delete":
            cid = str(data.get("id", ""))
            if not any(c["id"] == cid for c in cards):
                return self._json({"error": "no such card"}, 404)
            _save_calcs([c for c in cards if c["id"] != cid])
            _store_ef.card_mirror_remove(ROOT, cid)   # the folder lets go of what the save wrote
            _start_rebuild(f"removed calculation card {cid}")
            return self._json({"ok": True})
        return self._json({"error": "unknown op"}, 400)

    def _layout(self):
        """Remember where the owner put a card on the map. Only exceptions are stored:
        python still authors every position the study never moved."""
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._json({"error": "bad content-length"}, 400)
        if n <= 0 or n > 65536:
            return self._json({"error": "a layout is 1B–64KB"}, 400)
        try:
            data = json.loads(self.rfile.read(n))
        except Exception:
            return self._json({"error": "expected card ids mapped to a pair of numbers"}, 400)
        if not isinstance(data, dict) or len(data) > 500:
            return self._json({"error": "at most 500 card positions at a time"}, 400)
        known = _graph_ids()
        clean = {}
        for nid, xy in data.items():
            if not isinstance(nid, str) or not _SAFE_ID.fullmatch(nid):
                return self._json({"error": f"{nid} is not a card id"}, 400)
            if known and nid not in known:
                return self._json({"error": f"{nid} is not a card the engine publishes"}, 400)
            if (not isinstance(xy, (list, tuple)) or len(xy) != 2
                    or not all(isinstance(q, (int, float)) and not isinstance(q, bool) for q in xy)):
                return self._json({"error": f"{nid} must be a pair of numbers"}, 400)
            clean[nid] = [round(float(xy[0]), 1), round(float(xy[1]), 1)]
        try:
            LAYOUT.parent.mkdir(parents=True, exist_ok=True)
            tmp = LAYOUT.with_suffix(".tmp")
            tmp.write_text(json.dumps(clean, sort_keys=True))
            tmp.replace(LAYOUT)
        except OSError as exc:
            return self._json({"error": f"the layout could not be saved: {exc}"}, 500)
        return self._json({"ok": True, "kept": len(clean), "where": "data/engine_positions.json"})

    def _notes(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self._json({"error": "bad content-length"}, 400)
        if n <= 0 or n > 256 * 1024:
            return self._json({"error": "notes must be 1B–256KB"}, 400)
        try:
            data = json.loads(self.rfile.read(n))
        except Exception:
            return self._json({"error": "expected a JSON object"}, 400)
        def ok_val(v):  # plain body string, or {"t": title, "b": body}
            if isinstance(v, str):
                return True
            return (isinstance(v, dict)
                    and all(isinstance(v.get(k, ""), str) for k in ("t", "b"))
                    and set(v) <= {"t", "b"})
        if not isinstance(data, dict) or not all(isinstance(k, str) and ok_val(v) for k, v in data.items()):
            return self._json({"error": "expected string or {t,b} values"}, 400)
        INBOX.mkdir(exist_ok=True)
        # These notes are hand-authored and Source_inbox/ is not in git, so a POST that names a
        # subset would erase the rest without a trace (a break-test did exactly that). Keep a rolling
        # backup and say out loud which keys the write removed.
        cur = INBOX / "notes.json"
        prior: dict = {}
        if cur.exists():
            raw = cur.read_text()
            (INBOX / "notes.json.prev").write_text(raw)
            try:
                prior = json.loads(raw)
            except Exception:
                prior = {}
        dropped = [k for k in prior if k not in data] if isinstance(prior, dict) else []
        tmp = INBOX / "notes.json.tmp"
        tmp.write_text(json.dumps(data, indent=1))
        tmp.replace(cur)  # atomic — readers never see a half-write
        return self._json({"ok": True, "saved": len(data), "dropped": dropped})

    def do_POST(self):
        if self.path.startswith("/engine/"):
            return self._engine("POST")
        if self.path == "/api/llm":
            return self._llm()
        try:
            if self.path == "/api/notes":
                return self._notes()
            if self.path == "/api/layout":
                return self._layout()
            if self.path == "/api/calcs":
                return self._calcs()
            if self.path == "/api/defs":
                return self._defs()
            if self.path == "/api/libraries":
                return self._libraries()
            if self.path in ("/api/report", "/api/report/delete"):
                n = int(self.headers.get("Content-Length") or 0)
                if n > MAX_BODY:
                    return self._json({"error": "that report is too large"}, 413)
                try:
                    rec = json.loads(self.rfile.read(n).decode("utf-8"))
                except Exception:
                    return self._json({"error": "that report did not arrive as readable data"}, 400)
                idx, err = (_report_drop(rec.get("id")) if self.path.endswith("/delete") else _report_put(rec))
                if err:
                    return self._json({"error": err}, 409 if "delete one" in err else 400)
                if not self.path.endswith("/delete"):
                    # the record is saved — now keep the bytes it read, beside it, in its own folder
                    kept = _inputs_harvest(rec.get("id"), rec)
                    return self._json({"reports": idx, "inputs": kept})
                return self._json({"reports": idx})
            if self.path in ("/api/report/stamp", "/api/report/publish"):
                n = int(self.headers.get("Content-Length") or 0)
                try:
                    body = json.loads(self.rfile.read(n) or b"{}")
                except Exception:
                    return self._json({"error": "that request did not arrive as readable data"}, 400)
                if self.path.endswith("/stamp"):
                    idx, err = _report_stamp(body.get("id"), body.get("signoff"))
                    if err:
                        return self._json({"error": err}, 409)
                    return self._json({"reports": idx})
                rid, err = _report_publish(body.get("id"))
                if err:
                    return self._json({"error": err}, 409)
                return self._json({"latest": rid, "reports": _report_index()})
            if self.path == "/api/rebuild":
                # An engine function was edited through the Engine surface: the only
                # honest next step is to recompute every published figure from it.
                n = int(self.headers.get("Content-Length") or 0)
                why = "engine code edited"
                try:
                    why = str(json.loads(self.rfile.read(n) or b"{}").get("reason") or why)[:120]
                except (ValueError, json.JSONDecodeError):
                    pass
                _start_rebuild(why)
                return self._json({"state": "started", "reason": why})
            return self._do_post()
        except Exception as e:  # noqa: BLE001 - never drop the connection silently
            import traceback
            print("POST /api/upload crashed:\n" + traceback.format_exc(), flush=True)
            try:
                return self._json({"error": f"server error: {e.__class__.__name__}: {e}"}, 500)
            except Exception:
                pass

    def _do_post(self):
        if self.path != "/api/upload":
            return self._json({"error": "unknown endpoint"}, 404)
        with _lock:
            if _job["state"] == "running":
                return self._json({"error": "a build is already running — wait for it"}, 409)
            try:
                n = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return self._json({"error": "bad content-length"}, 400)
            if n <= 0 or n > MAX_BODY:
                return self._json({"error": f"file must be 1B–{MAX_BODY // 1024 // 1024} MB"}, 400)
            body = self.rfile.read(n)
            bm = re.search(r"boundary=(.+)", self.headers.get("Content-Type", ""))
            if not bm:
                return self._json({"error": "expected multipart/form-data"}, 400)
            parts = _parse_multipart(body, bm.group(1))
            f = parts.get("file")
            if not f or not f[0]:
                return self._json({"error": "no file field"}, 400)
            fname, blob = f
            ok, info = _validate(fname, blob)
            if not ok:
                return self._json({"error": f"validation failed — {info}"}, 422)
            INBOX.mkdir(exist_ok=True)
            stamp = time.strftime("%H%M%S")
            stored = f"{stamp}_{_slug(fname)}"
            (INBOX / stored).write_bytes(blob)
            name = (parts.get("name", (None, b""))[1] or b"").decode("utf-8", "replace").strip() \
                or Path(fname).stem
            entry = {"id": f"u{stamp}", "name": name[:60], "plain": f"uploaded {time.strftime('%Y-%m-%d')} · {info}",
                     "file": stored, "uploaded": datetime.now().isoformat(timespec="seconds")}
            reg = json.loads(REG.read_text()) if REG.exists() else []
            reg.append(entry)
            REG.write_text(json.dumps(reg, indent=1))
            _set("running", "uploaded — rebuilding snapshot", "")
            threading.Thread(target=_rebuild, daemon=True).start()
            return self._json({"ok": True, "id": entry["id"], "validated": info})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8734"))   # the A/E app's own port; 8722 is the sibling study's
    print(f"control server :{port} →", DIST, "· uploads →", INBOX)
    threading.Thread(target=_folder_watch, daemon=True).start()
    print("engine folder watcher on", _ENGINE_DIR, "— a saved .py rebuilds the study")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
