"""Shared pytest configuration.

Puts the project root and scripts/ on sys.path, and routes the API audit log to a
temporary location so tests never touch the repository working tree.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for p in (str(ROOT), str(SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

_TMP = Path(tempfile.mkdtemp(prefix="patram-autopilot-test-"))
os.environ.setdefault("PAPERWORK_AUDIT_LOG", str(_TMP / "audit-log.jsonl"))
# Make sure the keyless deterministic path is the default during tests.
os.environ.pop("PAPERWORK_LLM_PROVIDER", None)
os.environ.pop("PAPERWORK_LLM_API_KEY", None)
