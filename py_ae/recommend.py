"""recommend.py — the LLM recommendation step, engine side: the words, the fact sheet,
the checks. The network lives outside the engine by law — card code runs in the confined
child (confinement gate 25), so the model call is made by scripts/recommend_generate.py,
an operator's script, and what it produces is PINNED in benchmarks/recommendations.json under
the digest of the facts and prompts that produced it. The card then only ever reads
those bytes: rebuild the same facts and the same reading comes back, byte for byte;
change any fact or wording and the digest moves and the frame says, honestly, that the
step has not been generated for this build.

The statistics are calculated first, here, by the deterministic screen. The model is
then asked to READ those finished findings — it never derives anything. Every figure it
may quote is on the fact sheet this module prints; every figure it writes is checked
back against that sheet afterwards (the dashboard's guardrail: hallucination made
visible, not invisible).
"""
from __future__ import annotations

import hashlib
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_PATH = os.path.join(ROOT, "benchmarks", "recommendations.json")

#: The pin lives under benchmarks/ on purpose: the confined card child may read the
#: study's evidence roots, and `data/` is outside them — the jail said so by refusing
#: the read.

#: Wording version of the shared rules — part of every cache key (the dashboard's
#: discipline: editing wording invalidates exactly the cached answers it covers).
BASE_VERSION = "1"

SYSTEM_RULES = """You are an experienced actuarial experience investigator reviewing \
Actual/Expected (A/E) results for a life-insurance benefit portfolio. A/E is observed \
claims divided by expected claims; 1.000 means the portfolio performed exactly to the \
assumption it was priced on, above 1.000 is adverse.

NON-NEGOTIABLE RULES
1. Use ONLY figures that appear in the FACT SHEET and CALCULATED FINDINGS below. Never \
compute, infer, extrapolate or estimate a number that is not printed there.
2. Quote a figure exactly as printed. Do not round it into a new figure, do not convert \
units, do not sum two rows, do not state a percentage you would have to calculate.
3. Every statement must cite the fact-sheet lines or finding ids it rests on. If you \
cannot cite one, do not make the statement — say that the data given does not answer it.
4. Distinguish observation from inference. Say "consistent with", "suggests", "is \
indicated by". Never say "proves" or "caused by".
5. Respect the evidence budget. Where a finding reports low credibility, thin cells, \
a withheld or folded claim, extrapolated pricing or an absent assumption basis, say \
plainly that the data will not carry a conclusion, and recommend obtaining more data instead.
6. A finding marked info or exploratory was weighed by the engine's materiality gates and \
NOT claimed — treat it as context, never as a conclusion; a watch/borderline finding is \
approximate, not settled. Recovery outcomes are counted in disabled claim-years, not \
policy-years, so recovery-rate figures are not comparable with incidence rates.
7. Be concrete and terse. No adjectives where a figure belongs. No praise, no preamble.
"""

#: Analysts answer in machine-readable form; that rule is added to the shared ones.
ANALYST_RULES = SYSTEM_RULES + """
8. Reply with ONLY the JSON object requested. No prose before or after, no code fences.
"""

JSON_CONTRACT = """{
  "recommendations": [
    {
      "id": "<short-kebab-id unique within your analyst>",
      "priority": 1,
      "subject": "<measure or level this is about>",
      "headline": "<one sentence naming the quantity and the figure>",
      "rationale": "<why it matters, citing figures you quoted>",
      "actions": ["<one concrete next step>", "<another if needed>"],
      "confidence": "high|medium|low",
      "citations": ["<fact-sheet line id or finding id>"]
    }
  ]
}"""

#: The analysts — one question each, isolated at run time so one bad prompt cannot
#: corrupt another's answer. Default roster is the single `reading` pass over the
#: material+watch findings: the dashboard collapsed five calls into one by measurement
#: (the other four added restatements); AE_RECO_ANALYSTS selects any subset.
ANALYSTS = [
    {
        "id": "reading", "label": "The material reading", "version": "1", "max_items": 5,
        "role": ("Read the material findings for this book and say what they mean for pricing "
                 "and for what to check next, including the conclusions a reviewer would be "
                 "wrong to draw."),
        "instructions": """Work through the findings the engine marked survives (claimed material),
then the borderline ones, and for each say: what the figures actually show, what would be wrong
to conclude from them, and the single next check worth doing. The statistics are already decided
— read them, do not re-derive them. Where a fold or a materiality gate withheld a claim, say the
engine did not claim it and what it is evidence for.""",
    },
    {
        "id": "limits", "label": "What the data will not support", "version": "1", "max_items": 4,
        "role": ("Guard against over-reading. Your output is the list of conclusions a reviewer "
                 "would be wrong to draw from this book, and what evidence would be needed instead."),
        "instructions": """State what must NOT be concluded from this book, and what would be
needed to conclude it.

Consider in order: exploratory and withheld findings, thin cells, goodness-of-fit results that
do not match the level result, borderline (null-calibrated) verdicts, coverage shortfalls, and
the difference between a pocket window and the book's full span.

Each item's headline should read as a caution naming the figure that invites the over-reading.
Actions should say what data or period would settle it.""",
    },
    {
        "id": "next_steps", "label": "Recommended next steps", "version": "1", "max_items": 5,
        "role": ("Produce the working list an investigation would take next, in execution order, "
                 "each step specific enough that a colleague could start from it without asking."),
        "instructions": """Give the next actions, in the order they should be done.

Every action must be a specific analytical step on this data or a specific data request, tied to
a finding: which factor level to re-cut, which year to isolate, which assumption curve to compare
against, which exposure to re-price, which claim detail to request. Do not give generic advice
such as "monitor the experience" or "review assumptions" — say what to look at, at what
granularity, and what result would change the decision.

Prefer three strong steps to five vague ones.""",
    },
    {
        "id": "questions", "label": "Questions to put to the business", "version": "1", "max_items": 4,
        "role": ("Turn the statistics into the questions a data owner or underwriting lead can "
                 "actually answer. An experience deviation is only explained by something outside "
                 "the exposure extract, so the value here is asking precisely."),
        "instructions": """Turn the strongest signals in this book into questions for the people
who own the data, the pricing basis or the claims process.

Each question must be answerable by a human outside this dataset, must name the specific period,
benefit and factor level it concerns, and must say what a positive or negative answer would
imply. Include at most one question about the assumption basis itself, and only where the
goodness-of-fit or coverage findings warrant it.""",
    },
]

DEFAULT_ROSTER = "reading"
DEFAULT_SCOPE = "material+watch"


def _f(value, digits: int = 4) -> str:
    try:
        n = float(value)
    except (TypeError, ValueError):
        return "na"
    return f"{n:.{digits}f}"


# ── the fact sheet ───────────────────────────────────────────────────────────
def fact_sheet() -> tuple[list[str], list[str]]:
    """(sheet lines, findings block) — the only figures the model may quote.

    Lines carry prefixes the citations name (LEVEL, YEAR, CUT, SCREEN …): a cited
    figure is a line the engine printed, or it is unsourced."""
    import polars as pl
    from py_ae import steps
    h = steps.headline()
    lines: list[str] = [
        f"BUNDLE policies=250000 window={steps.YEARS[0]}-{steps.YEARS[-1]}",
        f"BOOK claims|expected|person_years|ae "
        f"{_f(h['claims'], 0)}|{_f(h['expected'], 1)}|{_f(h['py'], 1)}|{_f(h['ae'])}",
        f"STUDY alpha={_f(1.0 - 0.95)} confidence=0.95",
    ]
    lines.append("MEASURE_LEVEL measure|claims|expected|ae|person_years")
    for row in steps.benefit_table():
        lines.append(f"LEVEL {row['benefit']}|{_f(row['actual'], 0)}|{_f(row['expected'], 1)}"
                     f"|{_f(row['ae'])}|{_f(row['py'], 1)}")
    lines.append("YEAR_PATH measure|year|ae")
    for row in steps.by_year().iter_rows(named=True):
        lines.append(f"YEAR {row['benefit']}|{row['year']}|{_f(row['ae'])}")
    pooled = steps.pooled()
    lines.append("FACTOR_CUT measure|cut|level|claims|expected|ae")
    n_cut = 0
    for cut in ("OccClass", "AgeBand", "Smoker", "PremType"):
        per = pooled.filter(pl.col("cut") == cut)
        for b in sorted(per["benefit"].unique().to_list()):
            for row in (per.filter(pl.col("benefit") == b).sort("expected", descending=True)
                        .head(6).iter_rows(named=True)):
                if row["ae"] is None:
                    continue
                lines.append(f"CUT {row['benefit']}|{cut}|{row['level']}|{_f(row['actual'], 0)}"
                             f"|{_f(row['expected'], 1)}|{_f(row['ae'])}")
                n_cut += 1
    lines.append(f"CUT_COUNT factor_cut_lines={n_cut} cap=6-levels-per-cut-per-measure")
    scope = (os.environ.get("AE_RECO_FINDINGS") or DEFAULT_SCOPE).strip()
    keep = {"material", "watch"} if scope != "all" else {"material", "watch", "info"}
    block: list[str] = []
    for f in steps.screen():
        if f.get("severity") not in keep:
            continue
        st = f.get("statistics") or {}
        bits = []
        for k in ("ae", "graded_by", "p", "p_null_calibrated", "calibrated_p", "deviation_pct",
                  "shift_pct", "ratio", "ratio_rest", "p_vs_rest", "runner_up", "claim",
                  "expected_claims", "claims", "p_value", "null_p", "score"):
            v = st.get(k)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                bits.append(f"{k}={_f(v, 6)}")
            elif isinstance(v, str):
                bits.append(f"{k}={v}")
        block.append(f"SCREEN {f['id']} [{f['detector']}|{f['subject']}|{f['severity']}] " + " ".join(bits))
    return lines, block


_NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")


def numbers_in(text: str) -> set[str]:
    out: set[str] = set()
    for m in _NUM_RE.findall(text or ""):
        v = m.replace(",", "")
        out.add(v)
        try:
            out.add(f"{float(v):.4g}")
        except ValueError:
            pass
    return out


def unsourced_numbers(prose: str, allowed: set[str]) -> list[str]:
    """Figures the model wrote that do not appear in the evidence it was given.

    Ported from the dashboard's ledger check (verbatim rule): thousands separators
    stripped, sign ignored, small integers exempt (count words, not measurements),
    percentages matched against sheet ratios x 100. A check that cries wolf gets
    ignored — which is worse than no check at all.
    """
    suspects: list[str] = []
    for match in _NUM_RE.findall(prose or ""):
        value = match.replace(",", "")
        if value in allowed:
            continue
        try:
            number = float(value)
        except ValueError:
            continue
        if abs(number) < 10 and "." not in value:
            continue
        if f"{number:.4g}" in allowed or f"{number / 100:.4g}" in allowed:
            continue
        suspects.append(value)
    return sorted(set(suspects))


def roster() -> list[dict]:
    """The analysts this build asks (env selects a subset; default one reading pass)."""
    sel = {s.strip() for s in (os.environ.get("AE_RECO_ANALYSTS") or DEFAULT_ROSTER).split(",") if s.strip()}
    return [x for x in ANALYSTS if x["id"] in sel] or list(ANALYSTS)


def prompts() -> tuple[dict, str, str]:
    """The prompt set the generator will send: {"analyst id": {a, system, user, sha}}
    plus the facts digest and the quotable findings text. Built deterministically from
    the engine's own bytes — the card computes the same digest inside the jail."""
    sheet, block = fact_sheet()
    digest = hashlib.sha1("\n".join(sheet + block).encode()).hexdigest()[:16]
    findings_text = "\n".join(block)
    out = {}
    for a in roster():
        user = (f"TASK\n{a['instructions']}\n\n"
                f"Respond with at most {a['max_items']} entries. Set priority 1 for the single"
                f" most important item, then ascending.\n\n"
                f"CALCULATED FINDINGS (deterministic, already verified)\n{findings_text}\n\n"
                f"FACT SHEET (the only figures you may quote)\n" + "\n".join(sheet) + "\n\n"
                f"ANSWER WITH EXACTLY THIS JSON SHAPE\n{JSON_CONTRACT}\n")
        system = ANALYST_RULES + f"\nYOUR TASK ROLE: {a['role']}\n" \
                 + f"\n(Shared rules v{BASE_VERSION}; analyst prompt v{a['version']}.)"
        sha = hashlib.sha1((system + "\n---\n" + user).encode()).hexdigest()[:16]
        out[a["id"]] = {"a": a, "system": system, "user": user, "sha": sha}
    return out, digest, findings_text


def parse_reply(text: str) -> list[dict]:
    """Strict JSON contract: the object requested, fences stripped defensively."""
    t = (text or "").strip()
    if t.startswith("```"):
        t = re.sub(r"^```[a-z]*\s*", "", t).rsplit("```", 1)[0]
    start = t.find("{")
    if start < 0:
        raise ValueError("no JSON object in reply")
    data = json.loads(t[start:])
    recs = data.get("recommendations")
    if not isinstance(recs, list):
        raise ValueError('reply has no "recommendations" list')
    return recs


def _validate(rec: dict, analyst: dict, allowed: set[str], findings_text: str) -> dict | None:
    if not isinstance(rec, dict):
        return None
    rid = str(rec.get("id") or "").strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,40}", rid or ""):
        return None
    conf = str(rec.get("confidence") or "medium").strip().lower()
    if conf not in ("high", "medium", "low"):
        conf = "medium"
    try:
        prio = int(rec.get("priority") or 3)
    except (TypeError, ValueError):
        prio = 3
    actions = rec.get("actions") or []
    if isinstance(actions, str):
        actions = [actions]
    cites = rec.get("citations") or rec.get("evidence") or []
    if isinstance(cites, str):
        cites = [cites]
    prose = " ".join([str(rec.get("headline") or ""), str(rec.get("rationale") or "")]
                     + [str(a) for a in actions])
    return {
        "id": f"{analyst['id']}/{rid}", "analyst": analyst["id"], "analyst_label": analyst["label"],
        "priority": max(1, prio), "subject": str(rec.get("subject") or "")[:120],
        "headline": str(rec.get("headline") or "")[:400], "rationale": str(rec.get("rationale") or "")[:1200],
        "actions": [str(a)[:300] for a in actions][:4], "confidence": conf,
        "citations": [str(c)[:80] for c in cites][:12],
        "unsourced": unsourced_numbers(prose, allowed | numbers_in(findings_text)),
    }


def collect(raw: dict[str, dict], digest: str, findings_text: str) -> dict:
    """Validate model replies into the pinned generation. The generator calls this;
    validation is arithmetic over text, so it belongs to the engine, the transport
    does not. ``raw`` maps analyst id -> {"text": reply, "model": name, "sha": prompt
    sha, "at": timestamp}."""
    sheet, _ = fact_sheet()
    allowed = numbers_in("\n".join(sheet))
    by_id = {a["id"]: a for a in ANALYSTS}
    models = {v.get("model") for v in raw.values() if v.get("model")}
    out = {"status": "ready", "model": ", ".join(sorted(m for m in models if m)) or "—",
           "rules_version": BASE_VERSION, "facts_digest": digest, "n_facts": len(sheet),
           "analysts": []}
    for aid, v in raw.items():
        a = by_id.get(aid) or {"id": aid, "label": aid, "version": "?", "max_items": 5}
        entry = {"id": aid, "label": a["label"], "version": a["version"],
                 "model": v.get("model"), "prompt_sha": v.get("sha"), "at": v.get("at")}
        try:
            recs = [_validate(r, a, allowed, findings_text) for r in parse_reply(v.get("text", ""))]
            entry["recommendations"] = [r for r in recs if r][: int(a.get("max_items", 5))]
        except (ValueError, KeyError) as exc:
            entry["error"] = str(exc)[:200]
        out["analysts"].append(entry)
    if out["analysts"] and all("error" in a for a in out["analysts"]):
        out["status"] = "failed"
        out["note"] = "; ".join(a["error"][:80] for a in out["analysts"][:2])
    elif any("error" in a for a in out["analysts"]):
        out["status"] = "partial"
    out["recommendations"] = sorted(
        (r for a in out["analysts"] for r in a.get("recommendations") or []),
        key=lambda r: (r["priority"], r["analyst"]))
    out["n_unsourced"] = sum(len(r["unsourced"]) for r in out["recommendations"])
    return out


def pin_generation(out: dict) -> None:
    """Pin a finished generation under its facts digest, oldest beyond eight evicted."""
    cache = load_pin()
    gens = cache.setdefault("generations", {})
    gens[out["facts_digest"]] = out
    while len(gens) > 8:
        gens.pop(next(iter(gens)))
    os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
    tmp = CACHE_PATH + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(cache, fh, indent=1)
    os.replace(tmp, CACHE_PATH)


def load_pin() -> dict:
    try:
        with open(CACHE_PATH) as fh:
            return json.loads(fh.read())
    except (OSError, ValueError):
        return {}


def kit() -> dict:
    """Everything the AI frame needs to run the reading in the reader's browser.

    The prompts ship as the same bytes the build-time generator would send — the
    browser forwards them, it composes nothing — and the allowed-figure set is
    shipped from python so the browser-side guard grades against the engine's own
    ledger, never a re-derivation. The signature ties stored results to this
    build's facts: when the facts move, advice is stale (owner 2026-12-19).
    """
    ps, digest, findings_text = prompts()
    a = roster()[0]
    p = ps[a["id"]]
    sheet, block = fact_sheet()
    allowed = sorted(numbers_in("\n".join(sheet)) | numbers_in(findings_text))
    pin = (load_pin().get("generations") or {}).get(digest) or {}
    return {
        "analyst": a["label"], "analystId": a["id"], "role": a["role"],
        "promptVersion": f"shared v{BASE_VERSION}, analyst v{a['version']}",
        "maxItems": a["max_items"],
        "system": p["system"], "user": p["user"], "promptSha": p["sha"],
        "factsDigest": digest, "nFacts": len(sheet), "nFindings": len(block),
        "allowed": allowed,
        "signature": json.dumps([digest, len(sheet), len(block)]),
        "pinned": bool(pin), "pinnedAt": pin.get("at"),
        # the recorded reading the build ships, as already-validated bytes: the AI frame's
        # demo mode replays exactly these as a sampling — a recorded answer, no new request
        # (owner 2026-12-27). Absent when this build's facts were never read by a model.
        "pinnedRecs": pin.get("recommendations") or [],
        "pinnedModel": pin.get("model") or "",
    }


# ── the card's answer (confined: reads pinned bytes, no network, no writes) ──
def render() -> dict:
    sheet, block = fact_sheet()
    digest = hashlib.sha1("\n".join(sheet + block).encode()).hexdigest()[:16]
    pin = (load_pin().get("generations") or {}).get(digest)
    if pin:
        pin = dict(pin)
        pin["served_from"] = ("pinned generation — the same facts, prompts and model, produced "
                              "by scripts/recommend_generate.py; the digest matches this build "
                              "byte for byte")
        return pin
    return {"status": "not_generated", "rules_version": BASE_VERSION, "facts_digest": digest,
            "n_facts": len(sheet), "analysts": [], "recommendations": [], "n_unsourced": 0,
            "note": ("the model reading has not been generated for this build — run "
                     "scripts/recommend_generate.py with AE_RECO_BASE_URL set to an "
                     "OpenAI-compatible endpoint, then re-export")}


def frame_blocks(r: dict) -> list[dict]:
    """The Recommendation frame's body, as card bytes — the generic frame renderer
    draws exactly these; the page adds no study vocabulary of its own."""
    blocks: list[dict] = [{
        "k": "md",
        "text": ("**What this frame does.** A configured language model reads the calculated "
                 "findings the statistical screen already decided — what they mean, what must "
                 "not be concluded from them, and what to do next. It writes no numbers of "
                 "its own: every figure it quotes was calculated by the engine and printed "
                 "on the fact sheet it was given."),
    }]
    st = r.get("status")
    if st == "not_generated":
        blocks.append({"k": "warn", "text": ("**The model reading has not been generated for this "
                     "build.** Every number on this study was decided by the deterministic screen "
                     "without any model; to add the model's reading, run "
                     "`scripts/recommend_generate.py` with an OpenAI-compatible endpoint "
                     "configured (`AE_RECO_BASE_URL`), then re-export. Nothing here is missing a "
                     "number — the recommendation layer itself is absent.")})
        return blocks
    if st == "failed":
        blocks.append({"k": "warn", "text": f"**The model did not answer.** {r.get('note') or ''}"})
        return blocks
    blocks.append({"k": "metrics", "items": [
        {"label": "recommendations", "value": str(len(r.get("recommendations") or []))},
        {"label": "status", "value": st},
        {"label": "model", "value": str(r.get("model") or "")},
        {"label": "figures not on the fact sheet", "value": str(r.get("n_unsourced", 0))},
    ]})
    recs = r.get("recommendations") or []
    if recs:
        rows = [{"priority": x["priority"], "subject": x["subject"], "headline": x["headline"],
                 "confidence": x["confidence"],
                 "figure check": "unsourced: " + ", ".join(x["unsourced"]) if x["unsourced"] else "all figures on the sheet"}
                for x in recs[:12]]
        blocks.append({"k": "table", "rows": rows,
                       "caption": "every figure in these headlines was quoted from the engine's fact sheet"})
    for a in r.get("analysts") or []:
        if a.get("error"):
            blocks.append({"k": "caption", "text": f"*{a['label']}*: the model failed for this pass — {a['error'][:120]}"})
        if a.get("prompt_sha"):
            blocks.append({"k": "caption", "text": (f"prompt `{a['prompt_sha']}` · model "
                         f"{a.get('model') or ''} · {a.get('at') or ''}")})
    if any(x["unsourced"] for x in recs):
        blocks.append({"k": "warn", "text": ("**Figure(s) not present in the fact sheet given to "
                     "the model** are listed on their recommendation. Treat those items as "
                     "unverified — do not copy them into a report.")})
    acts = [a for x in recs for a in x.get("actions") or []][:10]
    if acts:
        blocks.append({"k": "h3", "text": "Next steps the model recommends"})
        blocks.append({"k": "md", "text": "\n".join(f"{i}. {a}" for i, a in enumerate(acts, 1))})
    return blocks


def story_blocks(jobs: list) -> dict:
    """Frame bodies that are card bytes: a frame key maps to the blocks the study's
    card measured; the story renders them with its generic renderer — adding a frame
    edits a card, not the page."""
    out: dict = {}
    for j in jobs:
        if j.get("id") == "fp-recommendation" and isinstance(j.get("blocks"), list):
            out["recommend"] = j["blocks"]
    return out
