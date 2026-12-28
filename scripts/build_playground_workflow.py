#!/usr/bin/env python3
"""Build the BharatGen Playground workflow JSON for Track 1 (Paperwork on autopilot).

The Playground stores workflows in the browser only and exports them as JSON
(Download / Share -> Copy as JSON). This script writes the exact JSON that is
imported into the Playground builder, so the submitted workflow file is
reproducible from this repository.

Output: playground/patram_workflow.json
"""
from __future__ import annotations

import json
import random
import string
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "playground" / "patram_workflow.json"

AS_OF = "2026-12-20"
COVERAGE_MIN = 1000000

rng = random.Random(20261220)


def rid() -> str:
    return "".join(rng.choice(string.ascii_lowercase + string.digits) for _ in range(7))


NAME_KEY_HINT = (
    "the name written for exact comparison: CAPITALS only, no punctuation; "
    "write Pvt / Pvt. as PRIVATE and Ltd / Ltd. / Limited as LIMITED; single spaces "
    "(example: SURYODAYA PRECISION COMPONENTS PRIVATE LIMITED)"
)

CLASSIFY_LABELS = [
    "business_registration",
    "safety_certificate",
    "insurance_coi",
    "undertaking",
    "wrong_document",
    "other",
]
CLASSIFY_DESCRIPTIONS = [
    "UDYAM / business registration certificate: a page with Registration No., Enterprise Name and Date of Registration",
    "occupational safety & health compliance / ISO 45001 certificate: a page with Certificate No., Issued To and Valid Until",
    "certificate of insurance / commercial general liability policy: a page with Policy No., Insurer, Insured, Coverage Limit and Policy End",
    "undertaking / self-declaration of compliance: a page where the vendor declares compliance and signs (Declarant Entity, Signature)",
    "a document that belongs to another process and is NOT part of a compliance pack: tax invoice, receipt, purchase order, application form, or contract / service agreement",
    "a covering letter or any other page that is none of the above (non-blocking)",
]


def rule(field: str = "", op: str = "equals", value: str = "", severity: str = "fail",
         calc: str | None = None, label: str | None = None, key: str | None = None,
         value2: str = "", other: str = "") -> dict:
    r = {
        "id": rid(),
        "field": field,
        "op": op,
        "value": value,
        "value2": value2,
        "other": other,
        "severity": severity,
    }
    if calc is not None:
        r["calc"] = calc
    if label is not None:
        r["label"] = label
    if key is not None:
        r["key"] = key
    return r


KINDS = ["business_registration", "safety_certificate", "insurance_coi", "undertaking"]


def has_kind(kind: str) -> str:
    return f'any(has(fe.items[*].kind, "{kind}"))'


def doc_field(kind: str, name: str) -> str:
    return f"fe.items[kind={kind}].{name}"


def gate(kind: str, value_expr: str, absent_literal: str) -> str:
    """Return value_expr when the document kind is in the pack, else a passing literal."""
    return f'if({has_kind(kind)}, {value_expr}, "{absent_literal}")'


def build_rules() -> list[dict]:
    rules: list[dict] = []

    # --- R-DOC-01 · every required document is in the pack -----------------
    doc_labels = {
        "business_registration": "R-DOC-01 MISSING_DOCUMENT · Business registration certificate (Udyam) is in the pack",
        "safety_certificate": "R-DOC-01 MISSING_DOCUMENT · Occupational safety certificate (ISO 45001) is in the pack",
        "insurance_coi": "R-DOC-01 MISSING_DOCUMENT · Certificate of insurance (COI) is in the pack",
        "undertaking": "R-DOC-01 MISSING_DOCUMENT · Signed undertaking / self-declaration is in the pack",
    }
    for k in KINDS:
        rules.append(rule(
            op="equals", value="true", severity="fail",
            calc=has_kind(k),
            label=doc_labels[k],
        ))

    # --- R-DOC-02 · no document from another process -----------------------
    rules.append(rule(
        op="equals", value="false", severity="fail",
        calc='any(has(fe.items[*].kind, "wrong_document"))',
        label="R-DOC-02 WRONG_DOCUMENT · No tax invoice, receipt, application or contract is in the pack",
    ))

    # --- R-EXP-01 · safety certificate valid on the check date -------------
    rules.append(rule(
        op="at_least", value=AS_OF, severity="fail",
        calc=gate("safety_certificate", doc_field("safety_certificate", "valid_until"), AS_OF),
        label="R-EXP-01 CERT_EXPIRED · Safety certificate Valid Until is on or after the check date "
              + AS_OF + " (inclusive; unreadable → human review)",
    ))
    rules.append(rule(
        op="equals", value="false", severity="flag",
        calc=gate("safety_certificate", doc_field("safety_certificate", "valid_until_faint"), "false"),
        label="R-EXP-01b LOW_CONFIDENCE_VALID_UNTIL · Valid Until is printed clearly, not faint",
    ))

    # --- R-EXP-02 · insurance valid on the check date ----------------------
    rules.append(rule(
        op="at_least", value=AS_OF, severity="fail",
        calc=gate("insurance_coi", doc_field("insurance_coi", "valid_until"), AS_OF),
        label="R-EXP-02 INSURANCE_EXPIRED · Insurance Policy End is on or after the check date "
              + AS_OF + " (inclusive; unreadable → human review)",
    ))

    # --- R-COI-01 · coverage at least USD 1,000,000, in USD ----------------
    cov = (
        f'if({doc_field("insurance_coi", "coverage_limit_usd")} >= {COVERAGE_MIN}, '
        f'if({doc_field("insurance_coi", "coverage_currency")} == "USD", true, false), false)'
    )
    rules.append(rule(
        op="equals", value="true", severity="fail",
        calc=gate("insurance_coi", cov, "true"),
        label="R-COI-01 COVERAGE_BELOW_MINIMUM · Coverage Limit is at least USD 1,000,000 and in USD "
              "(unreadable → human review)",
    ))

    # --- R-NAME-01 · the legal entity name agrees across the pack ----------
    name_labels = {
        "safety_certificate": "R-NAME-01 ENTITY_NAME_MISMATCH · Safety certificate 'Issued To' is the same entity as the business registration",
        "insurance_coi": "R-NAME-01 ENTITY_NAME_MISMATCH · Insurance 'Insured' is the same entity as the business registration",
        "undertaking": "R-NAME-01 ENTITY_NAME_MISMATCH · Undertaking 'Declarant Entity' is the same entity as the business registration",
    }
    for k in ["safety_certificate", "insurance_coi", "undertaking"]:
        cmp_expr = (
            f'{doc_field("business_registration", "entity_name_key")} == '
            f'{doc_field(k, "entity_name_key")}'
        )
        rules.append(rule(
            op="equals", value="true", severity="fail",
            calc=gate(k, f"if({cmp_expr}, true, false)", "true"),
            label=name_labels[k],
        ))

    # --- R-REG-01 · Udyam registration number format ------------------------
    reg = doc_field("business_registration", "registration_no")
    # UDYAM-XX-00-000000 = 18 characters, 8 digits (2 + 6) and 5 letters
    reg_ok = (
        f'if(has({reg}, "UDYAM-") && len({reg}) == 18 && len(digits({reg})) == 8, true, false)'
    )
    rules.append(rule(
        op="equals", value="true", severity="fail",
        calc=gate("business_registration", reg_ok, "true"),
        label="R-REG-01 INVALID_REGISTRATION_NO · Registration No. has the Udyam shape UDYAM-XX-00-000000",
    ))

    # --- R-SIGN-01 · undertaking is signed ----------------------------------
    rules.append(rule(
        op="equals", value="true", severity="fail",
        calc=gate("undertaking", doc_field("undertaking", "signed"), "true"),
        label="R-SIGN-01 MISSING_SIGNATURE · Undertaking has a signature "
              "(blank → reject; illegible → human review)",
    ))

    # --- Check date figure ---------------------------------------------------
    rules.append(rule(
        op="equals", value=AS_OF, severity="fail",
        calc=f'"{AS_OF}"',
        key="checked_on",
        label="Check date (as_of)",
    ))

    return rules


def build_workflow() -> dict:
    body = [
        {
            "id": "bc",
            "title": "Kind",
            "after": [],
            "type": "classify",
            "doc": "@item",
            "pages": {"mode": "first", "list": ""},
            "labels": CLASSIFY_LABELS,
            "descriptions": CLASSIFY_DESCRIPTIONS,
            "when": None,
        },
        {
            "id": "bx1",
            "title": "From the business registration",
            "after": ["bc"],
            "type": "extract",
            "doc": "@item",
            "pages": {"mode": "first", "list": ""},
            "fields": [
                {"key": "entity_name", "kind": "str", "hint": "Enterprise Name, as printed"},
                {"key": "entity_name_key", "kind": "str", "hint": "Enterprise Name — " + NAME_KEY_HINT},
                {"key": "registration_no", "kind": "str", "hint": "Registration No., exactly as printed, e.g. UDYAM-MH-00-000417 (keep the hyphens)"},
                {"key": "registered_on", "kind": "date", "hint": "Date of Registration, written as YYYY-MM-DD"},
                {"key": "certificate_status", "kind": "str", "hint": "Certificate Status, e.g. Active"},
            ],
            "when": {"block": "bc", "field": "label", "op": "equals", "value": "business_registration"},
        },
        {
            "id": "bx2",
            "title": "From the safety certificate",
            "after": ["bc"],
            "type": "extract",
            "doc": "@item",
            "pages": {"mode": "first", "list": ""},
            "fields": [
                {"key": "certificate_no", "kind": "str", "hint": "Certificate No., exactly as printed, e.g. SAFE-2026-0417"},
                {"key": "entity_name", "kind": "str", "hint": "Issued To, as printed"},
                {"key": "entity_name_key", "kind": "str", "hint": "Issued To — " + NAME_KEY_HINT},
                {"key": "valid_from", "kind": "date", "hint": "Valid From, written as YYYY-MM-DD (15 Jan 2026 → 2026-01-15)"},
                {"key": "valid_until", "kind": "date", "hint": "Valid Until, written as YYYY-MM-DD (30 June 2027 → 2027-06-30). If the value is covered, blurred or unreadable, return null — do not guess"},
                {"key": "valid_until_faint", "kind": "bool", "hint": "true if the Valid Until date is printed faintly (light grey / washed out) compared with the rest of the page; false if it is printed clearly in normal dark ink; null if there is no readable date"},
                {"key": "standard", "kind": "str", "hint": "Standard, e.g. ISO 45001:2018"},
                {"key": "signatory", "kind": "str", "hint": "Authorised Signatory, as printed"},
            ],
            "when": {"block": "bc", "field": "label", "op": "equals", "value": "safety_certificate"},
        },
        {
            "id": "bx3",
            "title": "From the insurance certificate",
            "after": ["bc"],
            "type": "extract",
            "doc": "@item",
            "pages": {"mode": "first", "list": ""},
            "fields": [
                {"key": "policy_no", "kind": "str", "hint": "Policy No., exactly as printed, e.g. CGL-SYN-2026-880417"},
                {"key": "insurer", "kind": "str", "hint": "Insurer, as printed"},
                {"key": "entity_name", "kind": "str", "hint": "Insured, as printed"},
                {"key": "entity_name_key", "kind": "str", "hint": "Insured — " + NAME_KEY_HINT},
                {"key": "valid_from", "kind": "date", "hint": "Policy Start, written as YYYY-MM-DD"},
                {"key": "valid_until", "kind": "date", "hint": "Policy End, written as YYYY-MM-DD (March 31, 2027 → 2027-03-31). If the value is covered, blurred or unreadable, return null — do not guess"},
                {"key": "coverage_limit_usd", "kind": "money", "hint": "Coverage Limit as a plain number in US dollars, no 'USD', commas or words: USD 2,000,000 → 2000000; USD 1.25 Million → 1250000. If covered or unreadable, return null — do not guess"},
                {"key": "coverage_currency", "kind": "code", "hint": "the 3-letter currency of the Coverage Limit, e.g. USD; null if unreadable"},
            ],
            "when": {"block": "bc", "field": "label", "op": "equals", "value": "insurance_coi"},
        },
        {
            "id": "bx4",
            "title": "From the undertaking",
            "after": ["bc"],
            "type": "extract",
            "doc": "@item",
            "pages": {"mode": "first", "list": ""},
            "fields": [
                {"key": "entity_name", "kind": "str", "hint": "Declarant Entity, as printed"},
                {"key": "entity_name_key", "kind": "str", "hint": "Declarant Entity — " + NAME_KEY_HINT},
                {"key": "signatory", "kind": "str", "hint": "Authorised Signatory, as printed"},
                {"key": "signed", "kind": "bool", "hint": "true if a signature is present (handwritten, or written as /s/ Name); false if the Signature line is blank; null if the signature is smudged, covered or illegible"},
                {"key": "date_signed", "kind": "date", "hint": "Date, written as YYYY-MM-DD"},
            ],
            "when": {"block": "bc", "field": "label", "op": "equals", "value": "undertaking"},
        },
    ]

    blocks = [
        {
            "id": "d1",
            "title": "Vendor compliance pack",
            "type": "document",
            "expected": "a quarterly vendor compliance pack: business registration certificate, occupational safety certificate, certificate of insurance, and a signed undertaking (one document per page)",
            "verify": False,
            "onMismatch": "stop",
            "sample": None,
            "fileName": None,
            "after": [],
        },
        {
            "id": "sp",
            "title": "Cut the pack into documents",
            "after": ["d1"],
            "type": "split",
            "doc": "d1",
            "method": "pages",
            "types": [],
            "perDocument": 1,
            "when": None,
        },
        {
            "id": "fe",
            "title": "Each document",
            "after": ["sp"],
            "type": "foreach",
            "source": "sp",
            "cap": 6,
            "body": body,
            "when": None,
        },
        {
            "id": "c1",
            "title": "Compliance checks",
            "after": ["fe"],
            "type": "check",
            "rules": build_rules(),
            "when": None,
        },
        {
            "id": "r1",
            "title": "Compliance desk review",
            "after": ["c1"],
            "type": "review",
            "instruction": (
                "A person makes the call on what the rules could not. FAIL (a check failed): "
                "return the pack to the vendor with the failed reason codes. ABSTAIN (a check is "
                "marked for human review because a value was unreadable or printed faintly): open "
                "the document, confirm or correct the field, and approve only when it is verified. "
                "PASS (every check passed): approve the auto-clear sign-off."
            ),
            "editable": True,
            "ports": True,
            "when": None,
        },
        {
            "id": "r2",
            "title": "Procurement sign-off (auto-clear)",
            "after": ["r1"],
            "type": "review",
            "instruction": (
                "Second person: confirm the machine checks passed and the clearance form is "
                "filled from the extracted fields, then approve to clear the vendor for the quarter."
            ),
            "editable": False,
            "when": {"block": "r1", "field": "outcome", "op": "equals", "value": "approve"},
        },
    ]

    return {
        "id": "vcap2601",
        "name": "Vendor Compliance & Safety Certificate Gatekeeper",
        "blocks": blocks,
        "version": 2,
        "real": [
            "Verify the Udyam registration number on the Udyam portal",
            "Check the ISO 45001 certificate with the certification body",
            "Confirm the insurance policy with the insurer",
            "Call the undertaking's signatory if the signature is illegible",
            "Record the quarterly clearance in the ERP vendor master",
        ],
    }


def main() -> None:
    wf = build_workflow()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(wf, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    n_rules = sum(1 for b in wf["blocks"] if b["type"] == "check" for _ in b["rules"])
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes): {len(wf['blocks'])} blocks, {n_rules} rules")


if __name__ == "__main__":
    main()
