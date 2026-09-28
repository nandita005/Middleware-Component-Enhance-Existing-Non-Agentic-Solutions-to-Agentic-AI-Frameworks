# admin_api.py
"""Read-only admin endpoints for persisted reports (local PostgreSQL).

Included by ``app.py`` as an optional FastAPI router; every failure is turned
into a structured, credential-free JSON error instead of a stack trace.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from utils.db_postgres import (
    database_configured,
    database_status,
    get_project,
    list_projects,
    overview,
)

admin_router = APIRouter(prefix="/api/admin", tags=["admin"])
logger = logging.getLogger("admin_api")


def _db_error(exc: Exception, *, status: int = 503) -> JSONResponse:
    """Structured database error that never exposes credentials."""
    if not database_configured():
        message = (
            "Database not configured. Set "
            "DATABASE_URL=postgresql://postgres:password@localhost:5432/"
            "middleware_db in .env to enable this endpoint."
        )
    else:
        message = "Database query failed. See server logs for details."
    logger.exception("Admin database error: %s", exc)
    return JSONResponse(
        status_code=status,
        content={"success": False, "error": message, "stage": "database"},
    )


def _not_found(message: str) -> JSONResponse:
    return JSONResponse(
        status_code=404,
        content={"success": False, "error": message, "stage": "database"},
    )


@admin_router.get("/status")
def admin_status() -> dict[str, Any]:
    """GET /api/admin/status - connectivity of the persistence layer."""
    return {"success": True, "database": database_status()}


@admin_router.get("/projects")
def admin_projects(limit: int = Query(20, ge=1, le=200)):
    """GET /api/admin/projects?limit=20"""
    if not database_configured():
        return _db_error(RuntimeError("database not configured"))
    try:
        projects = list_projects(limit)
        if projects is None:
            raise RuntimeError("project query returned no result")
        return {"success": True, "projects": projects}
    except Exception as exc:  # noqa: BLE001 - converted to structured error
        return _db_error(exc)


@admin_router.get("/projects/{project_id}")
def admin_project(project_id: str):
    """GET /api/admin/projects/<project_id>"""
    try:
        record = get_project(project_id)
    except Exception as exc:  # noqa: BLE001 - converted to structured error
        return _db_error(exc)
    if record is None:
        if not database_configured():
            return _db_error(RuntimeError("database not configured"))
        return _not_found("Project not found")
    return {
        "success": True,
        "project": {
            "id": record["id"],
            "company_name": record["company_name"],
            "project_name": record["project_name"],
            "created_at": record["created_at"],
        },
        "sections": record["sections"],
    }


@admin_router.get("/overview")
def admin_overview():
    """GET /api/admin/overview"""
    if not database_configured():
        return _db_error(RuntimeError("database not configured"))
    try:
        stats = overview()
        if stats is None:
            raise RuntimeError("overview query returned no result")
        return {"success": True, **stats}
    except Exception as exc:  # noqa: BLE001 - converted to structured error
        return _db_error(exc)
