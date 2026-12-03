"""Hard requirement: cross-ticket dependencies use stubs and are documented."""

from __future__ import annotations

import uuid
from pathlib import Path

from app.models.intel import IntelAlert, IntelApproval, IntelBrief, IntelBriefItem, IntelCheckItem
from app.stubs import (
    INTEGRATION_POINTS,
    IntelItemRef,
    StubIntelItemGateway,
    StubUserGateway,
    UserRef,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_stub_contracts_documented():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    table_columns = {
        "intel_check_items": set(IntelCheckItem.__table__.columns.keys()),
        "intel_brief_items": set(IntelBriefItem.__table__.columns.keys()),
        "intel_alerts": set(IntelAlert.__table__.columns.keys()),
        "intel_approvals": set(IntelApproval.__table__.columns.keys()),
        "intel_briefs": set(IntelBrief.__table__.columns.keys()),
    }

    for dotted, target in INTEGRATION_POINTS.items():
        table, column = dotted.split(".")
        assert column in table_columns[table], dotted
        assert dotted in readme, f"{dotted} missing from README"
        assert target in readme, f"{target} missing from README"

    assert "本单信息仅用于完成本单" in readme


def test_stub_gateways_are_deterministic():
    item_id = uuid.uuid4()
    user_id = uuid.uuid4()
    items = StubIntelItemGateway(items={item_id: IntelItemRef(item_id, uuid.uuid4())})
    users = StubUserGateway(users={user_id: UserRef(user_id, uuid.uuid4())})
    assert items.get_item(item_id) is not None
    assert items.get_item(uuid.uuid4()) is None
    assert users.get_user(user_id) is not None
