#!/usr/bin/env python
"""Scan deliverables for real-looking data and a configurable banned-word list.

Default checks:
- URLs must use example.com / example.org / example.net / example.test
- e-mail domains must be one of the same reserved domains
- no mainland mobile numbers, no 18-digit ID numbers
- no default banned words (the platform submitter handle is included)

A client-supplied banned-word list can be passed with ``--banned-file`` (one
word per line, UTF-8).  The default list stays active as well.

Usage::

    python scripts/scan_fictional.py
    python scripts/scan_fictional.py --banned-file client_banned_words.txt
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ALLOWED_DOMAINS = {"example.com", "example.org", "example.net", "example.test"}
DEFAULT_BANNED_WORDS = ("bobo",)
SCAN_SUFFIXES = {".py", ".md", ".json", ".yml", ".yaml", ".txt", ".ini"}

URL_RE = re.compile(r"https?://([^/\s\"']+)")
EMAIL_RE = re.compile(r"[\w.+-]+@([\w.-]+\.[A-Za-z]{2,})")
MOBILE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
ID_CARD_RE = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")


def scan_text(text: str, source: str, banned: tuple[str, ...]) -> list[str]:
    hits: list[str] = []
    for host in URL_RE.findall(text):
        hostname = host.split(":")[0].lower()
        if hostname not in ALLOWED_DOMAINS:
            hits.append(f"{source}: non-example URL host {hostname}")
    for domain in EMAIL_RE.findall(text):
        if domain.lower() not in ALLOWED_DOMAINS:
            hits.append(f"{source}: non-example e-mail domain {domain}")
    for number in MOBILE_RE.findall(text):
        hits.append(f"{source}: possible mainland mobile number {number}")
    for number in ID_CARD_RE.findall(text):
        hits.append(f"{source}: possible 18-digit ID number {number}")
    lowered = text.lower()
    for word in banned:
        if word.lower() in lowered:
            hits.append(f"{source}: banned word {word}")
    return hits


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--banned-file", default=None)
    args = parser.parse_args()

    banned = list(DEFAULT_BANNED_WORDS)
    if args.banned_file:
        path = Path(args.banned_file)
        if not path.exists():
            print(f"banned-word file not found: {path}")
            return 2
        banned.extend(
            line.strip()
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")
        )

    hits: list[str] = []
    for path in sorted(REPO_ROOT.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in SCAN_SUFFIXES:
            continue
        if path.name == "scan_fictional.py":
            continue
        if any(part in {".git", "__pycache__", ".pytest_cache", "evidence"} for part in path.parts):
            continue
        hits.extend(scan_text(path.read_text(encoding="utf-8", errors="replace"), str(path.relative_to(REPO_ROOT)), tuple(banned)))

    for hit in hits:
        print(hit)
    print(f"hits={len(hits)}")
    return 0 if not hits else 1


if __name__ == "__main__":
    sys.exit(main())
