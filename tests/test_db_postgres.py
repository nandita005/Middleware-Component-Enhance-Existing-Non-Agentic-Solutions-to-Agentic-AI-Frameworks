"""Local PostgreSQL layer: configuration, graceful degradation, ORM roundtrip."""

import os

import pytest

from utils import db_postgres


@pytest.fixture()
def clean_database(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")
    db_postgres.set_database_url("")
    yield
    db_postgres.set_database_url("")
    monkeypatch.setenv("DATABASE_URL", "")


def test_not_configured_when_url_missing(clean_database):
    assert db_postgres.database_configured() is False

    status = db_postgres.database_status()
    assert status["configured"] is False
    assert status["connected"] is False
    assert status["mode"] == "unconfigured"
    assert "DATABASE_URL" in status["message"]


def test_writes_degrade_to_none_without_database(clean_database):
    assert db_postgres.save_project("Acme", "Project") is None
    assert db_postgres.save_section("p", "final_report", "<html/>") is None
    assert db_postgres.save_document("p", "a.txt", "body") is None
    assert db_postgres.save_run("parsing", {"ok": True}) is None
    assert db_postgres.save_twin("p", "Order to Cash", {}, {}) is None
    assert db_postgres.get_twin("p") is None
    assert db_postgres.list_projects() == []
    assert db_postgres.get_project("p") is None
    assert db_postgres.overview() is None


def test_status_message_does_not_expose_credentials(clean_database):
    db_postgres.set_database_url(
        "postgresql://app_user:super-secret@localhost:5432/middleware_db"
    )
    try:
        status = db_postgres.database_status()
        assert status["configured"] is True
        dumped = str(status)
        assert "super-secret" not in dumped
        assert status["database"] == "middleware_db"
    finally:
        db_postgres.set_database_url("")


def test_sqlite_roundtrip_exercises_the_orm(tmp_path, monkeypatch):
    """Use SQLite to prove the SQLAlchemy models and CRUD work end to end."""
    database_file = tmp_path / "middleware_test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{database_file}")
    db_postgres.set_database_url(f"sqlite:///{database_file}")

    try:
        assert db_postgres.database_status()["connected"] is True

        project_id = db_postgres.save_project("Acme", "Support Automation")
        assert project_id

        section_id = db_postgres.save_section(
            project_id, "final_report", "<article>ok</article>", {"x": 1}
        )
        assert section_id
        assert db_postgres.save_document(project_id, "sop.txt", "orders") 

        record = db_postgres.get_project(project_id)
        assert record["company_name"] == "Acme"
        assert "final_report" in record["sections"]

        projects = db_postgres.list_projects()
        assert [row["id"] for row in projects] == [project_id]

        twin_id = db_postgres.save_twin(
            project_id, "Order to Cash", {"baseline": {}, "agentic": {}},
            {"deltas": []}, "simulated",
        )
        assert twin_id
        twin = db_postgres.get_twin(project_id)
        assert twin["label"] == "simulated"
        assert twin["graph"]["baseline"] == {}

        stats = db_postgres.overview()
        assert stats["total_projects"] == 1
        assert stats["total_sections"] == 1
    finally:
        db_postgres.set_database_url("")


def test_default_dsn_points_at_local_postgres():
    example = db_postgres.DEFAULT_DATABASE_URL
    assert example.startswith("postgresql://")
    assert "localhost:5432/middleware_db" in example
    assert not example.startswith("postgres://neon")
    assert "NEON" not in os.getenv("DATABASE_URL", "")
