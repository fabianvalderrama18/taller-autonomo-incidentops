"""Prueba unitaria inicial de las funciones del servidor MCP con repositorio en memoria."""

from pathlib import Path

import pytest

from src.adapters.inbound import mcp_server
from src.adapters.inbound.mcp_server import (
    check_health,
    create_incident,
    evaluate_incident_sla,
    get_active_incidents_summary,
    triage_incident,
)

REPORTE = "Mi cuenta individual está bloqueada hoy y no puedo acceder"


@pytest.fixture
def memoria(monkeypatch):
    """Repositorio en memoria, aislado por prueba, sin archivos compartidos."""
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    mcp_server._database_service.cache_clear()
    yield
    mcp_server._database_service.cache_clear()


def test_funciones_servidor_mcp_con_repositorio_en_memoria(memoria):
    """Given BD en memoria / When se encadenan las herramientas / Then JSON limpio y coherente."""
    creado = create_incident(
        "Cuenta bloqueada", REPORTE, "INC-M1", "2026-11-06T17:00:00"
    )
    segundo = create_incident(
        "Otra cuenta bloqueada", REPORTE, "INC-M2", "2026-11-06T17:10:00"
    )

    assert creado["incident_id"] == "INC-M1"
    assert creado["severity"] == "P2"
    assert creado["component"] == "auth-identity"
    assert creado["status"] == "OPEN"
    assert creado["created_at"] == "2026-11-06T17:00:00"
    assert isinstance(segundo["duplicate_of"], list)
    assert segundo["duplicate_of"] == ["INC-M1"]

    auditoria = evaluate_incident_sla("INC-M1", "2026-11-09T09:00:00")
    assert auditoria == {
        "incident_id": "INC-M1",
        "severity": "P2",
        "elapsed_minutes": 120,
        "allowed_minutes": 480,
        "remaining_minutes": 360,
        "is_breached": False,
        "requires_escalation": False,
    }

    resumen = get_active_incidents_summary("auth-identity", "2026-11-09T09:00:00")
    assert resumen["total_active"] == 2
    assert resumen["breached_count"] == 0
    assert [item["incident_id"] for item in resumen["incidents"]] == [
        "INC-M1",
        "INC-M2",
    ]

    propuesta = triage_incident("INC-OTRO", REPORTE)
    assert propuesta["incident_id"] == "INC-OTRO"
    assert propuesta["severity"] == "P2"
    assert get_active_incidents_summary(
        "auth-identity", "2026-11-09T09:00:00"
    )["total_active"] == 2

    assert check_health() == {"status": "ok", "database": "connected"}


def test_servidor_mcp_no_escribe_en_stdout():
    """Given servidor stdio / When se inspecciona el código / Then no hay print ni stdout."""
    codigo = Path(mcp_server.__file__).read_text(encoding="utf-8")
    assert "print(" not in codigo
    assert "sys.stdout" not in codigo
