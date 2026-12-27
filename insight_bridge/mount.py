"""
mount.py — put four of the insurance dashboard's screens into this app.

A slide in that codebase is a folder with ``render(data_store, tab_index=0)``, and it
reads the world through two things: the store dict and two session-state selections
(``measure_scope``, ``factor_scope``). So mounting one is three steps, all of which
happen here and nowhere else:

1. **Translate the view controls.** The sidebar asks for a *cause group* and a *cut*;
   those are written into the same two session keys the reused layer reads, so a slide
   never knows it has left its own app.
2. **Hand over the store.** :mod:`insight_bridge.frames` builds the eight frames, and
   the content fingerprint of the workbooks goes in as the bundle fingerprint — which is
   what makes the record, the knowledge base and the derived cache key onto *this* data.
3. **Render.** The vocabulary is already attached to the screen by
   :func:`insight_bridge.lexicon.install_display_hooks`, which decides per call whether
   the text came from a borrowed file, so a slide can be rendered straight from here.

If any step fails the tab explains itself and everything else in the study keeps
working: the insight layer is an addition here, never a dependency.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

from . import frames, lexicon, prompts, source

#: Sidebar display text for the two controls the reused layer reads.
SCOPE_ALL_LABEL = "Every cause group"
LINE_LABELS: Dict[str, str] = {code: label for code, _m, label in frames.LINES}
LINE_LABELS["All"] = SCOPE_ALL_LABEL

FACTOR_LABELS: Dict[str, str] = {
    "No factor": "No cut (whole group)",
    "Cause": "Cause of death",
    "Certification": "Doctor-certified vs coroner-referred",
}

LINE_COLORS: Dict[str, str] = {
    "All causes": "#1F4E79",
    "Respiratory (excl. COVID-19)": "#ED7D31",
    "Cancer": "#C44E52",
    "Cardio-cerebrovascular": "#4C72B0",
    "Dementia": "#5B6C7C",
    "Diabetes": "#548235",
    "Other causes": "#8FAADC",
    "All": "#2E75B6",
}


def register_lines() -> None:
    """
    Teach the borrowed layer this study's vocabulary of lines.

    ``MEASURES`` is the whitelist the selected line is validated against; ``BENEFITS``
    and ``SCOPES`` are what the chart helper orders categories by and what the report
    iterates over; ``LABELS``/``COLORS``/``ICONS`` are the display registries. All are
    module-level containers, so filling them in is registration, not a patch: EID's own
    four benefits keep their definitions in its code and are simply not in this study.
    """
    from pipeline.helpers import _benefit, _measure

    lines = tuple(frames.LINE_CODES)
    _benefit.BENEFITS = lines
    _benefit.SCOPES = lines + (_benefit.ALL,)
    _measure.MEASURES = lines
    for code, _members, label in frames.LINES:
        _benefit.LABELS.setdefault(code, label)
        _benefit.ICONS.setdefault(code, "⚰️" if code == "All causes" else "📉")
        _benefit.COLORS.setdefault(code, LINE_COLORS.get(code, "#2E75B6"))
    _benefit.LABELS.setdefault(_benefit.ALL, SCOPE_ALL_LABEL)
    register_retrieval()


#: Words a question or section prompt may use for a cause group, mapped to the name the
#: fact sheet prints. EID's own table names insurance lines ("mortality" → "Death",
#: "income" → "IP"), which is exactly the mapping that makes a model answer about
#: products this study never measured.
MEASURE_WORDS: Dict[str, str] = {
    "death": "All causes", "deaths": "All causes", "mortality": "All causes",
    "overall": "All causes", "all": "All causes",
    "cancer": "Cancer", "neoplasm": "Cancer", "tumour": "Cancer",
    "cardio": "Cardio-cerebrovascular", "cardiac": "Cardio-cerebrovascular",
    "stroke": "Cardio-cerebrovascular", "heart": "Cardio-cerebrovascular",
    "dementia": "Dementia", "alzheimer": "Dementia",
    "respiratory": "Respiratory (excl. COVID-19)",
    "influenza": "Respiratory (excl. COVID-19)",
    "diabetes": "Diabetes",
    "digestive": "Digestive", "liver": "Digestive",
    "coroner": "Other diseases", "external": "Other diseases",
    "injury": "Other diseases", "suicide": "Other diseases",
    "covid": "COVID-19", "covid-19": "COVID-19", "coronavirus": "COVID-19",
    "pandemic": "COVID-19",
}

#: Which kinds of fact line a question is asking for, kept to the four prefixes this
#: study's fact sheet can contain. EID's RECOVERY and LAPSE lines are not built here,
#: and their insurance vocabulary ("premium", "smoker", "surrender") matches nothing in
#: a mortality series.
CATEGORY_KEYWORDS: Dict[str, set] = {
    "LEVEL": {"level", "overall", "total", "whole", "entire", "aggregate", "a/e", "ratio",
              "benchmark", "expected", "observed", "actual", "deaths", "mortality"},
    "YEAR": {"year", "years", "trend", "drift", "path", "over", "time", "each", "by",
             "when", "started", "ended", "increasing", "decreasing", "worsening",
             "improving", "deteriorating"},
    "CUT": {"factor", "cut", "level", "split", "stream", "certification", "cause",
            "which", "worst", "best", "coroner", "excluded"},
    "FIT": {"fit", "significance", "significant", "chi", "chi²", "test", "p-value",
            "pvalue", "hypothesis", "shape", "goodness", "noise", "credible",
            "credibility"},
}


def register_retrieval() -> None:
    """
    Point the chat's keyword retrieval at this study's lines and line kinds.

    Retrieval decides which fact lines reach the model, so a stale vocabulary here does
    two quiet things: it drops the lines a mortality question is about, and it reports
    "cause groups: CI, Death" under every answer as though this were a book of policies.
    Both are module-level tables, so this is registration, not a patch.
    """
    try:
        from pipeline.slides.slide_07_ask_data import _retriever
    except Exception as exc:  # noqa: BLE001 - the chat keeps its own defaults
        source._STATUS.problems.append(f"retriever vocabulary not reachable: {exc}")
        return
    _retriever._MEASURE_WORDS = dict(MEASURE_WORDS)
    _retriever._CATEGORY_KEYWORDS = {k: set(v) for k, v in CATEGORY_KEYWORDS.items()}


def retune_materiality() -> Dict[str, Any]:
    """
    Move the screen's size floors from claim volumes to death counts.

    EID's gates were calibrated on a book of insurance claims, where ten of them is
    nothing and twenty-five in a pocket is not worth a decision. This study counts
    national deaths: a deviation of ten is rounding, and the gate would let every
    cause-year through as "material". The bars are configuration, not arithmetic — the
    engine reads them by name at call time — so they are set here, from this app's
    ``config.toml``, and reported in diagnostics when a bar cannot be found.
    """
    from pipeline.insights.stats import _materiality

    applied: Dict[str, Any] = {}
    try:
        from pipeline.helpers._config import read_config_toml

        table = read_config_toml().get("insights") or {}
    except Exception:  # noqa: BLE001 - no config section is not an error, just defaults
        table = {}
    wanted = {
        "MIN_MOVEMENT_CLAIMS": ("materiality_min_movement_deaths", 500.0),
        "MIN_POCKET_CLAIMS": ("materiality_min_pocket_deaths", 500.0),
        "MIN_POCKET_SHARE": ("materiality_min_pocket_share", 0.05),
    }
    for name, (key, default) in wanted.items():
        if not hasattr(_materiality, name):
            applied[name] = "missing from the reused layer"
            continue
        value = float(table.get(key, default))
        setattr(_materiality, name, value)
        applied[name] = value
    tolerances = table.get("materiality_tolerances") or {}
    for detector, value in tolerances.items():
        if detector in _materiality.TOLERANCES:
            _materiality.TOLERANCES[detector] = float(value)
            applied[f"TOLERANCES[{detector}]"] = float(value)
        else:
            applied[f"TOLERANCES[{detector}]"] = "no such gate to retune"
    return applied


def data_store(cfg: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    The eight frames plus identity, rebuilt only when the workbooks' bytes change.

    Cached on the content fingerprint rather than on Streamlit's argument hashing:
    hashing nine megabytes of Excel on every rerun would make the study slower than the
    statistics it is there to inspect.
    """
    status = source.install()
    if not status.ready:
        return {}
    fingerprint = frames.data_fingerprint()
    store = _build_cached(fingerprint, _config_sig(cfg or {}))
    # The reused trigger reads this, not the store, for its cache key and its record row.
    st.session_state["_bundle_fingerprint"] = fingerprint
    register_lines()
    st.session_state["_bridge_materiality"] = retune_materiality()
    # Section prompts live in EID's own per-snapshot catalogue, so seeding them here is
    # the reviewer-editable route, not an override: an edited prompt is never rewritten.
    try:
        st.session_state["_bridge_prompts"] = prompts.seed(store)
    except Exception as exc:  # noqa: BLE001 - defaults are worse wording, not a broken app
        st.session_state["_bridge_prompts"] = {"error": str(exc)}
    return store


@st.cache_data(show_spinner=False)
def _build_cached(fingerprint: str, config_sig: str) -> Dict[str, Any]:
    store = frames.build()
    store["_bridge_fingerprint"] = fingerprint
    store["_bridge_config_sig"] = config_sig
    return store


def _config_sig(cfg: Dict[str, Any]) -> str:
    """Stable identity of the analysis settings folded into the frames."""
    keys = ("confidence_level", "full_credibility_threshold", "scale_factor",
            "min_cohort_size")
    return "|".join(f"{k}={cfg.get(k)}" for k in keys if cfg.get(k) is not None)


def apply_view(scope: str, factor: str, cfg: Optional[Dict[str, Any]] = None) -> None:
    """Write the sidebar's choices into the keys the reused layer reads."""
    st.session_state["measure_scope"] = scope
    st.session_state["factor_scope"] = factor
    for key, value in (cfg or {}).items():
        st.session_state[key] = value


def current_view() -> Tuple[str, str]:
    from pipeline.helpers._measure import FACTOR_NONE

    scope = st.session_state.get("measure_scope") or "All"
    if scope not in frames.LINE_CODES and scope != "All":
        scope = "All"
    factor = st.session_state.get("factor_scope") or FACTOR_NONE
    return scope, factor


def sidebar_controls() -> Tuple[str, str]:
    """
    The two scope selectors, in this app's own words.

    Deliberately *not* built by the borrowed layer: its sidebar is an insurance
    sidebar, and its ``measure_options``/``factor_options`` are computed from a bundle.
    Here the options are this study's cause groups and cuts, mapped back onto the
    dashboard's own sentinel values.
    """
    scope_options = ["All", *frames.LINE_CODES]
    factor_options = ["No factor", "Cause"]
    if current_view()[0] in ("All", "All causes"):
        factor_options.append("Certification")

    labels = [LINE_LABELS.get(o, o) for o in scope_options]
    index = max(0, scope_options.index(current_view()[0]))
    picked_label = st.selectbox("Cause group", labels, index=index, key="ib_scope_widget",
                                help="The line the statistical screen, the model and the "
                                     "report are asked about. 'Every cause group' runs the "
                                     "screen over all seven at once.")
    scope = scope_options[labels.index(picked_label)]

    factor_labels = [FACTOR_LABELS.get(o, o) for o in factor_options]
    f_index = max(0, factor_options.index(current_view()[1]))
    picked_factor = st.selectbox("Cut by", factor_labels, index=f_index,
                                 key="ib_factor_widget",
                                 help="Splits each year's expected deaths by this "
                                      "attribute. The screen's per-level findings and the "
                                      "report's cut section follow it.")
    factor = factor_options[factor_labels.index(picked_factor)]
    return scope, factor


def unavailable(status: source.BridgeStatus) -> None:
    """The honest empty state: what is missing and how to point this app at the layer."""
    st.error("The reused insight layer is not attached, so this tab cannot run. "
             "Everything else in the study still works.")
    for problem in status.problems:
        st.write(problem)
    with st.expander("Diagnostics", expanded=False):
        st.code(f"EID repo: {status.eid_repo or 'not resolved'}\n"
                f"version:  {status.version or 'unknown'}\n"
                f"config:   {status.config_path or 'not redirected'}", language=None)


def render_tab(store: Dict[str, Any], module, tab_index: int = 0,
               heading: Optional[str] = None) -> None:
    """
    One borrowed screen, in this app's voice, with its framing note above it.

    The header and the benchmark line are this repo's copy — what the reused slide
    prints afterwards is EID's, filtered through the lexicon.
    """
    if heading:
        st.subheader(heading)
    st.caption(
        f"**Data of record:** the three source workbooks, content hash "
        f"`{str((store.get('bundle_meta') or {}).get('fingerprint'))[:12]}`. "
        f"**Benchmark:** {frames.BENCHMARK_NOTE} "
        "In this study the layer's event count is deaths and its exposure is the "
        "standard-population equivalent implied by deaths ÷ SDR."
    )
    st.divider()
    module.render(store, tab_index=tab_index)


def render_slide(store: Dict[str, Any], name: str, heading: Optional[str] = None) -> None:
    """
    A borrowed slide, with its inner sections chosen by one control and rendered once.

    ``TABS`` is the slide's own declaration, read rather than assumed, so a slide that
    reorganises itself reorganises this tab. What is *not* copied is the host's habit of
    rendering every section into a Streamlit tab strip: a slide's controls — the
    "Calculate statistics" button, the model's settings — are drawn whatever the section,
    so three sections open at once means three widgets with the same generated ID and the
    page dies. One section at a time is also what the dashboard itself does.
    """
    module = source.slide_module(name)
    if module is None:
        st.error(f"The reused slide `{name}` could not be imported.")
        return
    labels = list(getattr(module, "TABS", ()) or ())
    if heading:
        st.subheader(heading)
    if not labels:
        render_tab(store, module, 0, None)
        return
    chosen = st.radio("Section", labels, horizontal=True,
                      label_visibility="collapsed",
                      key=f"ib_section_{getattr(module, 'LABEL', name)}")
    render_tab(store, module, labels.index(chosen), None)


def diagnostics(store: Dict[str, Any]) -> None:
    """The seam, opened: what is attached, what it wrote, what did not arrive."""
    status = source.install()
    st.markdown(f"**Attachment.** {status.one_line()}")
    st.markdown(f"**EID repo.** `{status.eid_repo}` · version `{status.version}`")
    st.markdown(f"**Configuration.** `{status.config_path}`")
    for name, path in status.record_paths.items():
        st.markdown(f"- `{name}` → `{path}`")
    lex = lexicon.status()
    st.markdown(f"**Vocabulary rules attached:** {len(lex['installed'])}"
                + (f" · **failed:** {', '.join(lex['failed'])}" if lex["failed"] else ""))
    gates = st.session_state.get("_bridge_materiality") or retune_materiality()
    st.markdown("**Size floors in force (deaths):** "
                + " · ".join(f"`{k}` {v}" for k, v in sorted(gates.items())))
    seeded = st.session_state.get("_bridge_prompts") or {}
    if seeded:
        st.markdown("**Report section prompts:** "
                    + (f"`error: {seeded['error']}`" if seeded.get("error") else
                       f"{len(seeded.get('written', []))} seeded from this study, "
                       f"{len(seeded.get('kept', []))} left as the reviewer wrote them "
                       f"(scope `{str(seeded.get('scope'))[:12]}`)"))
    with st.expander("Installed rules", expanded=False):
        for item in lex["installed"]:
            st.text(item)
    if status.problems:
        st.warning(" · ".join(status.problems))
    if store:
        counts = {key: (int(len(value)) if isinstance(value, pd.DataFrame) else "-")
                  for key, value in store.items() if isinstance(value, pd.DataFrame)}
        st.markdown("**Frames handed to the kernel:** "
                    + " · ".join(f"`{k}` {v}" for k, v in sorted(counts.items())))
