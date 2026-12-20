"""Rule-engine tests across the three playbooks (driven through the full pipeline)."""

from __future__ import annotations

import build_data as bd

from app.engine.extract import SourceDoc
from app.engine.pipeline import run_pipeline

AS_OF = "2026-12-20"


def _run(playbook: str, docs: list[tuple[str, str]], as_of: str = AS_OF):
    sources = [SourceDoc(f"d{i + 1}", name, text=text) for i, (name, text) in enumerate(docs)]
    return run_pipeline(playbook, sources, as_of)


def _vendor_pack(**overrides: str) -> list[tuple[str, str]]:
    def ov(k, d):
        return overrides.get(k, d)
    return [
        ("Business Registration", bd.business_registration(entity=ov("br.entity", bd.VENDOR), reg_no=ov("br.reg_no", bd.VENDOR_REG_NO))),
        ("Safety Certificate", bd.safety_certificate(entity=ov("sc.entity", bd.VENDOR), valid_until=ov("sc.valid_until", "2027-06-30"))),
        ("Certificate of Insurance", bd.insurance_coi(entity=ov("coi.entity", bd.VENDOR), coverage=ov("coi.coverage", "USD 2,000,000"), end=ov("coi.end", "2027-03-31"))),
        ("Undertaking", bd.undertaking(entity=ov("und.entity", bd.VENDOR), signature=ov("und.signature", "/s/ Ananya Kulkarni"))),
    ]


def _by_rule(result, rule_id: str):
    return [c for c in result.checks if c.rule_id == rule_id]


# --------------------------------------------------------------------------
# vendor-compliance
# --------------------------------------------------------------------------

def test_vendor_clean_pack_passes():
    r = _run("vendor-compliance", _vendor_pack())
    assert r.decision == "PASS"
    assert r.reason_codes == ["ALL_CHECKS_PASSED"]
    assert len(r.checks) == 8
    assert all(c.status in ("pass", "skipped") for c in r.checks)


def test_valid_until_equal_check_date_passes_inclusive():
    r = _run("vendor-compliance", _vendor_pack(**{"sc.valid_until": AS_OF}))
    assert r.decision == "PASS"
    chk = _by_rule(r, "R-EXP-01")[0]
    assert chk.status == "pass"
    assert "inclusive" in chk.message


def test_expired_one_day_fails():
    r = _run("vendor-compliance", _vendor_pack(**{"sc.valid_until": "2026-12-19"}))
    assert r.decision == "FAIL"
    assert r.reason_codes == ["CERT_EXPIRED"]
    chk = _by_rule(r, "R-EXP-01")[0]
    assert chk.status == "fail"
    assert "1 day(s)" in chk.message
    assert chk.expected == ">= 2026-12-20"
    assert chk.actual == "2026-12-19"


def test_missing_valid_until_line_is_fail():
    docs = _vendor_pack()
    docs[1] = (docs[1][0], docs[1][1].replace("Valid Until: 2027-06-30\n", ""))
    r = _run("vendor-compliance", docs)
    assert r.decision == "FAIL"
    assert "CERT_VALID_UNTIL_MISSING" in r.reason_codes


def test_invalid_calendar_date_is_abstain_not_guess():
    r = _run("vendor-compliance", _vendor_pack(**{"sc.valid_until": "2027-02-30"}))
    assert r.decision == "ABSTAIN"
    assert r.reason_codes == ["UNREADABLE_VALID_UNTIL"]


def test_coverage_boundaries():
    exact = _run("vendor-compliance", _vendor_pack(**{"coi.coverage": "USD 1,000,000"}))
    assert exact.decision == "PASS"
    below = _run("vendor-compliance", _vendor_pack(**{"coi.coverage": "USD 999,999"}))
    assert below.decision == "FAIL"
    assert below.reason_codes == ["COVERAGE_BELOW_MINIMUM"]
    assert "shortfall USD 1" in _by_rule(below, "R-COI-01")[0].message


def test_insurance_expiry():
    r = _run("vendor-compliance", _vendor_pack(**{"coi.end": "2026-12-01"}))
    assert r.decision == "FAIL"
    assert r.reason_codes == ["INSURANCE_EXPIRED"]


def test_entity_name_mismatch():
    r = _run("vendor-compliance", _vendor_pack(**{"coi.entity": "Suryodaya Precision Component Pvt. Ltd."}))
    assert r.decision == "FAIL"
    assert "ENTITY_NAME_MISMATCH" in r.reason_codes
    msg = _by_rule(r, "R-NAME-01")[0].message
    assert "Component Pvt. Ltd" in msg


def test_missing_signature_fails_but_illegible_abstains():
    blank = _run("vendor-compliance", _vendor_pack(**{"und.signature": "[blank]"}))
    assert blank.decision == "FAIL"
    assert blank.reason_codes == ["MISSING_SIGNATURE"]
    illegible = _run("vendor-compliance", _vendor_pack(**{"und.signature": "[illegible — ink smudged]"}))
    assert illegible.decision == "ABSTAIN"
    assert illegible.reason_codes == ["ILLEGIBLE_SIGNATURE"]


def test_missing_document_and_wrong_document():
    three = _vendor_pack()[:3]
    missing = _run("vendor-compliance", three)
    assert missing.decision == "FAIL"
    assert missing.reason_codes == ["MISSING_DOCUMENT"]
    assert _by_rule(missing, "R-SIGN-01")[0].status == "skipped"

    wrong_docs = [_vendor_pack()[0], ("Tax Invoice", bd.tax_invoice()), _vendor_pack()[2], _vendor_pack()[3]]
    wrong = _run("vendor-compliance", wrong_docs)
    assert wrong.decision == "FAIL"
    assert set(wrong.reason_codes) == {"MISSING_DOCUMENT", "WRONG_DOCUMENT"}


def test_extra_unrecognised_document_is_non_blocking():
    docs = _vendor_pack() + [("Covering Letter", bd.covering_letter())]
    r = _run("vendor-compliance", docs)
    assert r.decision == "PASS"
    other = [d for d in r.documents if d.kind == "other"]
    assert len(other) == 1


def test_fail_takes_precedence_over_abstain():
    docs = _vendor_pack(**{"sc.valid_until": "[blurred]", "coi.coverage": "USD 500,000"})
    r = _run("vendor-compliance", docs)
    assert r.decision == "FAIL"
    assert r.reason_codes == ["COVERAGE_BELOW_MINIMUM", "UNREADABLE_VALID_UNTIL"]
    assert "1 item(s) also need review" in r.summary


def test_invalid_registration_number():
    r = _run("vendor-compliance", _vendor_pack(**{"br.reg_no": "REG-2026-0001"}))
    assert r.decision == "FAIL"
    assert r.reason_codes == ["INVALID_REGISTRATION_NO"]


def test_confidence_threshold_boundary():
    def safety_json(conf: float) -> tuple[str, str]:
        return ("Safety JSON", "")
    base = _vendor_pack()
    from app.engine.extract import SourceDoc as SD

    def run_with_conf(conf: float):
        srcs = [
            SD("d1", base[0][0], text=base[0][1]),
            SD("d2", "Safety JSON", declared_type="safety_certificate", fields={
                "certificate_no": "SAFE-2026-0417", "entity_name": bd.VENDOR,
                "valid_from": "2026-01-15", "valid_until": {"value": "2027-06-30", "confidence": conf},
                "standard": "ISO 45001:2018",
            }),
            SD("d3", base[2][0], text=base[2][1]),
            SD("d4", base[3][0], text=base[3][1]),
        ]
        return run_pipeline("vendor-compliance", srcs, AS_OF)

    at_threshold = run_with_conf(0.80)
    assert at_threshold.decision == "PASS"
    below = run_with_conf(0.79)
    assert below.decision == "ABSTAIN"
    assert below.reason_codes == ["LOW_CONFIDENCE_VALID_UNTIL"]


# --------------------------------------------------------------------------
# expense-claim
# --------------------------------------------------------------------------

def test_expense_clean_passes():
    r = _run("expense-claim", [("Tax Invoice", bd.tax_invoice()), ("Cash Receipt", bd.cash_receipt())])
    assert r.decision == "PASS", r.summary
    assert r.reason_codes == ["ALL_CHECKS_PASSED"]


def test_expense_amount_mismatch():
    r = _run("expense-claim", [("Tax Invoice", bd.tax_invoice()), ("Cash Receipt", bd.cash_receipt(amount="INR 45,000"))])
    assert r.decision == "FAIL"
    assert r.reason_codes == ["AMOUNT_MISMATCH"]
    msg = _by_rule(r, "R-AMT-01")[0].message
    assert "₹48,380" in msg and "₹45,000" in msg and "₹3,380" in msg


def test_expense_vendor_window_gstin_cap_and_stamp():
    vendor = _run("expense-claim", [("Tax Invoice", bd.tax_invoice()), ("Cash Receipt", bd.cash_receipt(vendor="Some Other Traders"))])
    assert vendor.decision == "FAIL" and vendor.reason_codes == ["VENDOR_NAME_MISMATCH"]

    old = _run("expense-claim", [("Tax Invoice", bd.tax_invoice(invoice_date="2026-10-01")), ("Cash Receipt", bd.cash_receipt(receipt_date="2026-10-01"))])
    assert old.decision == "FAIL" and old.reason_codes == ["CLAIM_WINDOW_EXCEEDED"]

    future = _run("expense-claim", [("Tax Invoice", bd.tax_invoice(invoice_date="2026-12-25")), ("Cash Receipt", bd.cash_receipt(receipt_date="2026-12-25"))])
    assert future.decision == "FAIL" and future.reason_codes == ["INVOICE_DATE_IN_FUTURE"]

    gst = _run("expense-claim", [("Tax Invoice", bd.tax_invoice(gstin="INVALID-GST-42")), ("Cash Receipt", bd.cash_receipt())])
    assert gst.decision == "FAIL" and gst.reason_codes == ["INVALID_GSTIN"]

    cap = _run("expense-claim", [("Tax Invoice", bd.tax_invoice(total="INR 68,000")), ("Cash Receipt", bd.cash_receipt(amount="INR 68,000"))])
    assert cap.decision == "FAIL" and cap.reason_codes == ["OVER_POLICY_CAP"]

    unpaid = _run("expense-claim", [("Tax Invoice", bd.tax_invoice()), ("Cash Receipt", bd.cash_receipt(paid_stamp="UNPAID"))])
    assert unpaid.decision == "FAIL" and unpaid.reason_codes == ["PAYMENT_NOT_CONFIRMED"]


def test_expense_missing_receipt():
    r = _run("expense-claim", [("Tax Invoice", bd.tax_invoice())])
    assert r.decision == "FAIL"
    assert r.reason_codes == ["MISSING_DOCUMENT"]


# --------------------------------------------------------------------------
# contract-intake
# --------------------------------------------------------------------------

def test_contract_clean_passes():
    r = _run("contract-intake", [("Application", bd.registration_application()), ("Service Agreement", bd.service_agreement())])
    assert r.decision == "PASS", r.summary
    assert r.reason_codes == ["ALL_CHECKS_PASSED"]


def test_contract_rule_failures():
    def run_app_con(**overrides):
        return _run("contract-intake", [
            ("Application", bd.registration_application()),
            ("Service Agreement", bd.service_agreement(**overrides)),
        ])

    term = run_app_con(term="24 months")
    assert term.decision == "FAIL" and term.reason_codes == ["TERM_EXCEEDS_LIMIT"]

    val = run_app_con(annual_value="INR 1,500,000")
    assert val.decision == "FAIL" and val.reason_codes == ["VALUE_MISMATCH"]

    pay = run_app_con(payment_terms="Net 60 days")
    assert pay.decision == "FAIL" and pay.reason_codes == ["PAYMENT_TERMS_EXCEED_LIMIT"]

    back = run_app_con(effective="2026-12-01")
    assert back.decision == "FAIL" and back.reason_codes == ["BACKDATED_EFFECTIVE_DATE"]

    unsigned = run_app_con(signed_buyer="[blank]")
    assert unsigned.decision == "FAIL" and unsigned.reason_codes == ["MISSING_SIGNATURE"]

    name = run_app_con(counterparty="Nilgiri Industrial Fastener Pvt. Ltd.")
    assert name.decision == "FAIL" and name.reason_codes == ["ENTITY_NAME_MISMATCH"]


def test_contract_abstain_on_unreadable_term_and_signature():
    r = _run("contract-intake", [
        ("Application", bd.registration_application()),
        ("Service Agreement", bd.service_agreement(term="[blurred] months", signed_buyer="[illegible]")),
    ])
    assert r.decision == "ABSTAIN"
    assert r.reason_codes == ["UNREADABLE_TERM", "ILLEGIBLE_SIGNATURE"]
