#!/usr/bin/env python3
"""Render the 15 synthetic test cases (data/test-cases.json) into per-document PDFs.

Output: data/test-pdfs/TC-XX/NN_<doc-name>.pdf + data/test-pdfs/manifest.json

Blurred / occluded / illegible values are drawn as an actual grey occluding box over the
value area (so a page-image reading model sees an unreadable region, not the marker text).
Low-confidence values are printed in a faded 55% grey. Blank values become an empty line.
Every PDF footer carries the synthetic-sample notice.

Run:  python3 scripts/export_pdfs.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.pdfbase.pdfmetrics import stringWidth  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402

from app.engine.parsers import BLANK_RE, CONF_RE, UNREADABLE_RE  # noqa: E402

CASES_PATH = ROOT / "data" / "test-cases.json"
OUT_DIR = ROOT / "data" / "test-pdfs"

MARGIN_X = 54
MARGIN_TOP = 54
MARGIN_BOTTOM = 54
PAGE_W, PAGE_H = A4
MAX_W = PAGE_W - 2 * MARGIN_X


def slugify(name: str) -> str:
    s = name.lower()
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s or "document"


def wrap_text(text: str, font: str, size: float, max_w: float) -> list[str]:
    words = text.split()
    if not words:
        return [""]
    lines: list[str] = []
    cur = words[0]
    for w in words[1:]:
        trial = cur + " " + w
        if stringWidth(trial, font, size) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def draw_document(c: canvas.Canvas, case_id: str, doc_name: str, text: str) -> int:
    """Draw one document (1 page expected) and return the number of pages used."""
    pages = 0
    size = 10.5
    lead = 15.5
    font = "Helvetica"

    def footer(page_no: int) -> None:
        c.setFont("Helvetica", 7.5)
        c.setFillGray(0.45)
        c.drawString(MARGIN_X, 28, f"SYNTHETIC SAMPLE — generated for the Patram Innovision Hackathon test set — {case_id} · page {page_no}")
        c.setFillGray(0)

    def header() -> None:
        nonlocal y
        c.setFont("Helvetica", 8)
        c.setFillGray(0.35)
        c.drawString(MARGIN_X, PAGE_H - 32, "SYNTHETIC SAMPLE — NOT A REAL DOCUMENT — FOR TESTING ONLY")
        c.setFillGray(0)
        y = PAGE_H - MARGIN_TOP

    y = PAGE_H - MARGIN_TOP
    header()
    pages = 1
    title_done = False
    blank_streak = 0

    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        if not line.strip():
            blank_streak += 1
            if blank_streak <= 1:
                y -= lead * 0.6
            continue
        blank_streak = 0
        # Skip the textual synthetic header (already drawn at the top of the page).
        if line.startswith("[SYNTHETIC SAMPLE"):
            continue

        if y < MARGIN_BOTTOM + lead * 2:
            footer(pages)
            c.showPage()
            pages += 1
            header()

        m = re.match(r"^([A-Za-z][A-Za-z0-9 /&().'\-]{1,48}?)\s*:\s*(.*)$", line)
        if m:
            label, value = m.group(1), m.group(2)
            c.setFont(font, size)
            c.setFillGray(0)
            label_text = f"{label}: "
            c.drawString(MARGIN_X, y, label_text)
            x_val = MARGIN_X + stringWidth(label_text, font, size)

            if value and BLANK_RE.search(value):
                # blank / unsigned: an empty signature line
                c.setStrokeGray(0.75)
                c.line(x_val, y - 2, x_val + 150, y - 2)
                c.setStrokeGray(0)
            elif value and UNREADABLE_RE.search(value):
                # occluding box over the value region (no readable text underneath)
                box_w = min(MAX_W - (x_val - MARGIN_X), max(70, len(value) * 4.2 + 30))
                c.setFillGray(0.62)
                c.rect(x_val, y - 3, box_w, 13, stroke=0, fill=1)
                c.setFillGray(0.74)
                for k in range(3):
                    c.rect(x_val + 4 + k * box_w / 4, y - 3, box_w / 9, 13, stroke=0, fill=1)
                c.setFillGray(0)
                # the unreadable value must not be printed
            else:
                value_clean = value
                faded = False
                cm = CONF_RE.search(value_clean)
                if cm:
                    faded = True
                    value_clean = (value_clean[: cm.start()] + " " + value_clean[cm.end():]).strip()
                if faded:
                    c.setFillGray(0.55)
                c.setFont(font, size)
                if x_val + stringWidth(value_clean, font, size) <= PAGE_W - MARGIN_X:
                    c.drawString(x_val, y, value_clean)
                else:
                    # wrap the remainder onto the next lines
                    avail = MAX_W - (x_val - MARGIN_X)
                    words = value_clean.split()
                    cur, first = "", True
                    for w in words:
                        trial = (cur + " " + w).strip()
                        if stringWidth(trial, font, size) <= (avail if first else MAX_W):
                            cur = trial
                        else:
                            c.drawString(x_val if first else MARGIN_X, y, cur)
                            y -= lead
                            first = False
                            cur = w
                    if cur:
                        c.drawString(x_val if first else MARGIN_X, y, cur)
                c.setFillGray(0)
            y -= lead
            continue

        # Free text line
        bold = (not title_done) and (line.upper() == line) and any(ch.isalpha() for ch in line)
        use_font = "Helvetica-Bold" if bold else font
        use_size = 12 if bold else size
        if bold:
            title_done = True
        c.setFont(use_font, use_size)
        c.setFillGray(0)
        for wl in wrap_text(line, use_font, use_size, MAX_W):
            if y < MARGIN_BOTTOM + lead * 2:
                footer(pages)
                c.showPage()
                pages += 1
                header()
                c.setFont(use_font, use_size)
            c.drawString(MARGIN_X, y, wl)
            y -= lead if not bold else lead + 3

    footer(pages)
    c.showPage()
    return pages


def main() -> int:
    bundle = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    default_as_of = bundle.get("default_as_of", "2026-12-20")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest_cases = []
    total_files = 0
    for case in bundle["cases"]:
        cid = case["id"]
        cdir = OUT_DIR / cid
        cdir.mkdir(parents=True, exist_ok=True)
        files = []
        for i, doc in enumerate(case["documents"], start=1):
            fname = f"{i:02d}_{slugify(doc['name'])}.pdf"
            fpath = cdir / fname
            c = canvas.Canvas(str(fpath), pagesize=A4)
            c.setTitle(f"{cid} {doc['name']} (synthetic)")
            c.setAuthor("Paperwork Autopilot — synthetic test set")
            draw_document(c, cid, doc["name"], doc["text"])
            c.save()
            files.append(str(fpath.relative_to(OUT_DIR)))
            total_files += 1
        manifest_cases.append({
            "id": cid,
            "title": case["title"],
            "category": case.get("category"),
            "as_of": case.get("as_of", default_as_of),
            "expected_decision": case["expected"]["decision"],
            "expected_reason_codes": case["expected"]["reason_codes"],
            "files": files,
        })
    manifest = {
        "note": "Synthetic test-case PDFs for the BharatGen Playground run. 1 document per PDF, 1 page. Check date 2026-12-20.",
        "generated_by": "scripts/export_pdfs.py",
        "cases": manifest_cases,
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {total_files} PDFs in {len(manifest_cases)} case folders under data/test-pdfs/ (+ manifest.json)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
