"""Inyección semántica en IncidentService, factory y herramienta MCP (ADR-007)."""

import asyncio

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from src.adapters.inbound import mcp_server
from src.adapters.inbound.mcp_server import search_similar_incidents
from src.adapters.outbound import factory
from src.application.services import IncidentService, ValidationError
from src.domain.models import DuplicateDetectionResult, SimilarIncidentMatch

REPORTE = "Mi cuenta individual está bloqueada hoy y no puedo acceder"


class RepositorioFalso:
    def __init__(self) -> None:
        self.guardados: list = []
        self.llamadas: list[tuple] = []

    def save_incident(self, incident) -> None:
        self.guardados.append(incident)

    def get_incident(self, incident_id: str):
        return next((i for i in self.guardados if i.incident_id == incident_id), None)

    def find_open_duplicates(self, duplicate_group_key, exclude_incident_id=None):
        self.llamadas.append((duplicate_group_key, exclude_incident_id))
        return [
            i
            for i in self.guardados
            if i.duplicate_group_key == duplicate_group_key
            and i.incident_id != exclude_incident_id
            and i.status != "RESOLVED"
        ]

    def list_active_incidents(self, component_filter=None):
        return []

    def check_health(self) -> bool:
        return True


class StoreFalso:
    def __init__(self, resultados=(), error: Exception | None = None) -> None:
        self.resultados = list(resultados)
        self.error = error
        self.indexaciones: list[tuple] = []
        self.consultas: list[tuple] = []

    def index_incident(self, incident_id, title, raw_text, component, status) -> None:
        self.indexaciones.append((incident_id, title, raw_text, component, status))
        if self.error:
            raise self.error

    def search_similar(
        self,
        query_text,
        limit=5,
        only_open=True,
        exclude_incident_id=None,
        min_similarity=0.45,
    ):
        self.consultas.append((query_text, limit, only_open, exclude_incident_id, min_similarity))
        return list(self.resultados)


class DetectorFalso:
    def __init__(self, resultado: DuplicateDetectionResult | None = None) -> None:
        self.resultado = resultado or DuplicateDetectionResult(
            True, ["INC-9"], "semantic_llm_verified", "Mismo HTTP 502.", ["INC-9"]
        )
        self.llamadas: list[tuple] = []

    def detect_open_duplicates(self, incident_id, title, raw_text, duplicate_group_key):
        self.llamadas.append((incident_id, title, raw_text, duplicate_group_key))
        return self.resultado


def test_servicio_usa_detector_inyectado_e_indexa_tras_guardar():
    repositorio = RepositorioFalso()
    store = StoreFalso()
    detector = DetectorFalso()
    servicio = IncidentService(repositorio, store, detector)

    resultado = servicio.create_incident("Cuenta bloqueada", REPORTE, "INC-N1", status="IN_PROGRESS")

    assert resultado["is_duplicate"] is True
    assert resultado["duplicate_of"] == ["INC-9"]
    assert repositorio.llamadas == []
    assert len(detector.llamadas) == 1
    assert detector.llamadas[0][0] == "INC-N1"
    guardado = repositorio.guardados[0]
    assert store.indexaciones == [
        (
            "INC-N1",
            "Cuenta bloqueada",
            REPORTE,
            guardado.component,
            "IN_PROGRESS",
        )
    ]


def test_servicio_sin_detector_conserva_la_busqueda_de_la_semana_2():
    repositorio = RepositorioFalso()
    servicio = IncidentService(repositorio)
    servicio.create_incident("Cuenta bloqueada", REPORTE, "INC-1")

    segundo = servicio.create_incident("Otra cuenta bloqueada", REPORTE, "INC-2")

    assert segundo["is_duplicate"] is True
    assert segundo["duplicate_of"] == ["INC-1"]
    assert repositorio.llamadas[1][1] == "INC-2"


def test_fallo_de_indexacion_avisa_en_stderr_y_no_aborta(capsys):
    repositorio = RepositorioFalso()
    store = StoreFalso(error=RuntimeError("cuota excedida"))
    servicio = IncidentService(repositorio, store)

    resultado = servicio.create_incident("Cuenta bloqueada", REPORTE, "INC-N2")

    assert resultado["incident_id"] == "INC-N2"
    assert len(repositorio.guardados) == 1
    error = capsys.readouterr().err
    assert "Aviso: no se pudo indexar INC-N2" in error
    assert "cuota excedida" in error


def test_busqueda_semantica_del_servicio_valida_y_delega():
    hallazgo = SimilarIncidentMatch(
        "INC-1", "Cuenta bloqueada", "auth-identity", "OPEN", 0.91, "bloqueo"
    )
    store = StoreFalso([hallazgo])
    servicio = IncidentService(RepositorioFalso(), store)

    assert servicio.search_similar_incidents("  error 502  ", limit=3, only_open=False) == [
        hallazgo
    ]
    assert store.consultas == [("error 502", 3, False, None, 0.45)]

    with pytest.raises(ValidationError, match="query no puede estar vacía"):
        servicio.search_similar_incidents("   ")
    with pytest.raises(ValidationError, match="limit debe ser mayor que cero"):
        servicio.search_similar_incidents("consulta", limit=0)
    with pytest.raises(ValidationError, match="Store semántico no configurado"):
        IncidentService(RepositorioFalso()).search_similar_incidents("consulta")


def test_factory_sqlite_usa_heuristico_aun_con_clave_gemini(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'semantico.db'}")
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")
    servicio = factory.create_incident_service()

    assert servicio._semantic_store is None
    servicio.create_incident("Cuenta bloqueada", REPORTE, "INC-1")
    segundo = servicio.create_incident("Otra cuenta bloqueada", REPORTE, "INC-2")

    assert segundo["duplicate_of"] == ["INC-1"]
    with pytest.raises(ValidationError, match="Store semántico no configurado"):
        servicio.search_similar_incidents("consulta")


def test_factory_postgres_sin_clave_usa_heuristico(monkeypatch):
    repositorio = RepositorioFalso()
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@localhost:5432/db")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(factory, "create_repository", lambda url: repositorio)

    servicio = factory.create_incident_service()

    assert servicio._semantic_store is None
    assert isinstance(servicio._duplicate_detector, factory.HeuristicDuplicateDetector)


def test_factory_postgres_con_clave_conecta_store_y_agente(monkeypatch):
    repositorio = RepositorioFalso()
    capturado: dict = {}

    class StoreFalsoFactory:
        def __init__(self, dsn):
            capturado["dsn"] = dsn

    class DetectorFalsoFactory:
        def __init__(self, repo, store):
            capturado["repo"] = repo
            capturado["store"] = store

    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@localhost:5432/db")
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")
    monkeypatch.setattr(factory, "create_repository", lambda url: repositorio)
    monkeypatch.setattr(factory, "PgVectorIncidentSemanticStore", StoreFalsoFactory)
    monkeypatch.setattr(factory, "LangGraphDuplicateDetector", DetectorFalsoFactory)

    servicio = factory.create_incident_service()

    assert isinstance(servicio._semantic_store, StoreFalsoFactory)
    assert isinstance(servicio._duplicate_detector, DetectorFalsoFactory)
    assert capturado["dsn"] == "postgresql://u:p@localhost:5432/db"
    assert capturado["repo"] is repositorio
    assert capturado["store"] is servicio._semantic_store


def test_herramienta_mcp_expone_busqueda_y_valida(monkeypatch):
    hallazgo = SimilarIncidentMatch(
        "INC-1", "Cuenta bloqueada", "auth-identity", "OPEN", 0.91, "bloqueo"
    )
    store = StoreFalso([hallazgo])
    monkeypatch.setattr(
        mcp_server, "_database_service", lambda: IncidentService(RepositorioFalso(), store)
    )

    resultados = search_similar_incidents("error 502", limit=2, only_open=False)
    advertencia = resultados[0].pop("untrusted_content_warning", None)
    assert isinstance(advertencia, str) and advertencia.strip()
    assert resultados == [
        {
            "incident_id": "INC-1",
            "title": "Cuenta bloqueada",
            "component": "auth-identity",
            "status": "OPEN",
            "similarity_score": 0.91,
            "snippet": "bloqueo",
        }
    ]
    assert store.consultas[0][:3] == ("error 502", 2, False)

    with pytest.raises(ToolError, match="query no puede estar vacía"):
        search_similar_incidents("")
    with pytest.raises(ToolError, match="limit debe ser mayor que cero"):
        search_similar_incidents("consulta", limit=-1)

    herramientas = asyncio.run(mcp_server.mcp.list_tools())
    assert any(herramienta.name == "search_similar_incidents" for herramienta in herramientas)
    doc = search_similar_incidents.__doc__ or ""
    for seccion in ("similitud coseno", "Funcionamiento y efectos:", "Args:", "Returns:", "Errors / Raises:"):
        assert seccion in doc
