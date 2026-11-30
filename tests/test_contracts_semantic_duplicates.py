"""Contratos puros para búsqueda semántica y detección de duplicados (ADR-007)."""

from dataclasses import FrozenInstanceError, fields
from inspect import signature
from pathlib import Path
from typing import get_type_hints

import pytest

from src.application.ports import DuplicateDetectorPort, IncidentSemanticSearchPort
from src.domain import models
from src.domain.models import DuplicateDetectionResult, SimilarIncidentMatch


def test_modelos_de_similitud_son_puros_y_congelados():
    """Los resultados de inferencia son datos inmutables del dominio."""
    assert [campo.name for campo in fields(SimilarIncidentMatch)] == [
        "incident_id",
        "title",
        "component",
        "status",
        "similarity_score",
        "snippet",
    ]
    assert [campo.name for campo in fields(DuplicateDetectionResult)] == [
        "is_duplicate",
        "duplicate_of",
        "strategy",
        "rationale",
        "candidate_ids",
    ]

    hallazgo = SimilarIncidentMatch(
        "INC-1", "Pago caído", "payments-gateway", "OPEN", 0.9, "HTTP 502"
    )
    deteccion = DuplicateDetectionResult(
        True, ["INC-1"], "exact-key", "Misma clave canónica", ["INC-1"]
    )
    with pytest.raises(FrozenInstanceError):
        hallazgo.snippet = "otro"
    with pytest.raises(FrozenInstanceError):
        deteccion.strategy = "semantic"

    assert get_type_hints(SimilarIncidentMatch)["status"] is models.IncidentStatus
    assert get_type_hints(DuplicateDetectionResult)["duplicate_of"] == list[str]


def test_puertos_son_runtime_checkable_y_conformidad_es_estructural():
    """Una implementación con los métodos necesarios satisface cada puerto."""

    class Buscador:
        def index_incident(
            self,
            incident_id: str,
            title: str,
            raw_text: str,
            component: str,
            status: str,
        ) -> None:
            return None

        def search_similar(self, query_text: str, limit: int = 5) -> list:
            return []

    class Detector:
        def detect_open_duplicates(
            self,
            incident_id: str,
            title: str,
            raw_text: str,
            duplicate_group_key: str,
        ) -> DuplicateDetectionResult:
            return DuplicateDetectionResult(False, [], "exact-key", "Sin candidatos", [])

    class Incompleto:
        def index_incident(self, incident_id: str) -> None:
            return None

    assert isinstance(Buscador(), IncidentSemanticSearchPort)
    assert isinstance(Detector(), DuplicateDetectorPort)
    assert not isinstance(Incompleto(), IncidentSemanticSearchPort)
    assert not isinstance(Incompleto(), DuplicateDetectorPort)


def test_busqueda_semantica_expone_los_valores_por_defecto_acordados():
    """El contrato fija los límites y el umbral sin depender de una implementación."""
    parametros = signature(IncidentSemanticSearchPort.search_similar).parameters
    assert parametros["limit"].default == 5
    assert parametros["only_open"].default is True
    assert parametros["exclude_incident_id"].default is None
    assert parametros["min_similarity"].default == 0.45
    assert signature(IncidentSemanticSearchPort.search_similar).return_annotation == list[
        SimilarIncidentMatch
    ]
    assert (
        signature(DuplicateDetectorPort.detect_open_duplicates).return_annotation
        is DuplicateDetectionResult
    )


def test_dominio_no_importa_aplicacion_ni_adaptadores():
    """Los modelos nuevos no abren dependencias hacia capas externas."""
    codigo = Path(models.__file__).read_text(encoding="utf-8")
    assert "src.application" not in codigo
    assert "src.adapters" not in codigo
