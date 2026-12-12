"""Pruebas aisladas del detector LangGraph y su fallback determinista (ADR-007)."""

from datetime import datetime

import pytest

from src.adapters.outbound import langgraph_duplicate_detector as modulo
from src.adapters.outbound.langgraph_duplicate_detector import (
    DuplicateVerdict,
    HeuristicDuplicateDetector,
    LangGraphDuplicateDetector,
    NODE_FALLBACK,
    NODE_RETRIEVE,
    NODE_VERIFY,
    STRATEGY_FALLBACK,
    STRATEGY_HEURISTIC,
    STRATEGY_SEMANTIC,
    STRATEGY_SHORT_CIRCUIT,
    route_after_retrieval,
)
from src.application.ports import (
    DuplicateDetectorPort,
    IncidentRepositoryPort,
    IncidentSemanticSearchPort,
)
from src.domain.models import Incident, SimilarIncidentMatch

CLAVE = "payments-gateway:payment_http_502"


def incidente(incident_id: str) -> Incident:
    return Incident(
        incident_id,
        f"Título {incident_id}",
        "payments-gateway",
        "P1",
        "OPEN",
        datetime(2026, 11, 28, 9, 0),
        duplicate_group_key=CLAVE,
    )


def candidato(incident_id: str, score: float = 0.9) -> SimilarIncidentMatch:
    return SimilarIncidentMatch(
        incident_id, f"Título {incident_id}", "payments-gateway", "OPEN", score, "HTTP 502"
    )


class RepositorioFalso:
    def __init__(self, encontrados=()) -> None:
        self.encontrados = list(encontrados)
        self.llamadas: list[tuple] = []

    def save_incident(self, incident) -> None:
        raise NotImplementedError

    def get_incident(self, incident_id: str):
        return None

    def find_open_duplicates(self, duplicate_group_key, exclude_incident_id=None):
        self.llamadas.append((duplicate_group_key, exclude_incident_id))
        return list(self.encontrados)

    def list_active_incidents(self, component_filter=None):
        return []

    def check_health(self) -> bool:
        return True


class BusquedaFalsa:
    def __init__(self, resultados=(), error: Exception | None = None) -> None:
        self.resultados = list(resultados)
        self.error = error
        self.llamadas: list[dict] = []

    def index_incident(self, incident_id, title, raw_text, component, status) -> None:
        raise NotImplementedError

    def search_similar(
        self,
        query_text,
        limit=5,
        only_open=True,
        exclude_incident_id=None,
        min_similarity=0.45,
    ):
        self.llamadas.append(
            {
                "query_text": query_text,
                "limit": limit,
                "only_open": only_open,
                "exclude_incident_id": exclude_incident_id,
                "min_similarity": min_similarity,
            }
        )
        if self.error:
            raise self.error
        return list(self.resultados)


class VerificadorFalso:
    def __init__(self, veredicto: DuplicateVerdict | None = None, error: Exception | None = None) -> None:
        self.veredicto = veredicto
        self.error = error
        self.prompts: list[str] = []

    def invoke(self, prompt: str):
        self.prompts.append(prompt)
        if self.error:
            raise self.error
        return self.veredicto


def test_heuristico_encapsula_la_busqueda_por_clave_canonical():
    repositorio = RepositorioFalso([incidente("INC-1"), incidente("INC-2")])
    detector = HeuristicDuplicateDetector(repositorio)

    resultado = detector.detect_open_duplicates("INC-3", "Pago caído", "HTTP 502", CLAVE)

    assert resultado.is_duplicate is True
    assert resultado.duplicate_of == ["INC-1", "INC-2"]
    assert resultado.strategy == STRATEGY_HEURISTIC
    assert CLAVE in resultado.rationale
    assert repositorio.llamadas == [(CLAVE, "INC-3")]
    assert isinstance(detector, DuplicateDetectorPort)
    assert isinstance(repositorio, IncidentRepositoryPort)


def test_heuristico_sin_coincidencias_devuelve_resultado_negativo():
    detector = HeuristicDuplicateDetector(RepositorioFalso())

    resultado = detector.detect_open_duplicates("INC-3", "Pago caído", "HTTP 502", CLAVE)

    assert resultado.is_duplicate is False
    assert resultado.duplicate_of == []
    assert resultado.candidate_ids == []
    assert resultado.strategy == STRATEGY_HEURISTIC


def test_sin_candidatos_termina_en_end_sin_llamar_al_modelo():
    busqueda = BusquedaFalsa()
    verificador = VerificadorFalso(
        DuplicateVerdict(duplicate_ids=["INC-9"], rationale="No debería usarse")
    )
    detector = LangGraphDuplicateDetector(
        RepositorioFalso(), busqueda, verifier=verificador
    )

    resultado = detector.detect_open_duplicates("INC-3", "Pago caído", "HTTP 502", CLAVE)

    assert resultado.is_duplicate is False
    assert resultado.strategy == STRATEGY_SHORT_CIRCUIT
    assert "no se invocó" in resultado.rationale
    assert verificador.prompts == []
    assert busqueda.llamadas == [
        {
            "query_text": "Pago caído\nHTTP 502",
            "limit": 5,
            "only_open": True,
            "exclude_incident_id": "INC-3",
            "min_similarity": 0.50,
        }
    ]
    assert isinstance(busqueda, IncidentSemanticSearchPort)
    assert isinstance(detector, DuplicateDetectorPort)


def test_error_del_store_semantico_va_al_fallback_determinista():
    repositorio = RepositorioFalso([incidente("INC-1")])
    busqueda = BusquedaFalsa(error=RuntimeError("pgvector caído"))
    detector = LangGraphDuplicateDetector(repositorio, busqueda, verifier=VerificadorFalso())

    resultado = detector.detect_open_duplicates("INC-3", "Pago caído", "HTTP 502", CLAVE)

    assert resultado.strategy == STRATEGY_FALLBACK
    assert resultado.duplicate_of == ["INC-1"]
    assert repositorio.llamadas == [(CLAVE, "INC-3")]


def _prompt_text(prompt) -> str:
    """Extrae el texto del prompt aunque sea una lista de mensajes del adaptador."""
    if isinstance(prompt, str):
        return prompt
    return "\n".join(str(getattr(message, "content", message)) for message in prompt)


def test_verificacion_estructurada_acepta_solo_candidatos_conocidos():
    verificador = VerificadorFalso(
        DuplicateVerdict(duplicate_ids=["INC-1", "INC-999"], rationale="Mismo HTTP 502.")
    )
    detector = LangGraphDuplicateDetector(
        RepositorioFalso(),
        BusquedaFalsa([candidato("INC-1"), candidato("INC-2", 0.8)]),
        verifier=verificador,
    )

    resultado = detector.detect_open_duplicates("INC-3", "Pago caído", "HTTP 502", CLAVE)

    assert resultado.strategy == STRATEGY_SEMANTIC
    assert resultado.is_duplicate is True
    assert resultado.duplicate_of == ["INC-1"]
    assert resultado.candidate_ids == ["INC-1", "INC-2"]
    assert "INC-2" in _prompt_text(verificador.prompts[0])
    assert "causa raíz" in _prompt_text(verificador.prompts[0])


@pytest.mark.parametrize(
    "error",
    [TimeoutError("timeout"), ValueError("respuesta inválida")],
)
def test_fallo_del_modelo_va_al_fallback(error):
    repositorio = RepositorioFalso([incidente("INC-1")])
    detector = LangGraphDuplicateDetector(
        repositorio,
        BusquedaFalsa([candidato("INC-1")]),
        verifier=VerificadorFalso(error=error),
    )

    resultado = detector.detect_open_duplicates("INC-3", "Pago caído", "HTTP 502", CLAVE)

    assert resultado.strategy == STRATEGY_FALLBACK
    assert resultado.duplicate_of == ["INC-1"]
    assert repositorio.llamadas == [(CLAVE, "INC-3")]


def test_sin_gemini_api_key_va_al_fallback(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    repositorio = RepositorioFalso([incidente("INC-1")])
    detector = LangGraphDuplicateDetector(
        repositorio, BusquedaFalsa([candidato("INC-1")])
    )

    resultado = detector.detect_open_duplicates("INC-3", "Pago caído", "HTTP 502", CLAVE)

    assert resultado.strategy == STRATEGY_FALLBACK
    assert repositorio.llamadas == [(CLAVE, "INC-3")]


def test_modelo_por_defecto_usa_chat_google_y_salida_estructurada(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    capturado: dict = {}

    class ModeloFalso:
        def __init__(self, **kwargs):
            capturado.update(kwargs)

        def with_structured_output(self, schema):
            capturado["schema"] = schema
            return VerificadorFalso(
                DuplicateVerdict(duplicate_ids=[], rationale="Solo comparten componente.")
            )

    monkeypatch.setattr(modulo, "ChatGoogleGenerativeAI", ModeloFalso)
    detector = LangGraphDuplicateDetector(
        RepositorioFalso(), BusquedaFalsa([candidato("INC-1")]), request_timeout=7.0
    )

    resultado = detector.detect_open_duplicates("INC-3", "Pago caído", "HTTP 502", CLAVE)

    assert capturado["model"] == "gemini-3.5-flash-lite"
    assert capturado["request_timeout"] == 7.0
    assert capturado["schema"] is DuplicateVerdict
    assert resultado.strategy == STRATEGY_SEMANTIC
    assert resultado.is_duplicate is False


def test_grafo_tiene_tres_nodos_y_un_enrutador_condicional():
    detector = LangGraphDuplicateDetector(RepositorioFalso(), BusquedaFalsa())
    grafo = detector.graph.get_graph()

    for nombre in (NODE_RETRIEVE, NODE_VERIFY, NODE_FALLBACK):
        assert nombre in grafo.nodes
    condicionales = [edge for edge in grafo.edges if edge.conditional]
    assert {edge.source for edge in condicionales} == {NODE_RETRIEVE}
    assert {edge.target for edge in condicionales} == {NODE_VERIFY, NODE_FALLBACK, "__end__"}
    assert route_after_retrieval(
        {
            "incident_id": "INC-3",
            "title": "Pago",
            "raw_text": "HTTP 502",
            "duplicate_group_key": CLAVE,
            "candidates": [candidato("INC-1")],
            "error": None,
            "result": None,
        }
    ) == NODE_VERIFY
