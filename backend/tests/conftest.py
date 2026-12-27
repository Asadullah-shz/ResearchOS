import sys

import pytest
from fastapi.testclient import TestClient

from app import store
from app.auth import create_access_token, hash_password
from app import main as main_module


@pytest.fixture(autouse=True)
def initialize_test_database(monkeypatch, tmp_path):
    """Initialize an isolated database and authenticate legacy API test clients."""
    monkeypatch.setattr(
        store.settings,
        "database_url",
        f"sqlite:///{tmp_path / 'researchos-test.db'}",
    )
    monkeypatch.setattr(store.settings, "environment", "test")
    monkeypatch.setattr(
        store.settings,
        "storage_dir",
        str(tmp_path / "uploads"),
    )
    store.init_db()
    monkeypatch.setattr(main_module, "enforce_auth_rate_limit", lambda *args, **kwargs: None)
    test_user_id = "pytest-default-user"
    with store.connect() as db:
        db.execute("INSERT INTO users (id,email,password_hash,created_at) VALUES (?,?,?,?)", (test_user_id, "pytest-default@example.com", hash_password("pytest-password-2026!"), store.now()))
    token = create_access_token(test_user_id)
    for module in list(sys.modules.values()):
        candidate = getattr(module, "client", None)
        if isinstance(candidate, TestClient):
            candidate.headers.update({"Authorization": f"Bearer {token}"})
