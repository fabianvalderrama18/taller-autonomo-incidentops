"""Verificación offline del agente de duplicados y del adaptador MCP (Semana 3).

Todos los dobles son puramente locales: similitud cosena calculada en Python y
un LLM falso con veredicto prefijado. No se contacta a Google AI, PostgreSQL ni
Docker; la única dependencia externa es el propio ``ruff`` del entorno virtual.
"""

import asyncio
import re
import subprocess
import unicodedata
from collections import Counter
from datetime import datetime
from math import sqrt
from pathlib import Path

from src.adapters.inbound import mcp_server
from src.adapters.inbound.mcp_server import create_incident, search_similar_incidents
from src.adapters.outbound.langgraph_duplicate_detector import (
    DuplicateVerdict,
    LangGraphDuplicateDetector,
    STRATEGY_FALLBACK,
    STRATEGY_SEMANTIC,
    STRATEGY_SHORT_CIRCUIT,
)
from src.application.ports import (
    DuplicateDetectorPort,
    IncidentSemanticSearchPort,
)
from src.application.services import IncidentService
from src.domain.models import Incident, SimilarIncidentMatch

CLAVE_PAGOS = "payments-gateway:payment_http_502"
REPORTE_3101 = (
    "La pasarela de pagos devuelve HTTP 502 al procesar una cuenta individual "
    "y no puedo completar el pago."
)
REPORTE_3102 = (
    "No puedo completar el pago porque la pasarela de pagos marca HTTP 502 "
    "al procesar la cuenta individual."
)
REPORTE_REDIS_1 = (
    "Redis cache está lento y presenta timeouts intermitentes en la cola "
    "de mensajería del worker."
)
REPORTE_REDIS_2 = (
    "Redis cache responde lento y tiene timeouts en la cola de mensajería "
    "del worker."
)


def _tokens(texto: str) -> Counter[str]:
    """Tokeniza sin acentos ni mayúsculas y recorta el plural más común."""
    normal = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    palabras = re.findall(r"[a-z0-9]+", normal)
    return Counter(p[:-1] if len(p) > 4 and p.endswith("s") else p for p in palabras)


def _coseno(izquierda: str, derecha: str) -> float:
    """Similitud cosena sobre vectores de frecuencia de términos."""
    a, b = _tokens(izquierda), _tokens(derecha)
    numerador = sum(frecuencia * b.get(palabra, 0) for palabra, frecuencia in a.items())
    denominador = sqrt(sum(v * v for v in a.values())) * sqrt(
        sum(v * v for v in b.values())
    )
    return numerador / denominador if denominador else 0.0


class StoreSemanticoEnMemoria:
    """Doble de ``IncidentSemanticSearchPort``: coseno TF en Python, sin red."""

    def __init__(self) -> None:
        self.documentos: dict[str, tuple[str, str, str, str]] = {}
        self.consultas: list[dict] = []

    def index_incident(
        self, incident_id, title, raw_text, component, status
    ) -> None:
        self.documentos[incident_id] = (title, raw_text, component, status)

    def search_similar(
        self,
        query_text,
        limit=5,
        only_open=True,
        exclude_incident_id=None,
        min_similarity=0.45,
    ) -> list[SimilarIncidentMatch]:
        self.consultas.append(
            {
                "query_text": query_text,
                "limit": limit,
                "only_open": only_open,
                "exclude_incident_id": exclude_incident_id,
                "min_similarity": min_similarity,
            }
        )
        abiertos = {"OPEN", "IN_PROGRESS", "ESCALATION_REQUIRED"}
        hallazgos: list[SimilarIncidentMatch] = []
        for incident_id, (title, raw_text, component, status) in self.documentos.items():
            if incident_id == exclude_incident_id:
                continue
            if only_open and status not in abiertos:
                continue
            score = _coseno(query_text, f"{title}\n{raw_text}")
            if score < min_similarity:
                continue
            hallazgos.append(
                SimilarIncidentMatch(
                    incident_id,
                    title,
                    component,
                    status,
                    round(score, 4),
                    raw_text[:120],
                )
            )
        hallazgos.sort(key=lambda hallazgo: hallazgo.similarity_score, reverse=True)
        return hallazgos[:limit]


class RepositorioEnMemoria:
    """Doble del repositorio: solo sirve para el fallback determinista."""

    def __init__(self, incidentes: tuple[Incident, ...] = ()) -> None:
        self.incidentes = {i.incident_id: i for i in incidentes}
        self.busquedas_por_clave: list[tuple[str, str | None]] = []

    def save_incident(self, incident: Incident) -> None:
        self.incidentes[incident.incident_id] = incident

    def get_incident(self, incident_id: str) -> Incident | None:
        return self.incidentes.get(incident_id)

    def find_open_duplicates(
        self, duplicate_group_key: str, exclude_incident_id: str | None = None
    ) -> list[Incident]:
        self.busquedas_por_clave.append((duplicate_group_key, exclude_incident_id))
        abiertos = {"OPEN", "IN_PROGRESS", "ESCALATION_REQUIRED"}
        return [
            incidente
            for incidente in self.incidentes.values()
            if incidente.duplicate_group_key == duplicate_group_key
            and incidente.incident_id != exclude_incident_id
            and incidente.status in abiertos
        ]

    def list_active_incidents(self, component_filter=None) -> list[Incident]:
        return list(self.incidentes.values())

    def check_health(self) -> bool:
        return True


class LLMDeterministaFalso:
    """Veredicto estructurado prefijado; nunca construye un cliente de Google."""

    def __init__(
        self,
        *,
        duplicate_ids: tuple[str, ...] = (),
        rationale: str = "",
        error: Exception | None = None,
    ) -> None:
        self.duplicate_ids = list(duplicate_ids)
        self.rationale = rationale
        self.error = error
        self.prompts: list[str] = []

    def invoke(self, prompt: str) -> DuplicateVerdict:
        self.prompts.append(prompt)
        if self.error is not None:
            raise self.error
        return DuplicateVerdict(
            duplicate_ids=list(self.duplicate_ids), rationale=self.rationale
        )


def _prompt_text(prompt) -> str:
    """Extrae el texto del prompt aunque sea una lista de mensajes del adaptador."""
    if isinstance(prompt, str):
        return prompt
    return "\n".join(str(getattr(message, "content", message)) for message in prompt)


def _incidente(incident_id: str, clave: str) -> Incident:
    return Incident(
        incident_id,
        f"Título de {incident_id}",
        "payments-gateway",
        "P1",
        "OPEN",
        datetime(2026, 11, 28, 9, 0),
        duplicate_group_key=clave,
    )


def _detector(repositorio, store, llm) -> LangGraphDuplicateDetector:
    return LangGraphDuplicateDetector(repositorio, store, verifier=llm)


def test_ruff_confirma_fronteras_hexagonales_sin_errores():
    """El chequeo estático exigido se ejecuta desde la raíz de la entrega."""
    raiz = Path(__file__).resolve().parents[1]
    resultado = subprocess.run(
        ["uv", "run", "ruff", "check", "src/"],
        cwd=raiz,
        capture_output=True,
        text=True,
        check=False,
    )

    assert resultado.returncode == 0, resultado.stdout + resultado.stderr
    assert "All checks passed" in resultado.stdout


def test_duplicado_parafraseado_inc_3101_inc_3102():
    store = StoreSemanticoEnMemoria()
    store.index_incident(
        "INC-3101",
        "Pasarela de pagos con HTTP 502",
        REPORTE_3101,
        "payments-gateway",
        "OPEN",
    )
    repositorio = RepositorioEnMemoria((_incidente("INC-3101", CLAVE_PAGOS),))
    llm = LLMDeterministaFalso(
        duplicate_ids=("INC-3101",),
        rationale="Ambos reportan el mismo HTTP 502 de la pasarela al pagar con una cuenta individual.",
    )
    detector = _detector(repositorio, store, llm)

    resultado = detector.detect_open_duplicates(
        "INC-3102", "Cuenta individual no puede pagar", REPORTE_3102, CLAVE_PAGOS
    )

    assert resultado.is_duplicate is True
    assert resultado.duplicate_of == ["INC-3101"]
    assert resultado.strategy == STRATEGY_SEMANTIC
    assert resultado.candidate_ids == ["INC-3101"]
    assert "HTTP 502" in resultado.rationale
    assert len(llm.prompts) == 1 and "INC-3101" in _prompt_text(llm.prompts[0])
    assert repositorio.busquedas_por_clave == []
    assert store.consultas[0]["min_similarity"] == 0.50
    assert store.consultas[0]["only_open"] is True
    assert store.consultas[0]["exclude_incident_id"] == "INC-3102"
    assert isinstance(store, IncidentSemanticSearchPort)
    assert isinstance(detector, DuplicateDetectorPort)


def test_rechaza_falso_positivo_redis_pese_a_alta_similitud():
    assert _coseno(REPORTE_REDIS_1, REPORTE_REDIS_2) > 0.7

    store = StoreSemanticoEnMemoria()
    store.index_incident(
        "INC-3103", "Redis cache lento", REPORTE_REDIS_1, "redis-cache", "OPEN"
    )
    repositorio = RepositorioEnMemoria(
        (_incidente("INC-3103", "redis-cache:timeout"),)
    )
    llm = LLMDeterministaFalso(
        rationale=(
            "Comparten Redis, cola y timeouts, pero no comparten causa raíz: "
            "saturación del pool frente a un consumer atascado."
        )
    )
    detector = _detector(repositorio, store, llm)

    resultado = detector.detect_open_duplicates(
        "INC-3104", "Timeouts en Redis", REPORTE_REDIS_2, "redis-cache:timeout"
    )

    assert resultado.candidate_ids == ["INC-3103"]
    assert resultado.is_duplicate is False
    assert resultado.duplicate_of == []
    assert resultado.strategy == STRATEGY_SEMANTIC
    assert "no comparten causa raíz" in resultado.rationale
    assert len(llm.prompts) == 1
    assert repositorio.busquedas_por_clave == []


def test_sin_candidatos_cortocircuito_sin_invocar_al_llm():
    store = StoreSemanticoEnMemoria()
    store.index_incident(
        "INC-3101", "Pasarela con 502", REPORTE_3101, "payments-gateway", "RESOLVED"
    )
    repositorio = RepositorioEnMemoria((_incidente("INC-3101", CLAVE_PAGOS),))
    llm = LLMDeterministaFalso(
        duplicate_ids=("INC-3101",), rationale="No debería llegar a invocarse"
    )
    detector = _detector(repositorio, store, llm)

    resultado = detector.detect_open_duplicates(
        "INC-3102", "Cuenta individual", REPORTE_3102, CLAVE_PAGOS
    )

    assert resultado.is_duplicate is False
    assert resultado.strategy == STRATEGY_SHORT_CIRCUIT
    assert resultado.candidate_ids == []
    assert "no se invocó" in resultado.rationale
    assert llm.prompts == []
    assert repositorio.busquedas_por_clave == []


def test_fallo_del_llm_activa_el_fallback_determinista():
    store = StoreSemanticoEnMemoria()
    store.index_incident(
        "INC-3101", "Pasarela con 502", REPORTE_3101, "payments-gateway", "OPEN"
    )
    repositorio = RepositorioEnMemoria((_incidente("INC-3101", CLAVE_PAGOS),))
    llm = LLMDeterministaFalso(error=TimeoutError("el modelo no respondió"))
    detector = _detector(repositorio, store, llm)

    resultado = detector.detect_open_duplicates(
        "INC-3102", "Cuenta individual", REPORTE_3102, CLAVE_PAGOS
    )

    assert resultado.strategy == STRATEGY_FALLBACK
    assert resultado.is_duplicate is True
    assert resultado.duplicate_of == ["INC-3101"]
    assert len(llm.prompts) == 1
    assert repositorio.busquedas_por_clave == [(CLAVE_PAGOS, "INC-3102")]


def test_herramientas_mcp_crean_indexan_y_buscan(monkeypatch, capsys):
    store = StoreSemanticoEnMemoria()
    store.index_incident(
        "INC-3101", "Pasarela con HTTP 502", REPORTE_3101, "payments-gateway", "OPEN"
    )
    repositorio = RepositorioEnMemoria((_incidente("INC-3101", CLAVE_PAGOS),))
    llm = LLMDeterministaFalso(
        duplicate_ids=("INC-3101",), rationale="Mismo HTTP 502 en cuenta individual."
    )
    servicio = IncidentService(repositorio, store, _detector(repositorio, store, llm))
    monkeypatch.setattr(mcp_server, "_database_service", lambda: servicio)

    creado = create_incident(
        title="Cuenta individual no puede pagar",
        raw_text=REPORTE_3102,
        incident_id="INC-3102",
        created_at="2026-11-28T10:00:00",
    )

    assert creado["incident_id"] == "INC-3102"
    assert creado["status"] == "OPEN"
    assert creado["is_duplicate"] is True
    assert creado["duplicate_of"] == ["INC-3101"]
    assert repositorio.get_incident("INC-3102") is not None
    assert "INC-3102" in store.documentos

    hallazgos = search_similar_incidents("pasarela de pagos HTTP 502", limit=2)

    assert hallazgos
    assert all(isinstance(hallazgo, dict) for hallazgo in hallazgos)
    assert {"incident_id", "title", "component", "status", "similarity_score", "snippet"} <= set(
        hallazgos[0]
    )
    assert any(hallazgo["incident_id"] == "INC-3102" for hallazgo in hallazgos)
    assert capsys.readouterr().out == ""


def test_las_seis_herramientas_estan_registradas_en_el_servidor():
    herramientas = asyncio.run(mcp_server.mcp.list_tools())
    nombres = {herramienta.name for herramienta in herramientas}

    assert {
        "triage_incident",
        "create_incident",
        "get_active_incidents_summary",
        "evaluate_incident_sla",
        "check_health",
        "search_similar_incidents",
    } <= nombres
