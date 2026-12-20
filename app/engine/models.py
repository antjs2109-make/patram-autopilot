"""Data models for the Paperwork Autopilot pipeline."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

# Field value states
FIELD_OK = "ok"
FIELD_MISSING = "missing"
FIELD_UNREADABLE = "unreadable"
FIELD_LOW_CONFIDENCE = "low_confidence"

# Check statuses
CHECK_PASS = "pass"
CHECK_FAIL = "fail"
CHECK_ABSTAIN = "abstain"
CHECK_SKIPPED = "skipped"

# Decisions
DECISION_PASS = "PASS"
DECISION_FAIL = "FAIL"
DECISION_ABSTAIN = "ABSTAIN"

# Human review actions
REVIEW_APPROVE = "approve"
REVIEW_REJECT = "reject"
REVIEW_REQUEST_DOCUMENTS = "request_documents"

HUMAN_OUTCOME = {
    REVIEW_APPROVE: "APPROVED",
    REVIEW_REJECT: "REJECTED",
    REVIEW_REQUEST_DOCUMENTS: "DOCUMENTS_REQUESTED",
}


@dataclass
class FieldValue:
    key: str
    label: str
    value: Any = None
    raw: str | None = None
    confidence: float = 0.0
    status: str = FIELD_MISSING
    doc_id: str = ""
    doc_kind: str = ""
    snippet: str = ""
    source: str = "extractor"  # extractor | json | human_correction

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class DocumentResult:
    doc_id: str
    name: str
    kind: str
    kind_label: str
    kind_confidence: float
    kind_reason: str
    declared_type: str | None = None
    fields: dict[str, FieldValue] = field(default_factory=dict)
    extra: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "doc_id": self.doc_id,
            "name": self.name,
            "kind": self.kind,
            "kind_label": self.kind_label,
            "kind_confidence": round(self.kind_confidence, 3),
            "kind_reason": self.kind_reason,
            "declared_type": self.declared_type,
            "fields": {k: v.to_dict() for k, v in self.fields.items()},
            "extra": list(self.extra),
            "notes": list(self.notes),
        }


@dataclass
class CheckResult:
    rule_id: str
    name: str
    status: str
    reason_code: str | None = None
    message: str = ""
    evidence: list[str] = field(default_factory=list)
    expected: str | None = None
    actual: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class PipelineResult:
    playbook_id: str
    playbook_name: str
    as_of: str
    mode: str
    documents: list[DocumentResult]
    checks: list[CheckResult]
    decision: str
    reason_codes: list[str]
    summary: str
    form: dict
    stages: list[dict]

    def to_dict(self) -> dict:
        return {
            "playbook_id": self.playbook_id,
            "playbook_name": self.playbook_name,
            "as_of": self.as_of,
            "mode": self.mode,
            "documents": [d.to_dict() for d in self.documents],
            "checks": [c.to_dict() for c in self.checks],
            "decision": self.decision,
            "reason_codes": list(self.reason_codes),
            "summary": self.summary,
            "form": self.form,
            "stages": list(self.stages),
        }
