"""Provenance-preserving parsers for PDF, Markdown, and plain-text documents."""

import io
import re
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

SUPPORTED_EXTENSIONS = {".pdf", ".md", ".markdown", ".txt"}

_MD_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


class DocumentParseError(ValueError):
    """Raised when an uploaded document cannot be parsed or has no text layer."""


@dataclass(frozen=True)
class ParsedSegment:
    """Extracted document text bound to its page or section provenance."""

    text: str
    page_num: int | None = None
    section_heading: str | None = None


def _normalize_text(raw: str) -> str:
    text = raw.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _parse_pdf(data: bytes) -> list[ParsedSegment]:
    try:
        reader = PdfReader(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001
        raise DocumentParseError(f"Failed to read PDF file: {exc}") from exc

    segments: list[ParsedSegment] = []
    for idx, page in enumerate(reader.pages, start=1):
        extracted = _normalize_text(page.extract_text() or "")
        if extracted:
            segments.append(ParsedSegment(text=extracted, page_num=idx))

    if not segments:
        raise DocumentParseError(
            "PDF contains no extractable text layer (empty or scanned image-only PDF)."
        )
    return segments


def _parse_markdown(text: str) -> list[ParsedSegment]:
    normalized = _normalize_text(text)
    if not normalized:
        raise DocumentParseError("Markdown document is empty.")

    segments: list[ParsedSegment] = []
    current_heading: str | None = None
    buffer: list[str] = []

    for line in normalized.split("\n"):
        match = _MD_HEADING_RE.match(line)
        if match:
            body = _normalize_text("\n".join(buffer))
            if body:
                segments.append(
                    ParsedSegment(text=body, section_heading=current_heading)
                )
            current_heading = match.group(2).strip()
            buffer = [line]
        else:
            buffer.append(line)

    tail = _normalize_text("\n".join(buffer))
    if tail:
        segments.append(ParsedSegment(text=tail, section_heading=current_heading))

    if not segments:
        raise DocumentParseError("Markdown document contains no readable content.")
    return segments


def _parse_txt(text: str) -> list[ParsedSegment]:
    normalized = _normalize_text(text)
    if not normalized:
        raise DocumentParseError("Text document is empty.")
    return [ParsedSegment(text=normalized)]


def parse_document(filename: str, data: bytes) -> list[ParsedSegment]:
    """Parse raw file bytes into provenance-tagged text segments."""
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        allowed = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise DocumentParseError(
            f"Unsupported file extension '{ext or '<none>'}'. Allowed: {allowed}"
        )

    if not data:
        raise DocumentParseError("Uploaded file is empty.")

    if ext == ".pdf":
        return _parse_pdf(data)

    try:
        decoded = data.decode("utf-8")
    except UnicodeDecodeError:
        decoded = data.decode("latin-1")

    if ext in {".md", ".markdown"}:
        return _parse_markdown(decoded)
    return _parse_txt(decoded)
