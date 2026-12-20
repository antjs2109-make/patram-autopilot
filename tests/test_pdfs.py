"""Checks for the exported synthetic test-case PDFs (for the BharatGen Playground run)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PDF_DIR = ROOT / "data" / "test-pdfs"


def test_pdf_export_manifest_and_files():
    manifest = json.loads((PDF_DIR / "manifest.json").read_text(encoding="utf-8"))
    cases = json.loads((ROOT / "data" / "test-cases.json").read_text(encoding="utf-8"))["cases"]
    assert len(manifest["cases"]) == 15
    total = 0
    for m, c in zip(manifest["cases"], cases):
        assert m["id"] == c["id"]
        assert m["expected_decision"] == c["expected"]["decision"]
        assert m["expected_reason_codes"] == c["expected"]["reason_codes"]
        assert len(m["files"]) == len(c["documents"])
        for rel in m["files"]:
            p = PDF_DIR / rel
            assert p.exists(), rel
            assert p.stat().st_size > 800
            assert p.read_bytes()[:5] == b"%PDF-"
            total += 1
    assert total == 60


def test_blurred_marker_is_a_grey_box_not_text():
    pymupdf = pytest.importorskip("pymupdf")
    doc = pymupdf.open(str(PDF_DIR / "TC-12" / "02_occupational_safety_certificate.pdf"))
    text = doc[0].get_text()
    assert "Valid Until:" in text
    assert "[blurred]" not in text
    assert "2027-06-30" not in text  # the value is occluded, not printed

    doc2 = pymupdf.open(str(PDF_DIR / "TC-15" / "02_occupational_safety_certificate.pdf"))
    text2 = doc2[0].get_text()
    assert "2027-06-30" in text2
    assert "0.62" not in text2  # confidence annotation is not printed on the page


def test_blank_signature_is_not_printed_as_text():
    pymupdf = pytest.importorskip("pymupdf")
    doc = pymupdf.open(str(PDF_DIR / "TC-09" / "04_undertaking_self_declaration.pdf"))
    text = doc[0].get_text()
    assert "Signature:" in text
    assert "[blank]" not in text
