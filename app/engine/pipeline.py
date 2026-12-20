"""Pipeline orchestrator: ① read → ② validate → ③ auto-fill → ④ human review gate."""

from __future__ import annotations

from datetime import date

from . import llm
from .extract import SourceDoc, evaluate_value, extract_document
from .formfill import build_form
from .models import (
    CHECK_ABSTAIN,
    CHECK_FAIL,
    CHECK_PASS,
    CHECK_SKIPPED,
    DECISION_ABSTAIN,
    DECISION_FAIL,
    DECISION_PASS,
    DocumentResult,
    PipelineResult,
)
from .playbooks import DEFAULT_AS_OF, DOC_KINDS, get_playbook
from .validate import VALIDATORS, aggregate_decision, build_summary


class PipelineError(ValueError):
    """Raised for invalid pipeline input (unknown playbook, bad date, bad override)."""


def _apply_overrides(
    docs: list[DocumentResult], overrides: dict[str, str] | None
) -> tuple[list[dict], list[str]]:
    """Apply human corrections keyed 'kind.field' (or 'doc_id.field'). Returns (applied, errors)."""
    applied: list[dict] = []
    errors: list[str] = []
    if not overrides:
        return applied, errors
    for path, new_value in overrides.items():
        if "." not in path:
            errors.append(f"invalid override path '{path}' (expected kind.field)")
            continue
        kind_or_id, _, field_key = path.partition(".")
        target = next((d for d in docs if d.kind == kind_or_id or d.doc_id == kind_or_id), None)
        if target is None or target.kind not in DOC_KINDS:
            errors.append(f"no document found for override path '{path}'")
            continue
        spec = next((f for f in DOC_KINDS[target.kind].fields if f.key == field_key), None)
        if spec is None:
            errors.append(f"unknown field '{field_key}' for document kind '{target.kind}'")
            continue
        old_fv = target.fields.get(field_key)
        new_fv = evaluate_value(
            spec, str(new_value), doc_id=target.doc_id, doc_kind=target.kind,
            snippet="human correction", source="human_correction", force_confidence=1.0,
        )
        if new_fv.status != "ok":
            errors.append(f"override value '{new_value}' for '{path}' could not be parsed ({new_fv.status})")
            continue
        target.fields[field_key] = new_fv
        applied.append({
            "path": path,
            "from": old_fv.raw if old_fv else None,
            "from_status": old_fv.status if old_fv else None,
            "to": new_value,
        })
    return applied, errors


def _build_stages(
    playbook_id: str, docs: list[DocumentResult], checks, decision: str, form: dict
) -> list[dict]:
    playbook = get_playbook(playbook_id)
    accepted = [d for d in docs if d.kind in playbook.required_docs]
    fields = [fv for d in accepted for fv in d.fields.values()]
    ok = sum(1 for f in fields if f.status == "ok")
    unreadable = sum(1 for f in fields if f.status == "unreadable")
    low = sum(1 for f in fields if f.status == "low_confidence")
    missing = sum(1 for f in fields if f.status == "missing")

    n_pass = sum(1 for c in checks if c.status == CHECK_PASS)
    n_fail = sum(1 for c in checks if c.status == CHECK_FAIL)
    n_abstain = sum(1 for c in checks if c.status == CHECK_ABSTAIN)
    n_skip = sum(1 for c in checks if c.status == CHECK_SKIPPED)

    if decision == DECISION_PASS:
        review_detail = "No blocking issues — cleared for auto-approval; reviewer sign-off is recorded for audit."
        review_status = "done"
    elif decision == DECISION_FAIL:
        review_detail = "Blocked: returned to the vendor with reason codes. A reviewer may override with corrections."
        review_status = "attention"
    else:
        review_detail = f"Queued for human review — {n_abstain} item(s) could not be confirmed from the scan (never guessed)."
        review_status = "queued"

    return [
        {
            "id": "read",
            "index": 1,
            "title": "Read — Classify & Extract",
            "subtitle": "Patram reading layer (Classify / Extract)",
            "status": "done",
            "detail": (
                f"{len(docs)} document(s) read · {ok + unreadable + low + missing} fields: "
                f"{ok} ok, {unreadable} unreadable, {low} low-confidence, {missing} missing"
            ),
        },
        {
            "id": "validate",
            "index": 2,
            "title": "Validate — Check rules",
            "subtitle": "Deterministic policy & cross-document checks",
            "status": "attention" if (n_fail or n_abstain) else "done",
            "detail": f"{len(checks)} rules ran: {n_pass} pass, {n_fail} fail, {n_abstain} abstain, {n_skip} skipped",
        },
        {
            "id": "form",
            "index": 3,
            "title": "Auto-fill — standard form",
            "subtitle": "Form populated from extracted fields",
            "status": "done",
            "detail": f"{form['title']} ({form['form_id']}) populated with {len(form['fields'])} fields",
        },
        {
            "id": "review",
            "index": 4,
            "title": "Human review gate",
            "subtitle": "Human-in-the-loop decision & audit log",
            "status": review_status,
            "detail": review_detail,
        },
    ]


def run_pipeline(
    playbook_id: str,
    sources: list[SourceDoc],
    as_of: str | None = None,
    overrides: dict[str, str] | None = None,
) -> PipelineResult:
    """Run the full deterministic pipeline on a list of documents."""
    try:
        playbook = get_playbook(playbook_id)
    except KeyError as exc:
        raise PipelineError(str(exc)) from exc
    as_of_str = as_of or DEFAULT_AS_OF
    try:
        as_of_date = date.fromisoformat(as_of_str)
    except ValueError as exc:
        raise PipelineError(f"invalid as_of date '{as_of_str}' (expected YYYY-MM-DD)") from exc
    if not sources:
        raise PipelineError("at least one document is required")

    mode = "deterministic"
    llm_notes: list[str] = []
    docs: list[DocumentResult] = []
    for src in sources:
        doc = extract_document(src, playbook)
        if llm.llm_enabled() and doc.kind in DOC_KINDS:
            used, note = llm.assist_document(doc, DOC_KINDS[doc.kind], text=src.text or "")
            if note:
                llm_notes.append(note)
            if used:
                mode = "llm-assisted"
        docs.append(doc)

    _applied, override_errors = _apply_overrides(docs, overrides)
    if override_errors:
        raise PipelineError("; ".join(override_errors))

    checks = VALIDATORS[playbook.id](docs, as_of_date, playbook)
    decision, reason_codes = aggregate_decision(checks)
    summary = build_summary(decision, checks, reason_codes)
    if llm_notes:
        summary += " (" + "; ".join(llm_notes) + ")"
    form = build_form(playbook, docs, decision, reason_codes, as_of_str)
    stages = _build_stages(playbook.id, docs, checks, decision, form)

    return PipelineResult(
        playbook_id=playbook.id,
        playbook_name=playbook.name,
        as_of=as_of_str,
        mode=mode,
        documents=docs,
        checks=checks,
        decision=decision,
        reason_codes=reason_codes,
        summary=summary,
        form=form,
        stages=stages,
    )
