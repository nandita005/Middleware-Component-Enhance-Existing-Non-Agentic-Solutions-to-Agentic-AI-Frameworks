"""Local PostgreSQL persistence (SQLAlchemy 2.x).

Deployment target:
    DATABASE_URL=postgresql://postgres:password@localhost:5432/middleware_db

Every function degrades gracefully: when PostgreSQL is not configured or the
server is unreachable the pipeline keeps running and the caller receives
``None``/an empty structure plus a structured reason from :func:`database_status`.
Credentials are never included in returned payloads or exception text.
"""

from __future__ import annotations

import os
import threading
import uuid
from contextlib import suppress
from typing import Any

from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session, sessionmaker

from models.database import (
    Base,
    DigitalTwinRecord,
    Document,
    Project,
    ReportSection,
    RunRecord,
)

DEFAULT_DATABASE_URL = (
    "postgresql://postgres:password@localhost:5432/middleware_db"
)

_ENGINE_LOCK = threading.Lock()
_ENGINE = None
_SESSION_FACTORY = None
_LAST_ERROR = ""


def _dsn() -> str:
    return (os.getenv("DATABASE_URL") or "").strip()


def _engine_url(raw: str) -> str:
    """Pin the documented ``postgresql://`` DSN to the psycopg2 driver.

    SQLAlchemy 2.1 resolves bare ``postgresql://`` to the psycopg 3 dialect,
    while this project ships ``psycopg2-binary``.
    """
    if raw.startswith("postgres://"):
        return "postgresql+psycopg2://" + raw[len("postgres://"):]
    if raw.startswith("postgresql://") and not raw.startswith("postgresql+"):
        return "postgresql+psycopg2://" + raw[len("postgresql://"):]
    return raw


def database_configured() -> bool:
    return bool(_dsn())


def set_database_url(url: str) -> None:
    """Override the DSN for this process (used by tests and local tooling)."""
    global _ENGINE, _SESSION_FACTORY, _LAST_ERROR
    with _ENGINE_LOCK:
        if _ENGINE is not None:
            with suppress(Exception):  # pragma: no cover - best effort dispose
                _ENGINE.dispose()
        _ENGINE = None
        _SESSION_FACTORY = None
        _LAST_ERROR = ""
    if url:
        os.environ["DATABASE_URL"] = url
    else:
        os.environ.pop("DATABASE_URL", None)


def _get_engine():
    global _ENGINE, _SESSION_FACTORY, _LAST_ERROR

    if not database_configured():
        return None
    if _ENGINE is not None:
        return _ENGINE

    with _ENGINE_LOCK:
        if _ENGINE is not None:
            return _ENGINE
        try:
            options: dict[str, Any] = {"pool_pre_ping": True, "future": True}
            if _dsn().startswith(("postgres://", "postgresql://")):
                options["connect_args"] = {"connect_timeout": 3}
            engine = create_engine(_engine_url(_dsn()), **options)
            _SESSION_FACTORY = sessionmaker(bind=engine, expire_on_commit=False)
            _ENGINE = engine
            _LAST_ERROR = ""
            try:
                Base.metadata.create_all(engine)
            except Exception as exc:  # noqa: BLE001
                _LAST_ERROR = f"schema bootstrap failed: {type(exc).__name__}"
            return engine
        except Exception as exc:  # noqa: BLE001 - never leak credentials
            _LAST_ERROR = f"{type(exc).__name__}"
            _ENGINE = None
            return None


def _session() -> Session | None:
    global _LAST_ERROR
    factory = _get_engine()
    if factory is None or _SESSION_FACTORY is None:
        return None
    try:
        session: Session = _SESSION_FACTORY()
        session.execute(text("SELECT 1"))
        return session
    except Exception as exc:  # noqa: BLE001
        _LAST_ERROR = f"{type(exc).__name__}"
        return None


def database_status() -> dict[str, Any]:
    """Structured connection state safe to expose over the API."""
    global _LAST_ERROR
    configured = database_configured()
    engine = _get_engine()
    connected = False
    if engine is not None:
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            connected = True
            _LAST_ERROR = ""
        except Exception:  # noqa: BLE001
            _LAST_ERROR = "connection_error"
    message = (
        "PostgreSQL connected."
        if connected
        else (
            "PostgreSQL not configured. Set DATABASE_URL in .env "
            "(postgresql://postgres:password@localhost:5432/middleware_db)."
            if not configured
            else f"Database unreachable ({_LAST_ERROR or 'connection error'})."
        )
    )
    return {
        "configured": configured,
        "connected": connected,
        "database": _database_name(),
        "error": "" if connected or not configured else _LAST_ERROR,
        "message": message,
        "mode": "connected" if connected else ("unconfigured" if not configured else "degraded"),
    }


def _database_name() -> str:
    dsn = _dsn()
    return dsn.rsplit("/", 1)[-1].split("?")[0] if dsn else ""


# ---------------------------------------------------------------------------
# Writes
# ---------------------------------------------------------------------------

def save_project(company_name: str, project_name: str) -> str | None:
    global _LAST_ERROR
    session = _session()
    if session is None:
        return None
    try:
        project = Project(
            id=str(uuid.uuid4()),
            company_name=(company_name or "")[:255],
            project_name=(project_name or "")[:255],
        )
        session.add(project)
        session.commit()
        return project.id
    except Exception as exc:  # noqa: BLE001
        session.rollback()
        _LAST_ERROR = f"{type(exc).__name__}"
        return None
    finally:
        session.close()


def save_section(
    project_id: str,
    section_name: str,
    content: str,
    extra_json: Any = None,
) -> str | None:
    global _LAST_ERROR
    session = _session()
    if session is None:
        return None
    try:
        section = ReportSection(
            id=str(uuid.uuid4()),
            project_id=project_id,
            section_name=(section_name or "")[:120],
            content=content or "",
            extra_json=extra_json or {},
        )
        session.add(section)
        session.commit()
        return section.id
    except Exception as exc:  # noqa: BLE001
        session.rollback()
        _LAST_ERROR = f"{type(exc).__name__}"
        return None
    finally:
        session.close()


def save_document(project_id: str, filename: str, content: str) -> str | None:
    global _LAST_ERROR
    session = _session()
    if session is None:
        return None
    try:
        document = Document(
            id=str(uuid.uuid4()),
            project_id=project_id,
            filename=(filename or "")[:512],
            content=content or "",
        )
        session.add(document)
        session.commit()
        return document.id
    except Exception as exc:  # noqa: BLE001
        session.rollback()
        _LAST_ERROR = f"{type(exc).__name__}"
        return None
    finally:
        session.close()


def save_run(
    stage: str,
    payload: dict[str, Any],
    project_id: str | None = None,
    status: str = "completed",
) -> str | None:
    global _LAST_ERROR
    session = _session()
    if session is None:
        return None
    try:
        record = RunRecord(
            id=str(uuid.uuid4()),
            project_id=project_id,
            stage=stage,
            status=status,
            payload=payload or {},
        )
        session.add(record)
        session.commit()
        return record.id
    except Exception as exc:  # noqa: BLE001
        session.rollback()
        _LAST_ERROR = f"{type(exc).__name__}"
        return None
    finally:
        session.close()


def save_twin(
    project_id: str,
    domain: str,
    graph: dict[str, Any],
    simulation: dict[str, Any] | None = None,
    label: str = "simulated",
) -> str | None:
    global _LAST_ERROR
    session = _session()
    if session is None:
        return None
    try:
        existing = session.execute(
            select(DigitalTwinRecord).where(
                DigitalTwinRecord.project_id == project_id
            )
        ).scalar_one_or_none()
        if existing is None:
            existing = DigitalTwinRecord(
                id=str(uuid.uuid4()), project_id=project_id
            )
            session.add(existing)
        existing.domain = domain or ""
        existing.graph_json = graph or {}
        existing.simulation_json = simulation or {}
        existing.label = label
        session.commit()
        return existing.id
    except Exception as exc:  # noqa: BLE001
        session.rollback()
        _LAST_ERROR = f"{type(exc).__name__}"
        return None
    finally:
        session.close()


# ---------------------------------------------------------------------------
# Reads
# ---------------------------------------------------------------------------

def get_twin(project_id: str) -> dict[str, Any] | None:
    global _LAST_ERROR
    session = _session()
    if session is None:
        return None
    try:
        record = session.execute(
            select(DigitalTwinRecord).where(
                DigitalTwinRecord.project_id == project_id
            )
        ).scalar_one_or_none()
        if record is None:
            return None
        return {
            "project_id": record.project_id,
            "domain": record.domain,
            "graph": record.graph_json or {},
            "simulation": record.simulation_json or {},
            "label": record.label,
            "created_at": record.created_at.isoformat()
            if record.created_at
            else None,
        }
    except Exception as exc:  # noqa: BLE001
        _LAST_ERROR = f"{type(exc).__name__}"
        return None
    finally:
        session.close()


def list_projects(limit: int = 20) -> list[dict[str, Any]]:
    session = _session()
    if session is None:
        return []
    try:
        rows = session.execute(
            select(Project)
            .order_by(Project.created_at.desc())
            .limit(max(1, min(int(limit), 200)))
        ).scalars()
        return [
            {
                "id": row.id,
                "company_name": row.company_name,
                "project_name": row.project_name,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in rows
        ]
    except Exception as exc:  # noqa: BLE001
        _LAST_ERROR = f"{type(exc).__name__}"
        return []
    finally:
        session.close()


def get_project(project_id: str) -> dict[str, Any] | None:
    global _LAST_ERROR
    session = _session()
    if session is None:
        return None
    try:
        project = session.execute(
            select(Project).where(Project.id == project_id)
        ).scalar_one_or_none()
        if project is None:
            return None
        sections = session.execute(
            select(ReportSection)
            .where(ReportSection.project_id == project_id)
            .order_by(ReportSection.section_name)
        ).scalars()
        return {
            "id": project.id,
            "company_name": project.company_name,
            "project_name": project.project_name,
            "created_at": project.created_at.isoformat()
            if project.created_at
            else None,
            "sections": {
                row.section_name: {
                    "id": row.id,
                    "content": row.content,
                    "extra": row.extra_json,
                    "created_at": row.created_at.isoformat()
                    if row.created_at
                    else None,
                }
                for row in sections
            },
        }
    except Exception as exc:  # noqa: BLE001
        _LAST_ERROR = f"{type(exc).__name__}"
        return None
    finally:
        session.close()


def overview() -> dict[str, Any] | None:
    global _LAST_ERROR
    session = _session()
    if session is None:
        return None
    try:
        total_projects = session.execute(
            select(func.count()).select_from(Project)
        ).scalar_one()
        total_sections = session.execute(
            select(func.count()).select_from(ReportSection)
        ).scalar_one()
        rows = session.execute(
            select(ReportSection.section_name, func.count())
            .group_by(ReportSection.section_name)
            .order_by(ReportSection.section_name)
        ).all()
        return {
            "total_projects": int(total_projects),
            "total_sections": int(total_sections),
            "sections_by_type": [
                {"section_name": name, "count": int(count)}
                for name, count in rows
                if name is not None
            ],
        }
    except Exception as exc:  # noqa: BLE001
        _LAST_ERROR = f"{type(exc).__name__}"
        return None
    finally:
        session.close()
