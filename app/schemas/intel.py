"""Pydantic schemas for the review / approval / brief / alert tables."""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import (
    AlertStatus,
    AlertType,
    ApprovalAction,
    BriefStatus,
    CheckField,
    CheckResult,
)

ISSUE_NO_RE = re.compile(r"^[0-9]{4}-W(0[1-9]|[1-4][0-9]|5[0-3])$")


class IntelCheckItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: uuid.UUID
    field: CheckField
    highlighted_text: str = Field(min_length=1)
    source_sentence_idx: int = Field(ge=0)
    source_sentence: str = Field(min_length=1)
    result: CheckResult = CheckResult.PENDING
    checked_by: uuid.UUID | None = None
    checked_at: datetime | None = None


class IntelApprovalCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: uuid.UUID | None = None
    brief_id: uuid.UUID | None = None
    action: ApprovalAction
    approver_id: uuid.UUID
    comment: str | None = None

    @model_validator(mode="after")
    def exactly_one_target(self) -> "IntelApprovalCreate":
        if (self.item_id is None) == (self.brief_id is None):
            raise ValueError("APPROVAL_TARGET_INVALID")
        return self


class IntelBriefCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    issue_no: str
    week_start: date
    status: BriefStatus = BriefStatus.DRAFT
    compiled_at: datetime | None = None
    approved_by: uuid.UUID | None = None
    approved_at: datetime | None = None

    @field_validator("issue_no")
    @classmethod
    def normalise_issue_no(cls, value: str) -> str:
        value = value.strip().upper()
        if not ISSUE_NO_RE.fullmatch(value):
            raise ValueError("ISSUE_NO_FORMAT_INVALID")
        return value


class IntelBriefItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    brief_id: uuid.UUID
    item_id: uuid.UUID
    section: str = Field(min_length=1, max_length=64)
    sort_order: int


class IntelAlertCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: uuid.UUID
    manager_id: uuid.UUID
    alert_type: AlertType = AlertType.SAME_DAY_HIGH_RELEVANCE
    status: AlertStatus = AlertStatus.PENDING
    delivered_at: datetime | None = None

    @model_validator(mode="after")
    def delivered_requires_timestamp(self) -> "IntelAlertCreate":
        if self.status in (AlertStatus.DELIVERED, AlertStatus.READ) and self.delivered_at is None:
            raise ValueError("DELIVERED_AT_REQUIRED")
        return self
