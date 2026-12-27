"""The two post-detector layers: ownership folds same-family claims, materiality weighs them.

Ported rule-for-rule from the dashboard's ``_ownership.py`` and ``_materiality.py``:
one claim per line keeps a reading from being counted three times; the gates keep a
number that is real but small out of the headline. Both mutate findings in place and
write their paper trail into ``statistics`` so the card itself shows why a claim was
withheld. ``withheld_from`` is written once — ownership folds to info first, and the
gates only ever weigh material/watch.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# ── ownership ────────────────────────────────────────────────────────────────
ASPECT_DETECTORS = ("level", "period_shift", "changepoint", "trend")
ASPECT_FAMILY = {"level": "offset", "period_shift": "step", "changepoint": "step",
                 "trend": "drift"}
CARD_FAMILY = {"step": "step", "shock": "step", "drift": "drift",
               "volatility": "scatter", "flat": "offset"}
FAMILY_OWNER = {"changepoint": 0, "level": 0, "trend": 0, "period_shift": 1}


def _family_of(f) -> str:
    shape = _card_shape(f)
    if shape is not None:
        return CARD_FAMILY.get(shape, shape)
    return ASPECT_FAMILY.get(f.detector, "")


def _card_shape(f):
    if f.detector != "shape" or str(f.severity) not in ("material", "watch"):
        return None
    shape = f.statistics.get("shape")
    if not shape or shape == "flat":
        return None
    return str(shape)


@dataclass
class Fold:
    line: str
    detector: str
    into: str
    shape: str
    reason: str

    def to_dict(self) -> dict:
        return {"line": self.line, "detector": self.detector, "into": self.into,
                "shape": self.shape, "reason": self.reason}


def _fmt(v) -> str:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return "\u2014"
    if x != x:
        return "\u2014"
    if x == int(x) and 1000 <= x <= 2200:
        return str(int(x))
    if abs(x) >= 1000:
        return f"{x:,.0f}"
    return f"{x:.3g}"


def _states(f) -> str:
    s = f.statistics
    if f.detector == "level":
        return f"level: whole-window A/E {_fmt(s.get('ae'))}"
    if f.detector == "period_shift":
        return (f"period shift: halves {_fmt(s.get('early_ae'))} \u2192 "
                f"{_fmt(s.get('late_ae'))}, ratio {_fmt(s.get('ratio_late_over_early'))}")
    if f.detector == "changepoint":
        return (f"changepoint: best break {_fmt(s.get('break_year'))}, A/E "
                f"{_fmt(s.get('ae_before'))} \u2192 {_fmt(s.get('ae_after'))}")
    if f.detector == "trend":
        return (f"trend: {_fmt(s.get('slope_per_year'))}/yr over the window, "
                f"\u03c4 {_fmt(s.get('tau'))}")
    return f"{f.detector}"


def apply_ownership(findings: list) -> tuple[list[Fold], list[str]]:
    cards: dict = {}
    for f in findings:
        shape = _card_shape(f)
        if shape is not None:
            cards[str(f.measure)] = (shape, str(f.id))

    groups: dict = {}
    for f in findings:
        if f.detector in ASPECT_DETECTORS and f.severity in ("material", "watch"):
            groups.setdefault((str(f.measure), _family_of(f)), []).append(f)

    folds: list[Fold] = []
    disagreements: set = set()
    for (line, family), members in groups.items():
        card = cards.get(line)
        if card and CARD_FAMILY.get(card[0], card[0]) == family:
            owner_id, owner_label, shape = card[1], "shape finding", card[0]
            rest = members
        else:
            members = sorted(members, key=lambda f: (FAMILY_OWNER.get(str(f.detector), 9),
                                                     str(f.detector), str(f.id)))
            owner_id, owner_label, shape, rest = members[0].id, members[0].detector, family, members[1:]
            if card:
                disagreements.add(f"{line}: {family} claimed by "
                                  + ", ".join(sorted(str(f.detector) for f in members))
                                  + f" while the shape card reads {card[0]}")
        for f in rest:
            f.statistics["folded_into"] = owner_id
            f.statistics["withheld_from"] = str(f.severity)
            f.severity = "info"
            folds.append(Fold(line=line, detector=str(f.detector), into=owner_id, shape=shape,
                              reason=f"both read {family} on this line"))
        if card:
            card_shape_name, card_id = card
            if CARD_FAMILY.get(card_shape_name, card_shape_name) != family:
                for f in members:
                    if CARD_FAMILY.get(card_shape_name, card_shape_name) == _family_of(f):
                        continue
                    f.statistics["shape_disagreement"] = (
                        f"{f.detector} reads {_family_of(f)}; this line's shape card reads "
                        f"{card_shape_name} \u2014 both are claimed because the screen cannot "
                        f"tell which reading is right")

    if folds:
        owners: dict = {}
        for f in findings:
            into = f.statistics.get("folded_into")
            if into:
                owners.setdefault(into, []).append(_states(f))
        for f in findings:
            if f.id in owners:
                f.statistics["folded_evidence"] = "; ".join(owners[f.id])
                f.statistics["folded_claims"] = len(owners[f.id])
    return folds, sorted(disagreements)


# ── materiality ──────────────────────────────────────────────────────────────
MIN_MOVEMENT_CLAIMS = 10.0
TOLERANCES = {"level": 0.02, "period_shift": 0.05, "changepoint": 0.05,
              "trend": 0.06, "shape": 0.05, "recovery": 0.10}
MIN_POCKET_CLAIMS = 25.0
MIN_POCKET_SHARE = 0.05
POCKET_DETECTORS = ("factor_outlier", "hypothesis")
WATCH_LINE_BUDGET = 0.05


def graded_p(f):
    s = f.statistics
    for key in ("p_null_calibrated", "calibrated_p", "p_value", "mann_kendall_p", "p_vs_parity"):
        v = s.get(key)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return float(v)
    return None


def _number(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _opt(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def is_pocket(f) -> bool:
    return f.detector in POCKET_DETECTORS


def effect_of(f) -> float:
    s = f.statistics
    d = f.detector
    if d == "level":
        return abs(_number(s.get("ae")) - 1.0) if s.get("ae") is not None else 0.0
    if d == "period_shift":
        return abs(_number(s.get("ratio_late_over_early")) - 1.0)
    if d == "changepoint":
        return abs(_number(s.get("ratio_shift")) - 1.0)
    if d == "trend":
        return abs(_number(s.get("total_change") or 0.0))
    if d == "shape":
        if s.get("shape") == "volatility":
            return abs(_number(s.get("dispersion_phi")) - 1.0)
        return abs(_number(s.get("magnitude") or 0.0))
    if d == "recovery":
        return abs(_number(s.get("weighted_ae") or s.get("ae")) - 1.0)
    if d == "factor_outlier":
        if s.get("ae_vs_line") is not None:
            return abs(_number(s["ae_vs_line"]) - 1.0)
        return abs(_number(s.get("deviation_from_book") or 0.0))
    if d == "hypothesis":
        return abs(_number(s.get("cohens_w") or 0.0))
    return 0.0


def pocket_share(f, line_expected, line_claims):
    s = f.statistics
    if f.detector == "hypothesis":
        inside = _opt(s.get("total_claims_in_test"))
        if inside is not None and line_claims:
            return inside / line_claims, "claims tested / claims in the line"
        return None, ""
    cell_expected = _opt(s.get("expected_claims"))
    if cell_expected is not None and line_expected:
        return abs(cell_expected) / line_expected, "cell expected / line expected"
    return None, ""


def family_alpha(tests_on_line: int, alpha: float = WATCH_LINE_BUDGET) -> float:
    if tests_on_line <= 1:
        return alpha
    return 1.0 - (1.0 - alpha) ** (1.0 / tests_on_line)


@dataclass
class Gate:
    name: str
    bar: str
    observed: str
    passes: bool


@dataclass
class Materiality:
    line: str
    detector: str
    gates: list = field(default_factory=list)
    effect: float = 0.0
    excess_claims: float | None = None
    coverage: float | None = None
    family_tests: int = 0
    family_alpha_value: float | None = None
    graded_by: str = ""

    @property
    def passes(self) -> bool:
        return all(g.passes for g in self.gates)

    def why(self) -> str:
        return "; ".join(f"{g.name} {g.bar}, this is {g.observed}" for g in self.gates
                         if not g.passes)

    def statistics(self) -> dict:
        out = {"materiality_effect": round(self.effect, 4),
               "materiality_passes": 1 if self.passes else 0}
        if self.excess_claims is not None:
            out["materiality_excess_claims"] = round(self.excess_claims, 1)
        if self.coverage is not None:
            out["materiality_coverage_share"] = round(self.coverage, 4)
        if self.family_tests:
            out["materiality_family_tests"] = self.family_tests
        if self.family_alpha_value is not None:
            out["materiality_family_alpha"] = round(self.family_alpha_value, 6)
        if not self.passes:
            out["materiality_withheld"] = self.why()
        return out

    def to_dict(self) -> dict:
        return {"line": self.line, "detector": self.detector, "passes": self.passes,
                "effect": round(self.effect, 4), "excess_claims": self.excess_claims,
                "coverage": self.coverage, "family_tests": self.family_tests,
                "family_alpha": self.family_alpha_value, "graded_by": self.graded_by,
                "gates": [vars(g) for g in self.gates]}


def assess(f, *, alpha: float, family_tests: int, line_expected=None, line_claims=None):
    s = f.statistics
    effect = effect_of(f)
    excess = _opt(s.get("excess_vs_line") if f.detector == "factor_outlier"
                  else s.get("excess_claims"))
    excess = abs(excess) if excess is not None else None
    share, share_basis = pocket_share(f, line_expected, line_claims)
    coverage = share
    pocket = is_pocket(f)
    verdict = Materiality(line=str(f.measure), detector=str(f.detector), effect=effect,
                          excess_claims=excess, coverage=coverage,
                          graded_by=str(s.get("graded_by") or ""))
    gates: list[Gate] = verdict.gates

    if pocket:
        if excess is not None:
            gates.append(Gate("pocket", f"\u2265 {MIN_POCKET_CLAIMS:.0f} claims",
                              f"{excess:.0f} claims", excess >= MIN_POCKET_CLAIMS))
        if share is not None:
            gates.append(Gate("pocket share",
                              f"\u2265 {MIN_POCKET_SHARE:.0%} of the line ({share_basis})",
                              f"{share:.1%}", share >= MIN_POCKET_SHARE))
        if excess is None and share is None:
            gates.append(Gate("pocket", "not judgeable from this finding",
                              "no claim count and no line denominator published", True))
    elif s.get("claim_basis") != "volatility":
        tolerance = TOLERANCES.get(f.detector)
        if tolerance is not None:
            gates.append(Gate(
                "size",
                f"\u2265 {tolerance:.2f} in its own units and \u2265 {MIN_MOVEMENT_CLAIMS:.0f} claims",
                f"{effect:.3f}, {excess if excess is not None else 0:.0f} claims",
                effect >= tolerance and (excess is None or excess >= MIN_MOVEMENT_CLAIMS)))

    calibrated = str(s.get("graded_by") or "").startswith("null-calibrated")
    p = graded_p(f)
    if pocket:
        family_tests_for = int(s.get("levels_screened") or family_tests or 0)
    else:
        family_tests_for = int(family_tests or 0)
    verdict.family_tests = family_tests_for
    fam = family_alpha(family_tests_for, alpha) if family_tests_for else None
    if (f.severity == "watch" and p is not None and fam is not None and calibrated
            and (not pocket or family_tests_for)):
        verdict.family_alpha_value = fam
        gates.append(Gate(
            "stream",
            f"p \u2264 {fam:.4f} (one spurious watch every {1.0 / WATCH_LINE_BUDGET:.0f} clean "
            f"{'lines' if not pocket else 'levels'}, across {family_tests_for} "
            f"tests on this {'line' if not pocket else 'level'})",
            f"p = {p:.4f}", p <= fam))
    return verdict


def apply_gates(findings: list, *, alpha: float, line_expected=None,
                line_claims=None) -> list[Materiality]:
    line_expected = line_expected or {}
    line_claims = line_claims or {}
    family: dict = {}
    for f in findings:
        if graded_p(f) is not None and not is_pocket(f):
            family[str(f.measure)] = family.get(str(f.measure), 0) + 1
    verdicts: list[Materiality] = []
    for f in findings:
        if f.severity not in ("material", "watch"):
            continue
        verdict = assess(f, alpha=alpha, family_tests=family.get(str(f.measure), 1),
                         line_expected=line_expected.get(str(f.measure)),
                         line_claims=line_claims.get(str(f.measure)))
        verdicts.append(verdict)
        if verdict.passes:
            f.statistics.update(verdict.statistics())
            continue
        f.statistics["withheld_from"] = str(f.severity)
        f.statistics.update(verdict.statistics())
        f.severity = "info"
    return verdicts
