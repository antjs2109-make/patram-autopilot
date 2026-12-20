#!/usr/bin/env python3
"""Scan the repository working tree for real secrets and personal data.

Checks: API-key/token patterns, private key blocks, JWTs, generic secret assignments,
Aadhaar-like 12-digit numbers, PAN-like IDs, e-mail addresses and Indian mobile numbers.
Exit code 0 when clean (0 findings), 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDE_DIRS = {".git", "__pycache__", ".pytest_cache", "var", "node_modules", ".venv", ".mypy_cache"}
TEXT_EXTS = {
    ".py", ".js", ".mjs", ".css", ".html", ".json", ".md", ".txt", ".yml", ".yaml",
    ".toml", ".cfg", ".ini", ".sh", ".example", ".gitignore",
}

PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("openai_key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}")),
    ("anthropic_key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{16,}")),
    ("github_token", re.compile(r"\b(?:ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|gho_[A-Za-z0-9]{30,})")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}")),
    ("slack_token", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}")),
    ("private_key_block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{6,}")),
    ("generic_secret_assignment", re.compile(
        r"(?i)(?:api[_-]?key|secret[_-]?key|access[_-]?token|auth[_-]?token|password)\s*[:=]\s*['\"][A-Za-z0-9_\-]{16,}['\"]"
    )),
    ("aadhaar_like", re.compile(r"\b\d{4}[\s-]\d{4}[\s-]\d{4}\b")),
    ("pan_like", re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")),
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("indian_mobile", re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)")),
]


def iter_files(root: Path):
    for p in sorted(root.rglob("*")):
        if p.is_dir():
            continue
        rel = p.relative_to(root)
        if any(part in EXCLUDE_DIRS for part in rel.parts):
            continue
        if p.suffix.lower() not in TEXT_EXTS and p.name not in {".gitignore", "Dockerfile"}:
            continue
        yield p


def scan_repo(root: str | Path | None = None) -> dict:
    root_p = Path(root) if root else ROOT
    findings: list[dict] = []
    files_scanned = 0
    for p in iter_files(root_p):
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        files_scanned += 1
        for lineno, line in enumerate(text.splitlines(), start=1):
            for rule, pattern in PATTERNS:
                m = pattern.search(line)
                if m:
                    excerpt = m.group(0)
                    masked = excerpt[:4] + "***" if len(excerpt) > 4 else "***"
                    findings.append({
                        "file": str(p.relative_to(root_p)),
                        "line": lineno,
                        "rule": rule,
                        "excerpt": masked,
                    })
    return {
        "ok": len(findings) == 0,
        "root": str(root_p),
        "files_scanned": files_scanned,
        "rules": len(PATTERNS),
        "findings": findings,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Scan for secrets / personal data")
    ap.add_argument("--json", action="store_true", help="print JSON report")
    args = ap.parse_args()
    report = scan_repo()
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"secret_scan: files_scanned={report['files_scanned']} rules={report['rules']} findings={len(report['findings'])}")
        for f in report["findings"]:
            print(f"  {f['file']}:{f['line']} [{f['rule']}] {f['excerpt']}")
        print("secret_scan:", "PASS — 0 secrets / PII patterns" if report["ok"] else "FAIL")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
