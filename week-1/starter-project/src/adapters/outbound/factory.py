"""Selección y ciclo de conexión de persistencia en el borde."""

import os
from contextlib import contextmanager

from src.adapters.outbound.langgraph_duplicate_detector import (
    HeuristicDuplicateDetector,
    LangGraphDuplicateDetector,
)
from src.adapters.outbound.pgvector_semantic_store import PgVectorIncidentSemanticStore
from src.adapters.outbound.postgres_repository import PostgresIncidentRepository
from src.adapters.outbound.sqlite_repository import SQLiteIncidentRepository
from src.application.ports import IncidentRepositoryPort
from src.application.services import IncidentService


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


def create_incident_service() -> IncidentService:
    """Compone el servicio según motor y credenciales disponibles.

    Con PostgreSQL y ``GEMINI_API_KEY`` conecta el store pgvector y el detector
    LangGraph. Sin clave o con SQLite usa solo el detector heurístico, que
    conserva la búsqueda determinista por clave canónica de la Semana 2.
    """
    url = os.getenv("DATABASE_URL", "sqlite:///:memory:")
    repository = create_repository(url)
    heuristic = HeuristicDuplicateDetector(repository)
    if not url.startswith("postgresql://") or not os.getenv("GEMINI_API_KEY"):
        return IncidentService(repository, duplicate_detector=heuristic)

    semantic_store = PgVectorIncidentSemanticStore(url)
    detector = LangGraphDuplicateDetector(repository, semantic_store)
    return IncidentService(repository, semantic_store, detector)


@contextmanager
def repository_scope():
    repository = create_repository()
    try:
        yield repository
    finally:
        close = getattr(repository, "close", None)
        if close:
            close()
