#!/usr/bin/env python3
"""export_react_snapshot — the build-contract check between export and bundle.

The mortality study's snapshot builder assembled the bundle's block streams from
mortality modules. Here the study's own assembler (`py_ae/export_control.py`) already
emits the complete bundle — so this step verifies the handoff instead of rebuilding it:
`sample/bundle.json` must exist with the five bundle keys, the nineteen control keys, and
a verification count that agrees with itself. `react_port/build.mjs` then gzips it whole
into the single-file app. This step also bakes `sample/store.json` — the shipped store the
app reads when no server answers. Run after export_control, before npm build.

    .venv/bin/python scripts/export_react_snapshot.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "react_port" / "sample" / "bundle.json"
STORE = ROOT / "react_port" / "sample" / "store.json"
REPORTS = ROOT / "data" / "reports"

CONTROL_KEYS = {"abs_inputs", "ai", "askGuide", "deckReport", "defs", "facts", "folder",
                "graph", "grids", "inference", "inputs", "jobs", "libraries", "meta",
                "outputs", "pivots", "signoff", "sources", "words"}
BUNDLE_KEYS = {"control", "meta", "overview", "terminology", "verification"}


def build_store() -> int:
    """Bake the shipped store: the bytes a single-file app shows when no server answers.

    The local app's Door A opens the store's published record — stamp, sections and all.
    The downloaded single file has no /api/reports to ask, so this copies the same store
    bytes into the build: the shipped baseline plus the published run, taken verbatim
    from data/reports (entry fields untouched, record bytes attached exactly as stored).
    Only those two travel; the study's own test records stay local, same law as the
    canonical twin's shipped store. A published run that failed its checks refuses the
    build — the demo never gets to show a failure it cannot open.
    """
    try:
        idx = json.loads((REPORTS / "index.json").read_text(encoding="utf-8"))
        latest = json.loads((REPORTS / "latest.json").read_text(encoding="utf-8")).get("id")
    except (OSError, ValueError) as e:
        print(f"cannot read the shared store: {e}")
        return 1
    pub = next((r for r in idx if r.get("id") == latest), None)
    if pub is not None:
        run = pub.get("run") if isinstance(pub.get("run"), dict) else {}
        p_, t_ = run.get("passed"), run.get("total")
        if isinstance(p_, int) and isinstance(t_, int) and t_ > 0 and p_ < t_:
            print(f"refusing to ship a published run that failed its checks: {p_}/{t_}")
            return 1
    keep = [r for r in idx if r.get("id") == "baseline"]
    if pub is not None and pub.get("id") != "baseline":
        keep.append(pub)
    reports = []
    for r in keep:
        try:
            rec = json.loads((REPORTS / f"{r['id']}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            print(f"store record {r['id']} cannot be read: {e}")
            return 1
        if not isinstance(rec.get("b64"), str) or not rec["b64"]:
            print(f"store record {r['id']} carries no bundle bytes")
            return 1
        reports.append({**r, "b64": rec["b64"]})
    shipped_latest = latest if any(x["id"] == latest for x in reports) else None
    store = {"latest": shipped_latest, "reports": reports}
    STORE.write_text(json.dumps(store, ensure_ascii=False), encoding="utf-8")
    signed = sum(1 for x in reports if isinstance((x.get("run") or {}).get("signoff"), dict))
    print(f"store snapshot: {len(reports)} record(s) · published={shipped_latest or 'none'} · "
          f"{signed} signed · {STORE.stat().st_size:,} bytes")
    return 0


def main() -> int:
    if not BUNDLE.is_file():
        print("bundle.json is missing — run scripts/export_control.py first")
        return 1
    b = json.loads(BUNDLE.read_text(encoding="utf-8"))
    missing = BUNDLE_KEYS - set(b)
    if missing:
        print(f"bundle.json is missing keys: {sorted(missing)}")
        return 1
    ctl = b["control"]
    absent = CONTROL_KEYS - set(ctl)
    if absent:
        print(f"control is missing keys: {sorted(absent)}")
        return 1
    v = ctl["signoff"]["verification"]
    if v["checks_passed"] != v["checks_total"]:
        print(f"refusing to ship a failing study: {v['checks_passed']}/{v['checks_total']} checks pass")
        return 1
    print(f"snapshot ok: {len(ctl['jobs'])} jobs · {v['checks_passed']}/{v['checks_total']} checks · "
          f"{len(b['verification']['blocks'])} verification blocks · "
          f"{BUNDLE.stat().st_size / 1e6:.2f} MB")
    return build_store()


if __name__ == "__main__":
    raise SystemExit(main())
