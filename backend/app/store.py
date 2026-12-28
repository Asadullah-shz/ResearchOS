import hashlib
import json
import sqlite3
from pathlib import Path
from threading import Lock
from uuid import uuid4
from datetime import datetime, timezone
from typing import Any
from app.config import settings

_lock = Lock()

def now() -> str:
    return datetime.now(timezone.utc).isoformat()

class PostgresConnection:
    """Small DB-API compatibility layer for the store's parameterized SQL."""

    def __init__(self, connection: Any):
        self.connection = connection

    @staticmethod
    def _translate_placeholders(query: str) -> str:
        """Translate qmark parameters without changing SQL literals or comments."""
        translated: list[str] = []
        index = 0
        state = "sql"

        while index < len(query):
            char = query[index]
            following = query[index + 1] if index + 1 < len(query) else ""

            if state == "single":
                translated.append(char)
                if char == "'" and following == "'":
                    translated.append(following)
                    index += 2
                    continue
                if char == "'":
                    state = "sql"
            elif state == "double":
                translated.append(char)
                if char == '"' and following == '"':
                    translated.append(following)
                    index += 2
                    continue
                if char == '"':
                    state = "sql"
            elif state == "line_comment":
                translated.append(char)
                if char == "\n":
                    state = "sql"
            elif state == "block_comment":
                if char == "*" and following == "/":
                    translated.extend((char, following))
                    index += 2
                    state = "sql"
                    continue
                translated.append(char)
            else:
                if char == "'":
                    state = "single"
                    translated.append(char)
                elif char == '"':
                    state = "double"
                    translated.append(char)
                elif char == "-" and following == "-":
                    translated.extend((char, following))
                    index += 2
                    state = "line_comment"
                    continue
                elif char == "/" and following == "*":
                    translated.extend((char, following))
                    index += 2
                    state = "block_comment"
                    continue
                else:
                    translated.append("%s" if char == "?" else char)

            index += 1

        return "".join(translated)

    def execute(self, query: str, params: tuple | list = ()):
        return self.connection.execute(self._translate_placeholders(query), params)

    def executemany(self, query: str, params_seq):
        cursor = self.connection.cursor()
        cursor.executemany(self._translate_placeholders(query), params_seq)
        return cursor

    def executescript(self, script: str) -> None:
        for statement in script.split(";"):
            if statement.strip():
                self.execute(statement)

    def __enter__(self):
        self.connection.__enter__()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return self.connection.__exit__(exc_type, exc_value, traceback)


def connect():
    url = settings.database_url
    if url.startswith(("postgresql://", "postgresql+psycopg://")):
        import psycopg
        from psycopg.rows import dict_row

        normalized_url = url.replace("postgresql+psycopg://", "postgresql://", 1)
        connection = psycopg.connect(
            normalized_url,
            row_factory=dict_row,
            connect_timeout=5,
        )
        return PostgresConnection(connection)
    if not url.startswith("sqlite:///"):
        raise RuntimeError("DATABASE_URL must use SQLite or PostgreSQL")
    path = url.removeprefix("sqlite:///")
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db

def init_db() -> None:
    if settings.environment.strip().lower() == "production":
        with connect() as db:
            try:
                migration = db.execute("SELECT version_num FROM alembic_version").fetchone()
            except Exception as exc:
                raise RuntimeError("Production database is not migrated; run 'alembic upgrade head' before starting ResearchOS") from exc
            if not migration:
                raise RuntimeError("Production database has no Alembic revision; run 'alembic upgrade head' before starting ResearchOS")
        return

    with _lock, connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS projects (id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '', research_question TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL, owner_user_id TEXT REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS project_members (project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE, role TEXT NOT NULL CHECK(role IN ('owner','editor','viewer')), created_at TEXT NOT NULL, PRIMARY KEY(project_id,user_id));
        CREATE TABLE IF NOT EXISTS papers (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, title TEXT NOT NULL, authors TEXT NOT NULL DEFAULT '[]', year INTEGER, doi TEXT, abstract TEXT NOT NULL DEFAULT '', source_url TEXT, created_at TEXT NOT NULL, UNIQUE(project_id, doi));
        CREATE TABLE IF NOT EXISTS notes (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, title TEXT NOT NULL, content TEXT NOT NULL, tags TEXT NOT NULL DEFAULT '[]', created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_papers_project ON papers(project_id); CREATE INDEX IF NOT EXISTS idx_notes_project ON notes(project_id);
        CREATE TABLE IF NOT EXISTS documents (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, filename TEXT NOT NULL, file_path TEXT NOT NULL, sha256 TEXT NOT NULL, page_count INTEGER NOT NULL, byte_size INTEGER NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(project_id, sha256));
        CREATE TABLE IF NOT EXISTS document_chunks (id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, page_number INTEGER NOT NULL, chunk_index INTEGER NOT NULL, content TEXT NOT NULL, char_start INTEGER NOT NULL, char_end INTEGER NOT NULL, UNIQUE(document_id, page_number, chunk_index));
        CREATE INDEX IF NOT EXISTS idx_documents_project ON documents(project_id); CREATE INDEX IF NOT EXISTS idx_chunks_project ON document_chunks(project_id);
        CREATE TABLE IF NOT EXISTS evidence_claims (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, claim_text TEXT NOT NULL, claim_type TEXT NOT NULL, confidence TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS claim_evidence (id TEXT PRIMARY KEY, claim_id TEXT NOT NULL REFERENCES evidence_claims(id) ON DELETE CASCADE, chunk_id TEXT NOT NULL REFERENCES document_chunks(id) ON DELETE CASCADE, relation TEXT NOT NULL CHECK(relation IN ('supports','contradicts','qualifies','mentions')), assessment TEXT NOT NULL, rationale TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, UNIQUE(claim_id,chunk_id,relation));
        CREATE INDEX IF NOT EXISTS idx_claims_project ON evidence_claims(project_id); CREATE INDEX IF NOT EXISTS idx_claim_evidence_claim ON claim_evidence(claim_id);
        CREATE TABLE IF NOT EXISTS analysis_runs (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE, provider TEXT NOT NULL, model TEXT NOT NULL, status TEXT NOT NULL, result_json TEXT NOT NULL, input_chunk_ids TEXT NOT NULL, warnings_json TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_analysis_document ON analysis_runs(project_id, document_id, created_at);
        CREATE TABLE IF NOT EXISTS workflow_runs (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, workflow_type TEXT NOT NULL, query TEXT NOT NULL, provider TEXT NOT NULL, status TEXT NOT NULL, result_json TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_workflow_runs_project ON workflow_runs(project_id, created_at);
        CREATE TABLE IF NOT EXISTS datasets (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, filename TEXT NOT NULL, file_path TEXT NOT NULL, sha256 TEXT NOT NULL, byte_size INTEGER NOT NULL, row_count INTEGER NOT NULL, column_count INTEGER NOT NULL, schema_json TEXT NOT NULL, created_at TEXT NOT NULL, dataset_group_id TEXT, version INTEGER, parent_dataset_id TEXT REFERENCES datasets(id), source_url TEXT, license TEXT, provenance_json TEXT NOT NULL DEFAULT '{}', UNIQUE(project_id, sha256));
        CREATE INDEX IF NOT EXISTS idx_datasets_project ON datasets(project_id, created_at);
        CREATE TABLE IF NOT EXISTS dataset_analyses (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, dataset_id TEXT NOT NULL REFERENCES datasets(id) ON DELETE CASCADE, status TEXT NOT NULL, result_json TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS literature_source_assessments (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, source_json TEXT NOT NULL, assessment_json TEXT NOT NULL, assessed_by TEXT REFERENCES users(id), created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_source_assessments_project ON literature_source_assessments(project_id,created_at);
        CREATE TABLE IF NOT EXISTS experiments (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, dataset_id TEXT NOT NULL REFERENCES datasets(id) ON DELETE CASCADE, dataset_sha256 TEXT NOT NULL, config_json TEXT NOT NULL, config_sha256 TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('awaiting_approval','approved','running','completed','failed')), created_by TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_experiments_project ON experiments(project_id,created_at);
        CREATE TABLE IF NOT EXISTS experiment_runs (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, experiment_id TEXT NOT NULL REFERENCES experiments(id) ON DELETE CASCADE, status TEXT NOT NULL CHECK(status IN ('completed','failed')), result_json TEXT NOT NULL, manifest_json TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_experiment_runs_experiment ON experiment_runs(experiment_id,created_at);
        CREATE INDEX IF NOT EXISTS idx_dataset_analyses_dataset ON dataset_analyses(project_id, dataset_id, created_at);
        CREATE TABLE IF NOT EXISTS manuscripts (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, title TEXT NOT NULL, current_version INTEGER NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS manuscript_revisions (id TEXT PRIMARY KEY, manuscript_id TEXT NOT NULL REFERENCES manuscripts(id) ON DELETE CASCADE, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, version INTEGER NOT NULL, content_json TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(manuscript_id, version));
        CREATE INDEX IF NOT EXISTS idx_manuscripts_project ON manuscripts(project_id, updated_at);
        CREATE TABLE IF NOT EXISTS research_plans (plan_id TEXT NOT NULL, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, version INTEGER NOT NULL, status TEXT NOT NULL CHECK(status IN ('draft','awaiting_approval','approved','changes_requested')), content_json TEXT NOT NULL, content_sha256 TEXT NOT NULL, created_by TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL, PRIMARY KEY(plan_id,version));
        CREATE INDEX IF NOT EXISTS idx_research_plans_project ON research_plans(project_id, created_at);
        CREATE TABLE IF NOT EXISTS approval_requests (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, milestone TEXT NOT NULL, artifact_type TEXT NOT NULL, artifact_id TEXT NOT NULL, artifact_version INTEGER NOT NULL, artifact_sha256 TEXT NOT NULL, summary TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('pending','approved','changes_requested','rejected','stale')), requested_by TEXT NOT NULL REFERENCES users(id), decided_by TEXT REFERENCES users(id), rationale TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, decided_at TEXT);
        CREATE INDEX IF NOT EXISTS idx_approvals_project ON approval_requests(project_id, created_at);
        CREATE TABLE IF NOT EXISTS research_workflow_runs (
            id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            plan_id TEXT NOT NULL, plan_version INTEGER NOT NULL, workflow_type TEXT NOT NULL,
            query TEXT NOT NULL, provider TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('queued','running','awaiting_approval','completed','failed','cancelled','rejected','needs_changes')),
            current_stage TEXT NOT NULL, progress INTEGER NOT NULL DEFAULT 0,
            attempt INTEGER NOT NULL DEFAULT 0, max_attempts INTEGER NOT NULL DEFAULT 3,
            lease_owner TEXT, lease_expires_at TEXT, last_error TEXT NOT NULL DEFAULT '',
            result_json TEXT NOT NULL DEFAULT '{}', created_by TEXT NOT NULL REFERENCES users(id),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL, started_at TEXT, finished_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_research_workflow_project ON research_workflow_runs(project_id, created_at);
        CREATE INDEX IF NOT EXISTS idx_research_workflow_queue ON research_workflow_runs(status, lease_expires_at, created_at);
        CREATE TABLE IF NOT EXISTS research_workflow_events (
            id TEXT PRIMARY KEY, workflow_id TEXT NOT NULL REFERENCES research_workflow_runs(id) ON DELETE CASCADE,
            event_type TEXT NOT NULL, stage TEXT NOT NULL, payload_json TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_research_workflow_events ON research_workflow_events(workflow_id, created_at);
        CREATE TABLE IF NOT EXISTS research_workflow_checkpoints (
            id TEXT PRIMARY KEY, workflow_id TEXT NOT NULL REFERENCES research_workflow_runs(id) ON DELETE CASCADE,
            stage TEXT NOT NULL, checkpoint_key TEXT NOT NULL, payload_json TEXT NOT NULL,
            payload_sha256 TEXT NOT NULL, created_at TEXT NOT NULL,
            UNIQUE(workflow_id, stage, checkpoint_key)
        );
        CREATE INDEX IF NOT EXISTS idx_research_workflow_checkpoints ON research_workflow_checkpoints(workflow_id, stage);
        CREATE TABLE IF NOT EXISTS research_literature_candidates (
            id TEXT PRIMARY KEY, workflow_id TEXT NOT NULL REFERENCES research_workflow_runs(id) ON DELETE CASCADE,
            candidate_key TEXT NOT NULL, provider TEXT NOT NULL, provider_id TEXT NOT NULL, doi TEXT,
            title TEXT NOT NULL, metadata_json TEXT NOT NULL, relevance_score REAL NOT NULL DEFAULT 0,
            screening_status TEXT NOT NULL CHECK(screening_status IN ('awaiting_researcher_screening','included','excluded','uncertain')),
            rationale TEXT NOT NULL DEFAULT '', decided_by TEXT REFERENCES users(id),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            UNIQUE(workflow_id, candidate_key)
        );
        CREATE INDEX IF NOT EXISTS idx_literature_candidates_workflow ON research_literature_candidates(workflow_id, screening_status, relevance_score);
        """)
        if isinstance(db, sqlite3.Connection):
            dataset_columns = {row["name"] for row in db.execute("PRAGMA table_info(datasets)")}
            additions = {
                "dataset_group_id": "TEXT",
                "version": "INTEGER",
                "parent_dataset_id": "TEXT REFERENCES datasets(id)",
                "source_url": "TEXT",
                "license": "TEXT",
                "provenance_json": "TEXT NOT NULL DEFAULT '{}'",
            }
            for column, definition in additions.items():
                if column not in dataset_columns:
                    db.execute(f"ALTER TABLE datasets ADD COLUMN {column} {definition}")
            db.execute("UPDATE datasets SET dataset_group_id=id WHERE dataset_group_id IS NULL")
            db.execute("UPDATE datasets SET version=1 WHERE version IS NULL")
        else:
            db.execute("ALTER TABLE datasets ADD COLUMN IF NOT EXISTS dataset_group_id TEXT")
            db.execute("ALTER TABLE datasets ADD COLUMN IF NOT EXISTS version INTEGER")
            db.execute("ALTER TABLE datasets ADD COLUMN IF NOT EXISTS parent_dataset_id TEXT REFERENCES datasets(id)")
            db.execute("ALTER TABLE datasets ADD COLUMN IF NOT EXISTS source_url TEXT")
            db.execute("ALTER TABLE datasets ADD COLUMN IF NOT EXISTS license TEXT")
            db.execute("ALTER TABLE datasets ADD COLUMN IF NOT EXISTS provenance_json TEXT NOT NULL DEFAULT '{}'")
            db.execute("UPDATE datasets SET dataset_group_id=id WHERE dataset_group_id IS NULL")
            db.execute("UPDATE datasets SET version=1 WHERE version IS NULL")
        db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_datasets_group_version_unique ON datasets(project_id,dataset_group_id,version)")
        if isinstance(db, sqlite3.Connection):
            project_columns = {row["name"] for row in db.execute("PRAGMA table_info(projects)")}
            if "owner_user_id" not in project_columns:
                db.execute("ALTER TABLE projects ADD COLUMN owner_user_id TEXT REFERENCES users(id)")
        else:
            db.execute("ALTER TABLE projects ADD COLUMN IF NOT EXISTS owner_user_id TEXT REFERENCES users(id)")

def row_dict(row: Any) -> dict:
    item = dict(row)
    for field in ("authors", "tags"):
        if field in item: item[field] = json.loads(item[field])
    return item

def create_user(email: str, password_hash: str) -> dict:
    stamp, ident = now(), str(uuid4())
    with _lock, connect() as db:
        db.execute("INSERT INTO users (id,email,password_hash,created_at) VALUES (?,?,?,?)", (ident, email.lower(), password_hash, stamp))
        return dict(db.execute("SELECT id,email,created_at FROM users WHERE id=?", (ident,)).fetchone())

def get_user_by_email(email: str) -> dict | None:
    with connect() as db:
        row = db.execute("SELECT * FROM users WHERE LOWER(email)=LOWER(?)", (email,)).fetchone()
        return dict(row) if row else None

def create_project(data: dict, owner_user_id: str | None = None) -> dict:
    stamp = now()
    with _lock, connect() as db:
        if owner_user_id is None:
            row = db.execute("SELECT id FROM users ORDER BY created_at LIMIT 1").fetchone()
            if not row and settings.environment == "test":
                db.execute("INSERT INTO users (id,email,password_hash,created_at) VALUES (?,?,?,?)", ("pytest-default-user", "pytest-default@example.com", "disabled", stamp))
                owner_user_id = "pytest-default-user"
            elif row:
                owner_user_id = row["id"]
            else:
                raise ValueError("A project owner is required")
        exists = db.execute("SELECT id FROM users WHERE id=?", (owner_user_id,)).fetchone()
        if not exists and settings.environment == "test":
            db.execute("INSERT INTO users (id,email,password_hash,created_at) VALUES (?,?,?,?)", (owner_user_id, owner_user_id + "@pytest.invalid", "disabled", stamp))
        ident = str(uuid4())
        db.execute("INSERT INTO projects (id,name,description,research_question,created_at,updated_at,owner_user_id) VALUES (?,?,?,?,?,?,?)", (ident, data["name"], data.get("description", ""), data.get("research_question", ""), stamp, stamp, owner_user_id))
        db.execute("INSERT INTO project_members (project_id,user_id,role,created_at) VALUES (?,?,?,?)", (ident, owner_user_id, "owner", stamp))
        return row_dict(db.execute("SELECT * FROM projects WHERE id=?", (ident,)).fetchone())

def list_projects(user_id: str) -> list[dict]:
    with connect() as db:
        return [row_dict(r) for r in db.execute("SELECT p.* FROM projects p JOIN project_members m ON m.project_id=p.id WHERE m.user_id=? ORDER BY p.updated_at DESC", (user_id,))]

def get_membership(project_id: str, user_id: str) -> str | None:
    with connect() as db:
        row = db.execute("SELECT role FROM project_members WHERE project_id=? AND user_id=?", (project_id, user_id)).fetchone()
        return row["role"] if row else None

def add_project_member(project_id: str, email: str, role: str) -> dict | None:
    user = get_user_by_email(email)
    if not user:
        return None
    stamp = now()
    with _lock, connect() as db:
        db.execute("INSERT INTO project_members (project_id,user_id,role,created_at) VALUES (?,?,?,?) ON CONFLICT(project_id,user_id) DO UPDATE SET role=excluded.role", (project_id, user["id"], role, stamp))
    return {"project_id": project_id, "user_id": user["id"], "email": user["email"], "role": role}

def get_project(project_id: str) -> dict | None:
    with connect() as db:
        row = db.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
        return row_dict(row) if row else None

def create_paper(project_id: str, data: dict) -> dict:
    stamp, ident = now(), str(uuid4())
    with _lock, connect() as db:
        db.execute("INSERT INTO papers VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (ident, project_id, data["title"], json.dumps(data.get("authors", [])), data.get("year"), data.get("doi"), data.get("abstract", ""), data.get("source_url"), stamp))
        return row_dict(db.execute("SELECT * FROM papers WHERE id=?", (ident,)).fetchone())

def list_papers(project_id: str) -> list[dict]:
    with connect() as db: return [row_dict(r) for r in db.execute("SELECT * FROM papers WHERE project_id=? ORDER BY created_at DESC", (project_id,))]

def create_note(project_id: str, data: dict) -> dict:
    stamp, ident = now(), str(uuid4())
    with _lock, connect() as db:
        db.execute("INSERT INTO notes VALUES (?, ?, ?, ?, ?, ?)", (ident, project_id, data["title"], data["content"], json.dumps(data.get("tags", [])), stamp))
        return row_dict(db.execute("SELECT * FROM notes WHERE id=?", (ident,)).fetchone())

def list_notes(project_id: str) -> list[dict]:
    with connect() as db: return [row_dict(r) for r in db.execute("SELECT * FROM notes WHERE project_id=? ORDER BY created_at DESC", (project_id,))]

def create_document(project_id: str, data: dict, chunks: list[dict]) -> dict:
    stamp, ident = now(), data.get("id") or str(uuid4())
    with _lock, connect() as db:
        db.execute("INSERT INTO documents (id,project_id,filename,file_path,sha256,page_count,byte_size,status,created_at) VALUES (?,?,?,?,?,?,?,?,?)", (ident, project_id, data["filename"], data["file_path"], data["sha256"], data["page_count"], data["byte_size"], data.get("status", "indexed"), stamp))
        db.executemany("INSERT INTO document_chunks (id,document_id,project_id,page_number,chunk_index,content,char_start,char_end) VALUES (?,?,?,?,?,?,?,?)", [(str(uuid4()), ident, project_id, c["page_number"], c["chunk_index"], c["text"], c["char_start"], c["char_end"]) for c in chunks])
        return dict(db.execute("SELECT * FROM documents WHERE id=?", (ident,)).fetchone())

def list_documents(project_id: str) -> list[dict]:
    with connect() as db: return [dict(r) for r in db.execute("SELECT id,project_id,filename,sha256,page_count,byte_size,status,created_at FROM documents WHERE project_id=? ORDER BY created_at DESC", (project_id,))]

def get_document(project_id: str, document_id: str) -> dict | None:
    with connect() as db:
        row = db.execute("SELECT id,project_id,filename,sha256,page_count,byte_size,status,created_at FROM documents WHERE id=? AND project_id=?", (document_id, project_id)).fetchone()
        return dict(row) if row else None

def list_document_chunks(project_id: str, document_id: str) -> list[dict]:
    with connect() as db: return [dict(r) for r in db.execute("SELECT id,document_id,page_number,chunk_index,content,char_start,char_end FROM document_chunks WHERE project_id=? AND document_id=? ORDER BY page_number,chunk_index", (project_id, document_id))]

def search_chunks(project_id: str, query: str, limit: int = 8) -> list[dict]:
    from app.retrieval import rank_chunks, tokenize

    terms = list(dict.fromkeys(tokenize(query)))[:12]
    if not terms:
        return []
    clauses = " OR ".join("LOWER(c.content) LIKE ?" for _ in terms)
    params = [project_id] + ["%" + term + "%" for term in terms]
    sql = "SELECT c.id,c.document_id,d.filename,c.page_number,c.chunk_index,c.content,c.char_start,c.char_end FROM document_chunks c JOIN documents d ON d.id=c.document_id WHERE c.project_id=? AND (" + clauses + ")"
    with connect() as db:
        candidates = [dict(row) for row in db.execute(sql, params)]
    return rank_chunks(query, candidates, limit)

def create_evidence_claim(project_id: str, data: dict) -> dict:
    stamp, ident = now(), str(uuid4())
    with _lock, connect() as db:
        db.execute("INSERT INTO evidence_claims (id,project_id,claim_text,claim_type,confidence,notes,created_at) VALUES (?,?,?,?,?,?,?)", (ident, project_id, data["claim_text"], data.get("claim_type", "finding"), data.get("confidence", "unassessed"), data.get("notes", ""), stamp))
        return dict(db.execute("SELECT * FROM evidence_claims WHERE id=?", (ident,)).fetchone())

def list_evidence_claims(project_id: str) -> list[dict]:
    with connect() as db: return [dict(r) for r in db.execute("SELECT * FROM evidence_claims WHERE project_id=? ORDER BY created_at DESC", (project_id,))]

def get_evidence_claim(project_id: str, claim_id: str) -> dict | None:
    with connect() as db:
        row = db.execute("SELECT * FROM evidence_claims WHERE id=? AND project_id=?", (claim_id, project_id)).fetchone()
        return dict(row) if row else None

def link_claim_evidence(project_id: str, claim_id: str, chunk_id: str, relation: str, assessment: str, rationale: str) -> dict:
    stamp, ident = now(), str(uuid4())
    with _lock, connect() as db:
        claim = db.execute("SELECT id FROM evidence_claims WHERE id=? AND project_id=?", (claim_id, project_id)).fetchone()
        if not claim: raise ValueError("Claim not found in this project")
        chunk = db.execute("SELECT id FROM document_chunks WHERE id=? AND project_id=?", (chunk_id, project_id)).fetchone()
        if not chunk: raise ValueError("Evidence chunk not found in this project")
        db.execute("INSERT INTO claim_evidence (id,claim_id,chunk_id,relation,assessment,rationale,created_at) VALUES (?,?,?,?,?,?,?)", (ident, claim_id, chunk_id, relation, assessment, rationale, stamp))
        return dict(db.execute("SELECT * FROM claim_evidence WHERE id=?", (ident,)).fetchone())

def list_claim_evidence(project_id: str, claim_id: str) -> list[dict]:
    with connect() as db: return [dict(r) for r in db.execute("SELECT ce.*,dc.page_number,dc.chunk_index,dc.content,d.filename FROM claim_evidence ce JOIN document_chunks dc ON dc.id=ce.chunk_id JOIN documents d ON d.id=dc.document_id JOIN evidence_claims ec ON ec.id=ce.claim_id WHERE ec.project_id=? AND ce.claim_id=? ORDER BY ce.created_at", (project_id, claim_id))]

def claim_evidence_summary(project_id: str, claim_id: str) -> dict:
    claim = get_evidence_claim(project_id, claim_id)
    if not claim: return {}
    links = list_claim_evidence(project_id, claim_id)
    supporting = [x for x in links if x["relation"] == "supports"]
    contradicting = [x for x in links if x["relation"] == "contradicts"]
    qualifying = [x for x in links if x["relation"] == "qualifies"]
    status = "unassessed"
    if supporting and contradicting: status = "mixed_evidence"
    elif supporting: status = "has_support"
    elif contradicting: status = "has_contradiction"
    return {"claim": claim, "evidence_count": len(links), "supporting_count": len(supporting), "contradicting_count": len(contradicting), "qualifying_count": len(qualifying), "assessment_status": status, "evidence": links, "warning": "Evidence links are researcher-recorded assessments; counts do not establish scientific truth."}

def save_analysis_run(project_id: str, document_id: str, provider: str, model: str, result: dict, chunk_ids: list[str], warnings: list[str]) -> dict:
    ident, stamp = str(uuid4()), now()
    with _lock, connect() as db:
        db.execute("INSERT INTO analysis_runs (id,project_id,document_id,provider,model,status,result_json,input_chunk_ids,warnings_json,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)", (ident, project_id, document_id, provider, model, "candidate_unreviewed", json.dumps(result), json.dumps(chunk_ids), json.dumps(warnings), stamp))
        return dict(db.execute("SELECT id,project_id,document_id,provider,model,status,input_chunk_ids,warnings_json,created_at FROM analysis_runs WHERE id=?", (ident,)).fetchone())

def list_analysis_runs(project_id: str, document_id: str) -> list[dict]:
    with connect() as db:
        rows = db.execute("SELECT id,project_id,document_id,provider,model,status,result_json,input_chunk_ids,warnings_json,created_at FROM analysis_runs WHERE project_id=? AND document_id=? ORDER BY created_at DESC", (project_id, document_id))
        output = []
        for row in rows:
            item = dict(row)
            for key in ("result_json", "input_chunk_ids", "warnings_json"): item[key] = json.loads(item[key])
            output.append(item)
        return output


def save_workflow_run(project_id: str, workflow_type: str, query: str, provider: str, status: str, result: dict) -> dict:
    ident, stamp = str(uuid4()), now()
    with _lock, connect() as db:
        db.execute(
            "INSERT INTO workflow_runs (id,project_id,workflow_type,query,provider,status,result_json,created_at) VALUES (?,?,?,?,?,?,?,?)",
            (ident, project_id, workflow_type, query, provider, status, json.dumps(result), stamp),
        )
        return {
            "id": ident,
            "project_id": project_id,
            "workflow_type": workflow_type,
            "query": query,
            "provider": provider,
            "status": status,
            "result": result,
            "created_at": stamp,
        }


def list_workflow_runs(project_id: str, workflow_type: str | None = None) -> list[dict]:
    with connect() as db:
        if workflow_type:
            rows = db.execute(
                "SELECT * FROM workflow_runs WHERE project_id=? AND workflow_type=? ORDER BY created_at DESC",
                (project_id, workflow_type),
            )
        else:
            rows = db.execute(
                "SELECT * FROM workflow_runs WHERE project_id=? ORDER BY created_at DESC",
                (project_id,),
            )
        output = []
        for row in rows:
            item = dict(row)
            item["result"] = json.loads(item.pop("result_json"))
            output.append(item)
        return output


def get_workflow_run(project_id: str, workflow_id: str) -> dict | None:
    with connect() as db:
        row = db.execute(
            "SELECT * FROM workflow_runs WHERE id=? AND project_id=?",
            (workflow_id, project_id),
        ).fetchone()
        if not row:
            return None
        item = dict(row)
        item["result"] = json.loads(item.pop("result_json"))
        return item


def create_dataset(project_id: str, data: dict) -> dict:
    ident, stamp = data.get("id") or str(uuid4()), now()
    with _lock, connect() as db:
        parent = db.execute(
            """SELECT id,dataset_group_id,version FROM datasets
            WHERE project_id=? AND LOWER(filename)=LOWER(?)
            ORDER BY version DESC,created_at DESC LIMIT 1""",
            (project_id, data["filename"]),
        ).fetchone()
        group_id = (parent["dataset_group_id"] or parent["id"]) if parent else ident
        version = (parent["version"] or 1) + 1 if parent else 1
        parent_id = parent["id"] if parent else None
        provenance = data.get("provenance") or {}
        db.execute(
            """INSERT INTO datasets
            (id,project_id,filename,file_path,sha256,byte_size,row_count,column_count,schema_json,created_at,
             dataset_group_id,version,parent_dataset_id,source_url,license,provenance_json)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (ident, project_id, data["filename"], data["file_path"], data["sha256"], data["byte_size"],
             data["row_count"], data["column_count"], json.dumps(data["schema"]), stamp,
             group_id, version, parent_id, data.get("source_url"), data.get("license"),
             json.dumps(provenance, ensure_ascii=False)),
        )
        row = db.execute("SELECT * FROM datasets WHERE id=?", (ident,)).fetchone()
        item = dict(row)
        item["schema"] = json.loads(item.pop("schema_json"))
        item["provenance"] = json.loads(item.pop("provenance_json") or "{}")
        return item


def list_datasets(project_id: str) -> list[dict]:
    with connect() as db:
        rows = db.execute(
            "SELECT * FROM datasets WHERE project_id=? ORDER BY created_at DESC",
            (project_id,),
        )
        output = []
        for row in rows:
            item = dict(row)
            item["schema"] = json.loads(item.pop("schema_json"))
            item["provenance"] = json.loads(item.pop("provenance_json") or "{}")
            output.append(item)
        return output


def get_dataset(project_id: str, dataset_id: str) -> dict | None:
    with connect() as db:
        row = db.execute(
            "SELECT * FROM datasets WHERE id=? AND project_id=?",
            (dataset_id, project_id),
        ).fetchone()
        if not row:
            return None
        item = dict(row)
        item["schema"] = json.loads(item.pop("schema_json"))
        item["provenance"] = json.loads(item.pop("provenance_json") or "{}")
        return item


def save_dataset_analysis(project_id: str, dataset_id: str, result: dict) -> dict:
    ident, stamp = str(uuid4()), now()
    status = result.get("status", "candidate_unreviewed")
    with _lock, connect() as db:
        db.execute(
            "INSERT INTO dataset_analyses (id,project_id,dataset_id,status,result_json,created_at) VALUES (?,?,?,?,?,?)",
            (ident, project_id, dataset_id, status, json.dumps(result), stamp),
        )
    return {
        "id": ident,
        "project_id": project_id,
        "dataset_id": dataset_id,
        "status": status,
        "result": result,
        "created_at": stamp,
    }


def list_dataset_analyses(project_id: str, dataset_id: str) -> list[dict]:
    with connect() as db:
        rows = db.execute(
            "SELECT id,project_id,dataset_id,status,result_json,created_at FROM dataset_analyses WHERE project_id=? AND dataset_id=? ORDER BY created_at DESC",
            (project_id, dataset_id),
        )
        output = []
        for row in rows:
            item = dict(row)
            item["result"] = json.loads(item.pop("result_json"))
            output.append(item)
        return output


def create_manuscript(project_id: str, title: str, sections: list[dict]) -> dict:
    ident, stamp = str(uuid4()), now()
    content = {"title": title, "sections": sections}
    with _lock, connect() as db:
        db.execute(
            "INSERT INTO manuscripts (id,project_id,title,current_version,created_at,updated_at) VALUES (?,?,?,?,?,?)",
            (ident, project_id, title, 1, stamp, stamp),
        )
        db.execute(
            "INSERT INTO manuscript_revisions (id,manuscript_id,project_id,version,content_json,created_at) VALUES (?,?,?,?,?,?)",
            (str(uuid4()), ident, project_id, 1, json.dumps(content), stamp),
        )
    return {"id": ident, "project_id": project_id, "title": title, "version": 1, "sections": sections, "created_at": stamp, "updated_at": stamp}


def get_manuscript(project_id: str, manuscript_id: str) -> dict | None:
    with connect() as db:
        row = db.execute(
            "SELECT * FROM manuscripts WHERE id=? AND project_id=?",
            (manuscript_id, project_id),
        ).fetchone()
        if not row:
            return None
        revision = db.execute(
            "SELECT content_json FROM manuscript_revisions WHERE manuscript_id=? AND version=?",
            (manuscript_id, row["current_version"]),
        ).fetchone()
        content = json.loads(revision["content_json"]) if revision else {"title": row["title"], "sections": []}
        return {
            "id": row["id"],
            "project_id": row["project_id"],
            "title": row["title"],
            "version": row["current_version"],
            "sections": content.get("sections", []),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }


def list_manuscripts(project_id: str) -> list[dict]:
    with connect() as db:
        rows = db.execute(
            "SELECT * FROM manuscripts WHERE project_id=? ORDER BY updated_at DESC",
            (project_id,),
        )
        output = []
        for row in rows:
            revision = db.execute(
                "SELECT content_json FROM manuscript_revisions WHERE manuscript_id=? AND version=?",
                (row["id"], row["current_version"]),
            ).fetchone()
            content = json.loads(revision["content_json"]) if revision else {"sections": []}
            output.append({
                "id": row["id"],
                "project_id": row["project_id"],
                "title": row["title"],
                "version": row["current_version"],
                "sections": content.get("sections", []),
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            })
        return output


def update_manuscript(project_id: str, manuscript_id: str, title: str, sections: list[dict], expected_version: int) -> dict:
    stamp = now()
    with _lock, connect() as db:
        cursor = db.execute(
            "UPDATE manuscripts SET title=?,current_version=current_version+1,updated_at=? WHERE id=? AND project_id=? AND current_version=?",
            (title, stamp, manuscript_id, project_id, expected_version),
        )
        if cursor.rowcount != 1:
            exists = db.execute(
                "SELECT id FROM manuscripts WHERE id=? AND project_id=?",
                (manuscript_id, project_id),
            ).fetchone()
            if not exists:
                return {}
            raise ValueError("Manuscript version conflict; fetch the latest revision before updating")
        next_version = expected_version + 1
        db.execute(
            "INSERT INTO manuscript_revisions (id,manuscript_id,project_id,version,content_json,created_at) VALUES (?,?,?,?,?,?)",
            (str(uuid4()), manuscript_id, project_id, next_version, json.dumps({"title": title, "sections": sections}), stamp),
        )
    return get_manuscript(project_id, manuscript_id)


def create_research_plan(project_id: str, user_id: str, content: dict, content_sha256: str, plan_id: str | None = None) -> dict:
    ident, stamp = plan_id or str(uuid4()), now()
    with _lock, connect() as db:
        row = db.execute("SELECT MAX(version) AS version FROM research_plans WHERE project_id=? AND plan_id=?", (project_id, ident)).fetchone()
        version = (row["version"] or 0) + 1
        db.execute(
            "INSERT INTO research_plans (plan_id,project_id,version,status,content_json,content_sha256,created_by,created_at) VALUES (?,?,?,?,?,?,?,?)",
            (ident, project_id, version, "draft", json.dumps(content), content_sha256, user_id, stamp),
        )
    return get_research_plan(project_id, ident, version)


def get_research_plan(project_id: str, plan_id: str, version: int | None = None) -> dict | None:
    with connect() as db:
        if version is None:
            row = db.execute("SELECT * FROM research_plans WHERE project_id=? AND plan_id=? ORDER BY version DESC LIMIT 1", (project_id, plan_id)).fetchone()
        else:
            row = db.execute("SELECT * FROM research_plans WHERE project_id=? AND plan_id=? AND version=?", (project_id, plan_id, version)).fetchone()
        if not row:
            return None
        item = dict(row)
        item["content"] = json.loads(item.pop("content_json"))
        return item


def list_research_plans(project_id: str) -> list[dict]:
    with connect() as db:
        rows = db.execute("SELECT p.* FROM research_plans p JOIN (SELECT plan_id, MAX(version) version FROM research_plans WHERE project_id=? GROUP BY plan_id) latest ON latest.plan_id=p.plan_id AND latest.version=p.version WHERE p.project_id=? ORDER BY p.created_at DESC", (project_id, project_id))
        output = []
        for row in rows:
            item = dict(row)
            item["content"] = json.loads(item.pop("content_json"))
            output.append(item)
        return output


def set_research_plan_status(project_id: str, plan_id: str, version: int, status: str) -> dict | None:
    with _lock, connect() as db:
        db.execute("UPDATE research_plans SET status=? WHERE project_id=? AND plan_id=? AND version=?", (status, project_id, plan_id, version))
    return get_research_plan(project_id, plan_id, version)


def create_approval_request(project_id: str, user_id: str, data: dict) -> dict:
    ident, stamp = str(uuid4()), now()
    with _lock, connect() as db:
        db.execute(
            "INSERT INTO approval_requests (id,project_id,milestone,artifact_type,artifact_id,artifact_version,artifact_sha256,summary,status,requested_by,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (ident, project_id, data["milestone"], data["artifact_type"], data["artifact_id"], data["artifact_version"], data["artifact_sha256"], data["summary"], "pending", user_id, stamp),
        )
    return get_approval_request(project_id, ident)


def get_approval_request(project_id: str, approval_id: str) -> dict | None:
    with connect() as db:
        row = db.execute("SELECT * FROM approval_requests WHERE project_id=? AND id=?", (project_id, approval_id)).fetchone()
        return dict(row) if row else None


def list_approval_requests(project_id: str) -> list[dict]:
    with connect() as db:
        return [dict(row) for row in db.execute("SELECT * FROM approval_requests WHERE project_id=? ORDER BY created_at DESC", (project_id,))]


def decide_approval_request(project_id: str, approval_id: str, user_id: str, decision: str, rationale: str) -> dict | None:
    stamp = now()
    with _lock, connect() as db:
        row = db.execute("SELECT * FROM approval_requests WHERE project_id=? AND id=?", (project_id, approval_id)).fetchone()
        if not row:
            return None
        if row["status"] != "pending":
            raise ValueError("Approval request is no longer pending")
        artifact_hash = None
        if row["artifact_type"] == "research_plan":
            artifact = get_research_plan(project_id, row["artifact_id"], row["artifact_version"])
            artifact_hash = artifact["content_sha256"] if artifact else None
        elif row["artifact_type"] == "dataset":
            artifact = get_dataset(project_id, row["artifact_id"])
            artifact_hash = artifact["sha256"] if artifact else None
        elif row["artifact_type"] == "analysis":
            artifact = get_dataset_analysis(project_id, row["artifact_id"])
            artifact_hash = (artifact.get("result") or {}).get("split_sha256") if artifact else None
        elif row["artifact_type"] == "experiment":
            artifact = get_experiment(project_id, row["artifact_id"])
            artifact_hash = artifact["config_sha256"] if artifact else None
        elif row["artifact_type"] == "manuscript":
            artifact = get_manuscript(project_id, row["artifact_id"])
            payload = {"title": artifact["title"], "sections": artifact["sections"]} if artifact else None
            artifact_hash = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest() if payload else None
        if artifact_hash != row["artifact_sha256"]:
            db.execute("UPDATE approval_requests SET status='stale',decided_by=?,rationale=?,decided_at=? WHERE id=? AND project_id=?", (user_id, "Artifact version or content hash changed; approval cannot be applied.", stamp, approval_id, project_id))
            return get_approval_request(project_id, approval_id)
        db.execute(
            "UPDATE approval_requests SET status=?,decided_by=?,rationale=?,decided_at=? WHERE id=? AND project_id=? AND status='pending'",
            (decision, user_id, rationale, stamp, approval_id, project_id),
        )
        if row["artifact_type"] == "research_plan":
            plan_status = "approved" if decision == "approved" else "changes_requested" if decision == "changes_requested" else "draft"
            db.execute("UPDATE research_plans SET status=? WHERE project_id=? AND plan_id=? AND version=?", (plan_status, project_id, row["artifact_id"], row["artifact_version"]))
        elif row["artifact_type"] == "experiment":
            experiment_status = "approved" if decision == "approved" else "failed"
            db.execute("UPDATE experiments SET status=? WHERE project_id=? AND id=?", (experiment_status, project_id, row["artifact_id"]))
    return get_approval_request(project_id, approval_id)


def save_source_quality_assessment(project_id: str, user_id: str, source: dict, assessment: dict) -> dict:
    ident, stamp = str(uuid4()), now()
    with _lock, connect() as db:
        db.execute(
            "INSERT INTO literature_source_assessments (id,project_id,source_json,assessment_json,assessed_by,created_at) VALUES (?,?,?,?,?,?)",
            (ident, project_id, json.dumps(source, ensure_ascii=False), json.dumps(assessment, ensure_ascii=False), user_id, stamp),
        )
    return {"id": ident, "project_id": project_id, "source": source, "assessment": assessment, "assessed_by": user_id, "created_at": stamp}


def list_source_quality_assessments(project_id: str) -> list[dict]:
    with connect() as db:
        rows = db.execute("SELECT * FROM literature_source_assessments WHERE project_id=? ORDER BY created_at DESC", (project_id,))
        return [{"id": row["id"], "project_id": row["project_id"], "source": json.loads(row["source_json"]),
                 "assessment": json.loads(row["assessment_json"]), "assessed_by": row["assessed_by"], "created_at": row["created_at"]} for row in rows]


def get_dataset_analysis(project_id: str, analysis_id: str) -> dict | None:
    with connect() as db:
        row = db.execute("SELECT * FROM dataset_analyses WHERE project_id=? AND id=?", (project_id, analysis_id)).fetchone()
        if not row:
            return None
        item = dict(row)
        item["result"] = json.loads(item.pop("result_json"))
        return item


def create_experiment(project_id: str, user_id: str, dataset: dict, config: dict, config_sha256: str) -> dict:
    ident, stamp = str(uuid4()), now()
    with _lock, connect() as db:
        db.execute(
            "INSERT INTO experiments (id,project_id,dataset_id,dataset_sha256,config_json,config_sha256,status,created_by,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (ident, project_id, dataset["id"], dataset["sha256"], json.dumps(config, ensure_ascii=False, sort_keys=True),
             config_sha256, "awaiting_approval", user_id, stamp),
        )
    return get_experiment(project_id, ident)


def get_experiment(project_id: str, experiment_id: str) -> dict | None:
    with connect() as db:
        row = db.execute("SELECT * FROM experiments WHERE project_id=? AND id=?", (project_id, experiment_id)).fetchone()
        if not row:
            return None
        item = dict(row)
        item["config"] = json.loads(item.pop("config_json"))
        return item


def list_experiments(project_id: str) -> list[dict]:
    with connect() as db:
        rows = db.execute("SELECT * FROM experiments WHERE project_id=? ORDER BY created_at DESC", (project_id,))
        output = []
        for row in rows:
            item = dict(row)
            item["config"] = json.loads(item.pop("config_json"))
            output.append(item)
        return output


def save_experiment_run(project_id: str, experiment_id: str, status: str, result: dict, manifest: dict) -> dict:
    ident, stamp = str(uuid4()), now()
    with _lock, connect() as db:
        db.execute(
            "INSERT INTO experiment_runs (id,project_id,experiment_id,status,result_json,manifest_json,created_at) VALUES (?,?,?,?,?,?,?)",
            (ident, project_id, experiment_id, status, json.dumps(result, ensure_ascii=False),
             json.dumps(manifest, ensure_ascii=False), stamp),
        )
        db.execute("UPDATE experiments SET status=? WHERE project_id=? AND id=?", ("completed" if status == "completed" else "failed", project_id, experiment_id))
    return {"id": ident, "project_id": project_id, "experiment_id": experiment_id, "status": status,
            "result": result, "manifest": manifest, "created_at": stamp}


def list_experiment_runs(project_id: str, experiment_id: str) -> list[dict]:
    with connect() as db:
        rows = db.execute("SELECT * FROM experiment_runs WHERE project_id=? AND experiment_id=? ORDER BY created_at DESC", (project_id, experiment_id))
        return [{"id": row["id"], "project_id": row["project_id"], "experiment_id": row["experiment_id"],
                 "status": row["status"], "result": json.loads(row["result_json"]),
                 "manifest": json.loads(row["manifest_json"]), "created_at": row["created_at"]} for row in rows]


def set_experiment_status(project_id: str, experiment_id: str, status: str) -> dict | None:
    with _lock, connect() as db:
        db.execute("UPDATE experiments SET status=? WHERE project_id=? AND id=?", (status, project_id, experiment_id))
    return get_experiment(project_id, experiment_id)
