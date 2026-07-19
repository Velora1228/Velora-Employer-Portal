"""Outcome-label generation — immutable, versioned, point-in-time.

``generate(as_of)`` recomputes delinquency (using the active label definition's
threshold, so the two agree by construction) and derives a good/bad/indeterminate/
censored outcome for every *funded* advance, appending an immutable snapshot only
when the outcome changes. Labels evolve as advances mature; the full history is
retained and every label carries its definition version + evidence, so training is
reproducible and any label is explainable.

Only funded advances (approved / modified) have repayment outcomes; rejected
requests carry no label — a documented selection-bias limitation (reject inference
is out of M6 scope). ``censored`` labels are kept but excluded from training.
"""
import dataclasses
import datetime
import decimal
import uuid
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from App.Core.context import Principal
from App.Core.enums import (
    AuditAction,
    HumanDecision,
    LabelOutcome,
    ObligationType,
)
from App.Core.errors import NotFoundError, ValidationError
from App.Core.label_defaults import DEFAULT_LABEL_DEFINITION
from App.Db.models import (
    AdvanceDelinquency,
    FinancialObligation,
    LabelDefinition,
    OutcomeLabel,
    Recommendation,
)
from App.Services import audit_service, delinquency_service

_ZERO = decimal.Decimal("0")


@dataclasses.dataclass
class GenerateSummary:
    as_of: datetime.date
    definition_version: int
    evaluated: int
    labeled: int  # new immutable snapshots written
    by_outcome: Dict[str, int]


@dataclasses.dataclass
class CoverageReport:
    as_of: datetime.date
    definition_version: int
    good: int
    bad: int
    indeterminate: int
    censored: int

    @property
    def mature(self) -> int:
        return self.good + self.bad + self.indeterminate

    @property
    def trainable(self) -> int:
        return self.good + self.bad


# ---- definitions ------------------------------------------------------------
def active_definition(db: Session) -> LabelDefinition:
    d = db.execute(
        select(LabelDefinition).where(LabelDefinition.is_active.is_(True))
    ).scalar_one_or_none()
    if d is None:
        raise NotFoundError("no active label definition")
    return d


def get_definition(db: Session, version: Optional[int]) -> LabelDefinition:
    if version is None:
        return active_definition(db)
    d = db.execute(
        select(LabelDefinition).where(LabelDefinition.version == version)
    ).scalar_one_or_none()
    if d is None:
        raise NotFoundError("label definition v%s not found" % version)
    return d


def list_definitions(db: Session) -> List[LabelDefinition]:
    return list(db.execute(
        select(LabelDefinition).order_by(LabelDefinition.version.desc())
    ).scalars().all())


def publish_definition(
    db: Session, principal: Principal, config: dict, notes: Optional[str] = None,
) -> LabelDefinition:
    """Publish a new active label definition, retiring the incumbent. Partial
    configs are merged onto the seeded default so a publish can tune one field."""
    if not isinstance(config, dict):
        raise ValidationError("config must be an object")
    merged = {**DEFAULT_LABEL_DEFINITION, **config}
    if int(merged.get("default_dpd_threshold", 0)) < 1:
        raise ValidationError("default_dpd_threshold must be >= 1")

    current = db.execute(
        select(LabelDefinition).where(LabelDefinition.is_active.is_(True))
    ).scalar_one_or_none()
    max_version = db.execute(select(LabelDefinition.version)
                             .order_by(LabelDefinition.version.desc())).scalars().first() or 0
    if current is not None:
        current.is_active = False
        db.flush()  # free the single-active slot before claiming it

    definition = LabelDefinition(
        version=int(max_version) + 1, is_active=True, config_json=merged,
        notes=notes, created_by=principal.user_id,
    )
    db.add(definition)
    db.flush()
    audit_service.record_event(
        db, company_id=principal.company_id, actor_user_id=principal.user_id,
        action=AuditAction.POLICY_CHANGE, entity_type="label_definition",
        entity_id=definition.id,
        detail={"event": "label_definition_published", "version": definition.version},
    )
    return definition


# ---- generation -------------------------------------------------------------
def _months_between(start: datetime.date, end: datetime.date) -> int:
    months = (end.year - start.year) * 12 + (end.month - start.month)
    if end.day < start.day:
        months -= 1
    return max(0, months)


def _recovery_ratio(rec: Recommendation, ob: FinancialObligation) -> Optional[decimal.Decimal]:
    principal = decimal.Decimal(str(rec.final_amount)) if rec.final_amount else _ZERO
    if principal <= 0:
        return None
    outstanding = (decimal.Decimal(str(ob.outstanding_balance))
                   if ob.outstanding_balance is not None else _ZERO)
    ratio = (principal - outstanding) / principal
    return max(_ZERO, min(decimal.Decimal("1"), ratio)).quantize(decimal.Decimal("0.0001"))


@dataclasses.dataclass
class _Derived:
    outcome: LabelOutcome
    is_mature: bool
    matured_at: Optional[datetime.date]
    reason: str


def _derive(rec, dq: AdvanceDelinquency, cfg: dict, as_of: datetime.date) -> _Derived:
    from App.Core.enums import DelinquencyState

    threshold = int(cfg.get("default_dpd_threshold", 90))
    maturation = int(cfg.get("maturation_months", 6))
    write_off_bad = bool(cfg.get("write_off_is_bad", True))

    if dq.delinquency_state == DelinquencyState.WRITTEN_OFF:
        return _Derived(
            LabelOutcome.BAD if write_off_bad else LabelOutcome.INDETERMINATE,
            True, dq.settled_at or as_of, "written off")
    if dq.ever_defaulted:
        return _Derived(LabelOutcome.BAD, True, dq.entered_default_at or as_of,
                        "defaulted: worst DPD %d >= %d" % (dq.worst_dpd, threshold))
    if dq.delinquency_state == DelinquencyState.SETTLED:
        return _Derived(LabelOutcome.GOOD, True, dq.settled_at or as_of,
                        "settled in full without default")

    decided = rec.human_decision_at.date() if rec.human_decision_at else as_of
    if _months_between(decided, as_of) >= maturation:
        return _Derived(LabelOutcome.INDETERMINATE, True, as_of,
                        "matured (%d mo) but still open, no default" % maturation)
    return _Derived(LabelOutcome.CENSORED, False, None, "not yet mature")


def _funded_obligations(db, company_id) -> List[FinancialObligation]:
    stmt = select(FinancialObligation).where(
        FinancialObligation.obligation_type == ObligationType.PRIOR_ADVANCE)
    if company_id is not None:
        stmt = stmt.where(FinancialObligation.company_id == company_id)
    return list(db.execute(stmt).scalars().all())


def _latest_labels(db, rec_ids, definition_id) -> Dict[uuid.UUID, OutcomeLabel]:
    if not rec_ids:
        return {}
    rows = db.execute(
        select(OutcomeLabel).where(
            OutcomeLabel.recommendation_id.in_(rec_ids),
            OutcomeLabel.label_definition_id == definition_id,
        ).order_by(OutcomeLabel.created_at, OutcomeLabel.id)
    ).scalars().all()
    latest: Dict[uuid.UUID, OutcomeLabel] = {}
    for r in rows:  # ascending order -> last write wins
        latest[r.recommendation_id] = r
    return latest


def generate(
    db: Session, as_of: datetime.date, *,
    definition_version: Optional[int] = None,
    company_id: Optional[uuid.UUID] = None,
) -> GenerateSummary:
    """Generate/refresh labels for all funded advances in scope as of ``as_of``."""
    definition = get_definition(db, definition_version)
    cfg = definition.config_json
    threshold = int(cfg.get("default_dpd_threshold", 90))

    # Delinquency must reflect this as_of + this definition's threshold.
    delinquency_service.recompute(db, as_of, company_id=company_id, dpd_threshold=threshold)

    obligations = _funded_obligations(db, company_id)
    ob_by_rec = {o.source_recommendation_id: o for o in obligations
                 if o.source_recommendation_id is not None}
    rec_ids = list(ob_by_rec.keys())
    recs = {r.id: r for r in db.execute(
        select(Recommendation).where(Recommendation.id.in_(rec_ids))
    ).scalars().all()} if rec_ids else {}
    dqs = {d.recommendation_id: d for d in db.execute(
        select(AdvanceDelinquency).where(AdvanceDelinquency.recommendation_id.in_(rec_ids))
    ).scalars().all()} if rec_ids else {}
    latest = _latest_labels(db, rec_ids, definition.id)

    evaluated = labeled = 0
    by_outcome: Dict[str, int] = {}
    for rec_id, ob in ob_by_rec.items():
        rec = recs.get(rec_id)
        dq = dqs.get(rec_id)
        if rec is None or dq is None:
            continue
        if rec.human_decision not in (HumanDecision.APPROVED, HumanDecision.MODIFIED):
            continue  # funded advances only (defensive; obligation implies funded)
        evaluated += 1
        d = _derive(rec, dq, cfg, as_of)
        by_outcome[d.outcome.value] = by_outcome.get(d.outcome.value, 0) + 1

        prev = latest.get(rec_id)
        if prev is not None and prev.outcome == d.outcome and prev.is_mature == d.is_mature:
            continue  # unchanged -> no new immutable snapshot

        db.add(OutcomeLabel(
            company_id=ob.company_id, recommendation_id=rec_id,
            label_definition_id=definition.id, label_definition_version=definition.version,
            outcome=d.outcome, is_mature=d.is_mature, as_of=as_of, matured_at=d.matured_at,
            observed_dpd=dq.worst_dpd, recovery_ratio=_recovery_ratio(rec, ob),
            reason=d.reason,
            provenance_json={
                "delinquency_state": dq.delinquency_state.value,
                "worst_dpd": dq.worst_dpd, "ever_defaulted": dq.ever_defaulted,
                "outstanding": str(dq.outstanding_amount) if dq.outstanding_amount else None,
                "decided_at": rec.human_decision_at.isoformat() if rec.human_decision_at else None,
                "definition_version": definition.version,
            },
        ))
        labeled += 1

    db.flush()
    return GenerateSummary(as_of=as_of, definition_version=definition.version,
                           evaluated=evaluated, labeled=labeled, by_outcome=by_outcome)


# ---- reads ------------------------------------------------------------------
def history(db: Session, recommendation_id: uuid.UUID) -> List[OutcomeLabel]:
    return list(db.execute(
        select(OutcomeLabel).where(OutcomeLabel.recommendation_id == recommendation_id)
        .order_by(OutcomeLabel.created_at, OutcomeLabel.id)
    ).scalars().all())


def latest_mature_labels(
    db: Session, *, definition_version: Optional[int] = None,
    company_id: Optional[uuid.UUID] = None,
) -> Dict[uuid.UUID, OutcomeLabel]:
    """The latest mature (good/bad) label per recommendation — the training view."""
    definition = get_definition(db, definition_version)
    stmt = select(OutcomeLabel).where(
        OutcomeLabel.label_definition_id == definition.id,
        OutcomeLabel.is_mature.is_(True),
        OutcomeLabel.outcome.in_([LabelOutcome.GOOD, LabelOutcome.BAD]),
    )
    if company_id is not None:
        stmt = stmt.where(OutcomeLabel.company_id == company_id)
    rows = db.execute(stmt.order_by(OutcomeLabel.created_at, OutcomeLabel.id)).scalars().all()
    latest: Dict[uuid.UUID, OutcomeLabel] = {}
    for r in rows:
        latest[r.recommendation_id] = r
    return latest


def coverage(
    db: Session, as_of: datetime.date, *,
    definition_version: Optional[int] = None,
    company_id: Optional[uuid.UUID] = None,
) -> CoverageReport:
    """Latest-label counts by outcome (for the training gate + a maturity view)."""
    definition = get_definition(db, definition_version)
    stmt = select(OutcomeLabel).where(OutcomeLabel.label_definition_id == definition.id)
    if company_id is not None:
        stmt = stmt.where(OutcomeLabel.company_id == company_id)
    rows = db.execute(stmt.order_by(OutcomeLabel.created_at, OutcomeLabel.id)).scalars().all()
    latest: Dict[uuid.UUID, OutcomeLabel] = {}
    for r in rows:
        latest[r.recommendation_id] = r
    counts = {o: 0 for o in ("good", "bad", "indeterminate", "censored")}
    for lbl in latest.values():
        counts[lbl.outcome.value] += 1
    return CoverageReport(as_of=as_of, definition_version=definition.version, **counts)
