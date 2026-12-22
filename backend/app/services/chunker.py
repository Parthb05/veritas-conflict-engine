"""Sentence- and paragraph-aware chunker preserving document provenance."""

import re
from dataclasses import dataclass

from app.services.parser import ParsedSegment

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class TextChunk:
    """Chunked text payload ready for embedding and relational persistence."""

    chunk_index: int
    content: str
    page_num: int | None
    section_heading: str | None


def _split_oversized_unit(unit: str, max_chars: int) -> list[str]:
    """Split an oversized paragraph/sentence on sentence then word boundaries."""
    sentences = _SENTENCE_SPLIT_RE.split(unit.strip())
    pieces: list[str] = []
    current = ""

    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        if len(sentence) > max_chars:
            if current:
                pieces.append(current)
                current = ""
            words = sentence.split()
            word_buf = ""
            for word in words:
                candidate = f"{word_buf} {word}".strip() if word_buf else word
                if len(candidate) <= max_chars:
                    word_buf = candidate
                else:
                    if word_buf:
                        pieces.append(word_buf)
                    word_buf = word
            if word_buf:
                pieces.append(word_buf)
            continue

        candidate = f"{current} {sentence}".strip() if current else sentence
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                pieces.append(current)
            current = sentence

    if current:
        pieces.append(current)
    return pieces


def _tail_overlap(text: str, overlap_chars: int) -> str:
    """Return a clean word-aligned trailing overlap slice."""
    if overlap_chars <= 0 or len(text) <= overlap_chars:
        return ""
    snippet = text[-overlap_chars:]
    first_space = snippet.find(" ")
    if first_space != -1 and first_space < len(snippet) - 1:
        return snippet[first_space + 1 :].strip()
    return snippet.strip()


def chunk_segments(
    segments: list[ParsedSegment],
    max_chars: int = 800,
    overlap_chars: int = 120,
) -> list[TextChunk]:
    """Split parsed segments into bounded, overlapping chunks with provenance."""
    if max_chars <= overlap_chars:
        raise ValueError("max_chars must be strictly greater than overlap_chars")

    chunks: list[TextChunk] = []
    chunk_idx = 0

    for segment in segments:
        paragraphs = [p.strip() for p in segment.text.split("\n\n") if p.strip()]
        units: list[str] = []
        for para in paragraphs:
            if len(para) <= max_chars:
                units.append(para)
            else:
                units.extend(_split_oversized_unit(para, max_chars))

        buffer = ""
        for unit in units:
            candidate = f"{buffer}\n\n{unit}".strip() if buffer else unit
            if len(candidate) <= max_chars:
                buffer = candidate
                continue

            if buffer:
                chunks.append(
                    TextChunk(
                        chunk_index=chunk_idx,
                        content=buffer,
                        page_num=segment.page_num,
                        section_heading=segment.section_heading,
                    )
                )
                chunk_idx += 1
                overlap = _tail_overlap(buffer, overlap_chars)
                buffer = f"{overlap}\n\n{unit}".strip() if overlap else unit
                if len(buffer) > max_chars:
                    buffer = unit
            else:
                buffer = unit

        if buffer:
            chunks.append(
                TextChunk(
                    chunk_index=chunk_idx,
                    content=buffer,
                    page_num=segment.page_num,
                    section_heading=segment.section_heading,
                )
            )
            chunk_idx += 1

    return chunks
