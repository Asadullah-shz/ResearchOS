from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.schemas import DocumentChunkResponse, DocumentResponse


def test_document_response_accepts_sha256_and_nonnegative_text_size():
    response = DocumentResponse(
        id="doc-1",
        project_id="project-1",
        filename="paper.pdf",
        sha256="a" * 64,
        page_count=2,
        text_chars=0,
        created_at=datetime.now(timezone.utc),
    )
    assert response.page_count == 2
    assert response.text_chars == 0


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("sha256", "not-a-digest"),
        ("page_count", 0),
        ("text_chars", -1),
    ],
)
def test_document_response_rejects_invalid_provenance_metadata(field, value):
    payload = {
        "id": "doc-1",
        "project_id": "project-1",
        "filename": "paper.pdf",
        "sha256": "a" * 64,
        "page_count": 1,
        "text_chars": 10,
        "created_at": datetime.now(timezone.utc),
    }
    payload[field] = value
    with pytest.raises(ValidationError):
        DocumentResponse(**payload)


def test_chunk_response_requires_valid_page_and_character_offsets():
    response = DocumentChunkResponse(
        id="chunk-1",
        document_id="doc-1",
        project_id="project-1",
        page_number=1,
        chunk_index=0,
        text="source excerpt",
        char_start=0,
        char_end=14,
    )
    assert response.char_end > response.char_start


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("page_number", 0),
        ("chunk_index", -1),
        ("text", ""),
        ("char_start", -1),
        ("char_end", 0),
    ],
)
def test_chunk_response_rejects_invalid_provenance_metadata(field, value):
    payload = {
        "id": "chunk-1",
        "document_id": "doc-1",
        "project_id": "project-1",
        "page_number": 1,
        "chunk_index": 0,
        "text": "source excerpt",
        "char_start": 0,
        "char_end": 14,
    }
    payload[field] = value
    with pytest.raises(ValidationError):
        DocumentChunkResponse(**payload)
