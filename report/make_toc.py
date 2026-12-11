# -*- coding: utf-8 -*-
"""Read the printed page number of every heading from a rendered PDF.

Usage:
    python report/make_toc.py report/preview.pdf

Writes ``report/toc.json`` mapping heading text -> printed page number.  The
printed numbers are counted from the first body page, which restarts at 1
because the body section has its own page numbering.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from docx import Document
from pypdf import PdfReader

HERE = Path(__file__).resolve().parent
DOCX = HERE / "信息论课程项目报告_短包通信.docx"
TOC_JSON = HERE / "toc.json"


def normalise(text: str) -> str:
    return re.sub(r"\s+", "", text)


def main(pdf_path: str) -> None:
    document = Document(DOCX)
    headings = [
        p.text.strip()
        for p in document.paragraphs
        if p.style.name.startswith("Heading") and p.text.strip()
    ]

    reader = PdfReader(pdf_path)
    pages = [normalise(page.extract_text() or "") for page in reader.pages]

    def last_page(key: str) -> int | None:
        """The heading also appears in the contents list, so take the last hit."""
        for index in range(len(pages) - 1, -1, -1):
            if key in pages[index]:
                return index
        return None

    # The body starts at the page carrying the first heading; that page is
    # printed as page 1, so its offset defines the mapping.
    offset = last_page(normalise(headings[0]))
    if offset is None:
        raise SystemExit("first heading not found in the PDF")

    result: dict[str, int] = {}
    for heading in headings:
        index = last_page(normalise(heading))
        if index is not None and index >= offset:
            result[heading] = index - offset + 1

    missing = [h for h in headings if h not in result]
    TOC_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {len(result)} entries to {TOC_JSON}")
    if missing:
        print("missing:", missing)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else str(HERE / "preview.pdf"))
