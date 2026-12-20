"""Rule engine: deterministic checks over extracted fields (Check rules in Patram Playground terms).

Decision precedence (documented business rule):
    any FAIL  ->  FAIL   (a human would reject / return the pack)
    else any ABSTAIN -> ABSTAIN (unreadable or low-confidence evidence is never guessed;
                                  the case is referred to a human reviewer)
    else      ->  PASS
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Callable

from .models import (
    CHECK_ABSTAIN,
    CHECK_FAIL,
    CHECK_PASS,
    CHECK_SKIPPED,
    DECISION_ABSTAIN,
    DECISION_FAIL,
    DECISION_PASS,
    CheckResult,
    DocumentResult,
    FieldValue,
)
from .parsers import CONFIDENCE_THRESHOLD, format_money, normalize_entity
from .playbooks import DOC_KINDS, Playbook, doc_kind_label


def _chk(
    rule_id: str, name: str, status: str, reason_code: str | None, message: str, *,
    evidence: list[str] | None = None, expected: str | None = None, actual: str | None = None,
) -> CheckResult:
    return CheckResult(
        rule_id=rule_id, name=name, status=status, reason_code=reason_code, message=message,
        evidence=evidence or [], expected=expected, actual=actual,
    )


def _index(docs: list[DocumentResult], playbook: Playbook) -> tuple[dict[str, DocumentResult], list[DocumentResult], list[DocumentResult]]:
    """Return (by_kind, foreign_known_docs, duplicates)."""
    by_kind: dict[str, DocumentResult] = {}
    foreign: list[DocumentResult] = []
    dup: list[DocumentResult] = []
    for d in docs:
        if d.kind in DOC_KINDS:
            if d.kind in playbook.required_docs:
                if d.kind in by_kind:
                    dup.append(d)
                else:
                    by_kind[d.kind] = d
            else:
                foreign.append(d)
    return by_kind, foreign, dup


def _doc_presence_checks(docs: list[DocumentResult], playbook: Playbook) -> list[CheckResult]:
    by_kind, foreign, _dup = _index(docs, playbook)
    missing = [k for k in playbook.required_docs if k not in by_kind]
    checks: list[CheckResult] = []
    if missing:
        checks.append(_chk(
            "R-DOC-01", "Required documents present", CHECK_FAIL, "MISSING_DOCUMENT",
            "Missing required document(s): " + ", ".join(doc_kind_label(k) for k in missing) + ".",
            evidence=[f"missing:{k}" for k in missing],
            expected=f"{len(playbook.required_docs)} required documents",
            actual=f"{len(playbook.required_docs) - len(missing)} present",
        ))
    else:
        checks.append(_chk(
            "R-DOC-01", "Required documents present", CHECK_PASS, None,
            f"All {len(playbook.required_docs)} required document types present.",
            actual=f"{len(playbook.required_docs)}/{len(playbook.required_docs)} present",
        ))
    if foreign:
        for d in foreign:
            checks.append(_chk(
                "R-DOC-02", "Accepted document types", CHECK_FAIL, "WRONG_DOCUMENT",
                f"'{d.name}' was classified as {d.kind_label} ({d.kind}), which belongs to another process "
                f"and is not accepted here (required kinds: {', '.join(playbook.required_docs)}).",
                evidence=[f"{d.doc_id}:{d.kind}"], expected="one of the required document types", actual=d.kind,
            ))
    else:
        checks.append(_chk(
            "R-DOC-02", "Accepted document types", CHECK_PASS, None,
            "No unexpected document types uploaded.",
        ))
    return checks


# ---------------------------------------------------------------------------
# Field-state helper: never guess on unreadable / low-confidence values
# ---------------------------------------------------------------------------

def _state_verdict(
    fv: FieldValue | None, *, rule_id: str, name: str, subject: str,
    missing_code: str, unreadable_code: str, lowconf_code: str,
    evidence: str, fail_on_missing: bool = True,
) -> CheckResult | None:
    """Return a short-circuit CheckResult when the field cannot be used, else None."""
    if fv is None or fv.status == "missing":
        msg = f"{subject} is missing or blank."
        status, code = (CHECK_FAIL, missing_code) if fail_on_missing else (CHECK_ABSTAIN, missing_code)
        return _chk(rule_id, name, status, code, msg, evidence=[evidence])
    if fv.status == "unreadable":
        return _chk(
            rule_id, name, CHECK_ABSTAIN, unreadable_code,
            f"{subject} is unreadable in the scan (blurred/occluded) — value not guessed; refer to a human reviewer.",
            evidence=[evidence], actual=str(fv.raw),
        )
    if fv.status == "low_confidence":
        return _chk(
            rule_id, name, CHECK_ABSTAIN, lowconf_code,
            f"{subject} was read with low OCR confidence ({fv.confidence:.2f} < {CONFIDENCE_THRESHOLD:.2f}) — "
            "referred to a human reviewer.",
            evidence=[evidence], actual=str(fv.value if fv.value is not None else fv.raw),
        )
    return None


def _date_rule(
    checks: list[CheckResult], *, rule_id: str, name: str, doc: DocumentResult | None,
    key: str, as_of: date, subject: str, date_label: str,
    expired_code: str, missing_code: str, unreadable_code: str, lowconf_code: str,
) -> None:
    if doc is None:
        checks.append(_chk(rule_id, name, CHECK_SKIPPED, None, f"{subject} not provided — check skipped (see R-DOC-01)."))
        return
    fv = doc.fields.get(key)
    short = _state_verdict(
        fv, rule_id=rule_id, name=name, subject=f"{subject} {date_label}",
        missing_code=missing_code, unreadable_code=unreadable_code, lowconf_code=lowconf_code,
        evidence=f"{doc.kind}.{key}",
    )
    if short is not None:
        checks.append(short)
        return
    assert fv is not None
    d = date.fromisoformat(fv.value)
    delta = (d - as_of).days
    if delta >= 0:
        if delta == 0:
            msg = f"{subject} {date_label} is {d.isoformat()} — valid through the check date (inclusive boundary)."
        else:
            msg = f"{subject} {date_label} is {d.isoformat()} — {delta} day(s) remaining at check date {as_of.isoformat()}."
        checks.append(_chk(rule_id, name, CHECK_PASS, None, msg,
                           evidence=[f"{doc.kind}.{key}"], expected=f">= {as_of.isoformat()}", actual=d.isoformat()))
        return
    expired_days = -delta
    checks.append(_chk(
        rule_id, name, CHECK_FAIL, expired_code,
        f"{subject} {date_label} is {d.isoformat()} — EXPIRED {expired_days} day(s) before check date {as_of.isoformat()}.",
        evidence=[f"{doc.kind}.{key}"], expected=f">= {as_of.isoformat()}", actual=d.isoformat(),
    ))


def _money_compare(
    a: dict[str, Any] | None, b: dict[str, Any] | None,
) -> tuple[bool, str]:
    if a and b and a.get("currency") and b.get("currency") and a["currency"] != b["currency"]:
        return False, "currency mismatch"
    return abs(float(a.get("amount", 0)) - float(b.get("amount", 0))) <= 0.5, "amount"


# ---------------------------------------------------------------------------
# Playbook: vendor-compliance (Track 1 hero scenario)
# ---------------------------------------------------------------------------

def validate_vendor_compliance(docs: list[DocumentResult], as_of: date, playbook: Playbook) -> list[CheckResult]:
    checks = _doc_presence_checks(docs, playbook)
    by_kind, _foreign, _dup = _index(docs, playbook)
    opts = playbook.options

    # R-EXP-01 safety certificate validity (inclusive boundary on Valid Until)
    _date_rule(
        checks, rule_id="R-EXP-01", name="Safety certificate validity",
        doc=by_kind.get("safety_certificate"), key="valid_until", as_of=as_of,
        subject="Safety certificate", date_label="Valid Until",
        expired_code="CERT_EXPIRED", missing_code="CERT_VALID_UNTIL_MISSING",
        unreadable_code="UNREADABLE_VALID_UNTIL", lowconf_code="LOW_CONFIDENCE_VALID_UNTIL",
    )

    # R-EXP-02 insurance validity
    _date_rule(
        checks, rule_id="R-EXP-02", name="Insurance validity",
        doc=by_kind.get("insurance_coi"), key="valid_until", as_of=as_of,
        subject="Certificate of insurance", date_label="Policy End",
        expired_code="INSURANCE_EXPIRED", missing_code="INSURANCE_VALID_UNTIL_MISSING",
        unreadable_code="UNREADABLE_INSURANCE_VALID_UNTIL", lowconf_code="LOW_CONFIDENCE_INSURANCE_VALID_UNTIL",
    )

    # R-COI-01 coverage limit
    coi = by_kind.get("insurance_coi")
    if coi is None:
        checks.append(_chk("R-COI-01", "Coverage limit", CHECK_SKIPPED, None,
                           "Certificate of insurance not provided — check skipped (see R-DOC-01)."))
    else:
        min_cov = float(opts["min_coverage_usd"])
        fv = coi.fields.get("coverage_limit")
        short = _state_verdict(
            fv, rule_id="R-COI-01", name="Coverage limit", subject="Certificate of insurance Coverage Limit",
            missing_code="COVERAGE_LIMIT_MISSING", unreadable_code="UNREADABLE_COVERAGE_LIMIT",
            lowconf_code="LOW_CONFIDENCE_COVERAGE_LIMIT", evidence="insurance_coi.coverage_limit",
        )
        if short is not None:
            checks.append(short)
        else:
            assert fv is not None
            money = fv.value
            amount = float(money.get("amount", 0))
            currency = money.get("currency")
            if currency and currency != opts.get("coverage_currency", "USD"):
                checks.append(_chk(
                    "R-COI-01", "Coverage limit", CHECK_ABSTAIN, "COVERAGE_CURRENCY_REVIEW",
                    f"Coverage limit is stated in {currency}; policy minimum is defined in {opts.get('coverage_currency', 'USD')} "
                    "— currency conversion needs a human reviewer.",
                    evidence=["insurance_coi.coverage_limit"], actual=format_money(money),
                ))
            elif amount >= min_cov:
                checks.append(_chk(
                    "R-COI-01", "Coverage limit", CHECK_PASS, None,
                    f"Coverage limit {format_money(money)} meets the USD {min_cov:,.0f} minimum.",
                    evidence=["insurance_coi.coverage_limit"], expected=f">= USD {min_cov:,.0f}", actual=format_money(money),
                ))
            else:
                shortfall = min_cov - amount
                checks.append(_chk(
                    "R-COI-01", "Coverage limit", CHECK_FAIL, "COVERAGE_BELOW_MINIMUM",
                    f"Coverage limit {format_money(money)} is below the required minimum USD {min_cov:,.0f} "
                    f"(shortfall USD {shortfall:,.0f}).",
                    evidence=["insurance_coi.coverage_limit"], expected=f">= USD {min_cov:,.0f}", actual=format_money(money),
                ))

    # R-NAME-01 entity name consistency across required documents
    present = [k for k in playbook.required_docs if k in by_kind]
    entries: list[tuple[str, FieldValue | None]] = [(k, by_kind[k].fields.get("entity_name")) for k in present]
    missing_kinds = [k for k, fv in entries if fv is None or fv.status == "missing"]
    unreadable_kinds = [k for k, fv in entries if fv is not None and fv.status == "unreadable"]
    lowconf_kinds = [k for k, fv in entries if fv is not None and fv.status == "low_confidence"]
    usable = [(k, fv.value, normalize_entity(fv.value)) for k, fv in entries if fv is not None and fv.status == "ok"]
    distinct: dict[str, list[tuple[str, str]]] = {}
    for k, v, n in usable:
        distinct.setdefault(n, []).append((k, v))

    if len(distinct) > 1:
        ref = next((x for x in usable if x[0] == "business_registration"), usable[0])
        differing = [(k, v) for k, v, n in usable if n != ref[2]]
        detail = "; ".join(f"{doc_kind_label(k)} = '{v}'" for k, v in differing)
        checks.append(_chk(
            "R-NAME-01", "Entity name consistency", CHECK_FAIL, "ENTITY_NAME_MISMATCH",
            f"Entity name mismatch: expected '{ref[1]}' (from {doc_kind_label(ref[0])}), found {detail}.",
            evidence=[f"{k}.entity_name" for k, _ in differing],
            expected=ref[1], actual="; ".join(v for _, v in differing),
        ))
    elif missing_kinds:
        checks.append(_chk(
            "R-NAME-01", "Entity name consistency", CHECK_FAIL, "ENTITY_NAME_MISSING",
            "Entity name missing on: " + ", ".join(doc_kind_label(k) for k in missing_kinds) + ".",
            evidence=[f"{k}.entity_name" for k in missing_kinds],
        ))
    elif unreadable_kinds or lowconf_kinds:
        all_bad = unreadable_kinds + lowconf_kinds
        code = "UNREADABLE_ENTITY_NAME" if unreadable_kinds else "LOW_CONFIDENCE_ENTITY_NAME"
        checks.append(_chk(
            "R-NAME-01", "Entity name consistency", CHECK_ABSTAIN, code,
            "Entity name could not be confirmed on: " + ", ".join(doc_kind_label(k) for k in all_bad)
            + " — cross-document consistency needs a human reviewer.",
            evidence=[f"{k}.entity_name" for k in all_bad],
        ))
    elif len(distinct) == 1:
        ref_name = usable[0][1]
        checks.append(_chk(
            "R-NAME-01", "Entity name consistency", CHECK_PASS, None,
            f"Entity name matches across {len(usable)} document(s): '{ref_name}'.",
            evidence=[f"{k}.entity_name" for k, _, _ in usable], actual=ref_name,
        ))
    else:
        checks.append(_chk("R-NAME-01", "Entity name consistency", CHECK_SKIPPED, None,
                           "No documents to compare entity names."))

    # R-REG-01 registration number present and well-formed
    br = by_kind.get("business_registration")
    if br is None:
        checks.append(_chk("R-REG-01", "Registration number", CHECK_SKIPPED, None,
                           "Business registration certificate not provided — check skipped (see R-DOC-01)."))
    else:
        fv = br.fields.get("registration_no")
        short = _state_verdict(
            fv, rule_id="R-REG-01", name="Registration number", subject="Business registration Registration No.",
            missing_code="REGISTRATION_NO_MISSING", unreadable_code="UNREADABLE_REGISTRATION_NO",
            lowconf_code="LOW_CONFIDENCE_REGISTRATION_NO", evidence="business_registration.registration_no",
        )
        if short is not None:
            checks.append(short)
        else:
            assert fv is not None
            pattern = str(opts["registration_pattern"])
            if re.match(pattern, str(fv.value)):
                checks.append(_chk(
                    "R-REG-01", "Registration number", CHECK_PASS, None,
                    f"Registration number {fv.value} matches the UDYAM-XX-00-000000 format.",
                    evidence=["business_registration.registration_no"], actual=str(fv.value),
                ))
            else:
                checks.append(_chk(
                    "R-REG-01", "Registration number", CHECK_FAIL, "INVALID_REGISTRATION_NO",
                    f"Registration number '{fv.value}' does not match the required UDYAM-XX-00-000000 format.",
                    evidence=["business_registration.registration_no"], expected="UDYAM-XX-00-000000", actual=str(fv.value),
                ))

    # R-SIGN-01 undertaking signature
    und = by_kind.get("undertaking")
    if und is None:
        checks.append(_chk("R-SIGN-01", "Undertaking signature", CHECK_SKIPPED, None,
                           "Undertaking not provided — check skipped (see R-DOC-01)."))
    else:
        fv = und.fields.get("signed")
        if fv is None or fv.status == "missing":
            checks.append(_chk(
                "R-SIGN-01", "Undertaking signature", CHECK_FAIL, "MISSING_SIGNATURE",
                "The undertaking is unsigned (signature line is blank or missing).",
                evidence=["undertaking.signed"], expected="signed", actual="blank / missing",
            ))
        elif fv.status == "unreadable":
            checks.append(_chk(
                "R-SIGN-01", "Undertaking signature", CHECK_ABSTAIN, "ILLEGIBLE_SIGNATURE",
                "The signature area on the undertaking is illegible — cannot confirm it is signed; refer to a human reviewer.",
                evidence=["undertaking.signed"], actual=str(fv.raw),
            ))
        elif fv.status == "low_confidence":
            checks.append(_chk(
                "R-SIGN-01", "Undertaking signature", CHECK_ABSTAIN, "LOW_CONFIDENCE_SIGNATURE",
                f"The signature was read with low OCR confidence ({fv.confidence:.2f} < {CONFIDENCE_THRESHOLD:.2f}) — "
                "referred to a human reviewer.",
                evidence=["undertaking.signed"], actual=str(fv.raw),
            ))
        elif fv.value is True:
            checks.append(_chk(
                "R-SIGN-01", "Undertaking signature", CHECK_PASS, None,
                "Undertaking is signed.",
                evidence=["undertaking.signed"], actual="signed",
            ))
        else:
            checks.append(_chk(
                "R-SIGN-01", "Undertaking signature", CHECK_FAIL, "MISSING_SIGNATURE",
                "The undertaking is unsigned (signature line is blank or missing).",
                evidence=["undertaking.signed"], expected="signed", actual="blank / missing",
            ))

    return checks


# ---------------------------------------------------------------------------
# Playbook: expense-claim (invoice + receipt)
# ---------------------------------------------------------------------------

def validate_expense_claim(docs: list[DocumentResult], as_of: date, playbook: Playbook) -> list[CheckResult]:
    checks = _doc_presence_checks(docs, playbook)
    by_kind, _foreign, _dup = _index(docs, playbook)
    opts = playbook.options
    inv = by_kind.get("invoice")
    rec = by_kind.get("receipt")

    # R-AMT-01 invoice total == receipt amount paid
    if inv is None or rec is None:
        checks.append(_chk("R-AMT-01", "Amount match", CHECK_SKIPPED, None, "Invoice or receipt missing — check skipped."))
    else:
        fv_i = inv.fields.get("total")
        fv_r = rec.fields.get("amount_paid")
        short = None
        for fv, subj, ev in ((fv_i, "Invoice Total", "invoice.total"), (fv_r, "Receipt Amount Paid", "receipt.amount_paid")):
            short = _state_verdict(
                fv, rule_id="R-AMT-01", name="Amount match", subject=subj,
                missing_code="AMOUNT_MISSING", unreadable_code="UNREADABLE_AMOUNT",
                lowconf_code="LOW_CONFIDENCE_AMOUNT", evidence=ev,
            )
            if short:
                break
        if short:
            checks.append(short)
        else:
            assert fv_i is not None and fv_r is not None
            a, b = fv_i.value, fv_r.value
            ok, _ = _money_compare(a, b)
            if ok:
                checks.append(_chk("R-AMT-01", "Amount match", CHECK_PASS, None,
                                   f"Invoice total {format_money(a)} equals amount paid {format_money(b)}.",
                                   evidence=["invoice.total", "receipt.amount_paid"],
                                   actual=format_money(a)))
            elif (a.get("currency") and b.get("currency") and a["currency"] != b["currency"]):
                checks.append(_chk("R-AMT-01", "Amount match", CHECK_ABSTAIN, "CURRENCY_MISMATCH",
                                   f"Invoice is in {a['currency']} but receipt is in {b['currency']} — manual check required.",
                                   evidence=["invoice.total", "receipt.amount_paid"]))
            else:
                diff = abs(float(a.get("amount", 0)) - float(b.get("amount", 0)))
                checks.append(_chk("R-AMT-01", "Amount match", CHECK_FAIL, "AMOUNT_MISMATCH",
                                   f"Invoice total {format_money(a)} does not match amount paid {format_money(b)} "
                                   f"(difference {format_money({'amount': diff, 'currency': a.get('currency')})}).",
                                   evidence=["invoice.total", "receipt.amount_paid"],
                                   expected=format_money(a), actual=format_money(b)))

    # R-VEN-01 vendor match
    if inv is None or rec is None:
        checks.append(_chk("R-VEN-01", "Vendor match", CHECK_SKIPPED, None, "Invoice or receipt missing — check skipped."))
    else:
        fv_i = inv.fields.get("vendor_name")
        fv_r = rec.fields.get("vendor_name")
        short = None
        for fv, subj, ev in ((fv_i, "Invoice Vendor", "invoice.vendor_name"), (fv_r, "Receipt Received From", "receipt.vendor_name")):
            short = _state_verdict(fv, rule_id="R-VEN-01", name="Vendor match", subject=subj,
                                   missing_code="VENDOR_NAME_MISSING", unreadable_code="UNREADABLE_VENDOR_NAME",
                                   lowconf_code="LOW_CONFIDENCE_VENDOR_NAME", evidence=ev)
            if short:
                break
        if short:
            checks.append(short)
        else:
            assert fv_i is not None and fv_r is not None
            if normalize_entity(fv_i.value) == normalize_entity(fv_r.value):
                checks.append(_chk("R-VEN-01", "Vendor match", CHECK_PASS, None,
                                   f"Vendor name matches: '{fv_i.value}'.", evidence=["invoice.vendor_name", "receipt.vendor_name"]))
            else:
                checks.append(_chk("R-VEN-01", "Vendor match", CHECK_FAIL, "VENDOR_NAME_MISMATCH",
                                   f"Vendor name mismatch: invoice '{fv_i.value}' vs receipt '{fv_r.value}'.",
                                   evidence=["invoice.vendor_name", "receipt.vendor_name"],
                                   expected=str(fv_i.value), actual=str(fv_r.value)))

    # R-DATE-01 claim window
    if inv is None:
        checks.append(_chk("R-DATE-01", "Claim window", CHECK_SKIPPED, None, "Invoice missing — check skipped."))
    else:
        fv = inv.fields.get("invoice_date")
        short = _state_verdict(fv, rule_id="R-DATE-01", name="Claim window", subject="Invoice Invoice Date",
                               missing_code="INVOICE_DATE_MISSING", unreadable_code="UNREADABLE_INVOICE_DATE",
                               lowconf_code="LOW_CONFIDENCE_INVOICE_DATE", evidence="invoice.invoice_date")
        if short:
            checks.append(short)
        else:
            assert fv is not None
            d = date.fromisoformat(fv.value)
            age = (as_of - d).days
            window = int(opts["window_days"])
            if age < 0:
                checks.append(_chk("R-DATE-01", "Claim window", CHECK_FAIL, "INVOICE_DATE_IN_FUTURE",
                                   f"Invoice date {d.isoformat()} is after the check date {as_of.isoformat()}.",
                                   evidence=["invoice.invoice_date"], expected=f"<= {as_of.isoformat()}", actual=d.isoformat()))
            elif age > window:
                checks.append(_chk("R-DATE-01", "Claim window", CHECK_FAIL, "CLAIM_WINDOW_EXCEEDED",
                                   f"Invoice dated {d.isoformat()} is {age} day(s) before the check date "
                                   f"(claim window is {window} days).",
                                   evidence=["invoice.invoice_date"], expected=f"<= {window} days old", actual=f"{age} days old"))
            else:
                checks.append(_chk("R-DATE-01", "Claim window", CHECK_PASS, None,
                                   f"Invoice dated {d.isoformat()} is {age} day(s) old — within the {window}-day window.",
                                   evidence=["invoice.invoice_date"], actual=f"{age} days old"))

    # R-GST-01 GSTIN format
    if inv is None:
        checks.append(_chk("R-GST-01", "GSTIN format", CHECK_SKIPPED, None, "Invoice missing — check skipped."))
    else:
        fv = inv.fields.get("gstin")
        short = _state_verdict(fv, rule_id="R-GST-01", name="GSTIN format", subject="Invoice GSTIN",
                               missing_code="MISSING_GSTIN", unreadable_code="UNREADABLE_GSTIN",
                               lowconf_code="LOW_CONFIDENCE_GSTIN", evidence="invoice.gstin")
        if short:
            checks.append(short)
        elif re.match(str(opts["gstin_pattern"]), str(fv.value)):
            checks.append(_chk("R-GST-01", "GSTIN format", CHECK_PASS, None,
                               f"GSTIN {fv.value} matches the SYN-GST-0000 synthetic format.",
                               evidence=["invoice.gstin"], actual=str(fv.value)))
        else:
            checks.append(_chk("R-GST-01", "GSTIN format", CHECK_FAIL, "INVALID_GSTIN",
                               f"GSTIN '{fv.value}' does not match the SYN-GST-0000 format.",
                               evidence=["invoice.gstin"], expected="SYN-GST-0000", actual=str(fv.value)))

    # R-CAP-01 policy cap
    if inv is None:
        checks.append(_chk("R-CAP-01", "Policy cap", CHECK_SKIPPED, None, "Invoice missing — check skipped."))
    else:
        fv = inv.fields.get("total")
        short = _state_verdict(fv, rule_id="R-CAP-01", name="Policy cap", subject="Invoice Total",
                               missing_code="AMOUNT_MISSING", unreadable_code="UNREADABLE_AMOUNT",
                               lowconf_code="LOW_CONFIDENCE_AMOUNT", evidence="invoice.total")
        if short:
            checks.append(short)
        else:
            assert fv is not None
            money = fv.value
            cap = float(opts["cap_inr"])
            if money.get("currency") and money.get("currency") != "INR":
                checks.append(_chk("R-CAP-01", "Policy cap", CHECK_ABSTAIN, "UNSUPPORTED_CURRENCY",
                                   f"Claim is in {money['currency']} but the policy cap is defined in INR — manual check required.",
                                   evidence=["invoice.total"], actual=format_money(money)))
            elif float(money.get("amount", 0)) <= cap:
                checks.append(_chk("R-CAP-01", "Policy cap", CHECK_PASS, None,
                                   f"Claim total {format_money(money)} is within the INR {cap:,.0f} per-claim cap.",
                                   evidence=["invoice.total"], expected=f"<= INR {cap:,.0f}", actual=format_money(money)))
            else:
                checks.append(_chk("R-CAP-01", "Policy cap", CHECK_FAIL, "OVER_POLICY_CAP",
                                   f"Claim total {format_money(money)} exceeds the INR {cap:,.0f} per-claim cap.",
                                   evidence=["invoice.total"], expected=f"<= INR {cap:,.0f}", actual=format_money(money)))

    # R-PAY-01 paid stamp
    if rec is None:
        checks.append(_chk("R-PAY-01", "Payment confirmation", CHECK_SKIPPED, None, "Receipt missing — check skipped."))
    else:
        fv = rec.fields.get("paid_stamp")
        if fv is None or fv.status == "missing":
            checks.append(_chk("R-PAY-01", "Payment confirmation", CHECK_FAIL, "PAYMENT_NOT_CONFIRMED",
                               "Receipt has no PAID stamp.", evidence=["receipt.paid_stamp"], expected="PAID", actual="missing"))
        elif fv.status == "unreadable":
            checks.append(_chk("R-PAY-01", "Payment confirmation", CHECK_ABSTAIN, "UNREADABLE_PAID_STAMP",
                               "The PAID stamp area on the receipt is unreadable — refer to a human reviewer.",
                               evidence=["receipt.paid_stamp"], actual=str(fv.raw)))
        elif fv.status == "low_confidence":
            checks.append(_chk("R-PAY-01", "Payment confirmation", CHECK_ABSTAIN, "LOW_CONFIDENCE_PAID_STAMP",
                               f"The PAID stamp was read with low OCR confidence ({fv.confidence:.2f}).",
                               evidence=["receipt.paid_stamp"], actual=str(fv.raw)))
        elif fv.value is True:
            checks.append(_chk("R-PAY-01", "Payment confirmation", CHECK_PASS, None,
                               "Receipt carries a PAID stamp.", evidence=["receipt.paid_stamp"], actual="PAID"))
        else:
            checks.append(_chk("R-PAY-01", "Payment confirmation", CHECK_FAIL, "PAYMENT_NOT_CONFIRMED",
                               "Receipt does not carry a PAID stamp.", evidence=["receipt.paid_stamp"],
                               expected="PAID", actual="not confirmed"))

    return checks


# ---------------------------------------------------------------------------
# Playbook: contract-intake (application + contract)
# ---------------------------------------------------------------------------

def validate_contract_intake(docs: list[DocumentResult], as_of: date, playbook: Playbook) -> list[CheckResult]:
    checks = _doc_presence_checks(docs, playbook)
    by_kind, _foreign, _dup = _index(docs, playbook)
    opts = playbook.options
    app = by_kind.get("application")
    con = by_kind.get("contract")

    # R-ID-01 entity match
    if app is None or con is None:
        checks.append(_chk("R-ID-01", "Entity match", CHECK_SKIPPED, None, "Application or contract missing — check skipped."))
    else:
        fv_a = app.fields.get("applicant_name")
        fv_c = con.fields.get("counterparty_name")
        short = None
        for fv, subj, ev in ((fv_a, "Applicant Name", "application.applicant_name"),
                             (fv_c, "Contract Counterparty", "contract.counterparty_name")):
            short = _state_verdict(fv, rule_id="R-ID-01", name="Entity match", subject=subj,
                                   missing_code="ENTITY_NAME_MISSING", unreadable_code="UNREADABLE_ENTITY_NAME",
                                   lowconf_code="LOW_CONFIDENCE_ENTITY_NAME", evidence=ev)
            if short:
                break
        if short:
            checks.append(short)
        else:
            assert fv_a is not None and fv_c is not None
            if normalize_entity(fv_a.value) == normalize_entity(fv_c.value):
                checks.append(_chk("R-ID-01", "Entity match", CHECK_PASS, None,
                                   f"Applicant matches contract counterparty: '{fv_a.value}'.",
                                   evidence=["application.applicant_name", "contract.counterparty_name"]))
            else:
                checks.append(_chk("R-ID-01", "Entity match", CHECK_FAIL, "ENTITY_NAME_MISMATCH",
                                   f"Applicant '{fv_a.value}' does not match contract counterparty '{fv_c.value}'.",
                                   evidence=["application.applicant_name", "contract.counterparty_name"],
                                   expected=str(fv_a.value), actual=str(fv_c.value)))

    # R-TERM-01 term limit
    if con is None:
        checks.append(_chk("R-TERM-01", "Term limit", CHECK_SKIPPED, None, "Contract missing — check skipped."))
    else:
        fv = con.fields.get("term_months")
        short = _state_verdict(fv, rule_id="R-TERM-01", name="Term limit", subject="Contract Term",
                               missing_code="TERM_MISSING", unreadable_code="UNREADABLE_TERM",
                               lowconf_code="LOW_CONFIDENCE_TERM", evidence="contract.term_months")
        if short:
            checks.append(short)
        else:
            assert fv is not None
            max_term = int(opts["max_term_months"])
            if int(fv.value) <= max_term:
                checks.append(_chk("R-TERM-01", "Term limit", CHECK_PASS, None,
                                   f"Term is {fv.value} month(s) — within the {max_term}-month limit.",
                                   evidence=["contract.term_months"], expected=f"<= {max_term} months", actual=f"{fv.value} months"))
            else:
                checks.append(_chk("R-TERM-01", "Term limit", CHECK_FAIL, "TERM_EXCEEDS_LIMIT",
                                   f"Term of {fv.value} months exceeds the {max_term}-month limit.",
                                   evidence=["contract.term_months"], expected=f"<= {max_term} months", actual=f"{fv.value} months"))

    # R-VAL-01 value match
    if app is None or con is None:
        checks.append(_chk("R-VAL-01", "Value match", CHECK_SKIPPED, None, "Application or contract missing — check skipped."))
    else:
        fv_a = app.fields.get("estimated_annual_value")
        fv_c = con.fields.get("annual_value")
        short = None
        for fv, subj, ev in ((fv_a, "Estimated Annual Value", "application.estimated_annual_value"),
                             (fv_c, "Contract Annual Value", "contract.annual_value")):
            short = _state_verdict(fv, rule_id="R-VAL-01", name="Value match", subject=subj,
                                   missing_code="VALUE_MISSING", unreadable_code="UNREADABLE_VALUE",
                                   lowconf_code="LOW_CONFIDENCE_VALUE", evidence=ev)
            if short:
                break
        if short:
            checks.append(short)
        else:
            assert fv_a is not None and fv_c is not None
            a, c = fv_a.value, fv_c.value
            tol = max(1.0, 0.005 * float(a.get("amount", 0)))
            same_cur = (not a.get("currency")) or (not c.get("currency")) or a["currency"] == c["currency"]
            if same_cur and abs(float(a.get("amount", 0)) - float(c.get("amount", 0))) <= tol:
                checks.append(_chk("R-VAL-01", "Value match", CHECK_PASS, None,
                                   f"Contract annual value {format_money(c)} matches the application estimate.",
                                   evidence=["application.estimated_annual_value", "contract.annual_value"], actual=format_money(c)))
            else:
                checks.append(_chk("R-VAL-01", "Value match", CHECK_FAIL, "VALUE_MISMATCH",
                                   f"Contract annual value {format_money(c)} does not match the application estimate {format_money(a)}.",
                                   evidence=["application.estimated_annual_value", "contract.annual_value"],
                                   expected=format_money(a), actual=format_money(c)))

    # R-PAY-01 payment terms
    if con is None:
        checks.append(_chk("R-PAY-01", "Payment terms", CHECK_SKIPPED, None, "Contract missing — check skipped."))
    else:
        fv = con.fields.get("payment_terms_days")
        short = _state_verdict(fv, rule_id="R-PAY-01", name="Payment terms", subject="Contract Payment Terms",
                               missing_code="PAYMENT_TERMS_MISSING", unreadable_code="UNREADABLE_PAYMENT_TERMS",
                               lowconf_code="LOW_CONFIDENCE_PAYMENT_TERMS", evidence="contract.payment_terms_days")
        if short:
            checks.append(short)
        else:
            assert fv is not None
            max_days = int(opts["max_payment_terms_days"])
            if int(fv.value) <= max_days:
                checks.append(_chk("R-PAY-01", "Payment terms", CHECK_PASS, None,
                                   f"Payment terms Net {fv.value} days — within the Net {max_days} limit.",
                                   evidence=["contract.payment_terms_days"], expected=f"<= {max_days} days", actual=f"{fv.value} days"))
            else:
                checks.append(_chk("R-PAY-01", "Payment terms", CHECK_FAIL, "PAYMENT_TERMS_EXCEED_LIMIT",
                                   f"Payment terms Net {fv.value} days exceed the Net {max_days} limit.",
                                   evidence=["contract.payment_terms_days"], expected=f"<= {max_days} days", actual=f"{fv.value} days"))

    # R-EFF-01 effective date
    if con is None:
        checks.append(_chk("R-EFF-01", "Effective date", CHECK_SKIPPED, None, "Contract missing — check skipped."))
    else:
        fv = con.fields.get("effective_date")
        short = _state_verdict(fv, rule_id="R-EFF-01", name="Effective date", subject="Contract Effective Date",
                               missing_code="EFFECTIVE_DATE_MISSING", unreadable_code="UNREADABLE_EFFECTIVE_DATE",
                               lowconf_code="LOW_CONFIDENCE_EFFECTIVE_DATE", evidence="contract.effective_date")
        if short:
            checks.append(short)
        else:
            assert fv is not None
            d = date.fromisoformat(fv.value)
            if d < as_of:
                checks.append(_chk("R-EFF-01", "Effective date", CHECK_FAIL, "BACKDATED_EFFECTIVE_DATE",
                                   f"Effective date {d.isoformat()} is before the check date {as_of.isoformat()}.",
                                   evidence=["contract.effective_date"], expected=f">= {as_of.isoformat()}", actual=d.isoformat()))
            else:
                checks.append(_chk("R-EFF-01", "Effective date", CHECK_PASS, None,
                                   f"Effective date {d.isoformat()} is on or after the check date {as_of.isoformat()}.",
                                   evidence=["contract.effective_date"], actual=d.isoformat()))

    # R-SIGN-01 dual signature
    if con is None:
        checks.append(_chk("R-SIGN-01", "Dual signature", CHECK_SKIPPED, None, "Contract missing — check skipped."))
    else:
        fields = (("signed_by_provider", "Service Provider signature"), ("signed_by_buyer", "Buyer signature"))
        states: dict[str, str] = {}
        for key, subj in fields:
            fv = con.fields.get(key)
            if fv is None or fv.status == "missing" or (fv.status == "ok" and fv.value is False):
                states[key] = "fail"
            elif fv.status == "unreadable":
                states[key] = "unreadable"
            elif fv.status == "low_confidence":
                states[key] = "low_confidence"
            else:
                states[key] = "ok"
        bad = [k for k, v in states.items() if v == "fail"]
        unread = [k for k, v in states.items() if v == "unreadable"]
        low = [k for k, v in states.items() if v == "low_confidence"]
        if bad:
            checks.append(_chk("R-SIGN-01", "Dual signature", CHECK_FAIL, "MISSING_SIGNATURE",
                               "Missing signature on: " + ", ".join(k.replace("signed_by_", "") for k in bad) + ".",
                               evidence=[f"contract.{k}" for k in bad], expected="both parties signed"))
        elif unread:
            checks.append(_chk("R-SIGN-01", "Dual signature", CHECK_ABSTAIN, "ILLEGIBLE_SIGNATURE",
                               "Signature area is illegible on: " + ", ".join(k.replace("signed_by_", "") for k in unread)
                               + " — refer to a human reviewer.",
                               evidence=[f"contract.{k}" for k in unread]))
        elif low:
            checks.append(_chk("R-SIGN-01", "Dual signature", CHECK_ABSTAIN, "LOW_CONFIDENCE_SIGNATURE",
                               "Signature was read with low OCR confidence on: "
                               + ", ".join(k.replace("signed_by_", "") for k in low) + ".",
                               evidence=[f"contract.{k}" for k in low]))
        else:
            checks.append(_chk("R-SIGN-01", "Dual signature", CHECK_PASS, None,
                               "Both the service provider and the buyer have signed.",
                               evidence=["contract.signed_by_provider", "contract.signed_by_buyer"]))

    return checks


VALIDATORS: dict[str, Callable[[list[DocumentResult], date, Playbook], list[CheckResult]]] = {
    "vendor-compliance": validate_vendor_compliance,
    "expense-claim": validate_expense_claim,
    "contract-intake": validate_contract_intake,
}


def aggregate_decision(checks: list[CheckResult]) -> tuple[str, list[str]]:
    fails = [c for c in checks if c.status == CHECK_FAIL]
    abstains = [c for c in checks if c.status == CHECK_ABSTAIN]
    codes: list[str] = []
    for c in fails + abstains:
        if c.reason_code and c.reason_code not in codes:
            codes.append(c.reason_code)
    if fails:
        return DECISION_FAIL, codes
    if abstains:
        return DECISION_ABSTAIN, codes
    return DECISION_PASS, ["ALL_CHECKS_PASSED"]


def build_summary(decision: str, checks: list[CheckResult], reason_codes: list[str]) -> str:
    total = len(checks)
    failed = [c for c in checks if c.status == CHECK_FAIL]
    abstained = [c for c in checks if c.status == CHECK_ABSTAIN]
    if decision == DECISION_PASS:
        return f"PASS — all {total} checks passed (0 failed, 0 referred). Pack is cleared for auto-approval."
    if decision == DECISION_FAIL:
        first = failed[0]
        extra = f" (+{len(failed) - 1} more)" if len(failed) > 1 else ""
        tail = f"; {len(abstained)} item(s) also need review" if abstained else ""
        return f"FAIL — {len(failed)} blocking issue(s): {reason_codes[0]}{extra}. {first.message}{tail}"
    first = abstained[0]
    return (
        f"ABSTAIN — {len(abstained)} item(s) could not be confirmed from the scan; referred to a human reviewer. "
        f"{first.message}"
    )
