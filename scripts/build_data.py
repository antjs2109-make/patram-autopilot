#!/usr/bin/env python3
"""Build the synthetic datasets for Paperwork Autopilot.

Outputs (all 100% synthetic English documents — no real Aadhaar / PAN / bank / medical records):
  data/test-cases.json     — the 15 Track 1 test cases with pre-written expected outcomes
  data/seeds.json          — 3 one-click seed packs shown in the web UI
  data/sample-json-pack.json — a structured JSON upload sample

Run:  python3 scripts/build_data.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

AS_OF = "2026-12-20"
HEADER = "[SYNTHETIC SAMPLE — NOT A REAL DOCUMENT — FOR TESTING ONLY]"

VENDOR = "Suryodaya Precision Components Pvt. Ltd."
VENDOR_REG_NO = "UDYAM-MH-00-000417"


# ---------------------------------------------------------------------------
# Vendor compliance documents (Track 1 scenario)
# ---------------------------------------------------------------------------

def business_registration(
    entity: str = VENDOR,
    reg_no: str = VENDOR_REG_NO,
    reg_date: str = "2024-04-12",
) -> str:
    return f"""{HEADER}

UDYAM REGISTRATION CERTIFICATE
Issued by: National Facilitation Centre for Micro and Small Enterprises (fictional sample authority)

Registration No.: {reg_no}
Enterprise Name: {entity}
Type of Enterprise: Private Limited Company
Date of Registration: {reg_date}
Major Activity: Manufacturing — Precision Machined Components
Registered Office: Plot 14, Synthetic Industrial Estate, Pune, Maharashtra (fictional address)
Certificate Status: Active
Authorised Signatory: R. Deshmukh, Deputy Director (sample authority)
"""


def safety_certificate(
    entity: str = VENDOR,
    cert_no: str = "SAFE-2026-0417",
    valid_from: str = "2026-01-15",
    valid_until: str = "2027-06-30",
    standard: str = "ISO 45001:2018 — Occupational Health and Safety Management Systems",
) -> str:
    return f"""{HEADER}

OCCUPATIONAL SAFETY & HEALTH COMPLIANCE CERTIFICATE
Certification Body: Deccan Assurance Services (fictional sample body)

Certificate No.: {cert_no}
Issued To: {entity}
Standard: {standard}
Valid From: {valid_from}
Valid Until: {valid_until}
Certificate Status: Valid
Authorised Signatory: M. Iyer, Lead Auditor
"""


def insurance_coi(
    entity: str = VENDOR,
    policy_no: str = "CGL-SYN-2026-880417",
    insurer: str = "Kaveri General Insurance Co. (fictional sample insurer)",
    start: str = "2026-04-01",
    end: str = "2027-03-31",
    coverage: str = "USD 1,000,000",
) -> str:
    return f"""{HEADER}

CERTIFICATE OF INSURANCE — COMMERCIAL GENERAL LIABILITY

Policy No.: {policy_no}
Insurer: {insurer}
Insured: {entity}
Policy Start: {start}
Policy End: {end}
Coverage Limit: {coverage}
Per-Occurrence Deductible: USD 5,000
Certificate Holder: Patram Demo Manufacturing Ltd. (fictional sample buyer)
Policy Status: In Force
"""


def undertaking(
    entity: str = VENDOR,
    signatory: str = "Ananya Kulkarni, Director",
    signature: str = "/s/ Ananya Kulkarni",
    date_signed: str = "2026-12-01",
) -> str:
    return f"""{HEADER}

UNDERTAKING AND SELF-DECLARATION OF COMPLIANCE
To: Procurement Department, Patram Demo Manufacturing Ltd. (fictional sample buyer)

We, on behalf of {entity}, hereby declare that all information and compliance documents submitted with this application are true, complete and valid.
1. We will maintain valid occupational safety certification for the duration of the engagement.
2. We will notify the buyer at least 30 days before any certificate expiry.
3. No child or forced labour is used in our operations.

Declarant Entity: {entity}
Authorised Signatory: {signatory}
Signature: {signature}
Date: {date_signed}
"""


def covering_letter() -> str:
    return f"""{HEADER}

COVERING LETTER

To: Procurement Department, Patram Demo Manufacturing Ltd. (fictional sample buyer)
Subject: Quarterly vendor compliance pack

Dear Sir or Madam,
Please find enclosed four supporting papers for the quarterly vendor compliance clearance.
We confirm that all enclosed papers are current as of 2026-12-01.
Yours faithfully,
Ananya Kulkarni, Director
"""


def tax_invoice(
    invoice_no: str = "SYN-INV-2026-118",
    invoice_date: str = "2026-12-05",
    vendor: str = VENDOR,
    gstin: str = "SYN-GST-0042",
    total: str = "INR 48,380",
) -> str:
    return f"""{HEADER}

TAX INVOICE

Invoice No.: {invoice_no}
Invoice Date: {invoice_date}
Vendor: {vendor}
Bill To: Patram Demo Manufacturing Ltd. (fictional sample buyer)
GSTIN: {gstin}
Description: CNC machined mounting brackets — 500 units
Subtotal: INR 41,000
Tax: INR 7,380
Total: {total}
"""


def cash_receipt(
    receipt_no: str = "SYN-RCP-2026-204",
    receipt_date: str = "2026-12-05",
    vendor: str = VENDOR,
    amount: str = "INR 48,380",
    paid_stamp: str = "PAID",
) -> str:
    return f"""{HEADER}

CASH RECEIPT

Receipt No.: {receipt_no}
Receipt Date: {receipt_date}
Vendor: {vendor}
Received From: Patram Demo Manufacturing Ltd. (fictional sample buyer)
Amount Received: {amount}
Payment Method: Bank transfer (NEFT, fictional reference)
Paid Stamp: {paid_stamp}
"""


def registration_application(
    applicant: str = "Nilgiri Industrial Fasteners Pvt. Ltd.",
    start: str = "2027-01-02",
    value: str = "INR 1,200,000",
) -> str:
    return f"""{HEADER}

SERVICE PROVIDER REGISTRATION APPLICATION

Application No.: APP-SYN-2026-208
Applicant Name: {applicant}
Signatory Name: V. Nair
Requested Start Date: {start}
Estimated Annual Value: {value}
Category: Industrial fasteners and fixings
Signature: /s/ V. Nair
"""


def service_agreement(
    counterparty: str = "Nilgiri Industrial Fasteners Pvt. Ltd.",
    effective: str = "2027-01-02",
    term: str = "12 months",
    annual_value: str = "INR 1,200,000",
    payment_terms: str = "Net 45 days",
    signed_provider: str = "/s/ V. Nair",
    signed_buyer: str = "/s/ S. Rao",
) -> str:
    return f"""{HEADER}

SERVICE AGREEMENT

Contract No.: CTR-SYN-2026-031
Counterparty: {counterparty}
Effective Date: {effective}
Term: {term}
Annual Value: {annual_value}
Payment Terms: {payment_terms}
Signed By (Service Provider): {signed_provider}
Signed By (Buyer): {signed_buyer}
"""


def vendor_pack(**overrides: str) -> list[dict]:
    """Standard 4-document vendor compliance pack. Overrides map 'doc.field' -> value."""
    def ov(key: str, default: str) -> str:
        return overrides.get(key, default)

    docs = [
        {"name": "Business Registration Certificate", "text": business_registration(
            entity=ov("br.entity", VENDOR), reg_no=ov("br.reg_no", VENDOR_REG_NO), reg_date=ov("br.reg_date", "2024-04-12"),
        )},
        {"name": "Occupational Safety Certificate", "text": safety_certificate(
            entity=ov("sc.entity", VENDOR), cert_no=ov("sc.cert_no", "SAFE-2026-0417"),
            valid_from=ov("sc.valid_from", "2026-01-15"), valid_until=ov("sc.valid_until", "2027-06-30"),
        )},
        {"name": "Certificate of Insurance (COI)", "text": insurance_coi(
            entity=ov("coi.entity", VENDOR), start=ov("coi.start", "2026-04-01"),
            end=ov("coi.end", "2027-03-31"), coverage=ov("coi.coverage", "USD 2,000,000"),
        )},
        {"name": "Undertaking / Self-Declaration", "text": undertaking(
            entity=ov("und.entity", VENDOR), signature=ov("und.signature", "/s/ Ananya Kulkarni"),
            date_signed=ov("und.date", "2026-12-01"),
        )},
    ]
    return docs


# ---------------------------------------------------------------------------
# 15 test cases: 5 PASS / 6 FAIL / 4 ABSTAIN
# ---------------------------------------------------------------------------

def build_cases() -> list[dict]:
    cases: list[dict] = []

    def add(cid, title, category, description, decision, codes, rationale, docs, as_of=AS_OF):
        cases.append({
            "id": cid,
            "title": title,
            "category": category,
            "description": description,
            "as_of": as_of,
            "expected": {"decision": decision, "reason_codes": codes, "rationale": rationale},
            "documents": docs,
        })

    # ---- PASS (5) --------------------------------------------------------
    add(
        "TC-01", "Clean baseline — all four documents valid", "clean",
        "Business registration, ISO 45001 safety certificate, COI (USD 2.0M) and signed undertaking; names identical.",
        "PASS", ["ALL_CHECKS_PASSED"],
        "Every rule satisfied: no gaps, names match, all dates in the future, coverage above the USD 1.0M minimum.",
        vendor_pack(),
    )
    add(
        "TC-02", "Boundary — certificate valid on the check date (inclusive)", "boundary",
        "Safety certificate Valid Until is exactly the check date 2026-12-20.",
        "PASS", ["ALL_CHECKS_PASSED"],
        "Business rule R-EXP-01: a certificate is valid through its Valid Until date; valid_until >= as_of passes (delta = 0).",
        vendor_pack(**{"sc.valid_until": AS_OF}),
    )
    add(
        "TC-03", "Entity name cosmetic variants (Pvt. Ltd. / Private Limited)", "clean",
        "Same legal entity written four different ways across the four documents.",
        "PASS", ["ALL_CHECKS_PASSED"],
        "normalize_entity() maps Private->pvt, Limited->ltd and strips punctuation, so cosmetic variants compare equal.",
        vendor_pack(**{
            "br.entity": "SURYODAYA PRECISION COMPONENTS PRIVATE LIMITED",
            "sc.entity": "Suryodaya Precision Components Pvt Ltd.",
            "coi.entity": "suryodaya precision components pvt. ltd",
            "und.entity": "Suryodaya Precision Components Private Ltd",
        }),
    )
    add(
        "TC-04", "Minimum coverage boundary + extra covering letter", "boundary",
        "Coverage Limit equals exactly USD 1,000,000; a fifth covering-letter document is also uploaded.",
        "PASS", ["ALL_CHECKS_PASSED"],
        "Coverage == minimum passes (>=); an unrecognised supporting document is classified 'other' and is non-blocking.",
        vendor_pack(**{"coi.coverage": "USD 1,000,000"}) + [
            {"name": "Covering Letter", "text": covering_letter()},
        ],
    )
    add(
        "TC-05", "Mixed date and money formats", "clean",
        "Dates written as '15 Jan 2026', '30 June 2027', 'March 31, 2027', '12 April 2024', '01-Dec-2026'; coverage as 'USD 1.25 Million'.",
        "PASS", ["ALL_CHECKS_PASSED"],
        "All date formats parse to the same calendar dates; 'USD 1.25 Million' parses to 1,250,000 USD >= minimum.",
        vendor_pack(**{
            "br.reg_date": "12 April 2024",
            "sc.valid_from": "15 Jan 2026",
            "sc.valid_until": "30 June 2027",
            "coi.end": "March 31, 2027",
            "coi.coverage": "USD 1.25 Million",
            "und.date": "01-Dec-2026",
        }),
    )

    # ---- FAIL (6) --------------------------------------------------------
    add(
        "TC-06", "Expired 1-Day Trap — certificate expired 1 day before check date", "trap",
        "Signature, seal and legal name are perfect; only Valid Until (2026-12-19) is one day before the check date 2026-12-20.",
        "FAIL", ["CERT_EXPIRED"],
        "Keyword-matching models read 'Valid Until' as present and pass it; date arithmetic on R-EXP-01 catches the 1-day expiry.",
        vendor_pack(**{"sc.valid_until": "2026-12-19"}),
    )
    add(
        "TC-07", "Coverage below minimum — USD 500,000 vs required USD 1,000,000", "trap",
        "COI is in force and names match, but Coverage Limit is USD 500,000.",
        "FAIL", ["COVERAGE_BELOW_MINIMUM"],
        "R-COI-01: 500,000 < 1,000,000 minimum (shortfall USD 500,000).",
        vendor_pack(**{"coi.coverage": "USD 500,000"}),
    )
    add(
        "TC-08", "Cross-document entity mismatch ('Component' vs 'Components')", "trap",
        "COI Insured is 'Suryodaya Precision Component Pvt. Ltd.' — one letter missing versus the other three documents.",
        "FAIL", ["ENTITY_NAME_MISMATCH"],
        "R-NAME-01 compares normalised legal names across all four documents; a one-letter difference is a mismatch.",
        vendor_pack(**{"coi.entity": "Suryodaya Precision Component Pvt. Ltd."}),
    )
    add(
        "TC-09", "Missing signature — undertaking signature line blank", "trap",
        "All fields valid, but the undertaking Signature line reads [blank].",
        "FAIL", ["MISSING_SIGNATURE"],
        "A blank signature line is a hard failure (R-SIGN-01), not an abstention: the document is plainly unsigned.",
        vendor_pack(**{"und.signature": "[blank]"}),
    )
    add(
        "TC-10", "Missing required document — undertaking not submitted", "trap",
        "Only three of the four required documents are uploaded.",
        "FAIL", ["MISSING_DOCUMENT"],
        "R-DOC-01 detects that the undertaking is absent; dependent rules are marked skipped.",
        vendor_pack()[:3],
    )
    add(
        "TC-11", "Wrong document — tax invoice uploaded instead of safety certificate", "trap",
        "The pack contains business registration, COI, undertaking and a TAX INVOICE in place of the safety certificate.",
        "FAIL", ["MISSING_DOCUMENT", "WRONG_DOCUMENT"],
        "The invoice is classified as a document from another process (R-DOC-02 WRONG_DOCUMENT); the safety certificate is then missing (R-DOC-01).",
        [vendor_pack()[0], {"name": "Tax Invoice", "text": tax_invoice()}, vendor_pack()[2], vendor_pack()[3]],
    )

    # ---- ABSTAIN (4) -----------------------------------------------------
    add(
        "TC-12", "Blurred Valid Until on safety certificate → ABSTAIN", "abstain",
        "Safety certificate Valid Until reads [blurred]; everything else is clean.",
        "ABSTAIN", ["UNREADABLE_VALID_UNTIL"],
        "The expiry value is unreadable; the engine does not guess and refers the case to a human reviewer (confidence 0).",
        vendor_pack(**{"sc.valid_until": "[blurred]"}),
    )
    add(
        "TC-13", "Illegible undertaking signature → ABSTAIN", "abstain",
        "Undertaking Signature reads '[illegible — ink smudged]'.",
        "ABSTAIN", ["ILLEGIBLE_SIGNATURE"],
        "We cannot tell whether the undertaking is signed; guessing 'signed' would be a silent error, so the case abstains.",
        vendor_pack(**{"und.signature": "[illegible — ink smudged]"}),
    )
    add(
        "TC-14", "Occluded coverage limit on COI → ABSTAIN", "abstain",
        "COI Coverage Limit reads 'USD [obscured by ink stamp]'.",
        "ABSTAIN", ["UNREADABLE_COVERAGE_LIMIT"],
        "Coverage limit is masked by an ink stamp; cannot confirm it meets USD 1,000,000 → human review.",
        vendor_pack(**{"coi.coverage": "USD [obscured by ink stamp]"}),
    )
    add(
        "TC-15", "Low OCR confidence on Valid Until (0.62 < 0.80) → ABSTAIN", "abstain",
        "Safety certificate Valid Until reads '2027-06-30 (OCR confidence: 0.62)'.",
        "ABSTAIN", ["LOW_CONFIDENCE_VALID_UNTIL"],
        "Confidence 0.62 is below the 0.80 acceptance threshold, so the value is not trusted for an automated decision.",
        vendor_pack(**{"sc.valid_until": "2027-06-30 (OCR confidence: 0.62)"}),
    )

    return cases


def build_seeds() -> list[dict]:
    return [
        {
            "id": "clean-vendor",
            "title": "Vendor Compliance — Clean Pack",
            "subtitle": "4 valid documents · auto-clear path",
            "playbook_id": "vendor-compliance",
            "as_of": AS_OF,
            "documents": vendor_pack(),
        },
        {
            "id": "expense-trap",
            "title": "Invoice + Receipt — Amount Trap",
            "subtitle": "Tax invoice ₹48,380 vs receipt ₹45,000",
            "playbook_id": "expense-claim",
            "as_of": AS_OF,
            "documents": [
                {"name": "Tax Invoice", "text": tax_invoice()},
                {"name": "Cash Receipt", "text": cash_receipt(amount="INR 45,000")},
            ],
        },
        {
            "id": "contract-abstain",
            "title": "Application + Contract — Blurred Scan",
            "subtitle": "Blurred term + illegible buyer signature",
            "playbook_id": "contract-intake",
            "as_of": AS_OF,
            "documents": [
                {"name": "Registration Application", "text": registration_application()},
                {"name": "Service Agreement", "text": service_agreement(term="[blurred] months", signed_buyer="[illegible]")},
            ],
        },
    ]


def build_sample_json_pack() -> dict:
    return {
        "playbook_id": "vendor-compliance",
        "as_of": AS_OF,
        "documents": [
            {
                "name": "Business Registration (JSON)",
                "type": "business_registration",
                "fields": {
                    "entity_name": VENDOR, "registration_no": VENDOR_REG_NO,
                    "registered_on": "2024-04-12", "certificate_status": "Active",
                },
            },
            {
                "name": "Safety Certificate (JSON)",
                "type": "safety_certificate",
                "fields": {
                    "certificate_no": "SAFE-2026-0417", "entity_name": VENDOR,
                    "valid_from": "2026-01-15", "valid_until": "2027-06-30",
                    "standard": "ISO 45001:2018",
                },
            },
            {
                "name": "Insurance COI (JSON)",
                "type": "insurance_coi",
                "fields": {
                    "policy_no": "CGL-SYN-2026-880417", "insurer": "Kaveri General Insurance Co. (fictional)",
                    "entity_name": VENDOR, "valid_from": "2026-04-01", "valid_until": "2027-03-31",
                    "coverage_limit": "USD 1,000,000",
                },
            },
            {
                "name": "Undertaking (JSON)",
                "type": "undertaking",
                "fields": {
                    "entity_name": VENDOR, "signatory": "Ananya Kulkarni, Director",
                    "signed": True, "date_signed": "2026-12-01",
                },
            },
        ],
    }


def main() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    cases = build_cases()
    dist = {"PASS": 0, "FAIL": 0, "ABSTAIN": 0}
    for c in cases:
        dist[c["expected"]["decision"]] += 1
    bundle = {
        "meta": {
            "suite": "patram-track1-vendor-compliance",
            "version": "1.0",
            "scenario": "Vendor Compliance & Safety Certificate Gatekeeper (Track 1: Paperwork on autopilot)",
            "default_as_of": AS_OF,
            "cases": len(cases),
            "distribution": dist,
            "expected_written_before_run": True,
            "data_policy": "100% synthetic English documents. No real Aadhaar, PAN, bank or medical records; all names, numbers and authorities are fictional.",
            "abstain_rule": "Values that are blurred/occluded (confidence 0) or read with OCR confidence < 0.80 are never guessed: the case is ABSTAINED with a reason code for human review.",
            "precedence": "FAIL (any hard rule violation) > ABSTAIN (any unreadable/low-confidence item) > PASS.",
            "generated_by": "scripts/build_data.py",
        },
        "cases": cases,
    }
    (DATA / "test-cases.json").write_text(json.dumps(bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    seeds = {
        "meta": {"note": "One-click demo packs (synthetic). as_of 2026-12-20.", "as_of": AS_OF},
        "seeds": build_seeds(),
    }
    (DATA / "seeds.json").write_text(json.dumps(seeds, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (DATA / "sample-json-pack.json").write_text(
        json.dumps(build_sample_json_pack(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote data/test-cases.json ({len(cases)} cases: {dist})")
    print("wrote data/seeds.json (3 seeds)")
    print("wrote data/sample-json-pack.json")


if __name__ == "__main__":
    main()
