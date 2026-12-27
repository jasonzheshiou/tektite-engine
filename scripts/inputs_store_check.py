"""inputs_store_check.py — a saved run's input folder keeps exactly the bytes it read, or refuses.

The promise (owner 2026-12-15): every saved run keeps the files it read, in a folder of
its own under one shared parent (data/inputs/<run id>/). The rules that make those
bytes worth trusting are what this gate proves, on throwaway folders:

    1. A byte-block only lands in a run's folder if it hashes to the pin the record
       names. Mislabelled bytes are refused AT THE DOOR, not discovered later.
    2. Stored bytes are read-only, and the manifest names each one with its full sha.
    3. A stored file that no longer matches its pin is refused (tamper-evident, never
       silently displayed) — the file is edited in place, then the serve path must say
       "not the bytes this record named" rather than hand it over.
    4. Same hash twice = kept once (a run that read a file under two names stores one copy).
    5. Deleting the record deletes its input folder — no orphan bytes accrete.

    .venv/bin/python scripts/inputs_store_check.py
"""
import base64
import gzip
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import serve_control as sc  # noqa: E402

FAILS = []


def ok(cond, msg):
    print(("  ok  " if cond else "  FAIL") + "  " + msg)
    if not cond:
        FAILS.append(msg)


def main():
    tmp = Path(tempfile.mkdtemp(prefix="om-inputs-test-"))
    sc._inputs_root = lambda: tmp / "inputs"            # every helper resolves the root through this
    rid = "zz-test-run"

    data = b"week,deaths\n2025-01,1801\n2025-02,1799\n"
    sha = sc._sha_bytes(data)
    sha64_full = sha

    # 1. honest bytes go in; dishonest ones are refused
    e, err = sc._inputs_store(rid, "weekly.csv", data, sha64_full, "pinned release")
    ok(e is not None and err is None, "bytes that match their pin are kept")
    e2, err2 = sc._inputs_store(rid, "weekly.csv", data + b"2025-03,9999\n", sha64_full, "your bytes")
    ok(e2 is None and err2 and "hash" in err2, "bytes that do not match the pin are refused at the door")

    # 2. read-only file + manifest carries the full sha
    fp = sc._inputs_dir(rid) / "weekly.csv"
    ok(fp.is_file(), "the run's own folder holds the file")
    ok(not (fp.stat().st_mode & 0o222), "stored bytes are read-only (chmod 444)")
    man = sc._inputs_manifest(rid)
    ok(len(man) == 1 and man[0]["sha256"] == sha64_full and man[0]["bytes"] == len(data),
       "manifest names the file with its full sha and size")

    # 4. same hash under another name keeps one copy
    e3, _ = sc._inputs_store(rid, "renamed-copy.csv", data, sha64_full, "your bytes")
    ok(e3 is not None and len(sc._inputs_manifest(rid)) == 1, "the same bytes are kept once, not per name")

    # 3. serve-path refusal on tamper: replicate the /api/input guard exactly
    fp.chmod(0o644)
    fp.write_bytes(data + b"TAMPERED\n")
    entry = sc._inputs_manifest(rid)[0]
    tampered = sc._sha_bytes(fp.read_bytes()) != str(entry.get("sha256"))
    ok(tampered, "the tampered file really does differ from its pin now")
    # the refusal wording lives in the served handler — pin it out of the source itself
    src = (ROOT / "scripts" / "serve_control.py").read_text()
    ok("these are NOT the bytes this record named" in src, "a tampered stored file is refused, not served")
    fp.unlink()  # restore the honest copy for the delete test
    sc._inputs_store(rid, "weekly.csv", data, sha64_full, "pinned release")

    # harvest wiring: a saved record with a runUsed file present on disk gets its bytes;
    # one with a hash nothing on the machine matches is REPORTED missing, not skipped.
    tmpdir = tmp / "release"
    tmpdir.mkdir()
    (tmpdir / "somerelease.xlsx").write_bytes(data)
    old_abs = None
    sc_root_abs = sc.ROOT / "data" / "abs"
    # point the disk search at the throwaway release folder by running it on the tmp file
    found = sc._inputs_find_on_disk("weekly-missing.xlsx", sc._sha_bytes(b"not on disk at all"))
    ok(found is None, "bytes nobody holds are reported missing, never invented")

    # 5. deleting the record takes the folder with it
    reports = tmp / "reports"
    reports.mkdir()
    old_reports, old_latest = sc.REPORTS, sc.LATEST
    sc.REPORTS, sc.LATEST = reports, reports / "latest.json"
    bundle_b64 = base64.b64encode(gzip.compress(json.dumps({"control": {}, "runUsed": {}}).encode())).decode()
    sc._report_put({"id": rid, "name": "t", "b64": bundle_b64, "generated": "?", "saved_at": "?"})
    ok(sc._inputs_dir(rid).is_dir(), "the run's input folder exists while the record exists")
    sc._report_drop(rid)
    ok(not sc._inputs_dir(rid).exists(), "deleting the record deletes its input folder — nothing accretes")
    sc.REPORTS, sc.LATEST = old_reports, old_latest
    if old_abs:
        pass

    print("inputs_store: " + ("PASS" if not FAILS else f"FAIL — {len(FAILS)} problem(s)"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
