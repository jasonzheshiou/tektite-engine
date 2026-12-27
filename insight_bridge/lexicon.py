"""
lexicon.py — the reused layer speaks insurance; this file makes it speak mortality.

EID's statistics kernel is frame-shaped: its numbers come from DataFrames, and none of
its detectors import an insurance class. Its *prose* is a different matter — several
hundred mentions of claims, policies and benefits are written into detector headlines,
method notes, fact-sheet column headers and slide copy. Deleting that would mean editing
every file this bridge exists to avoid copying, and those files keep changing.

So the vocabulary is applied at three chokepoints, each chosen because it is a single
place that everything else flows through:

1. **Where a finding is born.** ``StatFinding.__post_init__``, ``EvidenceDetail`` and
   ``FindingSize.one_line`` are the only ways a card's text, its evidence table and its
   size line get made — by detectors, present and future. Rewriting them here means a new
   detector EID adds tomorrow arrives in mortality wording without any edit here.
2. **Where the model's evidence is made.** ``Ledger.__post_init__`` is the fact sheet,
   the only thing the model is allowed to read; if the sheet says deaths, the advice says
   deaths. Report markdown is wrapped at its builders for the same reason.
3. **Where text reaches the screen.** :func:`install_display_hooks` replaces
   ``st.markdown`` and its siblings once, for the whole process, and each call asks
   where its text came from: a sentence written by a file inside EID is re-worded, this
   app's own copy is not. Asking the caller rather than wrapping a render is what makes
   the filter survive EID's ``@st.fragment`` chat panel, which redraws outside the
   page's script run.

Every rule is a whole-word, case-preserving substitution. Uppercase tokens that are
machine identifiers — ``MEASURE_LEVEL``, ``FACTOR_CUT``, a store key — are deliberately
left alone, because the citation checker and the audit trail match on them.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

#: Phrase-level rules, applied first: the single-word map would mangle these.
PHRASES: Tuple[Tuple[str, str], ...] = (
    # Whole sentences the borrowed report sections write about the *data model*, not
    # about numbers: what an A/E is measured against, what each line's exposure unit is,
    # what has no basis. Translating these word by word leaves statements that are true
    # of a book of policies and false of a mortality series, so each is replaced with
    # this study's equivalent sentence. They are EID's sentences, matched literally at
    # the display and prompt chokepoints — nothing is copied into a report builder.
    ("- Expected is priced cell by cell from the bundle's own assumption tables, so a "
     "line can genuinely sit off 1.000; it is not scaled to the claim targets here.",
     "- Expected is built cell by cell from the workbook's own 2015-19 trend of each "
     "cause's age-standardised rate, so a line can genuinely sit off 1.000; it is not "
     "scaled to any target."),
    ("- The four incidence lines are per policy person-years. The IP termination line "
     "is per disabled claim-year: its A/E is comparable with theirs, its rates are not.",
     "- Every cause group is deaths against the population implied by deaths ÷ SDR, so "
     "the seven groups share one basis and their A/E ratios are comparable."),
    ("- Termination has no assumed basis in this bundle, so lapse is described and "
     "never compared to an assumption.",
     "- COVID-19 has no benchmark before 2020, so its deviation is measured on fewer "
     "years than the others and the missing cells are reported, not smoothed."),
    ("- Narrowing the study window re-prices exposure over the selected years only, so "
     "a narrowed figure will not equal the bundle's published report summed over the "
     "same years.",
     "- Narrowing the study window rebuilds the benchmark over the selected years only, "
     "so a narrowed figure will not equal the full-window total."),
    ("- Incidence lines count claims per policy person-year; the IP termination line "
     "counts terminations per disabled claim-year. The ratios are comparable across the "
     "two; the underlying rates are not.",
     "- Every cause group counts deaths against the population implied by deaths ÷ SDR, "
     "so the A/E ratios are comparable across groups; the underlying rates are the "
     "workbook's own age-standardised rates."),
    ("(per policy person-year; the IP termination line per disabled claim-year)",
     "(the population implied by deaths ÷ SDR)"),
    ("annual actual claim counts by benefit", "annual actual deaths by cause group"),
    ("expected claims re-priced cell by cell from this bundle's own assumption tables",
     "expected deaths rebuilt cell by cell from this workbook's own benchmark trend"),
    # The borrowed prompts and help texts name EID's product lines. Left alone, a model
    # asked about "IP income protection incidence and TPD" answers about them, so these
    # long, specific forms go first — the report's own section prompts are replaced
    # wholesale in `prompts.py`; this covers what still comes from EID's code.
    ("Death, TPD, IP, CI, IP Termination",
     "All causes, Cancer, Cardio-cerebrovascular, Respiratory, COVID-19"),
    ("IP income protection incidence and TPD", "each cause group"),
    ("IP (income protection) and TPD claims", "the cause groups' deaths"),
    ("a TPD point and a CI point", "a Cancer point and a Respiratory point"),
    ("Death's drift and TPD's drift", "one cause group's drift and another's"),
    # Sentences where the generic word swaps would collide with themselves: EID writes
    # "priced on the assumption tables", and mapping both halves turns that into
    # "benchmarked on the benchmark tables". Matched on EID's own wording, before the
    # single-word rules run.
    ("priced on the assumption tables", "built from the trend baseline"),
    ("priced from the assumption tables", "built from the trend baseline"),
    ("Pricing coverage of the assumption tables", "Coverage of the trend baseline"),
    ("coverage of the assumption tables", "coverage of the trend baseline"),
    ("the shape the assumption priced", "the shape the trend baseline implied"),
    ("the assumption priced", "the trend baseline implied"),
    ("**Termination recovery**", "**Recovery experience**"),
    ("Termination recovery", "Recovery experience"),
    ("IP claim termination", "the benchmark expectation"),
    ("claim termination", "the benchmark expectation"),
    ("income protection", "recovery experience"),
    ("the four incidence lines", "the cause groups"),
    ("incidence lines", "cause groups"),
    ("the statistical model behind each claim",
     "the statistical model behind each finding"),
    ("a life-insurance benefit portfolio", "an Australian mortality study"),
    ("life-insurance", "mortality"),
    ("an experienced actuarial experience investigator reviewing",
     "an experienced mortality analyst reviewing"),
    ("per policy person-years", "per population unit"),
    ("per policy person-year", "per population unit"),
    ("policy person-years", "population units"),
    ("policy person-year", "population unit"),
    ("disabled claim-years", "disabled years"),
    ("disabled claim-year", "disabled year"),
    ("actual/expected", "observed/expected"),
    ("A/E of claims", "A/E of deaths"),
    ("full credibility claims", "full credibility deaths"),
    ("per benefit", "per cause group"),
    ("the bundle", "the dataset"),
    ("in the bundle", "in the dataset"),
    ("claims weighed", "findings weighed"),
    ("claims withheld", "findings withheld"),
    ("the Death A/E", "the All causes A/E"),
    ("the book", "the cause group"),
    ("this book", "this cause group"),
    ("whole book", "whole dataset"),
    ("against the book", "against the cause group"),
    ("the line's deviation", "the cause group's deviation"),
    ("of the line", "of the cause group"),
    ("IP termination", "recovery experience"),
    ("Pricing coverage of the assumption tables", "Coverage of the benchmark table"),
    ("Pricing coverage", "Benchmark coverage"),
    ("pricing coverage", "benchmark coverage"),
    ("off its assumption", "off its benchmark"),
    ("over assumption", "over the benchmark"),
    ("under assumption", "under the benchmark"),
    ("assumed curves", "benchmark curves"),
    ("assumption table coverage", "benchmark coverage"),
    ("assumption tables", "benchmark tables"),
    ("priced directly from the tables", "given a benchmark directly"),
    ("outside the age table", "outside the benchmarked causes"),
    ("with no occupation match", "with no cause match"),
    ("the priced tables", "the benchmark table"),
    ("Age — · — · Occ ", "Cause "),
    ("disabled claim-years", "years of life"),
    ("person-years", "population units"),
    ("policy-years", "population units"),
    ("policy-year", "population unit"),
    ("policy years", "population units"),
    ("claim counts", "death counts"),
    ("claim count", "death count"),
    ("claims paid", "deaths"),
)

#: ``from -> to``. Whole-word, case-insensitive, applied after :data:`PHRASES`.
#: The word boundary is what keeps identifiers alive: ``assumptions_master`` and
#: ``ClaimCount`` hold their underscore or their camel case, so a rule only ever
#: fires on prose.
TERMS: Dict[str, str] = {
    "claimants": "deceased persons",
    "claimant": "deceased person",
    "claims": "deaths",
    "claim": "death",
    "claimed": "asserted",
    "claiming": "asserting",
    "policies": "records",
    "policy": "record",
    "assumptions": "benchmarks",
    "assumption": "benchmark",
    "assumed": "expected",
    "pricing": "benchmarking",
    "priced": "benchmarked",
    "benefit lines": "cause groups",
    "benefit line": "cause group",
    "benefits": "cause groups",
    "benefit": "cause group",
    "measures": "cause groups",
    "measure": "cause group",
    "bundle": "dataset",
    "underwriting": "classification",
    "underwritten": "classified",
    "insurer": "Institute",
    "insurance": "mortality study",
    "morbidity": "mortality",
    "termination": "recovery",
}

_PATTERN_KIND = re.IGNORECASE


def _pattern(word: str) -> re.Pattern:
    """
    A whole-word matcher for one rule.

    The guards are only added at an end that actually sits against a word: a rule that
    runs up to a space ("Age — · — · Occ ") would otherwise demand that the *next*
    word not be a word, and could never match anything.
    """
    head = r"(?<!\w)" if word[:1].isalnum() else ""
    tail = r"(?!\w)" if word[-1:].isalnum() else ""
    return re.compile(f"{head}{re.escape(word)}{tail}", _PATTERN_KIND)


_COMPILED: List[Tuple[re.Pattern, str]] = (
    [(_pattern(word), replacement) for word, replacement in PHRASES]
    + [(_pattern(word), replacement) for word, replacement in TERMS.items()]
)

#: Cheap pre-check: if none of these appear, no rule can fire. Lowercased, because it
#: is tested against ``text.lower()`` — a rule written with capitals ("A/E of claims")
#: would otherwise be skipped by the very check meant to let it through.
_TRIGGERS = frozenset(key.lower() for key in ({k for k, _ in PHRASES} | set(TERMS)))


def substitute(text: Any) -> Any:
    """
    One piece of text, re-worded for a mortality study.

    Non-strings pass through untouched and a string with no trigger word costs one
    ``lower()`` call, because this runs over every field of every finding of every run.
    """
    if not isinstance(text, str) or not text:
        return text
    if not any(word in text.lower() for word in _TRIGGERS):
        return text
    out = text
    for pattern, replacement in _COMPILED:
        out = pattern.sub(replacement, out)
    return out


def substitute_deep(value: Any) -> Any:
    """Substitute inside lists, dicts and tuples too — evidence rows and plot specs."""
    if isinstance(value, str):
        return substitute(value)
    if isinstance(value, list):
        return [substitute_deep(v) for v in value]
    if isinstance(value, tuple):
        return tuple(substitute_deep(v) for v in value)
    if isinstance(value, dict):
        return {k: substitute_deep(v) for k, v in value.items()}
    return value


# ---------------------------------------------------------------------------
# chokepoints 1 and 2: rewrite where the text is made
# ---------------------------------------------------------------------------

_PROSE_FIELDS: Dict[str, Tuple[str, ...]] = {
    "StatFinding": ("subject", "headline", "body", "method", "what_it_tests"),
    "EvidenceDetail": ("note",),
    "Ledger": ("text",),
}

_INSTALLED: List[str] = []
_FAILURES: List[str] = []


def _set(instance: Any, name: str, value: Any) -> None:
    try:
        setattr(instance, name, value)
    except Exception:  # a frozen dataclass
        object.__setattr__(instance, name, value)


def _wrap_fields(cls: Optional[type], fields: Tuple[str, ...], label: str,
                 deep: Tuple[str, ...] = ()) -> None:
    """
    Re-word the given fields every time an instance of ``cls`` is made.

    Wrapping ``__init__`` rather than adding a ``__post_init__`` is deliberate: the
    dataclass decorator bakes the ``__post_init__`` call into the generated
    ``__init__`` when the class is created, so a hook added afterwards never fires.
    ``__init__`` is looked up on the class at call time, which is what makes this
    survive a detector EID has not written yet — and ``dataclasses.replace`` too,
    since a rebuilt finding is a new call.
    """
    if cls is None:
        _FAILURES.append(f"{label}: class missing")
        return
    if getattr(cls, "_mortality_lexicon", False):
        return
    original_init = cls.__init__

    def __init__(self, *args, **kwargs):  # noqa: N807 - same name, wrapped reason
        original_init(self, *args, **kwargs)
        for name in fields:
            if hasattr(self, name):
                _set(self, name, substitute(getattr(self, name)))
        for name in deep:
            if hasattr(self, name):
                _set(self, name, substitute_deep(getattr(self, name)))

    cls.__init__ = __init__
    cls._mortality_lexicon = True
    _INSTALLED.append(label)


def _wrap_return(func: Callable, label: str) -> Callable:
    """Re-word whatever a function hands back as a string (report markdown does)."""

    def wrapper(*args, **kwargs):
        result = func(*args, **kwargs)
        if isinstance(result, str):
            return substitute(result)
        return result

    wrapper.__name__ = getattr(func, "__name__", label)
    wrapper.__qualname__ = getattr(func, "__qualname__", label)
    wrapper.__doc__ = func.__doc__
    wrapper.__wrapped__ = func
    wrapper._mortality_lexicon = True
    _INSTALLED.append(label)
    return wrapper


def _sibling_modules(package: str) -> Iterator[ModuleType]:
    """Every already-imported module inside one slide package, to re-bind name imports."""
    for name, module in list(sys.modules.items()):
        if name.startswith(package) and module is not None:
            yield module


def _reword_report(report: Any) -> Any:
    """Re-word every piece of prose a finished report carries, in place."""
    if report is None:
        return report
    for note in ("dispersion_note", "calibration_note", "materiality_note",
                 "ownership_note", "scope", "factor"):
        if hasattr(report, note):
            _set(report, note, substitute(getattr(report, note)))
    errors = getattr(report, "detector_errors", None)
    if isinstance(errors, dict):
        for key, value in list(errors.items()):
            errors[key] = substitute(value)
    for finding in getattr(report, "findings", ()) or ():
        for name in _PROSE_FIELDS["StatFinding"]:
            if hasattr(finding, name):
                _set(finding, name, substitute(getattr(finding, name)))
        if hasattr(finding, "statistics"):
            _set(finding, "statistics", substitute_deep(finding.statistics))
        detail = getattr(finding, "detail", None)
        if detail is not None:
            _set(detail, "note", substitute(getattr(detail, "note", "")))
            for attribute in ("columns", "rows", "plot"):
                if hasattr(detail, attribute):
                    _set(detail, attribute, substitute_deep(getattr(detail, attribute)))
        size = getattr(finding, "size", None)
        if size is not None and hasattr(size, "excess_claims"):
            _set(size, "money_basis", substitute(getattr(size, "money_basis", "")))
    return report


def _wrap_llm_calls() -> None:
    """
    Re-word what leaves for the model, so the model cannot imitate what it never reads.

    The borrowed prompts were written for an insurance book — they name income
    protection, TPD and the recovery line as things to ask about — and a model repeats
    the vocabulary it is handed. Re-wording the *request* at the provider boundary is
    the one place that covers the advice call, the chat and every report section,
    whoever assembled the prompt.
    """
    try:
        from pipeline.insights.provider import _protocol, _stub, local_openai
    except Exception as exc:  # noqa: BLE001 - no provider, nothing to wrap
        _FAILURES.append(f"provider package not importable: {exc}")
        return
    for module in (_protocol, _stub, local_openai):
        for cls_name in dir(module):
            cls = getattr(module, cls_name)
            if not isinstance(cls, type):
                continue
            for method in ("complete", "complete_json"):
                func = cls.__dict__.get(method)
                if func is None or getattr(func, "_mortality_lexicon", False):
                    continue

                def make(original: Callable) -> Callable:
                    def wrapper(self, *args, **kwargs):
                        if args:
                            args = tuple(substitute(a) for a in args[:2]) + tuple(args[2:])
                        for key in ("system", "user"):
                            if isinstance(kwargs.get(key), str):
                                kwargs[key] = substitute(kwargs[key])
                        return original(self, *args, **kwargs)

                    wrapper.__name__ = original.__name__
                    wrapper.__qualname__ = getattr(original, "__qualname__", method)
                    wrapper.__doc__ = original.__doc__
                    wrapper._mortality_lexicon = True
                    return wrapper

                setattr(cls, method, make(func))
                _INSTALLED.append(f"{cls.__name__}.{method}")


def _wrap_run_all() -> None:
    """Wrap the engine's entry point wherever the package has bound it by name."""
    try:
        from pipeline.insights import stats as stats_package
        from pipeline.insights.stats import _engine
    except Exception as exc:  # noqa: BLE001 - no engine, no engine wording
        _FAILURES.append(f"stats engine not importable: {exc}")
        return
    original = getattr(_engine, "run_all", None)
    if original is None or getattr(original, "_mortality_lexicon", False):
        return

    def run_all(ctx, *args, **kwargs):  # noqa: ANN001 - the engine's own signature
        return _reword_report(original(ctx, *args, **kwargs))

    run_all._mortality_lexicon = True
    run_all.__wrapped__ = original
    run_all.__doc__ = original.__doc__
    run_all.__name__ = "run_all"
    for holder in (stats_package, _engine):
        if getattr(holder, "run_all", None) in (original, None):
            setattr(holder, "run_all", run_all)
    _INSTALLED.append("stats.run_all")
    # Consumers that did `from … import run_all` hold the original object; re-point them.
    for name, module in list(sys.modules.items()):
        if not name.startswith("pipeline.") or module is None:
            continue
        for attr in ("run_all",):
            if getattr(module, attr, None) is original:
                setattr(module, attr, run_all)
                _INSTALLED.append(f"{module.__name__}.{attr} re-bound")


def install() -> Dict[str, List[str]]:
    """
    Attach the vocabulary to the reused layer. Calling it twice is a no-op.

    Returns ``{"installed": [...], "failed": [...]}`` for the diagnostics panel: a rule
    that could not attach is reported rather than swallowed, because a silently
    insurance-worded mortality report is the failure nobody would notice.
    """
    try:
        from pipeline.insights import _ledger
        from pipeline.insights.stats import _schema
    except Exception as exc:  # noqa: BLE001 - no layer, nothing to re-word
        _FAILURES.append(f"insight layer not importable: {exc}")
        return {"installed": _INSTALLED, "failed": _FAILURES}

    _wrap_fields(_schema.StatFinding, _PROSE_FIELDS["StatFinding"], "StatFinding",
                 deep=("statistics",))
    _wrap_fields(_schema.EvidenceDetail, _PROSE_FIELDS["EvidenceDetail"],
                 "EvidenceDetail", deep=("columns", "rows", "plot"))
    _wrap_fields(_ledger.Ledger, _PROSE_FIELDS["Ledger"], "Ledger")

    one_line = getattr(_schema.FindingSize, "one_line", None)
    if one_line is not None and not getattr(one_line, "_mortality_lexicon", False):
        def _sized_line(self, *args, **kwargs):
            return substitute(one_line(self, *args, **kwargs))
        _sized_line._mortality_lexicon = True
        _schema.FindingSize.one_line = _sized_line
        _INSTALLED.append("FindingSize.one_line")
    else:
        _FAILURES.append("FindingSize.one_line: missing")

    # Every report section's own builder, so the markdown is re-worded where it is
    # written rather than only where the app paints it: the download, the record and an
    # HTML export all read the same strings, and a reviewer must not get insurance
    # wording in one of those and mortality wording in another.
    try:
        from pipeline.slides.slide_08_report_builder import sections as _registry

        for module in _registry.discover():
            builder = getattr(module, "build", None)
            if callable(builder) and not getattr(builder, "_mortality_lexicon", False):
                setattr(module, "build",
                        _wrap_return(builder, f"{module.__name__}.build"))
    except Exception as exc:  # noqa: BLE001 - the display filter still covers the page
        _FAILURES.append(f"report sections not reachable: {exc}")

    # The engine's return value is the last place its prose is assembled: the
    # materiality gate appends "not claimed: size ≥ …" to a headline *after* the
    # finding was constructed, so a constructor hook alone would miss it. Wrapping
    # the call covers everything downstream — the screen, the model's prompt, the
    # record and the knowledge base — from one place.
    _wrap_run_all()
    _wrap_llm_calls()
    install_display_hooks()

    package = "pipeline.slides.slide_08_report_builder"
    for module_path, names in (
        (f"{package}._build", ("build", "build_prompted", "footer")),
    ):
        try:
            module = __import__(module_path, fromlist=list(names))
        except Exception as exc:  # noqa: BLE001 - a moved builder is a note, not a crash
            _FAILURES.append(f"{module_path}: {exc}")
            continue
        for name in names:
            func = getattr(module, name, None)
            if func is None:
                _FAILURES.append(f"{module_path}.{name}: missing")
                continue
            if getattr(func, "_mortality_lexicon", False):
                continue
            wrapped = _wrap_return(func, f"{module_path.split('.')[-1]}.{name}")
            setattr(module, name, wrapped)
            for other in _sibling_modules(package):
                if getattr(other, name, None) is func:
                    setattr(other, name, wrapped)
                    _INSTALLED.append(f"{other.__name__}.{name} re-bound")

    # A saved report is stored as markdown and re-read from disk on every later
    # preview, so the wording has to be fixed on the way in, not on the way out.
    try:
        from pipeline.insights import _records

        if not getattr(_records.store_report, "_mortality_lexicon", False):
            original_store = _records.store_report

            def store_report(markdown="", *args, **kwargs):  # noqa: ANN001
                return original_store(substitute(markdown), *args, **kwargs)

            store_report._mortality_lexicon = True
            store_report.__wrapped__ = original_store
            store_report.__doc__ = original_store.__doc__
            _records.store_report = store_report
            _INSTALLED.append("_records.store_report (argument)")
    except Exception as exc:  # noqa: BLE001
        _FAILURES.append(f"pipeline.insights._records.store_report: {exc}")
    return {"installed": _INSTALLED, "failed": _FAILURES}


# ---------------------------------------------------------------------------
# chokepoint 3: the screen
# ---------------------------------------------------------------------------

#: Streamlit calls whose first positional argument is display text. ``chat_input`` is
#: among them because its argument is the placeholder a reader sees before typing.
_TEXT_CALLS: Tuple[str, ...] = ("markdown", "caption", "info", "warning", "success",
                                "error", "chat_input", "text")

_EID_PACKAGE_ROOT: Optional[Path] = None
_SAVED: Dict[str, Callable] = {}


def _eid_root() -> Optional[Path]:
    global _EID_PACKAGE_ROOT
    if _EID_PACKAGE_ROOT is None:
        try:
            import pipeline  # noqa: F401

            _EID_PACKAGE_ROOT = Path(list(pipeline.__path__)[0]).resolve().parent
        except Exception:  # noqa: BLE001
            return None
    return _EID_PACKAGE_ROOT


def _caller_is_reused_layer(depth: int = 8) -> bool:
    """
    True when the text on screen was written by a file in the dashboard repo.

    The first frame that is neither this module nor Streamlit's own plumbing decides:
    inside the borrowed slides the answer is yes, inside this app's code it is no. That
    test, not a scope set by the caller, is what makes the filter survive an
    ``@st.fragment`` rerun — the chat redraws itself outside the page's script run, so
    any "during this call only" filter would miss it.
    """
    root = _eid_root()
    if root is None:
        return False
    prefix = str(root)
    try:
        frame = sys._getframe(2)
    except ValueError:
        return False
    for _ in range(depth):
        filename = frame.f_code.co_filename
        if filename.startswith(prefix):
            return True
        if "streamlit" not in filename and filename != __file__:
            return False
        frame = frame.f_back
        if frame is None:
            return False
    return False


def install_display_hooks() -> None:
    """
    Re-word text the *reused* slides put on screen, and only theirs.

    Installed once, at :func:`install`, rather than wrapped around each render: EID's
    chat and generation panels are Streamlit fragments, which redraw on their own
    outside the page's script run, and a borrowed sentence that arrives in a fragment
    is as insurance-flavoured as one that arrives in the body.
    """
    import streamlit as st

    if _SAVED:
        return

    def make(original: Callable) -> Callable:
        def wrapper(*args, **kwargs):
            if args and isinstance(args[0], str) and _caller_is_reused_layer():
                args = (substitute(args[0]),) + tuple(args[1:])
            if isinstance(kwargs.get("help"), str) and _caller_is_reused_layer():
                kwargs = dict(kwargs, help=substitute(kwargs["help"]))
            return original(*args, **kwargs)

        wrapper.__name__ = original.__name__
        wrapper.__qualname__ = getattr(original, "__qualname__", original.__name__)
        wrapper.__doc__ = original.__doc__
        wrapper.__wrapped__ = original
        wrapper._mortality_lexicon = True
        return wrapper

    for name in _TEXT_CALLS:
        original = getattr(st, name, None)
        if callable(original) and not getattr(original, "_mortality_lexicon", False):
            _SAVED[name] = original
            setattr(st, name, make(original))
            _INSTALLED.append(f"st.{name}")


def display_status() -> Dict[str, bool]:
    """Whether each text call is currently filtered — for the diagnostics panel."""
    import streamlit as st

    return {name: bool(getattr(getattr(st, name, None), "_mortality_lexicon", False))
            for name in _TEXT_CALLS}


def status() -> Dict[str, List[str]]:
    """What attached and what did not, for the diagnostics expander."""
    return {"installed": list(_INSTALLED), "failed": list(_FAILURES)}
