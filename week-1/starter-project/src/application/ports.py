"""Puertos secundarios de la capa de aplicación (ADR-003, ADR-004)."""

from typing import Protocol, runtime_checkable

from src.domain.models import (
    DuplicateDetectionResult,
    Incident,
    IncidentStatus,
    SimilarIncidentMatch,
    TriageResult,
)


@runtime_checkable
class IncidentRepositoryPort(Protocol):
    """Persistencia de incidentes; el cálculo de SLA queda en el dominio.

    El puerto solo expone operaciones de almacenamiento y devuelve entidades de
    dominio. La conformidad es estructural: las implementaciones concretas no
    heredan de este ``Protocol`` para evitar falsos positivos en ``isinstance``.
    """

    def save_incident(self, incident: Incident) -> None: ...

    def get_incident(self, incident_id: str) -> Incident | None: ...

    def find_open_duplicates(
        self, duplicate_group_key: str, exclude_incident_id: str | None = None
    ) -> list[Incident]: ...

    def list_active_incidents(
        self, component_filter: str | None = None
    ) -> list[Incident]: ...

    def check_health(self) -> bool: ...


@runtime_checkable
class IncidentSemanticSearchPort(Protocol):
    """Indexación y búsqueda semántica de incidentes, sin motor concreto."""

    def index_incident(
        self,
        incident_id: str,
        title: str,
        raw_text: str,
        component: str,
        status: IncidentStatus,
    ) -> None: ...

    def search_similar(
        self,
        query_text: str,
        limit: int = 5,
        only_open: bool = True,
        exclude_incident_id: str | None = None,
        min_similarity: float = 0.45,
    ) -> list[SimilarIncidentMatch]: ...


@runtime_checkable
class DuplicateDetectorPort(Protocol):
    """Detección de duplicados abiertos con resultado explicable."""

    def detect_open_duplicates(
        self,
        incident_id: str,
        title: str,
        raw_text: str,
        duplicate_group_key: str,
    ) -> DuplicateDetectionResult: ...


@runtime_checkable
class TriageClassifierPort(Protocol):
    """Clasificación sustituible; devuelve exclusivamente entidades de dominio."""

    def classify(self, incident_id: str, raw_text: str) -> TriageResult: ...
