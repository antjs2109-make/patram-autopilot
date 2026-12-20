"""Guard test: the repository contains no real secrets or personal-data patterns."""

from __future__ import annotations

from pathlib import Path

from secret_scan import scan_repo

ROOT = Path(__file__).resolve().parents[1]


def test_no_secrets_or_pii_patterns_in_repo():
    report = scan_repo(ROOT)
    assert report["files_scanned"] >= 10
    assert report["ok"] is True, report["findings"]
    assert report["findings"] == []
