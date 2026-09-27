# admin_api.py
"""Read-only admin endpoints for persisted reports (optional PostgreSQL)."""

import logging

import psycopg2.extras
from flask import Blueprint, jsonify, request

from utils.db_postgres import database_configured, get_conn

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")
logger = logging.getLogger("admin_api")


def _db_error(exc: Exception):
    """Structured database error that never exposes credentials."""
    if not database_configured():
        message = (
            "Database not configured. Set DATABASE_URL or NEON_DB_* variables "
            "in .env to enable this endpoint."
        )
    else:
        message = "Database query failed. See server logs for details."
    logger.exception("Admin database error: %s", exc)
    return jsonify({"success": False, "error": message, "stage": "database"}), 503


def _row_to_dict(row):
    return dict(row)


@admin_bp.route("/projects", methods=["GET"])
def list_projects():
    """GET /api/admin/projects?limit=20"""
    try:
        limit = int(request.args.get("limit", 20))
        conn = get_conn()
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(
            """
            SELECT id, company_name, project_name, created_at
            FROM projects
            ORDER BY created_at DESC
            LIMIT %s
            """,
            (limit,),
        )
        rows = cur.fetchall()
        cur.close()
        conn.close()

        return jsonify({
            "success": True,
            "projects": [_row_to_dict(r) for r in rows],
        })
    except Exception as exc:  # noqa: BLE001 - converted to structured error
        return _db_error(exc)


@admin_bp.route("/projects/<project_id>", methods=["GET"])
def get_project(project_id: str):
    """GET /api/admin/projects/<project_id>"""
    try:
        conn = get_conn()
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

        cur.execute(
            """
            SELECT id, company_name, project_name, created_at
            FROM projects
            WHERE id = %s
            """,
            (project_id,),
        )
        proj = cur.fetchone()
        if not proj:
            cur.close()
            conn.close()
            return jsonify({"success": False, "error": "Project not found"}), 404

        cur.execute(
            """
            SELECT id, section_name, content, extra_json, created_at
            FROM sections
            WHERE project_id = %s
            ORDER BY section_name
            """,
            (project_id,),
        )
        rows = cur.fetchall()
        cur.close()
        conn.close()

        sections_map = {}
        for row in rows:
            item = _row_to_dict(row)
            name = item["section_name"] or "unknown"
            sections_map[name] = {
                "id": item["id"],
                "content": item["content"],
                "extra": item.get("extra_json"),
                "created_at": item["created_at"].isoformat()
                if item.get("created_at") else None,
            }

        return jsonify({
            "success": True,
            "project": _row_to_dict(proj),
            "sections": sections_map,
        })
    except Exception as exc:  # noqa: BLE001 - converted to structured error
        return _db_error(exc)


@admin_bp.route("/overview", methods=["GET"])
def overview():
    """GET /api/admin/overview"""
    try:
        conn = get_conn()
        cur = conn.cursor()

        cur.execute("SELECT COUNT(*) FROM projects;")
        total_projects = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*) FROM sections;")
        total_sections = cur.fetchone()[0]

        cur.execute(
            """
            SELECT section_name, COUNT(*)
            FROM sections
            GROUP BY section_name
            ORDER BY section_name;
            """
        )
        rows = cur.fetchall()
        cur.close()
        conn.close()

        return jsonify({
            "success": True,
            "total_projects": total_projects,
            "total_sections": total_sections,
            "sections_by_type": [
                {"section_name": r[0], "count": r[1]}
                for r in rows if r[0] is not None
            ],
        })
    except Exception as exc:  # noqa: BLE001 - converted to structured error
        return _db_error(exc)
