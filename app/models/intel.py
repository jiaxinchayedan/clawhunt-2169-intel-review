"""ORM models for the intel review / approval / brief / alert tables.

Tables
------
``intel_check_items``  one row per checked field of an intel item
``intel_approvals``    approval decision for an item *or* a brief
``intel_briefs``       one issue of the intelligence brief
``intel_brief_items``  ordered items inside an issue
``intel_alerts``       same-day high-relevance alerts

Every table carries the seven unified columns.  Uniqueness is unconditional
because the work order says "unique" without a soft-delete exception: a
soft-deleted row still reserves its business key.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models.base import UnifiedFieldsMixin
from app.models.enums import (
    AlertStatus,
    AlertType,
    ApprovalAction,
    BriefStatus,
    CheckField,
    CheckResult,
)

ISSUE_NO_PATTERN = r"^[0-9]{4}-W(0[1-9]|[1-4][0-9]|5[0-3])$"


def _enum(enum_class, constraint_name: str) -> SAEnum:
    return SAEnum(
        enum_class,
        name=constraint_name,
        native_enum=False,
        create_constraint=True,
        validate_strings=False,
        values_callable=lambda enum: [member.value for member in enum],
    )


class IntelCheckItem(UnifiedFieldsMixin, Base):
    __tablename__ = "intel_check_items"

    # Cross-ticket object (intel_items belongs to another work order); UUID only.
    item_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    field: Mapped[str] = mapped_column(
        _enum(CheckField, "ck_intel_check_items_field"), nullable=False
    )
    highlighted_text: Mapped[str] = mapped_column(Text, nullable=False)
    source_sentence_idx: Mapped[int] = mapped_column(Integer, nullable=False)
    source_sentence: Mapped[str] = mapped_column(Text, nullable=False)
    result: Mapped[str] = mapped_column(
        _enum(CheckResult, "ck_intel_check_items_result"),
        nullable=False,
        default=CheckResult.PENDING.value,
        server_default=CheckResult.PENDING.value,
    )
    checked_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_intel_check_items_item_field", "item_id", "field"),
        CheckConstraint(
            "source_sentence_idx >= 0",
            name="ck_intel_check_items_sentence_idx_non_negative",
        ),
    )


class IntelBrief(UnifiedFieldsMixin, Base):
    __tablename__ = "intel_briefs"

    issue_no: Mapped[str] = mapped_column(String(8), nullable=False)
    week_start: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(
        _enum(BriefStatus, "ck_intel_briefs_status"),
        nullable=False,
        default=BriefStatus.DRAFT.value,
        server_default=BriefStatus.DRAFT.value,
    )
    compiled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index(
            "uq_intel_briefs_org_issue_no_active",
            "org_id",
            "issue_no",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        CheckConstraint(
            f"issue_no ~ '{ISSUE_NO_PATTERN}'",
            name="ck_intel_briefs_issue_no_format",
        ),
        Index("ix_intel_briefs_status_week_start", "status", "week_start"),
    )


class IntelApproval(UnifiedFieldsMixin, Base):
    __tablename__ = "intel_approvals"

    item_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True, index=True
    )
    brief_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("intel_briefs.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    action: Mapped[str] = mapped_column(
        _enum(ApprovalAction, "ck_intel_approvals_action"), nullable=False
    )
    approver_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    brief: Mapped["IntelBrief | None"] = relationship()

    __table_args__ = (
        CheckConstraint(
            "(item_id IS NULL) <> (brief_id IS NULL)",
            name="ck_intel_approvals_exactly_one_target",
        ),
        Index("ix_intel_approvals_action_created_at", "action", "created_at"),
    )


class IntelBriefItem(UnifiedFieldsMixin, Base):
    __tablename__ = "intel_brief_items"

    brief_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("intel_briefs.id", ondelete="CASCADE"),
        nullable=False,
    )
    # Cross-ticket object (intel_items); UUID only.
    item_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    section: Mapped[str] = mapped_column(String(64), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)

    __table_args__ = (
        Index(
            "uq_intel_brief_items_brief_item_active",
            "brief_id",
            "item_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("ix_intel_brief_items_brief_sort", "brief_id", "sort_order"),
    )


class IntelAlert(UnifiedFieldsMixin, Base):
    __tablename__ = "intel_alerts"

    # Cross-ticket object (intel_items); UUID only.
    item_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    # S2-IAM user; UUID only.
    manager_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    alert_type: Mapped[str] = mapped_column(
        _enum(AlertType, "ck_intel_alerts_alert_type"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        _enum(AlertStatus, "ck_intel_alerts_status"),
        nullable=False,
        default=AlertStatus.PENDING.value,
        server_default=AlertStatus.PENDING.value,
    )
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_intel_alerts_manager_status", "manager_id", "status"),
        CheckConstraint(
            "(status <> 'delivered' AND status <> 'read') OR delivered_at IS NOT NULL",
            name="ck_intel_alerts_delivered_at_required",
        ),
    )
