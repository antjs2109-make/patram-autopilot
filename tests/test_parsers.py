"""Unit tests for the deterministic parsers."""

from __future__ import annotations

from datetime import date

import pytest

from app.engine import parsers as P


@pytest.mark.parametrize("text,expected", [
    ("2027-06-30", date(2027, 6, 30)),
    ("2026/12/31", date(2026, 12, 31)),
    ("31.12.2026", date(2026, 12, 31)),
    ("12/31/2026", date(2026, 12, 31)),
    ("30 June 2027", date(2027, 6, 30)),
    ("15 Jan 2026", date(2026, 1, 15)),
    ("15-Jan-2027", date(2027, 1, 15)),
    ("June 30, 2027", date(2027, 6, 30)),
    ("March 31, 2027", date(2027, 3, 31)),
    ("01-Dec-2026", date(2026, 12, 1)),
    ("Issue date: 5 September 2026 (sample)", date(2026, 9, 5)),
])
def test_parse_date_formats(text, expected):
    assert P.parse_date(text) == expected


@pytest.mark.parametrize("text", ["2027-02-30", "not a date", "", None, "32/01/2027"])
def test_parse_date_invalid_returns_none(text):
    assert P.parse_date(text) is None


@pytest.mark.parametrize("text,amount,currency", [
    ("$1,000,000", 1000000.0, "USD"),
    ("USD 2,000,000", 2000000.0, "USD"),
    ("USD 1.25 Million", 1250000.0, "USD"),
    ("$500K", 500000.0, "USD"),
    ("1,200,000 USD", 1200000.0, "USD"),
    ("INR 48,380", 48380.0, "INR"),
    ("₹18,500.00", 18500.0, "INR"),
    ("Rs. 50,000", 50000.0, "INR"),
    ("USD 5 lakh", 500000.0, "USD"),
])
def test_parse_money(text, amount, currency):
    m = P.parse_money(text)
    assert m == {"amount": amount, "currency": currency}


@pytest.mark.parametrize("text", ["", None, "no digits here"])
def test_parse_money_none(text):
    assert P.parse_money(text) is None


def test_parse_int():
    assert P.parse_int("12 months") == 12
    assert P.parse_int("Net 45 days") == 45
    assert P.parse_int("none") is None


def test_parse_signature():
    assert P.parse_signature("/s/ Ananya Kulkarni") is True
    assert P.parse_signature("Digitally signed by V. Nair") is True
    assert P.parse_signature("unsigned") is False
    assert P.parse_signature("not signed") is False
    assert P.parse_signature("[blank]") is False
    assert P.parse_signature("") is None


def test_parse_paid_stamp():
    assert P.parse_paid_stamp("PAID") is True
    assert P.parse_paid_stamp("UNPAID") is False
    assert P.parse_paid_stamp("not paid") is False
    assert P.parse_paid_stamp("pending") is False


def test_normalize_entity_variants_equal():
    variants = [
        "Suryodaya Precision Components Pvt. Ltd.",
        "SURYODAYA PRECISION COMPONENTS PRIVATE LIMITED",
        "Suryodaya Precision Components Pvt Ltd",
        "suryodaya precision components pvt. ltd",
        "Suryodaya Precision Components Private Ltd",
    ]
    norms = {P.normalize_entity(v) for v in variants}
    assert norms == {"suryodaya precision components pvt ltd"}
    assert P.normalize_entity("Suryodaya Precision Component Pvt. Ltd.") != "suryodaya precision components pvt ltd"


def test_strip_confidence():
    assert P.strip_confidence("2027-06-30 (OCR confidence: 0.62)") == ("2027-06-30", 0.62)
    assert P.strip_confidence("[conf 0.55] 30 June 2027") == ("30 June 2027", 0.55)
    assert P.strip_confidence("2027-06-30") == ("2027-06-30", None)


def test_blank_unreadable_ambiguous_markers():
    assert P.is_blank("[blank]") is True
    assert P.is_blank("(unsigned)") is True
    assert P.is_blank("") is True
    assert P.is_blank("PAID") is False
    assert P.is_unreadable("[blurred]") is True
    assert P.is_unreadable("USD [obscured by ink stamp]") is True
    assert P.is_unreadable("[illegible — ink smudged]") is True
    assert P.is_unreadable("█████") is True
    assert P.is_unreadable("2027-06-30") is False
    assert P.has_ambiguous_chars("2027-0?-30") is True
    assert P.has_ambiguous_chars("2027-06-30") is False


def test_extract_labeled_lines():
    rows = P.extract_labeled_lines("Certificate No.: SAFE-2026-0417\nValid Until: 2027-06-30")
    assert rows[0][0] == "Certificate No." and rows[0][1] == "SAFE-2026-0417"
    assert rows[1][0] == "Valid Until" and rows[1][1] == "2027-06-30"
    assert P.norm_label("Registration No.") == "registration no"
