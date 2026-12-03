"""Enumerations for review, approval, brief and alert tables.

Six enumerated value groups are declared once here.  SQLAlchemy renders each
into a database CHECK constraint (``native_enum=False, create_constraint=True``)
and Pydantic validates the same objects, so ORM, API schema and migration share
one vocabulary.
"""

from __future__ import annotations

from enum import Enum


class CheckField(str, Enum):
    SUMMARY_NUMBER = "summary_number"
    SUMMARY_DATE = "summary_date"
    DEADLINE = "deadline"
    PUBLISHER = "publisher"
    PUBLISHED_AT = "published_at"
    CONDITION = "condition"


class CheckResult(str, Enum):
    PENDING = "pending"
    OK = "ok"
    WRONG = "wrong"
    FIXED = "fixed"


class ApprovalAction(str, Enum):
    APPROVE = "approve"
    REJECT = "reject"


class BriefStatus(str, Enum):
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    PUBLISHED = "published"
    WITHDRAWN = "withdrawn"


class AlertType(str, Enum):
    SAME_DAY_HIGH_RELEVANCE = "same_day_high_relevance"


class AlertStatus(str, Enum):
    PENDING = "pending"
    DELIVERED = "delivered"
    READ = "read"
