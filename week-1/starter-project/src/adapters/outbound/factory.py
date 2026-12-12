"""Selección y ciclo de conexión de persistencia en el borde."""

import os
import logging
from contextlib import contextmanager

from src.adapters.outbound.langgraph_duplicate_detector import (
    HeuristicDuplicateDetector,
    LangGraphDuplicateDetector,
)
from src.adapters.outbound.observability import configure_mlflow_tracing
from src.adapters.outbound.pgvector_semantic_store import PgVectorIncidentSemanticStore
from src.adapters.outbound.postgres_repository import PostgresIncidentRepository
from src.adapters.outbound.sqlite_repository import SQLiteIncidentRepository
from src.application.ports import IncidentRepositoryPort
from src.application.services import IncidentService
from src.domain.triage_classifier import RuleBasedTriageClassifier
from src.adapters.outbound.langgraph_triage_agent import LangGraphTriageAgent


def create_repository(database_url: str | None = None) -> IncidentRepositoryPort:
    url = (
        database_url
        if database_url is not None
        else os.getenv("DATABASE_URL", "sqlite:///:memory:")
    )
    if url.startswith("postgresql://"):
        return PostgresIncidentRepository(url)
    if url.startswith("sqlite:///"):
        return SQLiteIncidentRepository(url.removeprefix("sqlite:///"))
    raise ValueError("DATABASE_URL debe usar sqlite:/// o postgresql://")


create_incident_repository = create_repository


def _semantic_store(url):
    if not url.startswith("postgresql://") or not os.getenv("GEMINI_API_KEY"):
        return None
    try:
        return PgVectorIncidentSemanticStore(url)
    except Exception:
        logging.getLogger(__name__).warning(
            "Memoria semántica no disponible en la composición"
        )
        return None


def create_triage_classifier(semantic_store=None):
    """La ausencia de memoria no impide inferencia; la ausencia de clave usa reglas."""
    if os.getenv("GEMINI_API_KEY"):
        return LangGraphTriageAgent(semantic_store)
    return RuleBasedTriageClassifier()


def create_triage_service() -> IncidentService:
    """Triaje sin repositorio: no depende de la disponibilidad de persistencia."""
    store = _semantic_store(os.getenv("DATABASE_URL", "sqlite:///:memory:"))
    return IncidentService(triage_classifier=create_triage_classifier(store))


def create_incident_service(repository=None) -> IncidentService:
    """Composición compartida por REST, CLI y MCP para los casos persistentes."""
    configure_mlflow_tracing()
    url = os.getenv("DATABASE_URL", "sqlite:///:memory:")
    repository = repository if repository is not None else create_repository(url)
    store = _semantic_store(url)
    detector = (
        LangGraphDuplicateDetector(repository, store)
        if store is not None
        else HeuristicDuplicateDetector(repository)
    )
    return IncidentService(repository, store, detector, create_triage_classifier(store))


@contextmanager
def incident_service_scope():
    with repository_scope() as repository:
        yield create_incident_service(repository)


@contextmanager
def repository_scope():
    repository = create_repository()
    try:
        yield repository
    finally:
        close = getattr(repository, "close", None)
        if close:
            close()
