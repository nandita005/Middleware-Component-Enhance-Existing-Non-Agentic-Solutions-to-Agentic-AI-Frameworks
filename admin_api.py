# backend/admin_api.py

from flask import Blueprint, jsonify, request
import psycopg2.extras

from utils.db_postgres import get_conn

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


def _row_to_dict(row):
    # row is a psycopg2.extras.RealDictRow -> can be returned directly
    return dict(row)


@admin_bp.route("/projects", methods=["GET"])
def list_projects():
    """
    Return recent projects for the Digital Twin admin view.
    GET /api/admin/projects?limit=20
    """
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

        projects = [_row_to_dict(r) for r in rows]
        return jsonify({"success": True, "projects": projects})
    except Exception as e:
        print("[/api/admin/projects] ERROR:", e)
        return jsonify({"success": False, "error": str(e)}), 500


@admin_bp.route("/projects/<project_id>", methods=["GET"])
def get_project(project_id):
    """
    Return one project + all sections.
    GET /api/admin/projects/<project_id>
    """
    try:
        conn = get_conn()
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

        # Project row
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

        # Sections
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
        for r in rows:
            d = _row_to_dict(r)
            name = d["section_name"] or "unknown"
            sections_map[name] = {
                "id": d["id"],
                "content": d["content"],
                "extra": d.get("extra_json"),
                "created_at": d["created_at"].isoformat()
                if d.get("created_at")
                else None,
            }

        return jsonify(
            {
                "success": True,
                "project": _row_to_dict(proj),
                "sections": sections_map,
            }
        )
    except Exception as e:
        print("[/api/admin/projects/<id>] ERROR:", e)
        return jsonify({"success": False, "error": str(e)}), 500


@admin_bp.route("/overview", methods=["GET"])
def overview():
    """
    Small stats summary for the admin dashboard.
    GET /api/admin/overview
    """
    try:
        conn = get_conn()
        cur = conn.cursor()

        # total projects
        cur.execute("SELECT COUNT(*) FROM projects;")
        total_projects = cur.fetchone()[0]

        # total sections
        cur.execute("SELECT COUNT(*) FROM sections;")
        total_sections = cur.fetchone()[0]

        # sections by type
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

        sections_by_type = [
            {"section_name": r[0], "count": r[1]} for r in rows if r[0] is not None
        ]

        return jsonify(
            {
                "success": True,
                "total_projects": total_projects,
                "total_sections": total_sections,
                "sections_by_type": sections_by_type,
            }
        )
    except Exception as e:
        print("[/api/admin/overview] ERROR:", e)
        return jsonify({"success": False, "error": str(e)}), 500
