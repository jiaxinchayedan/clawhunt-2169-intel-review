"""Shared pytest fixtures (PostgreSQL 16 only)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[1]

TABLES_IN_TRUNCATE_ORDER = (
    "intel_brief_items",
    "intel_approvals",
    "intel_alerts",
    "intel_check_items",
    "intel_briefs",
)


def _database_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL", "").strip()
    if not url:
        raise pytest.UsageError(
            "TEST_DATABASE_URL is not set; point it at a disposable PostgreSQL 16 database"
        )
    return url


@pytest.fixture(scope="session")
def engine():
    url = _database_url()
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=REPO_ROOT,
        env={**os.environ, "DATABASE_URL": url},
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            "alembic upgrade head failed before tests:\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    eng = create_engine(url, pool_pre_ping=True)
    yield eng
    eng.dispose()


@pytest.fixture()
def session(engine):
    with Session(engine) as sess:
        yield sess
    with engine.begin() as connection:
        connection.execute(
            text(f"TRUNCATE TABLE {', '.join(TABLES_IN_TRUNCATE_ORDER)} RESTART IDENTITY CASCADE")
        )
