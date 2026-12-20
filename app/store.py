"""In-memory case store with an append-only JSONL audit log (human-in-the-loop record)."""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

KST = timezone(timedelta(hours=9))


def now_iso() -> str:
    return datetime.now(KST).isoformat(timespec="seconds")


class CaseStore:
    def __init__(self, audit_path: str | Path | None = None) -> None:
        self._lock = threading.Lock()
        self._cases: dict[str, dict[str, Any]] = {}
        self._audit: list[dict[str, Any]] = []
        self._seq = 0
        self.audit_path: Path | None = Path(audit_path) if audit_path else None
        if self.audit_path and self.audit_path.exists():
            for line in self.audit_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue
                self._audit.append(entry)
                self._seq = max(self._seq, int(entry.get("seq", 0)))

    # -- cases -------------------------------------------------------------
    def new_case_id(self) -> str:
        return "case-" + uuid.uuid4().hex[:8]

    def add_case(self, case: dict[str, Any]) -> None:
        with self._lock:
            self._cases[case["case_id"]] = case

    def get_case(self, case_id: str) -> dict[str, Any] | None:
        return self._cases.get(case_id)

    def list_cases(self) -> list[dict[str, Any]]:
        return sorted(self._cases.values(), key=lambda c: c["created_at"], reverse=True)

    def reset(self) -> None:
        """Clear in-memory cases and audit entries (used by tests; never called in production)."""
        with self._lock:
            self._cases.clear()
            self._audit.clear()

    # -- audit log ---------------------------------------------------------
    def append_audit(self, case_id: str, event: str, actor: str, detail: dict[str, Any] | None = None) -> dict[str, Any]:
        with self._lock:
            self._seq += 1
            entry = {
                "seq": self._seq,
                "ts": now_iso(),
                "case_id": case_id,
                "event": event,
                "actor": actor,
                "detail": detail or {},
            }
            self._audit.append(entry)
            if self.audit_path:
                self.audit_path.parent.mkdir(parents=True, exist_ok=True)
                with self.audit_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
            return entry

    def audit_for(self, case_id: str) -> list[dict[str, Any]]:
        return [e for e in self._audit if e["case_id"] == case_id]

    def all_audit(self) -> list[dict[str, Any]]:
        return list(self._audit)
