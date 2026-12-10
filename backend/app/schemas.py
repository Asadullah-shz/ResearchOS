from pydantic import BaseModel, Field
from typing import Literal

class PaperAnalysisRequest(BaseModel):
    max_chunks: int = Field(default=24, ge=1, le=60)

class EvidenceStatement(BaseModel):
    statement: str = Field(min_length=8, max_length=1500)
    chunk_ids: list[str] = Field(min_length=1, max_length=8)
    quote: str = Field(min_length=8, max_length=1200)
    confidence: Literal["low", "moderate", "high", "uncertain"] = "uncertain"

class PaperAnalysis(BaseModel):
    summary: str = Field(max_length=5000)
    research_question: str = Field(default="", max_length=2000)
    methods: list[str] = Field(default_factory=list, max_length=30)
    population_or_dataset: str = Field(default="", max_length=2000)
    key_findings: list[str] = Field(default_factory=list, max_length=30)
    limitations: list[str] = Field(default_factory=list, max_length=30)
    keywords: list[str] = Field(default_factory=list, max_length=30)
    evidence_statements: list[EvidenceStatement] = Field(default_factory=list, max_length=40)
    uncertainty: list[str] = Field(default_factory=list, max_length=30)

class AnalysisResult(BaseModel):
    document_id: str
    filename: str
    status: Literal["candidate_unreviewed"] = "candidate_unreviewed"
    provider: str
    model: str
    analysis: PaperAnalysis
    validated_chunk_ids: list[str]
    warnings: list[str] = Field(default_factory=list)
