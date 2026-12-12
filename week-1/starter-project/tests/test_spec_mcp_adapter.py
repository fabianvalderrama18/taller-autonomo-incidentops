"""Aceptación del adaptador primario MCP (spec 005)."""

import json
import logging
from dataclasses import replace

import pytest
from mcp import Client

from src.adapters.inbound.cli import app as cli
from src.adapters.inbound.mcp_server import (
    check_health,
    create_incident,
    evaluate_incident_sla,
    get_active_incidents_summary,
    mcp,
    triage_incident,
    _database_service,
)
from src.adapters.outbound.factory import create_repository


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def mcp_database(tmp_path, monkeypatch):
    """Base aislada por prueba; la caché del adaptador nunca se comparte."""
    url = f"sqlite:///{tmp_path / 'mcp.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    _database_service.cache_clear()
    yield url
    _database_service.cache_clear()


@pytest.fixture
async def mcp_client(mcp_database):
    async with Client(mcp, raise_exceptions=True) as client:
        yield client


def _result_json(result):
    assert result.is_error is False, result.content
    return json.loads(result.content[0].text)


@pytest.mark.anyio
async def test_bdd_triaje_sin_persistencia_ofrece_la_misma_propuesta(
    mcp_database, mcp_client, client, runner, canonical_reports
):
    """Given reporte canónico / When triaje por MCP, web y terminal / Then misma propuesta."""
    reporte = canonical_reports["INC-1001"]
    argumentos = {"incident_id": reporte["id"], "raw_text": reporte["raw_text"]}
    por_mcp = _result_json(await mcp_client.call_tool("triage_incident", argumentos))
    por_web = client.post("/api/v1/incidents/triage", json=argumentos).json()
    por_terminal = runner.invoke(
        cli,
        ["triage", "--incident-id", reporte["id"], "--raw-text", reporte["raw_text"]],
    )
    assert por_terminal.exit_code == 0, por_terminal.output
    assert por_mcp == por_web == json.loads(por_terminal.stdout)


@pytest.mark.anyio
async def test_bdd_registro_informa_duplicados_abiertos(
    mcp_database, mcp_client
):
    """Given equivalentes abiertos y resuelto / When registro por MCP / Then solo abiertos."""
    reporte = "Mi cuenta individual está bloqueada hoy y no puedo acceder"
    creado = _result_json(
        await mcp_client.call_tool(
            "create_incident",
            {
                "title": "Cuenta bloqueada",
                "raw_text": reporte,
                "incident_id": "A",
                "created_at": "2026-11-06T17:00:00",
            },
        )
    )
    repositorio = create_repository(mcp_database)
    original = repositorio.get_incident("A")
    repositorio.save_incident(
        replace(original, incident_id="B", status="IN_PROGRESS")
    )
    repositorio.save_incident(replace(original, incident_id="C", status="RESOLVED"))
    repositorio.close()

    otro = _result_json(
        await mcp_client.call_tool(
            "create_incident",
            {
                "title": "Otra cuenta bloqueada",
                "raw_text": reporte,
                "incident_id": "D",
                "created_at": "2026-11-06T17:10:00",
            },
        )
    )
    assert creado["status"] == "OPEN"
    assert otro["is_duplicate"] is True
    assert otro["duplicate_of"] == ["A", "B"]
    assert create_repository(mcp_database).get_incident("D") is not None


@pytest.mark.anyio
async def test_bdd_resumen_de_activos_coincide_entre_canales(
    mcp_database, mcp_client, client, runner, canonical_incidents
):
    """Given mismos activos y referencia / When resumen por tres canales / Then mismo JSON."""
    repositorio = create_repository(mcp_database)
    for incidente in canonical_incidents:
        repositorio.save_incident(incidente)
    repositorio.close()

    argumentos = {"component": "payments-gateway", "reference_time": "2026-11-05T12:00:00"}
    por_mcp = _result_json(
        await mcp_client.call_tool("get_active_incidents_summary", argumentos)
    )
    por_web = client.get("/api/v1/incidents/summary", params=argumentos).json()
    por_terminal = runner.invoke(
        cli,
        [
            "summary",
            "--component",
            argumentos["component"],
            "--reference-time",
            argumentos["reference_time"],
        ],
    )
    assert por_terminal.exit_code == 0, por_terminal.output
    advertencia = por_mcp.pop("untrusted_content_warning", None)
    assert isinstance(advertencia, str) and advertencia.strip()
    assert por_mcp == por_web == json.loads(por_terminal.stdout)


@pytest.mark.anyio
async def test_bdd_auditoria_de_sla_coincide_con_la_web(mcp_database, mcp_client, client):
    """Given P2 viernes 17 / When auditoría MCP y web / Then 120 de 480 minutos."""
    await mcp_client.call_tool(
        "create_incident",
        {
            "title": "Cuenta bloqueada",
            "raw_text": "Mi cuenta individual está bloqueada hoy y no puedo acceder",
            "incident_id": "A",
            "created_at": "2026-11-06T17:00:00",
        },
    )
    argumentos = {"incident_id": "A", "reference_time": "2026-11-09T09:00:00"}
    por_mcp = _result_json(
        await mcp_client.call_tool("evaluate_incident_sla", argumentos)
    )
    por_web = client.get(
        "/api/v1/incidents/A/sla", params={"reference_time": argumentos["reference_time"]}
    ).json()
    assert por_mcp == por_web
    assert por_mcp["elapsed_minutes"] == 120
    assert por_mcp["remaining_minutes"] == 360
    assert por_mcp["is_breached"] is False


@pytest.mark.anyio
async def test_bdd_auditoria_rechaza_incidentes_ausentes_y_fechas_anteriores(
    mcp_database, mcp_client
):
    """Given ID ausente y fecha anterior / When auditoría MCP / Then errores legibles."""
    await mcp_client.call_tool(
        "create_incident",
        {
            "title": "Cuenta bloqueada",
            "raw_text": "Mi cuenta individual está bloqueada hoy y no puedo acceder",
            "incident_id": "A",
            "created_at": "2026-11-06T17:00:00",
        },
    )
    ausente = await mcp_client.call_tool(
        "evaluate_incident_sla", {"incident_id": "no-existe"}
    )
    anterior = await mcp_client.call_tool(
        "evaluate_incident_sla",
        {"incident_id": "A", "reference_time": "2026-11-05T17:00:00"},
    )
    assert ausente.is_error is True
    assert "Incidente no encontrado" in ausente.content[0].text
    assert anterior.is_error is True
    assert "anterior a la creación" in anterior.content[0].text


@pytest.mark.anyio
async def test_bdd_salud_operativa_se_refleja_en_el_canal(
    mcp_database, mcp_client, client, runner
):
    """Given almacenamiento disponible / When salud por tres canales / Then conectividad."""
    por_mcp = _result_json(await mcp_client.call_tool("check_health", {}))
    por_web = client.get("/health").json()
    por_terminal = runner.invoke(cli, ["health"])
    assert por_terminal.exit_code == 0, por_terminal.output
    assert por_mcp == por_web == json.loads(por_terminal.stdout)


@pytest.mark.anyio
async def test_bdd_almacenamiento_caido_se_informa_como_indisponible(
    monkeypatch, mcp_client, caplog
):
    """Given ruta inalcanzable / When salud MCP / Then indisponibilidad sin trazas."""
    monkeypatch.setenv(
        "DATABASE_URL", "sqlite:////nonexistent-parent-incidentops-mcp/test.db"
    )
    _database_service.cache_clear()
    resultado = _result_json(await mcp_client.call_tool("check_health", {}))
    assert resultado == {"status": "error", "database": "unavailable"}
    assert "Fallo al comprobar la salud" in caplog.text
    assert "OperationalError" not in resultado.values()


@pytest.mark.anyio
async def test_bdd_diagnosticos_no_contaminan_el_canal(
    mcp_client, caplog, capsys
):
    """Given entrada inválida / When herramienta MCP / Then stdout limpio y log en stderr."""
    caplog.set_level(logging.INFO)
    resultado = await mcp_client.call_tool(
        "triage_incident", {"incident_id": "", "raw_text": "reporte"}
    )
    assert resultado.is_error is True
    assert "incident_id no puede estar vacío" in caplog.text
    assert capsys.readouterr().out == ""


def test_herramientas_mcp_documentan_el_contrato_para_el_modelo():
    """Toda herramienta expone funcionamiento, argumentos, salida y errores al modelo."""
    for herramienta in (
        triage_incident,
        create_incident,
        get_active_incidents_summary,
        evaluate_incident_sla,
        check_health,
    ):
        doc = herramienta.__doc__ or ""
        for seccion in (
            "Funcionamiento y efectos:",
            "Args:",
            "Returns:",
            "Errors / Raises:",
        ):
            assert seccion in doc, herramienta.__name__
        assert len(doc) > 700, herramienta.__name__
