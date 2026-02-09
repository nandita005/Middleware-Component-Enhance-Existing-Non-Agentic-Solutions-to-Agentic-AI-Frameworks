# utils/db_postgres.py
"""
Neon Postgres helper functions:
- get_conn()       -> open a DB connection using .env values
- save_project()   -> insert one row into projects table
- save_section()   -> insert one row into sections table
"""

import os
import uuid
import psycopg2
from psycopg2.extras import Json


def get_conn():
    return psycopg2.connect(
        host=os.getenv("NEON_DB_HOST"),
        port=os.getenv("NEON_DB_PORT", 5432),
        dbname=os.getenv("NEON_DB_NAME"),
        user=os.getenv("NEON_DB_USER"),
        password=os.getenv("NEON_DB_PASSWORD"),
        sslmode="require",  # 🔴 important for Neon
    )


def save_project(company_name: str, project_name: str) -> str:
    """
    Insert a new project and return its UUID.
    """
    project_id = str(uuid.uuid4())

    conn = get_conn()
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
    conn.close()

    return project_id


def save_section(project_id: str, section_name: str, content: str, extra_json=None) -> str:
    """
    Insert one section of a report (HTML or text) and return its UUID.
    extra_json can store metadata, numbers, etc.
    """
    section_id = str(uuid.uuid4())

    conn = get_conn()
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
    conn.close()

    return section_id
