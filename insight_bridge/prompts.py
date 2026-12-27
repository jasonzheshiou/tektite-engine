"""
insight_bridge.prompts — this study's report-section prompts, seeded into EID's store.

The Report Builder keeps its section prompts in a per-dataset catalogue
(``_prompts.catalog(data_sha)``) that the *Section prompts* tab edits and the record
saves. That catalogue is the designed place to change what the model is asked for; the
built-in defaults describe an insurance book — Death, IP income protection, TPD, claim
termination against assumed curves — and a model writes what it is told to write.

So the bridge does not patch EID's prompt strings. It seeds the catalogue, once, and
only where the stored text is still the untouched default:

* first run on a data snapshot → the four mortality prompts appear, ready to edit;
* the reviewer edits one, or adds a fifth section → nothing here overwrites it, ever;
* the workbooks change → a new ``data_sha``, a fresh catalogue, seeded again.

Keep the contract that the defaults carry, because the rest of the builder depends on
it: cite every quoted figure by finding id, keep one number per line and let the chart
carry the years, write the deep dive from curated insights only, and close on next
steps. Changing the *subject* is this file's job; changing the *discipline* is the
Section prompts tab's.
"""

from __future__ import annotations

from typing import Any, Dict, List

#: Mirrors ``_prompts.DEFAULT_SECTIONS`` ids so the seeded rows keep their positions,
#: their include flags and their place in the builder's figure-matching order.
SECTIONS: List[Dict[str, str]] = [
    {
        "section_id": "executive_summary",
        "title": "1. Executive summary",
        "prompt": (
            "Write the executive summary that opens a mortality experience study. It is a "
            "condensation and preview of the sections that follow — a reader of this "
            "summary alone must know what the study found and what it recommends, without "
            "reading on. Cover them in the order the sections do: (1) the overall "
            "experience — actual-versus-expected A/E by year for each cause group against "
            "the benchmark, the workbook's own 2015-19 trend of each cause's "
            "age-standardised rate extended across the window; (2) the deep dive — the "
            "reviewer's curated insights; (3) conclusions and next steps. Keep it "
            "direction-led: for each headline finding say which cause group runs above or "
            "below its benchmark and whether it is stable, deteriorating or broken at a "
            "particular year — the report's charts carry the numbers, so quote at most one "
            "figure in this whole summary, the single one the recommendation turns on, "
            "cited by finding id. Introduce no analysis, figure or opinion beyond what the "
            "sections it previews are built from. Say plainly where the evidence does not "
            "reach: COVID-19 has no benchmark before 2020 and 2024 counts are partly "
            "reconstructed, so neither supports a firm reading. Short markdown, no "
            "headings."),
    },
    {
        "section_id": "overall_experience",
        "title": "2. Overall experience",
        "prompt": (
            "Write the Overall experience section of a mortality experience study: "
            "actual-versus-expected experience, in A/E by year, for each cause group "
            "against the benchmark trend. Each cause group's chart follows directly after "
            "its text, so the text's job is the reading, not the re-listing of numbers: "
            "say what is happening and what it means, and let the chart carry the "
            "year-by-year detail. Structure it exactly like this: (a) open with two or "
            "three sentences on the overall direction across the cause groups — which run "
            "above or below benchmark and which is the decision-driver; (b) then one "
            "subsection per cause group, as markdown level-3 headings: '### All causes', "
            "'### Cancer', '### Cardio-cerebrovascular', '### Respiratory (excl. "
            "COVID-19)', '### Digestive', '### Other diseases', '### COVID-19' — each of "
            "two to four sentences giving the direction (above or below benchmark, and "
            "whether that deviation is significant or within noise), the shape (steady, "
            "drifting, or broken at a particular year), and the practical implication for "
            "how the period should be read; quote at most one number per cause group — "
            "the overall A/E, when it is materially off benchmark — cited by finding id, "
            "and describe the year pattern in words against that group's chart instead of "
            "restating years. For COVID-19, close its subsection by stating that the "
            "benchmark does not reach back before 2020, so its deviation is measured on "
            "fewer years than the others'; (c) close the section with a short 'Overall' "
            "wrap-up paragraph pulling the cause groups together in direction terms. "
            "Every number you do quote must come from the evidence and carry its finding "
            "id citation; every number you do not quote belongs to the charts."),
    },
    {
        "section_id": "deep_dive",
        "title": "3. Deep dive — curated insights",
        "prompt": (
            "Write the deep-dive section of a mortality experience study. Write ONLY from "
            "the reviewer's curated insights — the items under CURATED REVIEWER INSIGHTS "
            "in the evidence. Do not introduce calculated findings, opinions or figures "
            "that no curated insight raises. Structure: one subsection per cause group "
            "('### All causes', '### Cancer', and so on, plus '### Across the dataset' for "
            "cross-cutting insights) containing the curated insights for that group; give "
            "each insight its own bolded lead line and a short block — what the reviewer "
            "saw and what it implies, in direction-led words. Keep quoted figures minimal, "
            "at most one per insight and only where the figure itself is the point; say "
            "the rest in words and name which cause group's chart shows it. Each chart "
            "appears once for all the insights that share it: do not re-describe a chart "
            "for each insight; if several insights come from one chart, point them all at "
            "that one chart. If no curated insights are present, say so plainly in one "
            "sentence and stop — do not invent content. Close with a short 'Overall' "
            "paragraph: what the reviewer's insights, read together, mean for how this "
            "period of Australian mortality should be characterised."),
    },
    {
        "section_id": "overall_summary",
        "title": "4. Overall summary and next steps",
        "prompt": (
            "Write the closing section of a mortality experience study: the overall summary "
            "and next steps. This is NOT a repeat of the executive summary that opened the "
            "report — that previewed the findings; this section synthesises and closes, in "
            "direction terms: conclusions belong in words, not in figures quoted again. "
            "Three parts: (a) what we conclude — the combined reading of the overall "
            "experience and the deep-dive insights: where this period genuinely differs "
            "from the benchmark trend and what that does to the view of future mortality, "
            "each conclusion stated as a direction and a shape and tied to its cited "
            "finding id or curated insight rather than a restated number — quote a figure "
            "only where the number itself is the conclusion; (b) what must not be "
            "concluded — the honest limits: results short of full credibility, findings "
            "classed as watch rather than material, the cells with no benchmark (COVID-19 "
            "before 2020) and the 2024 counts rebuilt from rates, and what the detectors "
            "did NOT find, each tied to its citation rather than a quoted interval, and "
            "each with one short clause saying what it means for what the reader does next "
            "— a limit is only useful if the reader knows what it changes; (c) next steps "
            "— three to six concrete actions, each tied to a specific finding or curated "
            "insight (quote its citation), ordered by importance, naming any data or "
            "analysis a step depends on and what to monitor to confirm or reverse the "
            "conclusion. End on the monitoring point. Short markdown; no new figures "
            "beyond the evidence."),
    },
]


def seed(store: Dict[str, Any]) -> Dict[str, Any]:
    """
    Put the mortality prompts into this snapshot's catalogue, without overruling anyone.

    Returns a small report of what happened, for the diagnostics panel: a prompt is
    written only when the stored text is still the built-in default, so a reviewer's own
    edit is permanent and this function is safe to run on every page load.
    """
    from pipeline.insights import _knowledge
    from pipeline.slides.slide_08_report_builder import _prompts

    data_sha, _fingerprint = _knowledge.data_identity(store)
    scope = data_sha or "unscoped"
    wanted = {entry["section_id"]: entry for entry in SECTIONS}
    defaults = {row["section_id"]: row["prompt"]
                for row in _prompts.global_catalog()}
    rows = _prompts.catalog(scope)
    outcome = {"scope": scope, "written": [], "kept": [], "missing": []}
    stored = {row["section_id"]: row for row in rows}

    for section_id, entry in wanted.items():
        row = stored.get(section_id)
        if row is None:
            _prompts.add(scope, entry["title"], entry["prompt"])
            outcome["written"].append(section_id)
            continue
        untouched = row["prompt"] == defaults.get(section_id, "")
        if untouched and row["prompt"] != entry["prompt"]:
            _prompts.save(scope, section_id, title=entry["title"],
                          prompt=entry["prompt"], included=row["included"],
                          position=row["position"])
            outcome["written"].append(section_id)
        else:
            outcome["kept"].append(section_id)
    outcome["missing"] = [sid for sid in stored if sid not in wanted
                          and not sid.startswith("custom-")]
    return outcome
