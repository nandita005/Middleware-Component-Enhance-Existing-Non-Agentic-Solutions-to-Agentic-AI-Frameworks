# utils/db_postgres.py
"""Optional PostgreSQL (Neon) helpers.

The transformation pipeline runs without a database. When DATABASE_URL or the
NEON_DB_* variables are configured, generated reports can be persisted and
read back through /api/admin/*.

Functions:
    get_conn()                 -> open a connection using environment config
    save_project(...)          -> insert one row into projects, return its id
    save_section(...)          -> insert one row into sections, return its id
    database_configured()      -> True when connection settings are present
"""

import os
import uuid

import psycopg2
from psycopg2.extras import Json

_REQUIRED = ("NEON_DB_HOST", "NEON_DB_NAME", "NEON_DB_USER", "NEON_DB_PASSWORD")


def database_configured() -> bool:
    if (os.getenv("DATABASE_URL") or "").strip():
        return True
    return all((os.getenv(var) or "").strip() for var in _REQUIRED)


def _config_error() -> RuntimeError:
    return RuntimeError(
        "Database not configured. Set DATABASE_URL, or NEON_DB_HOST, "
        "NEON_DB_PORT, NEON_DB_NAME, NEON_DB_USER and NEON_DB_PASSWORD in .env."
    )


def get_conn():
    if not database_configured():
        raise _config_error()

    dsn = (os.getenv("DATABASE_URL") or "").strip()
    if dsn:
        return psycopg2.connect(dsn)

    return psycopg2.connect(
        host=os.getenv("NEON_DB_HOST"),
        port=os.getenv("NEON_DB_PORT", "5432"),
        dbname=os.getenv("NEON_DB_NAME"),
        user=os.getenv("NEON_DB_USER"),
        password=os.getenv("NEON_DB_PASSWORD"),
        sslmode=os.getenv("NEON_DB_SSLMODE", "require"),
    )


def save_project(company_name: str, project_name: str) -> str | None:
    """Insert a new project and return its UUID."""
    project_id = str(uuid.uuid4())

    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO projects (id, company_name, project_name)
            VALUES (%s, %s, %s)
            """,
            (project_id, company_name, project_name),
        )
        conn.commit()
        cur.close()
    finally:
        conn.close()

    return project_id


def save_section(project_id: str, section_name: str, content: str,
                 extra_json=None) -> str | None:
    """Insert one section of a report (HTML or text) and return its UUID."""
    section_id = str(uuid.uuid4())

    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO sections (id, project_id, section_name, content, extra_json)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (section_id, project_id, section_name, content, Json(extra_json or {})),
        )
        conn.commit()
        cur.close()
    finally:
        conn.close()

    return section_id
