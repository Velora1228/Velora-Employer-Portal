"""Per-request model scores — the champion decision score plus any shadow
(challenger) scores, recorded for offline comparison. Tenant-scoped: a score is
about a recommendation within a company, so RLS confines it like its parent."""
import uuid
from typing import Optional

from sqlalchemy import ForeignKey, Numeric, String, Boolean
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from App.Db.base import Base, TenantScoped, Timestamps, UUIDPk


class ModelScore(UUIDPk, TenantScoped, Timestamps, Base):
    """One model's score for one request. ``role`` is 'champion' (the model that
    drove the decision) or 'shadow' (a challenger scored for comparison only, with
    no effect on the recommendation)."""

    __tablename__ = "model_scores"

    recommendation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recommendations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("salary_advance_requests.id", ondelete="CASCADE"), nullable=False
    )
    model_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("model_versions.id", ondelete="RESTRICT"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # champion | shadow
    probability_of_repayment: Mapped[Optional[float]] = mapped_column(Numeric(5, 4))
    risk_score: Mapped[Optional[float]] = mapped_column(Numeric(6, 4))
    confidence: Mapped[Optional[float]] = mapped_column(Numeric(5, 4))
    is_calibrated: Mapped[Optional[bool]] = mapped_column(Boolean)
    explanation_json: Mapped[Optional[dict]] = mapped_column(JSONB)
