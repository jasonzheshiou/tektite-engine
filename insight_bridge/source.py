"""
source.py — find the Experience Investigation Dashboard, import it, and prove it is
the version this bridge was written against.

EID is a *path dependency*, not a vendored copy: this module puts its repo root on
``sys.path`` and imports ``pipeline`` from there. That buys the one thing that matters
— an EID change reaches the mortality study without anyone re-copying files — and it
costs a version risk, which is paid for here with a handshake.

Three things happen on :func:`install`:

1. **Path.** EID's repo root is resolved (``EID_REPO`` env var, then ``[insights]
   eid_repo`` in this repo's ``config.toml``, then the sibling-directory default) and
   put on ``sys.path``.
2. **Configuration.** EID's whole layer reads one ``config.toml`` — ``[llm]``,
   ``[records]``, ``[knowledge]``, ``[derived]``, ``[features]``. The path constant in
   ``pipeline.helpers._config`` is redirected at *this* repo's file, so a mortality run
   writes mortality history into ``records/`` here and never touches the insurance
   dashboard's own record. Absolute paths in this file keep the SQLite writers local
   even though EID resolves relative ones against its own root.
3. **Handshake.** Every dotted name in :data:`SURFACE` is resolved. Anything missing
   is returned as a problem rather than raised, because the honest failure mode is "no
   insight layer today, everything else works" — not a blank app.

Nothing in this module imports a slide at module level: the slides are the part EID
edits most often, and a broken slide must degrade one tab, not the import.
"""

from __future__ import annotations

import importlib
import os
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

#: Where this repo keeps its own settings (LLM endpoint, record paths, EID location).
REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = REPO_ROOT / "config.toml"

#: Default location of the sibling dashboard, if nothing says otherwise.
_DEFAULT_EID = Path("/home/jason/GitHub_Projects/Experience_Investigation_Dashboard")

#: ``dotted.name`` pairs that must exist for the reused layer to run. Checked, not
#: assumed: this is the list a future EID refactor is measured against.
SURFACE: Tuple[str, ...] = (
    # frame accessors — the read API the kernel uses instead of the store directly
    "pipeline.helpers._measure.summary_for",
    "pipeline.helpers._measure.by_year_for",
    "pipeline.helpers._measure.by_factor_for",
    "pipeline.helpers._measure.by_factor_year_for",
    "pipeline.helpers._measure.FACTOR_NONE",
    "pipeline.helpers._measure.SHARED_COLUMNS",
    "pipeline.helpers._measure.selected_measure",
    "pipeline.helpers._measure.selected_factor",
    "pipeline.helpers._measure.factor_options",
    # line registry (the ``Benefit`` column's domain) and its display labels
    "pipeline.helpers._benefit.ALL",
    "pipeline.helpers._benefit.LABELS",
    "pipeline.helpers._benefit.ICONS",
    "pipeline.helpers._benefit.COLORS",
    "pipeline.helpers._benefit.label",
    # analysis config + cache keys
    "pipeline.helpers._cache.AnalysisConfig",
    "pipeline.helpers._cache.DEFAULTS",
    "pipeline.helpers._cache.run_key",
    # the arithmetic the frames are scored with (reused, never reimplemented)
    "pipeline.helpers._scoring.oe_table_with_ci",
    "pipeline.helpers._scoring.credibility_z",
    "pipeline.helpers._scoring.credibility_weighted_ae",
    "pipeline.helpers._scoring.chi_squared_from_counts",
    # provenance census, so the audit trail can name this bridge as a producer
    "pipeline.helpers._audit_census.stamp",
    "pipeline.helpers._audit_census.note_produced",
    "pipeline.helpers._audit_census.note_step",
    "pipeline.helpers._audit_census.snapshot",
    # the deterministic statistics kernel
    "pipeline.insights.stats.run_all",
    "pipeline.insights.stats.detectors",
    "pipeline.insights.stats.StatContext",
    "pipeline.insights.stats.StatReport",
    "pipeline.insights.stats._schema.StatFinding",
    "pipeline.insights.stats._schema.EvidenceDetail",
    "pipeline.insights.stats._engine.report_key",
    # the model layer
    "pipeline.insights._ledger.build",
    "pipeline.insights._ledger.Ledger",
    "pipeline.insights._config.load_llm_config",
    "pipeline.insights.provider.get_provider",
    "pipeline.insights.provider.probe",
    "pipeline.insights._store.STAT_REPORT",
    "pipeline.insights._store.get",
    "pipeline.insights._store.put",
    # layer 6: the record, and the figures published for reports
    "pipeline.insights._records.record_run",
    "pipeline.insights._records.record_findings",
    "pipeline.insights._records.database_path",
    "pipeline.insights._figures.publish_view",
    # the report knowledge base
    "pipeline.insights._knowledge.add",
    "pipeline.insights._knowledge.selection",
    "pipeline.insights._knowledge.data_identity",
    "pipeline.insights._knowledge.database_path",
    # the four screens being reused
    "pipeline.slides.slide_05_statistical_screen.render",
    "pipeline.slides.slide_06_llm_recommendations.render",
    "pipeline.slides.slide_07_ask_data.render",
    "pipeline.slides.slide_08_report_builder.render",
)

#: The screens, in tab order, as ``(module stem, tab label)``.
SLIDES: Tuple[Tuple[str, str], ...] = (
    ("pipeline.slides.slide_05_statistical_screen", "Statistical screen"),
    ("pipeline.slides.slide_06_llm_recommendations", "LLM recommendations"),
    ("pipeline.slides.slide_07_ask_data", "Ask the data"),
    ("pipeline.slides.slide_08_report_builder", "Report builder"),
)


@dataclass
class BridgeStatus:
    """What :func:`install` found. Rendered verbatim on the diagnostics expander."""

    ready: bool = False
    eid_repo: str = ""
    version: str = ""
    config_path: str = ""
    record_paths: Dict[str, str] = field(default_factory=dict)
    #: What the vocabulary hook attached to, and what it could not find to attach to.
    lexicon: Dict[str, List[str]] = field(default_factory=dict)
    problems: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)

    def one_line(self) -> str:
        if not self.ready:
            return "Insight layer **unavailable** — see the diagnostics below."
        return (f"Insight layer attached to `{Path(self.eid_repo).name}` "
                f"({self.version or 'no git version'}) · config `{Path(self.config_path).name}`")


def _read_local_config() -> Dict[str, Any]:
    if not CONFIG_PATH.exists():
        return {}
    try:
        with open(CONFIG_PATH, "rb") as fh:
            return tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def eid_repo(configured: Optional[str] = None) -> Path:
    """Resolve the sibling dashboard's repo root (env var wins, then config.toml)."""
    raw = os.environ.get("EID_REPO", "").strip() or str(
        configured if configured is not None
        else (_read_local_config().get("insights") or {}).get("eid_repo", "")
    ).strip()
    if not raw:
        return _DEFAULT_EID
    return Path(os.path.expandvars(os.path.expanduser(raw))).resolve(strict=False)


def _git_version(repo: Path) -> str:
    """Short HEAD sha, so a drift report can name the exact EID build in use."""
    head = repo / ".git" / "HEAD"
    try:
        ref = head.read_text(encoding="utf-8").strip()
        if ref.startswith("ref:"):
            ref_file = repo / ".git" / ref.split(" ", 1)[1].strip()
            return ref_file.read_text(encoding="utf-8").strip()[:9]
        return ref[:9]
    except (OSError, IndexError):
        return ""


def _resolve(dotted: str) -> Any:
    module_path, _, attr = dotted.rpartition(".")
    module = importlib.import_module(module_path)
    return getattr(module, attr)


def install() -> BridgeStatus:
    """
    Put EID on the path, point its configuration at this repo, and check the surface.

    Idempotent: a second call returns the same verdict without re-importing.
    """
    if _STATUS.ready or _STATUS.problems:
        return _STATUS

    repo = eid_repo()
    _STATUS.eid_repo = str(repo)
    _STATUS.version = _git_version(repo)
    if not (repo / "pipeline").is_dir():
        _STATUS.problems.append(
            f"No `pipeline/` package under {repo}. Set [insights] eid_repo in "
            "config.toml, or export EID_REPO."
        )
        return _STATUS

    text = str(repo)
    if text not in sys.path:
        sys.path.insert(0, text)

    try:
        import pipeline  # noqa: F401
    except Exception as exc:  # noqa: BLE001 - degrade the tab, not the app
        _STATUS.problems.append(f"`import pipeline` from {repo} failed: {exc}")
        return _STATUS

    # Redirect EID's single config file onto this repo's, before anything reads it.
    try:
        from pipeline.helpers import _config as _eid_config

        _eid_config.CONFIG_PATH = CONFIG_PATH
        _STATUS.config_path = str(CONFIG_PATH)
    except Exception as exc:  # noqa: BLE001
        _STATUS.problems.append(f"could not redirect the insight layer's config: {exc}")

    missing: List[str] = []
    for dotted in SURFACE:
        try:
            _resolve(dotted)
        except Exception as exc:  # noqa: BLE001 - reported, never raised
            missing.append(f"`{dotted}` ({type(exc).__name__}: {exc})")
    if missing:
        _STATUS.problems.extend([
            "The dashboard's insight layer changed shape and this bridge has not been "
            "updated for it. Missing:"] + [f"  · {m}" for m in missing])
        return _STATUS

    _STATUS.record_paths = _record_paths()
    # Attach the vocabulary here, before anything imports a slide: a screen that did
    # `from pipeline.insights.stats import run_all` holds the function object it
    # imported, so the wording hook has to be in place first.
    try:
        from . import lexicon

        _STATUS.lexicon = lexicon.install()
    except Exception as exc:  # noqa: BLE001 - unworded is better than unrendered
        _STATUS.notes.append(f"vocabulary not attached: {exc}")
    _STATUS.ready = True
    return _STATUS


def _record_paths() -> Dict[str, str]:
    """Where the reused layer keeps its files, as this app shows them to the user."""
    out: Dict[str, str] = {}
    try:
        from pipeline.insights import _knowledge, _records

        out["record"] = str(_records.database_path())
        out["knowledge"] = str(_knowledge.database_path())
    except Exception as exc:  # noqa: BLE001 - diagnostics only
        out["error"] = str(exc)
    return out


def slide_modules() -> List[Tuple[Any, str]]:
    """``(module, tab label)`` for the screens to mount, importing them here (not at
    module level) so one broken slide cannot take the others down."""
    out: List[Tuple[Any, str]] = []
    for dotted, label in SLIDES:
        try:
            out.append((importlib.import_module(dotted), label))
        except Exception as exc:  # noqa: BLE001
            _STATUS.problems.append(f"slide `{dotted}` failed to import: {exc}")
    return out


def slide_module(name) -> Any:
    """
    One slide module, addressed three ways: its dotted path, its ``slide_0N`` stem,
    or the slide *number* (``5`` or ``"05"``). Returns ``None`` when it cannot be
    imported — a missing screen is an empty tab, never a broken app.
    """
    wanted = str(name).strip()
    if wanted.isdigit():
        # A bare number is a slide number, not a position in SLIDES: the screens are
        # named by what they are, and a fifth slide added later must not move the rest.
        stem = f"slide_{int(wanted):02d}"
        dotted = next((path for path, _ in SLIDES
                       if path.split(".")[-1].startswith(stem)), "")
    else:
        dotted = next((path for path, _ in SLIDES
                       if path == wanted or path.endswith(wanted)), wanted)
    try:
        return importlib.import_module(dotted)
    except Exception as exc:  # noqa: BLE001 - reported, not raised
        _STATUS.problems.append(f"slide `{dotted}` failed to import: {exc}")
        return None


def get(dotted: str) -> Any:
    """Resolve a surface name. Only valid after a ready :func:`install`."""
    return _resolve(dotted)


_STATUS = BridgeStatus()
