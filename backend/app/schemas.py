from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field

class HealthResponse(BaseModel):
    status: str
    service: str
    timestamp: datetime

class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=4000)
    research_question: str = Field(default="", max_length=4000)

class ProjectResponse(ProjectCreate):
    id: str
    created_at: datetime
    updated_at: datetime

class PaperCreate(BaseModel):
    title: str = Field(min_length=1, max_length=1000)
    authors: list[str] = Field(default_factory=list)
    year: int | None = Field(default=None, ge=1400, le=2200)
    doi: str | None = Field(default=None, max_length=255)
    abstract: str = Field(default="", max_length=30000)
    source_url: str | None = Field(default=None, max_length=2000)

class PaperResponse(PaperCreate):
    id: str
    project_id: str
    created_at: datetime

class AcademicPaperResponse(BaseModel):
    provider: Literal["crossref", "openalex"]
    provider_id: str
    title: str
    authors: list[str] = Field(default_factory=list)
    year: int | None = None
    doi: str | None = None
    abstract: str = ""
    source_url: str | None = None

class DocumentResponse(BaseModel):
    id: str
    project_id: str
    filename: str
    sha256: str
    page_count: int
    text_chars: int
    created_at: datetime

class DocumentChunkResponse(BaseModel):
    id: str
    document_id: str
    project_id: str
    page_number: int
    chunk_index: int
    text: str
    char_start: int
    char_end: int

class ResearchNoteCreate(BaseModel):
    title: str = Field(min_length=1, max_length=250)
    content: str = Field(min_length=1, max_length=30000)
    tags: list[str] = Field(default_factory=list)

class ResearchNoteResponse(ResearchNoteCreate):
    id: str
    project_id: str
    created_at: datetime
