"""Auto-fill of the standard approval form / summary sheet from extracted + validated data."""

from __future__ import annotations

import hashlib
from typing import Any

from .models import DocumentResult, FieldValue
from .parsers import format_money, normalize_entity
from .playbooks import Playbook, doc_kind_label

DECISION_DISPLAY = {
    "PASS": "APPROVED — AUTO-CLEARED (pending reviewer sign-off)",
    "FAIL": "REJECTED — RETURN TO VENDOR",
    "ABSTAIN": "REFERRED TO HUMAN REVIEW",
}

# (form label, doc kind, field key) — special keys start with "__".
FORM_LAYOUTS: dict[str, list[tuple[str, str, str]]] = {
    "vendor-compliance": [
        ("Vendor Legal Name", "business_registration", "entity_name"),
        ("Registration No.", "business_registration", "registration_no"),
        ("Date of Registration", "business_registration", "registered_on"),
        ("Safety Certificate No.", "safety_certificate", "certificate_no"),
        ("Safety Standard", "safety_certificate", "standard"),
        ("Safety Certificate Valid Until", "safety_certificate", "valid_until"),
        ("Insurance Policy No.", "insurance_coi", "policy_no"),
        ("Insurer", "insurance_coi", "insurer"),
        ("Coverage Limit", "insurance_coi", "coverage_limit"),
        ("Insurance Valid Until", "insurance_coi", "valid_until"),
        ("Undertaking Signed", "undertaking", "signed"),
        ("Undertaking Date", "undertaking", "date_signed"),
        ("Clearance Status", "__decision__", ""),
        ("Reason Codes", "__reason_codes__", ""),
        ("Checked On", "__as_of__", ""),
    ],
    "expense-claim": [
        ("Claimant Vendor", "invoice", "vendor_name"),
        ("Invoice No.", "invoice", "invoice_no"),
        ("Invoice Date", "invoice", "invoice_date"),
        ("Invoice Total", "invoice", "total"),
        ("GSTIN", "invoice", "gstin"),
        ("Receipt No.", "receipt", "receipt_no"),
        ("Amount Paid", "receipt", "amount_paid"),
        ("Payment Method", "receipt", "payment_method"),
        ("Paid Stamp", "receipt", "paid_stamp"),
        ("Voucher Status", "__decision__", ""),
        ("Reason Codes", "__reason_codes__", ""),
        ("Checked On", "__as_of__", ""),
    ],
    "contract-intake": [
        ("Service Provider", "application", "applicant_name"),
        ("Application No.", "application", "application_no"),
        ("Signatory", "application", "signatory_name"),
        ("Estimated Annual Value", "application", "estimated_annual_value"),
        ("Contract No.", "contract", "contract_no"),
        ("Effective Date", "contract", "effective_date"),
        ("Term (months)", "contract", "term_months"),
        ("Annual Value", "contract", "annual_value"),
        ("Payment Terms (days)", "contract", "payment_terms_days"),
        ("Approval Status", "__decision__", ""),
        ("Reason Codes", "__reason_codes__", ""),
        ("Checked On", "__as_of__", ""),
    ],
}


def _display_value(fv: FieldValue | None) -> tuple[str, str]:
    """Return (display text, status) for a FieldValue."""
    if fv is None or fv.status == "missing":
        return "— (missing)", "missing"
    if fv.status == "unreadable":
        return "(unreadable — not guessed)", "unreadable"
    if fv.status == "low_confidence":
        if fv.value is None:
            return f"(unconfirmed, OCR confidence {fv.confidence:.2f})", "low_confidence"
        disp = _format_parsed(fv)
        return f"{disp} (unconfirmed, OCR confidence {fv.confidence:.2f})", "low_confidence"
    return _format_parsed(fv), "ok"


def _format_parsed(fv: FieldValue) -> str:
    v = fv.value
    if isinstance(v, dict) and "amount" in v:
        return format_money(v)
    if isinstance(v, bool):
        return "Yes" if v else "No"
    if v is None:
        return "—"
    return str(v)


def _entity_slug(docs_by_kind: dict[str, DocumentResult]) -> str:
    name = ""
    for kind in ("business_registration", "invoice", "application", "undertaking"):
        d = docs_by_kind.get(kind)
        if d and "entity_name" in d.fields and d.fields["entity_name"].status == "ok":
            name = str(d.fields["entity_name"].value)
            break
        if d:
            for key in ("vendor_name", "applicant_name"):
                fv = d.fields.get(key)
                if fv and fv.status == "ok":
                    name = str(fv.value)
                    break
        if name:
            break
    norm = normalize_entity(name) or "unidentified"
    return hashlib.sha1(norm.encode("utf-8")).hexdigest()[:6].upper()


def build_form(
    playbook: Playbook,
    docs: list[DocumentResult],
    decision: str,
    reason_codes: list[str],
    as_of: str,
) -> dict[str, Any]:
    docs_by_kind: dict[str, DocumentResult] = {}
    for d in docs:
        if d.kind not in docs_by_kind:
            docs_by_kind[d.kind] = d

    layout = FORM_LAYOUTS.get(playbook.id, [])
    form_id = f"{playbook.form_prefix}-{as_of.replace('-', '')}-{_entity_slug(docs_by_kind)}"
    fields_out: list[dict[str, Any]] = []
    for label, kind, key in layout:
        if kind == "__decision__":
            fields_out.append({"label": label, "value": DECISION_DISPLAY[decision], "status": "ok",
                               "source": "rule-engine", "confidence": 1.0})
            continue
        if kind == "__reason_codes__":
            fields_out.append({"label": label, "value": ", ".join(reason_codes), "status": "ok",
                               "source": "rule-engine", "confidence": 1.0})
            continue
        if kind == "__as_of__":
            fields_out.append({"label": label, "value": as_of, "status": "ok",
                               "source": "rule-engine", "confidence": 1.0})
            continue
        doc = docs_by_kind.get(kind)
        fv = doc.fields.get(key) if doc else None
        disp, st = _display_value(fv)
        fields_out.append({
            "label": label, "value": disp, "status": st,
            "source": doc.name if doc else "(document not provided)",
            "doc_kind": kind, "field_key": key,
            "confidence": round(fv.confidence, 3) if fv else 0.0,
        })

    # Markdown rendering
    lines = [
        f"# {playbook.form_title}",
        "",
        f"- **Form ID**: {form_id}",
        f"- **Process**: {playbook.name}",
        f"- **Check date**: {as_of}",
        f"- **Status**: {DECISION_DISPLAY[decision]}",
        f"- **Reason codes**: {', '.join(reason_codes)}",
        "",
        "| Field | Value | Source |",
        "|---|---|---|",
    ]
    for f in fields_out:
        val = str(f["value"]).replace("|", "\\|")
        src = str(f.get("source", "")).replace("|", "\\|")
        lines.append(f"| {f['label']} | {val} | {src} |")
    lines += [
        "",
        "Reviewer: ____________________    Signature: ____________________    Date: __________",
    ]

    return {
        "form_id": form_id,
        "title": playbook.form_title,
        "process": playbook.name,
        "as_of": as_of,
        "status": decision,
        "status_text": DECISION_DISPLAY[decision],
        "reason_codes": list(reason_codes),
        "fields": fields_out,
        "markdown": "\n".join(lines),
    }
