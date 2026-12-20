"""Unit tests for classification and extraction."""

from __future__ import annotations

import build_data as bd

from app.engine.extract import SourceDoc, evaluate_value, extract_document
from app.engine.models import FIELD_LOW_CONFIDENCE, FIELD_MISSING, FIELD_OK, FIELD_UNREADABLE
from app.engine.playbooks import DOC_KINDS, VENDOR_COMPLIANCE


def _kind(text: str) -> str:
    doc = extract_document(SourceDoc("d1", "Doc", text=text), VENDOR_COMPLIANCE)
    return doc.kind


def test_classify_vendor_documents():
    assert _kind(bd.business_registration()) == "business_registration"
    assert _kind(bd.safety_certificate()) == "safety_certificate"
    assert _kind(bd.insurance_coi()) == "insurance_coi"
    assert _kind(bd.undertaking()) == "undertaking"


def test_classify_other_playbook_documents():
    assert _kind(bd.tax_invoice()) == "invoice"
    assert _kind(bd.cash_receipt()) == "receipt"
    assert _kind(bd.registration_application()) == "application"
    assert _kind(bd.service_agreement()) == "contract"


def test_classify_cover_letter_as_other():
    doc = extract_document(SourceDoc("d1", "Covering Letter", text=bd.covering_letter()), VENDOR_COMPLIANCE)
    assert doc.kind == "other"
    assert doc.kind_confidence == 0.0
    assert doc.fields == {}


def test_classify_fields_without_declared_type():
    doc = extract_document(
        SourceDoc("d1", "COI JSON", declared_type=None, fields={
            "policy_no": "CGL-SYN-1", "insurer": "X", "insured": "Y",
            "coverage_limit": "USD 1,000,000", "valid_until": "2027-03-31",
        }),
        VENDOR_COMPLIANCE,
    )
    assert doc.kind == "insurance_coi"
    assert doc.fields["coverage_limit"].status == FIELD_OK
    assert doc.fields["coverage_limit"].value == {"amount": 1000000.0, "currency": "USD"}


def test_declared_type_overrides_classification():
    doc = extract_document(
        SourceDoc("d1", "Safety JSON", declared_type="safety_certificate", fields={
            "entity_name": "X Pvt. Ltd.", "valid_until": "2027-06-30", "valid_from": "2026-01-15",
        }),
        VENDOR_COMPLIANCE,
    )
    assert doc.kind == "safety_certificate"
    assert doc.kind_confidence == 1.0
    assert "declared" in doc.kind_reason
    assert doc.fields["valid_until"].value == "2027-06-30"
    assert doc.fields["certificate_no"].status == FIELD_MISSING


def test_extract_safety_certificate_fields():
    doc = extract_document(SourceDoc("d1", "Safety", text=bd.safety_certificate()), VENDOR_COMPLIANCE)
    assert doc.kind == "safety_certificate"
    f = doc.fields
    assert f["certificate_no"].value == "SAFE-2026-0417"
    assert f["entity_name"].value == bd.VENDOR.rstrip(".")
    assert f["valid_from"].value == "2026-01-15"
    assert f["valid_until"].value == "2027-06-30"
    assert f["standard"].value.startswith("ISO 45001:2018")
    assert all(f[k].status == FIELD_OK for k in ("certificate_no", "entity_name", "valid_from", "valid_until"))


def test_extract_coverage_money_and_period():
    doc = extract_document(SourceDoc("d1", "COI", text=bd.insurance_coi(coverage="USD 1.25 Million")), VENDOR_COMPLIANCE)
    f = doc.fields
    assert f["coverage_limit"].value == {"amount": 1250000.0, "currency": "USD"}
    assert f["valid_from"].value == "2026-04-01"
    assert f["valid_until"].value == "2027-03-31"
    assert f["policy_no"].value == "CGL-SYN-2026-880417"
    assert f["entity_name"].value == bd.VENDOR.rstrip(".")  # from "Insured", not "Certificate Holder"


def test_extract_signature_states():
    signed = extract_document(SourceDoc("d1", "U", text=bd.undertaking()), VENDOR_COMPLIANCE)
    assert signed.fields["signed"].value is True
    assert signed.fields["signed"].status == FIELD_OK

    blank = extract_document(SourceDoc("d1", "U", text=bd.undertaking(signature="[blank]")), VENDOR_COMPLIANCE)
    assert blank.fields["signed"].status == FIELD_MISSING
    assert blank.fields["signed"].value is None

    illegible = extract_document(SourceDoc("d1", "U", text=bd.undertaking(signature="[illegible — ink smudged]")), VENDOR_COMPLIANCE)
    assert illegible.fields["signed"].status == FIELD_UNREADABLE
    assert illegible.fields["signed"].value is None  # never guessed


def test_extract_unreadable_values_are_never_guessed():
    doc = extract_document(SourceDoc("d1", "S", text=bd.safety_certificate(valid_until="[blurred]")), VENDOR_COMPLIANCE)
    fv = doc.fields["valid_until"]
    assert fv.status == FIELD_UNREADABLE
    assert fv.value is None
    assert fv.confidence == 0.0

    coi = extract_document(SourceDoc("d1", "C", text=bd.insurance_coi(coverage="USD [obscured by ink stamp]")), VENDOR_COMPLIANCE)
    assert coi.fields["coverage_limit"].status == FIELD_UNREADABLE
    assert coi.fields["coverage_limit"].value is None


def test_extract_low_confidence_marker():
    doc = extract_document(
        SourceDoc("d1", "S", text=bd.safety_certificate(valid_until="2027-06-30 (OCR confidence: 0.62)")),
        VENDOR_COMPLIANCE,
    )
    fv = doc.fields["valid_until"]
    assert fv.status == FIELD_LOW_CONFIDENCE
    assert fv.confidence == 0.62
    assert fv.value == "2027-06-30"


def test_extract_ambiguous_characters_not_parsed():
    doc = extract_document(SourceDoc("d1", "S", text=bd.safety_certificate(valid_until="2027-0?-30")), VENDOR_COMPLIANCE)
    fv = doc.fields["valid_until"]
    assert fv.status == FIELD_LOW_CONFIDENCE
    assert fv.value is None


def test_json_fields_parsing_and_extra_keys():
    spec = DOC_KINDS["safety_certificate"].fields[0]
    assert spec.key == "certificate_no"
    doc = extract_document(
        SourceDoc("d1", "Safety JSON", declared_type="safety_certificate", fields={
            "Certificate No.": "SAFE-1",
            "entity_name": "X Pvt. Ltd.",
            "valid_until": {"value": "2027-06-30", "confidence": 0.79},
            "valid_from": True,
            "mystery_key": "whatever",
        }),
        VENDOR_COMPLIANCE,
    )
    assert doc.fields["certificate_no"].value == "SAFE-1"
    assert doc.fields["valid_until"].status == FIELD_LOW_CONFIDENCE
    assert doc.fields["valid_until"].confidence == 0.79
    assert "mystery_key" in doc.extra
    # "True" is not a valid date → unreadable, not guessed
    assert doc.fields["valid_from"].status == FIELD_UNREADABLE


def test_evaluate_value_bool_signature_and_missing():
    sig_spec = DOC_KINDS["undertaking"].fields[2]
    assert sig_spec.key == "signed"
    fv = evaluate_value(sig_spec, True, doc_id="d1", doc_kind="undertaking", source="json", force_confidence=1.0)
    assert fv.status == FIELD_OK and fv.value is True
    fv2 = evaluate_value(sig_spec, None, doc_id="d1", doc_kind="undertaking")
    assert fv2.status == FIELD_MISSING
