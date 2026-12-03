"""Stubs for objects owned by other work orders.

The five tables in this delivery reference ``intel_items`` (S5-INTEL) and
S2-IAM users by UUID only.  No cross-ticket foreign key is created.  These
protocols let the review/approval flow be developed and tested before those
tickets land; the real gateway replaces the stub without changing callers.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class IntelItemRef:
    id: uuid.UUID
    org_id: uuid.UUID


@dataclass(frozen=True)
class UserRef:
    id: uuid.UUID
    org_id: uuid.UUID


class IntelItemGateway(Protocol):
    def get_item(self, item_id: uuid.UUID) -> IntelItemRef | None: ...


class UserGateway(Protocol):
    def get_user(self, user_id: uuid.UUID) -> UserRef | None: ...


@dataclass
class StubIntelItemGateway:
    """In-memory stand-in used by tests and local development."""

    items: dict[uuid.UUID, IntelItemRef] = field(default_factory=dict)

    def get_item(self, item_id: uuid.UUID) -> IntelItemRef | None:
        return self.items.get(item_id)


@dataclass
class StubUserGateway:
    users: dict[uuid.UUID, UserRef] = field(default_factory=dict)

    def get_user(self, user_id: uuid.UUID) -> UserRef | None:
        return self.users.get(user_id)


# Integration points documented in README.md (kept here so a rename is caught
# by tests/test_stubs.py):
INTEGRATION_POINTS: dict[str, str] = {
    "intel_check_items.item_id": "intel_items (S5-INTEL)",
    "intel_brief_items.item_id": "intel_items (S5-INTEL)",
    "intel_alerts.item_id": "intel_items (S5-INTEL)",
    "intel_alerts.manager_id": "S2-IAM users",
    "intel_approvals.approver_id": "S2-IAM users",
    "intel_briefs.approved_by": "S2-IAM users",
}
