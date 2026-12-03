#!/usr/bin/env python
"""Guard against third-party SDKs that send data outside the deployment.

The work order forbids any third-party SDK that transmits data abroad.  The
allowed dependency set is deliberately small: SQLAlchemy, Alembic, Pydantic,
psycopg and pytest.  This script fails if a known outbound-network package is
imported or pinned.

Usage::

    python scripts/scan_no_send.py
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

BLOCKED_MODULES = {
    "requests",
    "httpx",
    "aiohttp",
    "urllib3",
    "openai",
    "anthropic",
    "boto3",
    "botocore",
    "google",
    "azure",
    "sentry_sdk",
    "posthog",
    "mixpanel",
}

BLOCKED_REQUIREMENT_PREFIXES = tuple(f"{name}" for name in BLOCKED_MODULES)


def scan_python(path: Path) -> list[str]:
    hits: list[str] = []
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if root in BLOCKED_MODULES:
                    hits.append(f"{path.relative_to(REPO_ROOT)}: import {alias.name}")
        elif isinstance(node, ast.ImportFrom) and node.module:
            root = node.module.split(".")[0]
            if root in BLOCKED_MODULES:
                hits.append(f"{path.relative_to(REPO_ROOT)}: from {node.module} import ...")
    return hits


def main() -> int:
    hits: list[str] = []
    for directory in ("app", "scripts"):
        for path in (REPO_ROOT / directory).rglob("*.py"):
            if path.name == "scan_no_send.py":
                continue
            hits.extend(scan_python(path))

    requirements = (REPO_ROOT / "requirements.txt").read_text(encoding="utf-8")
    for line in requirements.splitlines():
        name = line.strip().lower()
        if not name or name.startswith("#"):
            continue
        for blocked in BLOCKED_REQUIREMENT_PREFIXES:
            if name.startswith(blocked):
                hits.append(f"requirements.txt: blocked dependency {line.strip()}")

    # psycopg is a database driver, not a telemetry SDK; it is explicitly allowed.
    for hit in hits:
        print(hit)
    print(f"outbound_calls={len(hits)}")
    return 0 if not hits else 1


if __name__ == "__main__":
    sys.exit(main())
