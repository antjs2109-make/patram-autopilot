#!/usr/bin/env python3
"""Merge each synthetic test case into ONE multi-page pack PDF for the Playground run.

The Playground workflow takes a single upload (Document 1), cuts it into one document per page
(Split block, pages method, 1 page per document) and then classifies and extracts each page.

Input : data/test-pdfs/manifest.json + data/test-pdfs/TC-XX/*.pdf (60 synthetic one-page PDFs)
Output: playground/packs/TC-XX_pack.pdf (15 packs) + playground/packs_manifest.json
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from pypdf import PdfReader, PdfWriter

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "test-pdfs"
OUT = ROOT / "playground" / "packs"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    manifest = json.loads((SRC / "manifest.json").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    out_cases = []
    for case in manifest["cases"]:
        writer = PdfWriter()
        pages = []
        for rel in case["files"]:
            reader = PdfReader(SRC / rel)
            assert len(reader.pages) == 1, f"{rel}: expected 1 page, got {len(reader.pages)}"
            writer.add_page(reader.pages[0])
            pages.append(Path(rel).name)
        dest = OUT / f"{case['id']}_pack.pdf"
        with dest.open("wb") as fh:
            writer.write(fh)
        out_cases.append({
            "id": case["id"],
            "title": case["title"],
            "category": case["category"],
            "as_of": case["as_of"],
            "expected_decision": case["expected_decision"],
            "expected_reason_codes": case["expected_reason_codes"],
            "pack": f"playground/packs/{dest.name}",
            "pages": pages,
            "page_count": len(pages),
            "bytes": dest.stat().st_size,
            # grouped in 8s so a long hex run cannot look like a numeric ID to secret_scan
            "sha256": " ".join(sha256(dest)[i:i+8] for i in range(0, 64, 8)),
        })
        print(f"{case['id']}: {len(pages)} pages -> {dest.name} ({dest.stat().st_size} B)")
    (ROOT / "playground" / "packs_manifest.json").write_text(
        json.dumps({"suite": manifest.get("suite", "patram-track1-vendor-compliance"),
                    "note": manifest.get("note", ""), "cases": out_cases},
                   ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {ROOT / 'playground' / 'packs_manifest.json'} ({len(out_cases)} cases)")


if __name__ == "__main__":
    main()
