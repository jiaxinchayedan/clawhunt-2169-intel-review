"""Translate database constraint violations into domain error codes."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError

CONSTRAINT_ERRORS: dict[str, tuple[str, int]] = {
    "ck_intel_approvals_exactly_one_target": ("APPROVAL_TARGET_INVALID", 422),
    "ck_intel_briefs_issue_no_format": ("ISSUE_NO_FORMAT_INVALID", 422),
    "ck_intel_briefs_status": ("BRIEF_STATUS_INVALID", 422),
    "ck_intel_check_items_field": ("CHECK_FIELD_INVALID", 422),
    "ck_intel_check_items_result": ("CHECK_RESULT_INVALID", 422),
    "ck_intel_approvals_action": ("APPROVAL_ACTION_INVALID", 422),
    "ck_intel_alerts_alert_type": ("ALERT_TYPE_INVALID", 422),
    "ck_intel_alerts_status": ("ALERT_STATUS_INVALID", 422),
    "ck_intel_alerts_delivered_at_required": ("DELIVERED_AT_REQUIRED", 422),
    "ck_intel_check_items_sentence_idx_non_negative": ("SENTENCE_IDX_INVALID", 422),
    "uq_intel_briefs_org_issue_no": ("ISSUE_NO_DUPLICATE", 409),
    "uq_intel_brief_items_brief_item": ("BRIEF_ITEM_DUPLICATE", 409),
    "fk_intel_approvals_brief_id_intel_briefs": ("BRIEF_NOT_FOUND", 422),
}

NOT_NULL_ERRORS: dict[str, tuple[str, int]] = {
    "issue_no": ("ISSUE_NO_REQUIRED", 422),
    "week_start": ("WEEK_START_REQUIRED", 422),
}


@dataclass(frozen=True)
class DomainConstraintError(Exception):
    code: str
    status_code: int
    constraint: str

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"{self.code} ({self.constraint})"


def translate_integrity_error(exc: IntegrityError) -> DomainConstraintError:
    message = str(getattr(exc, "orig", exc))
    for name, (code, status) in CONSTRAINT_ERRORS.items():
        if name in message:
            return DomainConstraintError(code=code, status_code=status, constraint=name)
    for column, (code, status) in NOT_NULL_ERRORS.items():
        if f'null value in column "{column}"' in message:
            return DomainConstraintError(
                code=code, status_code=status, constraint=f"not_null:{column}"
            )
    return DomainConstraintError(
        code="DATABASE_CONSTRAINT_VIOLATION", status_code=422, constraint="unknown"
    )
