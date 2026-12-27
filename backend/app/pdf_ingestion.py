import hashlib
import re
from dataclasses import dataclass

@dataclass(frozen=True)
class PageChunk:
    page_number: int
    chunk_index: int
    text: str
    char_start: int
    char_end: int

def sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()

def chunk_page_text(page_number: int, text: str, max_chars: int = 1200, overlap: int = 150) -> list[PageChunk]:
    """Split one page into bounded, overlapping chunks while preserving page and offset provenance."""
    if max_chars < 100 or overlap < 0 or overlap >= max_chars:
        raise ValueError("Invalid chunk size or overlap")
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return []
    chunks = []
    start = 0
    index = 0
    while start < len(cleaned):
        end = min(start + max_chars, len(cleaned))
        if end < len(cleaned):
            boundary = cleaned.rfind(" ", start + max_chars // 2, end)
            if boundary > start:
                end = boundary
        piece = cleaned[start:end].strip()
        if piece:
            leading = len(cleaned[start:end]) - len(cleaned[start:end].lstrip())
            actual_start = start + leading
            chunks.append(PageChunk(page_number, index, piece, actual_start, actual_start + len(piece)))
            index += 1
        if end >= len(cleaned):
            break
        start = max(start + 1, end - overlap)
    return chunks
