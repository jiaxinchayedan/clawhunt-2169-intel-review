"""标准 1：升级 / 降级可逆与 alembic check 零漂移。"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import psycopg
import pytest
from sqlalchemy import create_engine, inspect

REPO_ROOT = Path(__file__).resolve().parents[1]

EXPECTED_TABLES = {
    "intel_check_items",
    "intel_approvals",
    "intel_briefs",
    "intel_brief_items",
    "intel_alerts",
}


def _url() -> str:
    url = os.environ.get("MIGRATION_DATABASE_URL", "").strip()
    if not url:
        raise pytest.UsageError("MIGRATION_DATABASE_URL is not set")
    return url


def _run_alembic(*args: str) -> subprocess.CompletedProcess:
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=REPO_ROOT,
        env={**os.environ, "DATABASE_URL": _url()},
        capture_output=True,
        text=True,
    )
    print(f"$ alembic {' '.join(args)}")
    print(result.stdout)
    print(result.stderr)
    return result


def _reset_schema() -> None:
    dsn = _url().replace("postgresql+psycopg://", "postgresql://")
    with psycopg.connect(dsn, autocommit=True) as connection:
        connection.execute("DROP SCHEMA IF EXISTS public CASCADE")
        connection.execute("CREATE SCHEMA public")


def _intel_tables() -> set[str]:
    engine = create_engine(_url())
    try:
        return {
            name
            for name in inspect(engine).get_table_names()
            if name.startswith("intel_")
        }
    finally:
        engine.dispose()


def test_upgrade_downgrade_upgrade_then_check():
    _reset_schema()
    dsn = _url().replace("postgresql+psycopg://", "postgresql://")
    with psycopg.connect(dsn, autocommit=True) as connection:
        connection.execute("CREATE TABLE unrelated_probe (id integer PRIMARY KEY)")

    assert _run_alembic("upgrade", "head").returncode == 0
    assert _intel_tables() == EXPECTED_TABLES

    downgrade = _run_alembic("downgrade", "base")
    assert downgrade.returncode == 0, downgrade.stderr
    assert _intel_tables() == set()

    engine = create_engine(_url())
    try:
        assert "unrelated_probe" in inspect(engine).get_table_names()
    finally:
        engine.dispose()

    assert _run_alembic("upgrade", "head").returncode == 0

    check = _run_alembic("check")
    combined = check.stdout + check.stderr
    assert check.returncode == 0, combined
    assert "No new upgrade operations detected" in combined

    _reset_schema()
