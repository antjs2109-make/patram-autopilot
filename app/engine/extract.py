"""Deterministic field extraction driven by the playbook's field specs.

Each "Label: value" line is parsed by an explicit parser. Values that are blank,
masked/blurred or carry a low OCR-confidence marker are NOT guessed — they are tagged
with a status so the validation layer can route the case to a human reviewer.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from . import classify
from .models import (
    FIELD_LOW_CONFIDENCE,
    FIELD_MISSING,
    FIELD_OK,
    FIELD_UNREADABLE,
    DocumentResult,
    FieldValue,
)
from .parsers import (
    CLEAN_CONFIDENCE,
    CONFIDENCE_THRESHOLD,
    extract_labeled_lines,
    has_ambiguous_chars,
    is_blank,
    is_unreadable,
    norm_label,
    normalize_entity,  # noqa: F401  (re-exported for callers)
    parse_date,
    parse_int,
    parse_money,
    parse_paid_stamp,
    parse_signature,
    strip_confidence,
)
from .playbooks import DOC_KINDS, DocKindSpec, FieldSpec, Playbook, doc_kind_label


@dataclass
class SourceDoc:
    doc_id: str
    name: str
    text: str = ""
    fields: dict[str, Any] | None = None
    declared_type: str | None = None


def _parse(parser: str, text: str) -> tuple[Any, float]:
    if parser == "date":
        d = parse_date(text)
        return (d.isoformat() if d else None), CLEAN_CONFIDENCE
    if parser == "money":
        return parse_money(text), CLEAN_CONFIDENCE
    if parser == "int":
        return parse_int(text), CLEAN_CONFIDENCE
    if parser == "signature":
        return parse_signature(text), 0.90
    if parser == "paid_stamp":
        return parse_paid_stamp(text), 0.90
    cleaned = re.sub(r"\s+", " ", text).strip().strip(" .;")
    return (cleaned or None), CLEAN_CONFIDENCE


def evaluate_value(
    spec: FieldSpec,
    raw: Any,
    *,
    doc_id: str,
    doc_kind: str,
    snippet: str = "",
    source: str = "extractor",
    force_confidence: float | None = None,
) -> FieldValue:
    """Turn a raw value into a FieldValue with value, confidence and status."""

    def make(value, raw_text, confidence, status):
        return FieldValue(
            key=spec.key, label=spec.label, value=value, raw=raw_text,
            confidence=round(float(confidence), 3), status=status,
            doc_id=doc_id, doc_kind=doc_kind, snippet=snippet, source=source,
        )

    if raw is None:
        return make(None, None, 0.0, FIELD_MISSING)

    # JSON uploads may pass {"value": ..., "confidence": ...}
    explicit_conf: float | None = None
    if isinstance(raw, dict) and "value" in raw:
        if raw.get("confidence") is not None:
            try:
                explicit_conf = float(raw["confidence"])
            except (TypeError, ValueError):
                explicit_conf = None
        raw = raw.get("value")

    if raw is None:
        return make(None, None, 0.0, FIELD_MISSING)

    if isinstance(raw, bool):
        if spec.parser in {"signature", "paid_stamp"}:
            conf = explicit_conf if explicit_conf is not None else (force_confidence or 0.95)
            status = FIELD_OK if conf >= CONFIDENCE_THRESHOLD else FIELD_LOW_CONFIDENCE
            return make(raw, str(raw), conf, status)
        raw = "true" if raw else "false"

    if isinstance(raw, (int, float)) and spec.parser in {"int", "money"}:
        raw_text = str(raw)
    else:
        raw_text = str(raw)

    text, conf_marker = strip_confidence(raw_text)
    if is_blank(text):
        return make(None, raw_text, 0.0, FIELD_MISSING)
    if is_unreadable(text):
        return make(None, raw_text, 0.0, FIELD_UNREADABLE)
    if has_ambiguous_chars(text):
        conf = conf_marker if conf_marker is not None else 0.55
        return make(None, raw_text, min(conf, 0.55), FIELD_LOW_CONFIDENCE)

    value, parse_conf = _parse(spec.parser, text)
    if value is None:
        # Text is present but no valid value could be recognised — never guess.
        return make(None, raw_text, 0.20, FIELD_UNREADABLE)

    conf_candidates = [parse_conf]
    if explicit_conf is not None:
        conf_candidates.append(explicit_conf)
    if conf_marker is not None:
        conf_candidates.append(conf_marker)
    if force_confidence is not None and explicit_conf is None and conf_marker is None:
        conf_candidates = [force_confidence]
    conf = min(conf_candidates)
    status = FIELD_OK if conf >= CONFIDENCE_THRESHOLD else FIELD_LOW_CONFIDENCE
    return make(value, raw_text, conf, status)


def _label_map(text: str) -> dict[str, tuple[str, str]]:
    """Map normalised label -> (value, original line). First occurrence wins."""
    out: dict[str, tuple[str, str]] = {}
    for label, value, line in extract_labeled_lines(text):
        key = norm_label(label)
        if key and key not in out:
            out[key] = (value, line)
    return out


def _find_raw(spec: FieldSpec, labels: dict[str, tuple[str, str]], text: str) -> tuple[str | None, str]:
    for alias in (spec.label, *spec.aliases):
        k = norm_label(alias)
        if k in labels:
            value, line = labels[k]
            return value, line
    # Fallback: alias followed by a colon anywhere on its own line.
    for alias in spec.aliases:
        pattern = re.compile(
            r"(?im)^\s*(?:[-*\u2022]\s+)?(?:\*\*)?\s*" + re.escape(alias) + r"\s*(?:\*\*)?\s*[:\uff1a]\s*(.+?)\s*$"
        )
        m = pattern.search(text)
        if m:
            return m.group(1), m.group(0).strip()
    return None, ""


def extract_from_text(text: str, spec: DocKindSpec, doc_id: str) -> tuple[dict[str, FieldValue], list[str]]:
    labels = _label_map(text)
    fields: dict[str, FieldValue] = {}
    missing_labels: list[str] = []
    for fspec in spec.fields:
        raw, line = _find_raw(fspec, labels, text)
        if raw is None:
            missing_labels.append(fspec.label)
        fields[fspec.key] = evaluate_value(
            fspec, raw, doc_id=doc_id, doc_kind=spec.kind, snippet=line[:240], source="extractor",
        )
    return fields, missing_labels


def _resolve_json_key(key: str, spec: DocKindSpec) -> FieldSpec | None:
    k = norm_label(key).replace("_", " ")
    k_us = key.strip().lower()
    for fspec in spec.fields:
        if k_us == fspec.key.lower() or norm_label(key) == norm_label(fspec.label):
            return fspec
        for alias in fspec.aliases:
            if norm_label(alias) == norm_label(key) or alias.lower().replace(" ", "_") == k_us:
                return fspec
    return None


def extract_from_fields(
    fields_in: dict[str, Any], spec: DocKindSpec, doc_id: str
) -> tuple[dict[str, FieldValue], list[str], list[str]]:
    resolved: dict[str, Any] = {}
    extra: list[str] = []
    for key, value in fields_in.items():
        fspec = _resolve_json_key(key, spec)
        if fspec is None:
            extra.append(str(key))
        elif fspec.key not in resolved:
            resolved[fspec.key] = value

    out: dict[str, FieldValue] = {}
    for fspec in spec.fields:
        raw = resolved.get(fspec.key)
        out[fspec.key] = evaluate_value(
            fspec, raw, doc_id=doc_id, doc_kind=spec.kind, snippet="json field",
            source="json" if fspec.key in resolved else "json-absent",
            force_confidence=1.0 if fspec.key in resolved else None,
        )
    return out, extra, [f.label for f in spec.fields if f.key not in resolved]


def extract_document(source: SourceDoc, playbook: Playbook) -> DocumentResult:
    """Classify one document and extract its fields."""
    declared = (source.declared_type or "").strip() or None
    if declared and declared not in DOC_KINDS and declared != "other":
        declared = None

    text = source.text or ""
    has_text = bool(text.strip())
    has_fields = bool(source.fields)

    if declared:
        kind, kind_conf, kind_reason = declared, 1.0, "declared by uploader"
    elif has_text:
        kind, kind_conf, kind_reason = classify.classify_text(text)
    elif has_fields:
        kind, kind_conf, kind_reason = classify.classify_fields(list(source.fields.keys()))
    else:
        kind, kind_conf, kind_reason = "other", 0.0, "empty document"

    if kind in DOC_KINDS:
        spec = DOC_KINDS[kind]
        notes: list[str] = []
        if has_text or not has_fields:
            fields, missing = extract_from_text(text, spec, source.doc_id)
            extra: list[str] = []
        else:
            fields, extra, missing = extract_from_fields(source.fields or {}, spec, source.doc_id)
        # JSON fields can add / override text extraction when both are present.
        if has_text and has_fields:
            jfields, jextra, _ = extract_from_fields(source.fields or {}, spec, source.doc_id)
            extra = jextra
            for k, fv in jfields.items():
                if fv.status != FIELD_MISSING or fields[k].status == FIELD_MISSING:
                    if fv.status != FIELD_MISSING:
                        fields[k] = fv
        if missing:
            notes.append(f"{len(missing)} field label(s) not found: {', '.join(missing)}")
        return DocumentResult(
            doc_id=source.doc_id, name=source.name, kind=kind,
            kind_label=doc_kind_label(kind), kind_confidence=round(kind_conf, 2),
            kind_reason=kind_reason, declared_type=declared, fields=fields,
            extra=extra, notes=notes,
        )

    return DocumentResult(
        doc_id=source.doc_id, name=source.name, kind="other",
        kind_label=doc_kind_label("other"), kind_confidence=round(kind_conf, 2),
        kind_reason=kind_reason, declared_type=declared, fields={},
        extra=list((source.fields or {}).keys()), notes=["not classified as a known document type"],
    )
