from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
import fitz
from fastapi import FastAPI, HTTPException, UploadFile, File, Query
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.schemas import HealthResponse, ProjectCreate, ProjectResponse, PaperCreate, PaperResponse, AcademicPaperResponse, ResearchNoteCreate, ResearchNoteResponse
from app import store
from app.academic_search import ProviderError, search_papers

app = FastAPI(title=settings.app_name, version="0.2.0", description="ResearchOS research workspace API")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False, allow_methods=["GET", "POST"], allow_headers=["*"])
app.on_event("startup")(store.init_db)

@app.get("/health", response_model=HealthResponse)
def health():
    return HealthResponse(status="ok", service=settings.app_name, timestamp=datetime.now(timezone.utc))

@app.post(f"{settings.api_prefix}/projects", response_model=ProjectResponse, status_code=201)
def create_project(data: ProjectCreate):
    return store.create_project(data.model_dump())

@app.get(f"{settings.api_prefix}/projects", response_model=list[ProjectResponse])
def list_projects():
    return store.list_projects()

@app.get(f"{settings.api_prefix}/projects/{{project_id}}", response_model=ProjectResponse)
def get_project(project_id: str):
    project = store.get_project(project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    return project

@app.post(f"{settings.api_prefix}/projects/{{project_id}}/papers", response_model=PaperResponse, status_code=201)
def add_paper(project_id: str, data: PaperCreate):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    try:
        return store.create_paper(project_id, data.model_dump())
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise HTTPException(409, "Duplicate DOI in this project") from exc
        raise

@app.get(f"{settings.api_prefix}/projects/{{project_id}}/papers", response_model=list[PaperResponse])
def list_papers(project_id: str):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    return store.list_papers(project_id)

@app.get(f"{settings.api_prefix}/search/papers", response_model=list[AcademicPaperResponse])
def academic_paper_search(
    q: str = Query(min_length=2, max_length=300),
    source: str = Query(default="crossref", pattern="^(crossref|openalex)$"),
    page: int = Query(default=1, ge=1, le=100),
    per_page: int = Query(default=10, ge=1, le=20),
):
    try:
        return search_papers(source, q.strip(), page, per_page)
    except ProviderError as exc:
        raise HTTPException(502, str(exc)) from exc

@app.post(f"{settings.api_prefix}/projects/{{project_id}}/papers/import", response_model=PaperResponse, status_code=201)
def import_academic_paper(project_id: str, data: AcademicPaperResponse):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    paper = PaperCreate(title=data.title, authors=data.authors, year=data.year, doi=data.doi,
                        abstract=data.abstract, source_url=data.source_url)
    try:
        return store.create_paper(project_id, paper.model_dump())
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise HTTPException(409, "Paper with this DOI is already saved in this project") from exc
        raise

@app.post(f"{settings.api_prefix}/projects/{{project_id}}/notes", response_model=ResearchNoteResponse, status_code=201)
def add_note(project_id: str, data: ResearchNoteCreate):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    return store.create_note(project_id, data.model_dump())

@app.get(f"{settings.api_prefix}/projects/{{project_id}}/notes", response_model=list[ResearchNoteResponse])
def list_notes(project_id: str):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    return store.list_notes(project_id)

@app.post(f"{settings.api_prefix}/projects/{{project_id}}/papers/upload")
async def upload_pdf(project_id: str, file: UploadFile = File(...)):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    if file.content_type != "application/pdf" or not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(415, "Only PDF uploads are accepted")
    content = await file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(413, "PDF exceeds configured upload limit")
    try:
        doc = fitz.open(stream=content, filetype="pdf")
        text = "\n\n".join(page.get_text for page in doc)
        page_count = len(doc)
        doc.close()
    except Exception as exc:
        raise HTTPException(422, "PDF could not be parsed") from exc
    storage = Path(settings.storage_dir) / project_id
    storage.mkdir(parents=True, exist_ok=True)
    file_id = str(uuid4())
    (storage / f"{file_id}.pdf").write_bytes(content)
    return {"id": file_id, "filename": file.filename, "pages": page_count, "text_chars": len(text), "extracted_text": text[:50000], "note": "Extraction preview only; indexing and page provenance are planned."}
