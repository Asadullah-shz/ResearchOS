import json
import sqlite3
from pathlib import Path
from threading import Lock
from uuid import uuid4
from datetime import datetime, timezone
from app.config import settings

_lock = Lock()

def now() -> str:
    return datetime.now(timezone.utc).isoformat()

def connect() -> sqlite3.Connection:
    url = settings.database_url
    if not url.startswith("sqlite:///"):
        raise RuntimeError("This initial runtime supports SQLite only; PostgreSQL adapter is not implemented yet.")
    path = url.removeprefix("sqlite:///")
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db

def init_db() -> None:
    with _lock, connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS projects (
          id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
          research_question TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS papers (
          id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
          title TEXT NOT NULL, authors TEXT NOT NULL DEFAULT '[]', year INTEGER, doi TEXT,
          abstract TEXT NOT NULL DEFAULT '', source_url TEXT, created_at TEXT NOT NULL,
          UNIQUE(project_id, doi)
        );
        CREATE TABLE IF NOT EXISTS notes (
          id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
          title TEXT NOT NULL, content TEXT NOT NULL, tags TEXT NOT NULL DEFAULT '[]', created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_papers_project ON papers(project_id);
        CREATE INDEX IF NOT EXISTS idx_notes_project ON notes(project_id);
        """)

def row_dict(row: sqlite3.Row) -> dict:
    item = dict(row)
    for field in ("authors", "tags"):
        if field in item:
            item[field] = json.loads(item[field])
    return item

def create_project(data: dict) -> dict:
    stamp, ident = now(), str(uuid4())
    with _lock, connect() as db:
        db.execute("INSERT INTO projects VALUES (?, ?, ?, ?, ?, ?)", (ident, data["name"], data.get("description", ""), data.get("research_question", ""), stamp, stamp))
        return row_dict(db.execute("SELECT * FROM projects WHERE id=?", (ident,)).fetchone())

def list_projects() -> list[dict]:
    with connect() as db:
        return [row_dict(r) for r in db.execute("SELECT * FROM projects ORDER BY updated_at DESC")]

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
    with connect() as db:
        return [row_dict(r) for r in db.execute("SELECT * FROM papers WHERE project_id=? ORDER BY created_at DESC", (project_id,))]

def create_note(project_id: str, data: dict) -> dict:
    stamp, ident = now(), str(uuid4())
    with _lock, connect() as db:
        db.execute("INSERT INTO notes VALUES (?, ?, ?, ?, ?, ?)", (ident, project_id, data["title"], data["content"], json.dumps(data.get("tags", [])), stamp))
        return row_dict(db.execute("SELECT * FROM notes WHERE id=?", (ident,)).fetchone())

def list_notes(project_id: str) -> list[dict]:
    with connect() as db:
        return [row_dict(r) for r in db.execute("SELECT * FROM notes WHERE project_id=? ORDER BY created_at DESC", (project_id,))]
