"""Playbook definitions: document kinds, field specs, classification keywords and rule configs.

A playbook is one end-to-end paperwork process (e.g. Vendor Compliance Clearance).
The deterministic engine is generic: classification, extraction, validation and the
auto-filled form are all driven by these definitions.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

DEFAULT_AS_OF = os.environ.get("PAPERWORK_AS_OF", "2026-12-20")

# Human decision labels for each machine decision.
DECISION_LABELS = {
    "PASS": "AUTO-CLEARED",
    "FAIL": "REJECTED — RETURN TO VENDOR",
    "ABSTAIN": "REFERRED TO HUMAN REVIEW",
}


@dataclass(frozen=True)
class FieldSpec:
    key: str
    label: str
    aliases: tuple[str, ...]
    parser: str = "text"  # text | date | money | int | signature | paid_stamp


@dataclass(frozen=True)
class DocKindSpec:
    kind: str
    label: str
    keywords: tuple[tuple[str, float], ...]
    fields: tuple[FieldSpec, ...]


@dataclass(frozen=True)
class Playbook:
    id: str
    name: str
    short_name: str
    description: str
    required_docs: tuple[str, ...]
    form_title: str
    form_prefix: str
    options: dict[str, Any] = field(default_factory=dict)
    rules: tuple[tuple[str, str, str], ...] = ()  # (rule_id, name, description) for display


# ---------------------------------------------------------------------------
# Document kinds (shared across playbooks)
# ---------------------------------------------------------------------------

DOC_KINDS: dict[str, DocKindSpec] = {
    "business_registration": DocKindSpec(
        kind="business_registration",
        label="Business Registration Certificate",
        keywords=(
            ("udyam registration", 3.0),
            ("registration certificate", 2.5),
            ("certificate of incorporation", 3.0),
            ("business registration", 3.0),
            ("enterprise name", 2.0),
            ("date of registration", 2.0),
            ("registration no", 1.5),
        ),
        fields=(
            FieldSpec("entity_name", "Company / Enterprise Name",
                      ("Enterprise Name", "Name of Enterprise", "Legal Name", "Company Name", "Business Name")),
            FieldSpec("registration_no", "Registration No.",
                      ("Registration No", "Registration Number", "UDYAM Registration No", "UDYAM Registration Number")),
            FieldSpec("registered_on", "Date of Registration", ("Date of Registration", "Registration Date"), "date"),
            FieldSpec("certificate_status", "Certificate Status", ("Certificate Status", "Status")),
            FieldSpec("signatory", "Authorised Signatory", ("Authorised Signatory", "Authorized Signatory")),
        ),
    ),
    "safety_certificate": DocKindSpec(
        kind="safety_certificate",
        label="Occupational Safety Certificate",
        keywords=(
            ("occupational safety", 3.0),
            ("iso 45001", 3.0),
            ("iso 9001", 2.0),
            ("safety certificate", 3.0),
            ("safety & health", 2.0),
            ("safety and health", 2.0),
            ("certificate no", 1.0),
            ("valid until", 0.5),
        ),
        fields=(
            FieldSpec("certificate_no", "Certificate No.", ("Certificate No", "Certificate Number")),
            FieldSpec("entity_name", "Issued To", ("Issued To", "Awarded To", "Certificate Holder", "Company Name", "Legal Name")),
            FieldSpec("valid_from", "Valid From", ("Valid From", "Issue Date", "Date of Issue"), "date"),
            FieldSpec("valid_until", "Valid Until", ("Valid Until", "Expiry Date", "Valid To", "Expires On"), "date"),
            FieldSpec("standard", "Standard", ("Standard", "Certification Standard")),
            FieldSpec("signatory", "Authorised Signatory", ("Authorised Signatory", "Authorized Signatory")),
            FieldSpec("certificate_status", "Certificate Status", ("Certificate Status", "Status")),
        ),
    ),
    "insurance_coi": DocKindSpec(
        kind="insurance_coi",
        label="Certificate of Insurance (COI)",
        keywords=(
            ("certificate of insurance", 3.5),
            ("insurance policy", 2.5),
            ("policy no", 2.0),
            ("coverage limit", 2.0),
            ("insurer", 1.5),
            ("insured", 1.0),
        ),
        fields=(
            FieldSpec("policy_no", "Policy No.", ("Policy No", "Policy Number")),
            FieldSpec("insurer", "Insurer", ("Insurer", "Issuing Insurer", "Insurance Company")),
            FieldSpec("entity_name", "Insured", ("Insured", "Insured Name", "Named Insured")),
            FieldSpec("valid_from", "Policy Start", ("Policy Start", "Valid From", "Policy From", "Period From"), "date"),
            FieldSpec("valid_until", "Policy End", ("Policy End", "Valid Until", "Policy To", "Period To"), "date"),
            FieldSpec("coverage_limit", "Coverage Limit",
                      ("Coverage Limit", "Limit of Liability", "Coverage Limit (USD)", "Sum Insured"), "money"),
            FieldSpec("policy_status", "Policy Status", ("Policy Status", "Status")),
        ),
    ),
    "undertaking": DocKindSpec(
        kind="undertaking",
        label="Undertaking / Self-Declaration",
        keywords=(
            ("undertaking", 3.0),
            ("self-declaration", 2.5),
            ("hereby declare", 1.5),
            ("declarant entity", 2.0),
            ("declaration of compliance", 2.0),
        ),
        fields=(
            FieldSpec("entity_name", "Declarant Entity",
                      ("Declarant Entity", "Declaring Entity", "Entity Name", "Company Name", "Legal Name")),
            FieldSpec("signatory", "Authorised Signatory", ("Authorised Signatory", "Authorized Signatory", "Signatory")),
            FieldSpec("signed", "Signature", ("Signature", "Signed By"), "signature"),
            FieldSpec("date_signed", "Date Signed", ("Date Signed", "Date"), "date"),
        ),
    ),
    "invoice": DocKindSpec(
        kind="invoice",
        label="Tax Invoice",
        keywords=(
            ("tax invoice", 3.0),
            ("invoice no", 2.0),
            ("invoice date", 1.5),
            ("bill to", 1.5),
            ("subtotal", 1.0),
            ("gstin", 0.5),
        ),
        fields=(
            FieldSpec("invoice_no", "Invoice No.", ("Invoice No", "Invoice Number")),
            FieldSpec("invoice_date", "Invoice Date", ("Invoice Date", "Date of Invoice"), "date"),
            FieldSpec("vendor_name", "Vendor", ("Vendor", "Supplier Name", "Seller")),
            FieldSpec("bill_to", "Bill To", ("Bill To", "Buyer", "Customer")),
            FieldSpec("gstin", "GSTIN", ("GSTIN", "Vendor GSTIN", "GST No")),
            FieldSpec("total", "Total", ("Grand Total", "Total Amount", "Total", "Amount Due"), "money"),
        ),
    ),
    "receipt": DocKindSpec(
        kind="receipt",
        label="Payment Receipt",
        keywords=(
            ("cash receipt", 3.0),
            ("receipt no", 2.0),
            ("amount received", 2.0),
            ("payment method", 1.5),
            ("receipt date", 1.5),
            ("received from", 1.0),
            ("amount paid", 1.0),
        ),
        fields=(
            FieldSpec("receipt_no", "Receipt No.", ("Receipt No", "Receipt Number")),
            FieldSpec("receipt_date", "Receipt Date", ("Receipt Date", "Date Paid", "Date"), "date"),
            FieldSpec("vendor_name", "Vendor", ("Vendor", "Payee", "Seller", "Received From")),
            FieldSpec("amount_paid", "Amount Paid", ("Amount Paid", "Amount Received", "Total Paid", "Total"), "money"),
            FieldSpec("payment_method", "Payment Method", ("Payment Method", "Paid By", "Mode of Payment")),
            FieldSpec("paid_stamp", "Paid Stamp", ("Paid Stamp", "Payment Status", "Stamp"), "paid_stamp"),
        ),
    ),
    "application": DocKindSpec(
        kind="application",
        label="Service Provider Registration Application",
        keywords=(
            ("registration application", 3.0),
            ("application form", 2.5),
            ("application no", 1.5),
            ("applicant name", 2.0),
            ("requested start date", 1.5),
            ("estimated annual value", 1.5),
        ),
        fields=(
            FieldSpec("application_no", "Application No.", ("Application No", "Application Number")),
            FieldSpec("applicant_name", "Applicant Name", ("Applicant Name", "Applicant", "Name of Applicant")),
            FieldSpec("signatory_name", "Signatory Name", ("Signatory Name", "Authorised Signatory", "Authorized Signatory")),
            FieldSpec("requested_start_date", "Requested Start Date", ("Requested Start Date", "Start Date"), "date"),
            FieldSpec("estimated_annual_value", "Estimated Annual Value",
                      ("Estimated Annual Value", "Estimated Value", "Annual Value Estimate"), "money"),
            FieldSpec("category", "Category", ("Category", "Category of Supply")),
            FieldSpec("signed", "Signature", ("Signature", "Signed By"), "signature"),
        ),
    ),
    "contract": DocKindSpec(
        kind="contract",
        label="Service Agreement / Contract",
        keywords=(
            ("service agreement", 3.0),
            ("contract no", 1.5),
            ("effective date", 1.5),
            ("annual value", 1.0),
            ("payment terms", 1.5),
            ("signed by", 1.0),
            ("agreement", 0.5),
        ),
        fields=(
            FieldSpec("contract_no", "Contract No.", ("Contract No", "Contract Number", "Agreement No")),
            FieldSpec("counterparty_name", "Counterparty", ("Counterparty", "Service Provider", "Company Name")),
            FieldSpec("effective_date", "Effective Date", ("Effective Date", "Start Date"), "date"),
            FieldSpec("term_months", "Term", ("Term (months)", "Term", "Contract Term"), "int"),
            FieldSpec("annual_value", "Annual Value", ("Annual Value", "Contract Value", "Annual Contract Value"), "money"),
            FieldSpec("payment_terms_days", "Payment Terms", ("Payment Terms", "Payment Terms (days)"), "int"),
            FieldSpec("signed_by_provider", "Signed By (Service Provider)",
                      ("Signed By (Service Provider)", "Signed By (Provider)", "Provider Signature"), "signature"),
            FieldSpec("signed_by_buyer", "Signed By (Buyer)",
                      ("Signed By (Buyer)", "Signed By (Client)", "Buyer Signature"), "signature"),
        ),
    ),
}

# Kinds that belong to another process — uploading one of these is a wrong-document error.
ALL_PLAYBOOK_KINDS = tuple(DOC_KINDS.keys())

# ---------------------------------------------------------------------------
# Playbooks
# ---------------------------------------------------------------------------

VENDOR_COMPLIANCE = Playbook(
    id="vendor-compliance",
    name="Vendor Compliance & Safety Certificate Gatekeeper",
    short_name="Vendor Compliance",
    description=(
        "Quarterly vendor compliance clearance: business registration, occupational safety "
        "certificate, certificate of insurance and signed undertaking are classified, "
        "extracted, cross-checked against policy rules and routed to auto-clear / reject / human review."
    ),
    required_docs=("business_registration", "safety_certificate", "insurance_coi", "undertaking"),
    form_title="Vendor Compliance Clearance Form",
    form_prefix="VCC",
    options={
        "min_coverage_usd": 1000000.0,
        "coverage_currency": "USD",
        "registration_pattern": r"^UDYAM-[A-Z]{2}-\d{2}-\d{6}$",
        "confidence_threshold": 0.80,
    },
    rules=(
        ("R-DOC-01", "Required documents present", "All four compliance documents must be submitted."),
        ("R-DOC-02", "Accepted document types", "A document that belongs to another process (e.g. an invoice) is not accepted."),
        ("R-EXP-01", "Safety certificate validity", "Safety certificate Valid Until must be on or after the check date."),
        ("R-EXP-02", "Insurance validity", "Certificate of insurance Policy End must be on or after the check date."),
        ("R-COI-01", "Coverage limit", "Coverage limit must be at least USD 1,000,000."),
        ("R-NAME-01", "Entity name consistency", "Legal entity name must match across all four documents (cosmetic variants allowed)."),
        ("R-REG-01", "Registration number", "Registration number must be present in UDYAM-XX-00-000000 format."),
        ("R-SIGN-01", "Undertaking signature", "The undertaking must carry a signature."),
    ),
)

EXPENSE_CLAIM = Playbook(
    id="expense-claim",
    name="Expense Claim Evidence Audit",
    short_name="Expense Claim",
    description=(
        "Reimbursement gate: a tax invoice and its payment receipt are cross-checked for amount, "
        "vendor, claim window, GSTIN format and the per-claim policy cap."
    ),
    required_docs=("invoice", "receipt"),
    form_title="Expense Reimbursement Voucher",
    form_prefix="ERV",
    options={
        "cap_inr": 50000.0,
        "window_days": 30,
        "gstin_pattern": r"^SYN-GST-\d{4}$",
        "confidence_threshold": 0.80,
    },
    rules=(
        ("R-DOC-01", "Required documents present", "Both the invoice and the payment receipt must be submitted."),
        ("R-DOC-02", "Accepted document types", "Documents from another process are not accepted."),
        ("R-AMT-01", "Amount match", "Invoice total must equal the amount paid on the receipt."),
        ("R-VEN-01", "Vendor match", "Vendor name must match between invoice and receipt."),
        ("R-DATE-01", "Claim window", "Invoice date must fall within 30 days before the check date."),
        ("R-GST-01", "GSTIN format", "Invoice GSTIN must follow the synthetic SYN-GST-0000 format."),
        ("R-CAP-01", "Policy cap", "Claim total must not exceed INR 50,000."),
        ("R-PAY-01", "Payment confirmation", "Receipt must carry a PAID stamp."),
    ),
)

CONTRACT_INTAKE = Playbook(
    id="contract-intake",
    name="Service Contract Intake Review",
    short_name="Contract Intake",
    description=(
        "Contract intake gate: the registration application and the service agreement are compared "
        "for entity, value, term, payment terms, effective date and dual signature."
    ),
    required_docs=("application", "contract"),
    form_title="Contract Intake Approval Sheet",
    form_prefix="CIA",
    options={
        "max_term_months": 12,
        "max_payment_terms_days": 45,
        "confidence_threshold": 0.80,
    },
    rules=(
        ("R-DOC-01", "Required documents present", "Both the application and the contract must be submitted."),
        ("R-DOC-02", "Accepted document types", "Documents from another process are not accepted."),
        ("R-ID-01", "Entity match", "Applicant name must match the contract counterparty."),
        ("R-TERM-01", "Term limit", "Contract term must not exceed 12 months."),
        ("R-VAL-01", "Value match", "Contract annual value must equal the application estimate."),
        ("R-PAY-01", "Payment terms", "Payment terms must not exceed Net 45 days."),
        ("R-EFF-01", "Effective date", "Effective date must be on or after the check date."),
        ("R-SIGN-01", "Dual signature", "Both the service provider and the buyer must sign."),
    ),
)

PLAYBOOKS: dict[str, Playbook] = {
    VENDOR_COMPLIANCE.id: VENDOR_COMPLIANCE,
    EXPENSE_CLAIM.id: EXPENSE_CLAIM,
    CONTRACT_INTAKE.id: CONTRACT_INTAKE,
}


def get_playbook(playbook_id: str) -> Playbook:
    if playbook_id not in PLAYBOOKS:
        raise KeyError(f"Unknown playbook: {playbook_id}")
    return PLAYBOOKS[playbook_id]


def doc_kind_label(kind: str) -> str:
    if kind in DOC_KINDS:
        return DOC_KINDS[kind].label
    if kind == "other":
        return "Unrecognised / supporting document"
    return kind
