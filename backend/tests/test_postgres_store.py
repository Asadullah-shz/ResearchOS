import os
from uuid import uuid4

import pytest

from app import store


class FakeConnection:
    def __init__(self):
        self.calls = []

    def execute(self, query, params=()):
        self.calls.append((query, params))
        return None

    def cursor(self):
        return self

    def executemany(self, query, params_seq):
        self.calls.append((query, list(params_seq)))
        return None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False


def test_postgres_connection_translates_placeholders_and_splits_ddl():
    connection = FakeConnection()
    adapter = store.PostgresConnection(connection)
    adapter.execute("SELECT * FROM users WHERE id=?", ("user-1",))
    adapter.executemany("INSERT INTO users(id) VALUES (?)", [("u1",), ("u2",)])
    adapter.executescript("CREATE TABLE a (id TEXT); CREATE INDEX b ON a(id);")
    assert connection.calls[0] == ("SELECT * FROM users WHERE id=%s", ("user-1",))
    assert connection.calls[1] == ("INSERT INTO users(id) VALUES (%s)", [("u1",), ("u2",)])
    assert len(connection.calls) == 4


def test_postgres_placeholder_translation_ignores_literals_and_comments():
    query = """SELECT '?' AS literal, "?" AS identifier
        WHERE id=? AND note='it''s ?' -- ?
        /* ? */ AND status=?"""
    translated = store.PostgresConnection._translate_placeholders(query)

    assert translated == """SELECT '?' AS literal, "?" AS identifier
        WHERE id=%s AND note='it''s ?' -- ?
        /* ? */ AND status=%s"""




@pytest.mark.skipif(
    not os.getenv("RESEARCHOS_TEST_POSTGRES_URL"),
    reason="PostgreSQL integration service is not configured",
)
def test_postgres_store_initialization_and_project_crud(monkeypatch):
    from app.auth import hash_password

    monkeypatch.setattr(store.settings, "database_url", os.environ["RESEARCHOS_TEST_POSTGRES_URL"])
    monkeypatch.setattr(store.settings, "environment", "test")
    store.init_db()

    email = f"postgres-{uuid4().hex}@example.com"
    user = store.create_user(email, hash_password("Postgres-integration-password!"))
    assert store.get_user_by_email(email.upper())["id"] == user["id"]

    project = store.create_project(
        {"name": "PostgreSQL integration project"},
        owner_user_id=user["id"],
    )
    assert store.get_membership(project["id"], user["id"]) == "owner"
    assert store.get_project(project["id"])["name"] == "PostgreSQL integration project"

    paper = store.create_paper(
        project["id"],
        {"title": "PostgreSQL persistence test", "authors": ["Test Author"], "year": 2026},
    )
    assert store.list_papers(project["id"])[0]["id"] == paper["id"]

@pytest.mark.skipif(
    not os.getenv("RESEARCHOS_TEST_POSTGRES_URL"),
    reason="PostgreSQL integration service is not configured",
)
def test_postgres_store_isolates_projects_and_enforces_membership(monkeypatch):
    from app.auth import hash_password

    monkeypatch.setattr(store.settings, "database_url", os.environ["RESEARCHOS_TEST_POSTGRES_URL"])
    monkeypatch.setattr(store.settings, "environment", "test")
    store.init_db()

    suffix = uuid4().hex
    first_user = store.create_user(f"owner-{suffix}@example.com", hash_password("Postgres-test-password!"))
    second_user = store.create_user(f"other-{suffix}@example.com", hash_password("Postgres-test-password!"))
    first_project = store.create_project({"name": "Private PostgreSQL project"}, owner_user_id=first_user["id"])
    second_project = store.create_project({"name": "Other PostgreSQL project"}, owner_user_id=second_user["id"])

    paper = store.create_paper(
        first_project["id"],
        {"title": "Private project paper", "authors": ["Researcher"], "year": 2026},
    )

    assert store.get_membership(first_project["id"], first_user["id"]) == "owner"
    assert store.get_membership(first_project["id"], second_user["id"]) is None
    assert [item["id"] for item in store.list_papers(first_project["id"])] == [paper["id"]]
    assert store.list_papers(second_project["id"]) == []

    document = store.create_document(
        first_project["id"],
        {
            "filename": "study.pdf",
            "file_path": "/tmp/study.pdf",
            "sha256": "a" * 64,
            "page_count": 1,
            "byte_size": 128,
        },
        [{
            "page_number": 1,
            "chunk_index": 0,
            "text": "A source passage persisted through PostgreSQL batch insertion.",
            "char_start": 0,
            "char_end": 62,
        }],
    )
    chunks = store.list_document_chunks(first_project["id"], document["id"])
    assert len(chunks) == 1
    assert chunks[0]["content"].startswith("A source passage")
