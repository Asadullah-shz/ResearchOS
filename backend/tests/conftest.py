import pytest

from app import store


@pytest.fixture(autouse=True)
def initialize_test_database(monkeypatch, tmp_path):
    """Mirror the application's startup database initialization per test."""
    monkeypatch.setattr(
        store.settings,
        "database_url",
        f"sqlite:///{tmp_path / 'researchos-test.db'}",
    )
    monkeypatch.setattr(
        store.settings,
        "storage_dir",
        str(tmp_path / "uploads"),
    )
    store.init_db()
