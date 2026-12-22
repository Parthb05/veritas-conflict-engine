"""Unit tests for provenance-preserving PDF/MD/TXT parsing and chunking."""

import pytest

from app.services.chunker import chunk_segments
from app.services.parser import DocumentParseError, ParsedSegment, parse_document


def _build_minimal_two_page_pdf(page1: str, page2: str) -> bytes:
    """Construct a valid minimal 2-page PDF without external dependencies."""
    objects: list[bytes] = []

    def add_obj(body: str) -> int:
        objects.append(body.encode("latin-1"))
        return len(objects)

    catalog_id = add_obj("<< /Type /Catalog /Pages 2 0 R >>")
    assert catalog_id == 1
    pages_id = add_obj("<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >>")
    assert pages_id == 2
    add_obj(
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        "/Contents 5 0 R /Resources << /Font << /F1 7 0 R >> >> >>"
    )
    add_obj(
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        "/Contents 6 0 R /Resources << /Font << /F1 7 0 R >> >> >>"
    )

    stream1 = f"BT /F1 12 Tf 72 720 Td ({page1}) Tj ET"
    stream2 = f"BT /F1 12 Tf 72 720 Td ({page2}) Tj ET"
    add_obj(f"<< /Length {len(stream1)} >>\nstream\n{stream1}\nendstream")
    add_obj(f"<< /Length {len(stream2)} >>\nstream\n{stream2}\nendstream")
    add_obj("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    chunks = [b"%PDF-1.4\n"]
    offsets = [0]
    for idx, body in enumerate(objects, start=1):
        offsets.append(sum(len(c) for c in chunks))
        chunks.append(f"{idx} 0 obj\n".encode("latin-1"))
        chunks.append(body)
        chunks.append(b"\nendobj\n")

    xref_start = sum(len(c) for c in chunks)
    chunks.append(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
    chunks.append(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        chunks.append(f"{off:010d} 00000 n \n".encode("latin-1"))
    chunks.append(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_start}\n%%EOF\n"
        ).encode("latin-1")
    )
    return b"".join(chunks)


def test_parse_pdf_preserves_page_numbers() -> None:
    pdf_bytes = _build_minimal_two_page_pdf(
        "Reimbursement cap was 50000 USD in 2024.",
        "Effective 2026 the cap is 75000 USD.",
    )
    segments = parse_document("policy.pdf", pdf_bytes)
    assert len(segments) == 2
    assert segments[0].page_num == 1
    assert "50000" in segments[0].text
    assert segments[1].page_num == 2
    assert "75000" in segments[1].text


def test_parse_markdown_tracks_section_headings() -> None:
    md = (
        b"# Cloud Policy\n\n"
        b"General guidance.\n\n"
        b"## Section 4.2 Caps\n\n"
        b"Annual limit is 75000 USD.\n"
    )
    segments = parse_document("handbook.md", md)
    assert len(segments) == 2
    assert segments[0].section_heading == "Cloud Policy"
    assert segments[1].section_heading == "Section 4.2 Caps"


def test_parse_rejects_empty_or_unsupported_files() -> None:
    with pytest.raises(DocumentParseError, match="Unsupported file extension"):
        parse_document("archive.zip", b"abc")

    with pytest.raises(DocumentParseError, match="empty"):
        parse_document("empty.txt", b"   \n  ")


def test_chunk_segments_respects_bounds_and_provenance() -> None:
    long_text = " ".join(["Clause sentence number one is valid."] * 35)
    segments = [
        ParsedSegment(text=long_text, page_num=3, section_heading="Section 2")
    ]
    chunks = chunk_segments(segments, max_chars=250, overlap_chars=40)
    assert len(chunks) >= 3
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
    assert all(c.page_num == 3 for c in chunks)
    assert all(c.section_heading == "Section 2" for c in chunks)
    assert all(len(c.content) <= 250 for c in chunks)
