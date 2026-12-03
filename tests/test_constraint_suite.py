"""14 项约束回归，全部在真实 PostgreSQL 16 上执行。

覆盖 3 条编号验收标准中的约束行为，以及 11 条扩展用例：跨组织、软删后
软删后释放、期号格式、四格审批输入、外键与 CHECK 区分、编排唯一性、统一字段、
六组枚举与提醒送达时间。
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.errors import translate_integrity_error
from app.models.intel import (
    IntelAlert,
    IntelApproval,
    IntelBrief,
    IntelBriefItem,
    IntelCheckItem,
)

ORG_A = uuid.UUID("11111111-1111-4111-8111-111111111111")
ORG_B = uuid.UUID("22222222-2222-4222-8222-222222222222")
ITEM_ID = uuid.UUID("33333333-3333-4333-8333-333333333333")
MANAGER_ID = uuid.UUID("44444444-4444-4444-8444-444444444444")
APPROVER_ID = uuid.UUID("55555555-5555-4555-8555-555555555555")


def make_brief(session, **overrides):
    values = {
        "org_id": ORG_A,
        "issue_no": "2026-W45",
        "week_start": date(2026, 11, 2),
        "status": "draft",
    }
    values.update(overrides)
    brief = IntelBrief(**values)
    session.add(brief)
    session.flush()
    return brief


def make_check_item(session, **overrides):
    values = {
        "org_id": ORG_A,
        "item_id": ITEM_ID,
        "field": "summary_number",
        "highlighted_text": "1,234",
        "source_sentence_idx": 3,
        "source_sentence": "The fictional figure is 1,234 units.",
        "result": "pending",
    }
    values.update(overrides)
    row = IntelCheckItem(**values)
    session.add(row)
    session.flush()
    return row


def expect_error(session, code: str):
    with pytest.raises(IntegrityError) as raised:
        session.flush()
    translated = translate_integrity_error(raised.value)
    sqlstate = getattr(raised.value.orig, "sqlstate", None)
    session.rollback()

    # Database-observable judgement: unique violations are 23505, CHECK
    # violations are 23514, and foreign-key violations are 23503.  HTTP status
    # codes are only an application mapping and are not asserted here.
    if code in {"ISSUE_NO_DUPLICATE", "BRIEF_ITEM_DUPLICATE"}:
        expected_sqlstate = "23505"
    elif code == "BRIEF_NOT_FOUND":
        expected_sqlstate = "23503"
    else:
        expected_sqlstate = "23514"
    assert sqlstate == expected_sqlstate, (code, sqlstate, expected_sqlstate)
    assert translated.code == code, translated
    return translated


def test_single_revision_and_expected_constraints_in_catalog(session):
    """标准 1 的目录侧：单 revision，关键约束真实存在于 pg_catalog。"""

    revisions = session.execute(text("select version_num from alembic_version")).scalars().all()
    assert len(revisions) == 1

    constraints = set(
        session.execute(
            text(
                "select conname from pg_constraint "
                "where conrelid::regclass::text in "
                "('intel_briefs','intel_approvals','intel_brief_items','intel_check_items','intel_alerts')"
            )
        ).scalars()
    )
    expected = {
        "ck_intel_approvals_exactly_one_target",
        "ck_intel_briefs_issue_no_format",
        "fk_intel_approvals_brief_id_intel_briefs",
    }
    assert expected.issubset(constraints), expected - constraints

    indexes = dict(
        session.execute(
            text(
                "select indexname, indexdef from pg_indexes "
                "where schemaname = 'public' and indexname like 'uq_intel_%'"
            )
        ).all()
    )
    unique_indexes = {
        "uq_intel_briefs_org_issue_no_active",
        "uq_intel_brief_items_brief_item_active",
    }
    assert unique_indexes.issubset(indexes), unique_indexes - set(indexes)
    for name in unique_indexes:
        assert "deleted_at IS NULL" in indexes[name], (name, indexes[name])


def test_duplicate_issue_no_in_same_org_rejected(session):
    """标准 2：同一 org 内重复的 issue_no 被拒绝。"""

    make_brief(session, issue_no="2026-W45")
    session.commit()

    session.add(
        IntelBrief(org_id=ORG_A, issue_no="2026-W45", week_start=date(2026, 11, 2), status="draft")
    )
    translated = expect_error(session, "ISSUE_NO_DUPLICATE")
    assert translated.status_code == 409


def test_same_issue_no_in_different_org_allowed(session):
    make_brief(session, org_id=ORG_A, issue_no="2026-W45")
    make_brief(session, org_id=ORG_B, issue_no="2026-W45")
    session.commit()
    assert session.scalar(select(func.count()).select_from(IntelBrief)) == 2


def test_issue_no_reusable_after_soft_delete(session):
    """部分唯一索引：软删后释放期号，可重新使用。"""

    brief = make_brief(session, issue_no="2026-W45")
    session.commit()
    brief.deleted_at = func.now()
    session.commit()

    replacement = IntelBrief(
        org_id=ORG_A, issue_no="2026-W45", week_start=date(2026, 11, 9), status="draft"
    )
    session.add(replacement)
    session.commit()

    active = session.scalars(IntelBrief.active()).all()
    assert [row.issue_no for row in active] == ["2026-W45"]
    assert session.scalar(select(func.count()).select_from(IntelBrief)) == 2


def test_issue_no_invalid_format_rejected(session):
    for issue_no in ("2026-w45", "2026-W00", "2026-W54", "2026W45", "2026-W4"):
        session.add(
            IntelBrief(org_id=ORG_A, issue_no=issue_no, week_start=date(2026, 11, 2), status="draft")
        )
        translated = expect_error(session, "ISSUE_NO_FORMAT_INVALID")
        assert translated.status_code == 422


def test_both_targets_rejected(session):
    """标准 3：item_id 与 brief_id 同时填写时写入失败。"""

    brief = make_brief(session)
    session.commit()

    session.add(
        IntelApproval(
            org_id=ORG_A,
            item_id=ITEM_ID,
            brief_id=brief.id,
            action="approve",
            approver_id=APPROVER_ID,
        )
    )
    translated = expect_error(session, "APPROVAL_TARGET_INVALID")
    assert translated.status_code == 422


def test_no_target_rejected(session):
    session.add(
        IntelApproval(org_id=ORG_A, action="approve", approver_id=APPROVER_ID)
    )
    expect_error(session, "APPROVAL_TARGET_INVALID")


def test_item_only_target_ok(session):
    session.add(
        IntelApproval(
            org_id=ORG_A,
            item_id=ITEM_ID,
            action="approve",
            approver_id=APPROVER_ID,
            comment="Fictional approval.",
        )
    )
    session.commit()
    assert session.scalar(select(func.count()).select_from(IntelApproval)) == 1


def test_brief_only_target_ok(session):
    brief = make_brief(session)
    session.commit()
    session.add(
        IntelApproval(
            org_id=ORG_A,
            brief_id=brief.id,
            action="reject",
            approver_id=APPROVER_ID,
            comment="Fictional rejection.",
        )
    )
    session.commit()
    assert session.scalar(select(func.count()).select_from(IntelApproval)) == 1


def test_missing_brief_hits_foreign_key_not_check(session):
    session.add(
        IntelApproval(
            org_id=ORG_A,
            brief_id=uuid.uuid4(),
            action="approve",
            approver_id=APPROVER_ID,
        )
    )
    translated = expect_error(session, "BRIEF_NOT_FOUND")
    assert translated.code != "APPROVAL_TARGET_INVALID"


def test_brief_item_pair_unique(session):
    brief = make_brief(session)
    session.commit()
    session.add(
        IntelBriefItem(
            org_id=ORG_A, brief_id=brief.id, item_id=ITEM_ID, section="policy", sort_order=1
        )
    )
    session.commit()

    session.add(
        IntelBriefItem(
            org_id=ORG_A, brief_id=brief.id, item_id=ITEM_ID, section="policy", sort_order=2
        )
    )
    translated = expect_error(session, "BRIEF_ITEM_DUPLICATE")
    assert translated.status_code == 409


def test_brief_item_sort_order_does_not_weaken_uniqueness(session):
    brief = make_brief(session)
    session.commit()
    session.add(
        IntelBriefItem(
            org_id=ORG_A, brief_id=brief.id, item_id=ITEM_ID, section="industry", sort_order=10
        )
    )
    session.commit()

    for sort_order in (0, 11, 999):
        session.add(
            IntelBriefItem(
                org_id=ORG_A,
                brief_id=brief.id,
                item_id=ITEM_ID,
                section="industry",
                sort_order=sort_order,
            )
        )
        expect_error(session, "BRIEF_ITEM_DUPLICATE")


def test_unified_columns_and_soft_delete_filter(session):
    expected = {
        "id",
        "org_id",
        "site_id",
        "created_at",
        "created_by",
        "updated_at",
        "deleted_at",
    }
    for model in (IntelCheckItem, IntelApproval, IntelBrief, IntelBriefItem, IntelAlert):
        assert expected.issubset(set(model.__table__.columns.keys()))

    first = make_brief(session, issue_no="2026-W45")
    make_brief(session, issue_no="2026-W46", week_start=date(2026, 11, 9))
    session.commit()

    assert len(session.scalars(IntelBrief.active()).all()) == 2
    first.deleted_at = func.now()
    session.commit()
    active = session.scalars(IntelBrief.active()).all()
    assert [row.issue_no for row in active] == ["2026-W46"]


def test_six_enum_groups_and_delivered_at_rejected(session):
    brief = make_brief(session)
    session.commit()

    cases = [
        (IntelCheckItem, dict(item_id=ITEM_ID, field="BAD", highlighted_text="x",
                              source_sentence_idx=0, source_sentence="x"), "CHECK_FIELD_INVALID"),
        (IntelCheckItem, dict(item_id=ITEM_ID, field="deadline", highlighted_text="x",
                              source_sentence_idx=0, source_sentence="x", result="BAD"),
         "CHECK_RESULT_INVALID"),
        (IntelApproval, dict(item_id=ITEM_ID, action="BAD", approver_id=APPROVER_ID),
         "APPROVAL_ACTION_INVALID"),
        (IntelBrief, dict(issue_no="2026-W47", week_start=date(2026, 11, 16), status="BAD"),
         "BRIEF_STATUS_INVALID"),
        (IntelAlert, dict(item_id=ITEM_ID, manager_id=MANAGER_ID, alert_type="BAD"),
         "ALERT_TYPE_INVALID"),
        (IntelAlert, dict(item_id=ITEM_ID, manager_id=MANAGER_ID,
                          alert_type="same_day_high_relevance", status="BAD"),
         "ALERT_STATUS_INVALID"),
    ]
    for model, values, code in cases:
        session.add(model(org_id=ORG_A, **values))
        expect_error(session, code)

    session.add(
        IntelAlert(
            org_id=ORG_A,
            item_id=ITEM_ID,
            manager_id=MANAGER_ID,
            alert_type="same_day_high_relevance",
            status="delivered",
            delivered_at=None,
        )
    )
    expect_error(session, "DELIVERED_AT_REQUIRED")

    session.add(
        IntelAlert(
            org_id=ORG_A,
            item_id=ITEM_ID,
            manager_id=MANAGER_ID,
            alert_type="same_day_high_relevance",
            status="delivered",
            delivered_at=datetime.now(timezone.utc),
        )
    )
    session.commit()
    assert session.scalar(select(func.count()).select_from(IntelAlert)) == 1
