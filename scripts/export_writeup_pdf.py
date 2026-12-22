#!/usr/bin/env python3
"""Render the Track 1 write-up (docs/SUBMISSION.md, section 8) into a <= 2-page A4 PDF.

Output: docs/Patram_Track1_Writeup.pdf

The text lives in one place (docs/SUBMISSION.md section 8). This script only
formats it: it fails if the rendered document runs past two pages, so the
"write-up of up to 2 pages" rule stays enforced.

Run:  python3 scripts/export_writeup_pdf.py
"""

from __future__ import annotations

import html
import re
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "docs" / "SUBMISSION.md"
OUT = ROOT / "docs" / "Patram_Track1_Writeup.pdf"

MARGIN_X = 20 * mm
MARGIN_Y = 18 * mm
MAX_PAGES = 2


def extract_writeup(md_text: str) -> dict:
    """Return {"title": ..., "subtitle": ..., "paragraphs": [...]} from section 8."""
    m = re.search(r"^## 8\. .*?$(.*?)^## 9\. ", md_text, re.S | re.M)
    if not m:
        raise SystemExit("section 8 (Write-up) not found in docs/SUBMISSION.md")
    lines = m.group(1).strip().splitlines()
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    title = lines[i].strip() if i < len(lines) else "Write-up"
    i += 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    subtitle = ""
    if i < len(lines) and lines[i].strip().startswith("*") and not lines[i].strip().startswith("**"):
        subtitle = lines[i].strip()
        i += 1
    rest = "\n".join(lines[i:]).strip()
    paragraphs = [" ".join(p.split()) for p in re.split(r"\n\s*\n", rest) if p.strip()]
    return {"title": title, "subtitle": subtitle, "paragraphs": paragraphs}


def md_inline_to_markup(text: str) -> str:
    """Escape XML and turn **bold** / *italic* / `code` into reportlab markup."""
    s = html.escape(text, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s, flags=re.S)
    s = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<i>\1</i>", s, flags=re.S)
    s = re.sub(r"`(.+?)`", r'<font face="Courier">\1</font>', s)
    return s


def build_styles() -> dict[str, ParagraphStyle]:
    title = ParagraphStyle(
        "WriteupTitle", fontName="Helvetica-Bold", fontSize=15.5, leading=19,
        textColor=colors.HexColor("#111111"), spaceAfter=2,
    )
    subtitle = ParagraphStyle(
        "WriteupSubtitle", fontName="Helvetica-Oblique", fontSize=10, leading=13,
        textColor=colors.HexColor("#555555"), spaceAfter=10,
    )
    body = ParagraphStyle(
        "WriteupBody", fontName="Helvetica", fontSize=10.4, leading=14.4,
        textColor=colors.HexColor("#1a1a1a"), spaceAfter=8, alignment=4,
    )
    return {"title": title, "subtitle": subtitle, "body": body}


def footer(total_pages: int):
    def _footer(canvas, doc) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor("#777777"))
        canvas.drawString(
            MARGIN_X, 9 * mm,
            "Paperwork Autopilot — Patram Innovision Hackathon by BharatGen · Track 1: Paperwork on autopilot",
        )
        canvas.drawRightString(A4[0] - MARGIN_X, 9 * mm, f"Page {doc.page} of {total_pages}")
        canvas.restoreState()
    return _footer


def _count_pages(target) -> int:
    try:
        import pymupdf  # PyMuPDF >= 1.24
        with pymupdf.open(target) as pdf:
            return pdf.page_count
    except Exception:  # pragma: no cover - fallback if PyMuPDF is missing
        data = target.read_bytes() if isinstance(target, Path) else target.getvalue()
        return data.count(b"/Type /Page") - data.count(b"/Type /Pages")


def _build(story, target, total_pages: int) -> None:
    doc = SimpleDocTemplate(
        target, pagesize=A4,
        leftMargin=MARGIN_X, rightMargin=MARGIN_X,
        topMargin=MARGIN_Y, bottomMargin=16 * mm,
        title="Paperwork Autopilot — Vendor Compliance & Safety Certificate Gatekeeper (Track 1 write-up)",
        author="Mungyu",
        subject="Patram Innovision Hackathon by BharatGen — Track 1: Paperwork on autopilot",
    )
    doc.build(story, onFirstPage=footer(total_pages), onLaterPages=footer(total_pages))


def make_story(doc_parts: dict, styles: dict[str, ParagraphStyle]) -> list:
    story = [Paragraph(md_inline_to_markup(doc_parts["title"]), styles["title"])]
    if doc_parts.get("subtitle"):
        story.append(Paragraph(md_inline_to_markup(doc_parts["subtitle"]), styles["subtitle"]))
    for para in doc_parts["paragraphs"]:
        story.append(Paragraph(md_inline_to_markup(para), styles["body"]))
    return story


def main() -> int:
    import io

    md_text = SRC.read_text(encoding="utf-8")
    doc_parts = extract_writeup(md_text)
    styles = build_styles()

    # Pass 1: count pages, then rebuild fresh flowables with the real total in the footer.
    buf = io.BytesIO()
    _build(make_story(doc_parts, styles), buf, total_pages=MAX_PAGES)
    pages = _count_pages(buf)
    _build(make_story(doc_parts, styles), str(OUT), total_pages=pages)

    words = sum(len(p.split()) for p in doc_parts["paragraphs"])
    print(f"wrote {OUT.relative_to(ROOT)} — {pages} page(s), ~{words} words")
    if pages > MAX_PAGES:
        raise SystemExit(f"write-up is {pages} pages — over the {MAX_PAGES}-page limit")
    return 0


if __name__ == "__main__":
    sys.exit(main())
