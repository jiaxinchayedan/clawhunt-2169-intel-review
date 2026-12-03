"""Pydantic schema checks for the review/approval flow."""

from __future__ import annotations

import uuid

import pytest
from pydantic import ValidationError

from app.schemas.intel import (
    IntelAlertCreate,
    IntelApprovalCreate,
    IntelBriefCreate,
    IntelCheckItemCreate,
)


def test_approval_exactly_one_target():
    with pytest.raises(ValidationError):
        IntelApprovalCreate(action="approve", approver_id=uuid.uuid4())
    with pytest.raises(ValidationError):
        IntelApprovalCreate(
            item_id=uuid.uuid4(),
            brief_id=uuid.uuid4(),
            action="approve",
            approver_id=uuid.uuid4(),
        )

    approval = IntelApprovalCreate(item_id=uuid.uuid4(), action="approve", approver_id=uuid.uuid4())
    assert approval.brief_id is None


def test_issue_no_is_normalised_and_validated():
    brief = IntelBriefCreate(issue_no="  2026-w45 ", week_start="2026-11-02")
    assert brief.issue_no == "2026-W45"

    for value in ("2026-W00", "2026-W54", "2026W45"):
        with pytest.raises(ValidationError):
            IntelBriefCreate(issue_no=value, week_start="2026-11-02")


def test_alert_delivered_requires_timestamp():
    with pytest.raises(ValidationError):
        IntelAlertCreate(
            item_id=uuid.uuid4(),
            manager_id=uuid.uuid4(),
            alert_type="same_day_high_relevance",
            status="delivered",
        )

    alert = IntelAlertCreate(item_id=uuid.uuid4(), manager_id=uuid.uuid4())
    assert alert.status.value == "pending"


def test_check_item_rejects_negative_sentence_index():
    with pytest.raises(ValidationError):
        IntelCheckItemCreate(
            item_id=uuid.uuid4(),
            field="summary_number",
            highlighted_text="1,234",
            source_sentence_idx=-1,
            source_sentence="x",
        )
