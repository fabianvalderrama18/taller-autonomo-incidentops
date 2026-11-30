"""Clasificador de respaldo y validación pura de propuestas de triaje."""

import re
from dataclasses import replace
from typing import get_args

from src.domain.models import SeverityLevel, TeamName, TriageResult
from src.domain.triage_rules import classify_incident_report

COMPONENTS = (
    "payments-gateway",
    "auth-identity",
    "reporting-api",
    "frontend-ui",
    "database-cluster",
    "infra-certificates",
    "unknown-component",
)


def valid_triage(result: TriageResult, incident_id: str) -> bool:
    """Comprueba el contrato sin inferencia, I/O ni dependencia de aplicación."""
    return (
        isinstance(result, TriageResult)
        and result.incident_id == incident_id
        and result.severity in get_args(SeverityLevel)
        and result.recommended_team in get_args(TeamName)
        and result.component in COMPONENTS
        and isinstance(result.rationale, str)
        and bool(result.rationale.strip())
        and isinstance(result.duplicate_group_key, str)
        and bool(
            re.fullmatch(
                re.escape(result.component) + r":[a-z0-9_]+", result.duplicate_group_key
            )
        )
        and result.strategy in ("heuristic", "heuristic_fallback", "langgraph_agent")
        and isinstance(result.similar_incident_ids, tuple)
        and len(result.similar_incident_ids) <= 3
        and all(isinstance(i, str) and i.strip() for i in result.similar_incident_ids)
    )


class RuleBasedTriageClassifier:
    """Adapta las reglas existentes sin cambiar su política ni sus resultados."""

    def __init__(self, strategy: str = "heuristic_fallback") -> None:
        self.strategy = strategy

    def classify(self, incident_id: str, raw_text: str) -> TriageResult:
        return replace(
            classify_incident_report(incident_id, raw_text), strategy=self.strategy
        )
