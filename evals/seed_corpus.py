"""Corpus semilla aislado para las evaluaciones de deduplicación (Semana 4).

La base de evaluación es un PostgreSQL con pgvector en el perfil ``eval``
(``db-eval``, puerto 5433, base ``incidentops_eval``). Este módulo nunca debe
apuntar a la base operativa: la guarda de URL lo impide antes de abrir una
conexión y se revalida antes de truncar tablas.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable
from urllib.parse import unquote, urlsplit

from psycopg.conninfo import conninfo_to_dict

import psycopg
from psycopg.rows import dict_row

from src.adapters.outbound.factory import create_repository
from src.adapters.outbound.pgvector_semantic_store import PgVectorIncidentSemanticStore
from src.domain.models import Incident

SAMPLE_PATH = Path(__file__).resolve().parents[1] / "data" / "sample_incidents.json"
EVAL_DATABASE_ENV = "EVAL_DATABASE_URL"
OPERATIVE_DATABASE_ENV = "DATABASE_URL"
GEMINI_API_KEY_ENV = "GEMINI_API_KEY"

POSTGRES_SCHEMES = frozenset({"postgresql"})
DEFAULT_POSTGRES_PORT = 5432
EVAL_TABLES = ("incident_embeddings", "incidents")
LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})

SEED_INCIDENT_IDS = (
    "INC-1001",
    "INC-1002",
    "INC-1003",
    "INC-1004",
    "INC-1005",
    "INC-1007",
    "INC-1009",
    "INC-1010",
)
EXCLUDED_QUERY_INCIDENT_IDS = ("INC-1006", "INC-1008")

PAYMENT_PRODUCTION_KEY = "payments-gateway:payment_http_502"
PAYMENT_EVAL_KEY = "payments-gateway:http-502-outage"
PRODUCTION_TO_EVAL_GROUP_KEYS = {PAYMENT_PRODUCTION_KEY: PAYMENT_EVAL_KEY}
STRATEGY_EVAL_MAP = {"semantic_llm_verified": "langgraph_semantic_agent"}

# Metadatos canónicos fijados para el corpus de evaluación. No se recalculan
# desde el triaje ni se ajustan a los resultados de una corrida real.
CANONICAL_SEED_METADATA: dict[str, dict[str, str]] = {
    "INC-1001": {
        "title": "Gateway de pagos devuelve HTTP 502 de forma generalizada",
        "component": "payments-gateway",
        "severity": "P0",
        "recommended_team": "Backend-Core",
        "duplicate_group_key": PAYMENT_EVAL_KEY,
    },
    "INC-1002": {
        "title": "Cuenta de usuario bloqueada tras varios intentos",
        "component": "auth-identity",
        "severity": "P2",
        "recommended_team": "Security-IAM",
        "duplicate_group_key": "auth-identity:account_lockout",
    },
    "INC-1003": {
        "title": "Dashboard de reportes lento con más de 10.000 órdenes",
        "component": "reporting-api",
        "severity": "P2",
        "recommended_team": "Backend-Core",
        "duplicate_group_key": "reporting-api:large_dataset_latency",
    },
    "INC-1004": {
        "title": "Solicitud cosmética sobre el color del botón CSV",
        "component": "frontend-ui",
        "severity": "P3",
        "recommended_team": "Backend-Core",
        "duplicate_group_key": "frontend-ui:cosmetic_request",
    },
    "INC-1005": {
        "title": "Saturación del pool de conexiones de PostgreSQL",
        "component": "database-cluster",
        "severity": "P1",
        "recommended_team": "Data-DBA",
        "duplicate_group_key": "database-cluster:connection_saturation",
    },
    "INC-1007": {
        "title": "Exposición de facturas entre organizaciones",
        "component": "reporting-api",
        "severity": "P0",
        "recommended_team": "Security-IAM",
        "duplicate_group_key": "reporting-api:cross_tenant_data_exposure",
    },
    "INC-1009": {
        "title": "Exportación mensual a Excel lenta pero completa",
        "component": "reporting-api",
        "severity": "P2",
        "recommended_team": "Backend-Core",
        "duplicate_group_key": "reporting-api:export_latency",
    },
    "INC-1010": {
        "title": "Certificado TLS de staging próximo a vencer",
        "component": "infra-certificates",
        "severity": "P3",
        "recommended_team": "Platform-SRE",
        "duplicate_group_key": "infra-certificates:staging_certificate_maintenance",
    },
}


@dataclass(frozen=True)
class EvalEnvironment:
    """Recursos ya aislados y sembrados para ejecutar el runner de MLflow."""

    database_url: str
    repository: Any
    semantic_store: Any
    incident_ids: list[str]


def normalize_eval_duplicate_group_key(key: str) -> str:
    """Traduce la clave de producción a la clave canónica usada por las evals.

    La diferencia existe solo en ``evals/``: el runtime conserva
    ``payments-gateway:payment_http_502``. El golden y el corpus usan
    ``payments-gateway:http-502-outage``.
    """

    return PRODUCTION_TO_EVAL_GROUP_KEYS.get(key, key)


def map_eval_strategy(strategy: str) -> str:
    """Mapea una estrategia de producción a la etiqueta esperada por la eval.

    La estrategia original se conserva aparte en ``raw_strategy``; este mapeo
    no modifica ``src/``.
    """

    return STRATEGY_EVAL_MAP.get(strategy, strategy)


def _normalize_host(host: str) -> str:
    normalized = host.strip().lower().strip("[]")
    return "loopback" if normalized in LOOPBACK_HOSTS else normalized


def _parse_eval_url(raw_url: str) -> tuple[str, int, str]:
    """Valida sintaxis de DSN y devuelve la identidad host/puerto/base."""

    raw = raw_url.strip()
    if not raw:
        raise ValueError(f"{EVAL_DATABASE_ENV} no puede estar vacía")

    parsed = urlsplit(raw)
    if parsed.query:
        # Cualquier query string puede intentar redirigir host, puerto o base.
        raise ValueError("La URL de evaluación no admite query string (seguridad)")
    if parsed.fragment:
        raise ValueError("La URL de evaluación no admite fragmentos (seguridad)")
    if parsed.scheme not in POSTGRES_SCHEMES:
        raise ValueError("La URL de evaluación debe usar PostgreSQL")
    if not parsed.hostname:
        raise ValueError("La URL de evaluación debe declarar un host")

    try:
        port = parsed.port or DEFAULT_POSTGRES_PORT
    except ValueError as exc:
        raise ValueError("El puerto de la URL de evaluación no es válido") from exc

    database = unquote(parsed.path.lstrip("/"))
    if not database or "/" in database:
        raise ValueError("La URL de evaluación debe declarar una base de datos")
    if not database.endswith("_eval"):
        raise ValueError("La base de evaluación debe terminar en '_eval'")

    return _normalize_host(unquote(parsed.hostname)), port, database


def _operative_identity() -> tuple[str, int, str] | None:
    raw_operative = os.getenv(OPERATIVE_DATABASE_ENV, "").strip()
    if not raw_operative:
        return None
    parsed = urlsplit(raw_operative)
    if parsed.scheme not in {"postgresql", "postgres"}:
        return None
    # libpq resuelve también parámetros de consulta de DATABASE_URL. Comparar
    # solo el path permitiría eludir la guarda con ?dbname=incidentops_eval.
    try:
        config = conninfo_to_dict(raw_operative)
        port = int(config.get("port") or DEFAULT_POSTGRES_PORT)
    except (ValueError, psycopg.ProgrammingError) as exc:
        raise ValueError("DATABASE_URL no es una conexión PostgreSQL válida") from exc
    return (
        _normalize_host(config.get("host") or ""), port,
        config.get("dbname") or "",
    )


def resolve_eval_database_url(raw_url: str | None = None) -> str:
    """Valida y devuelve ``EVAL_DATABASE_URL`` sin permitir colisiones.

    Reglas de seguridad:
    - esquema PostgreSQL obligatorio;
    - la base debe terminar en ``_eval``;
    - sin query string ni fragmento;
    - identidad host/puerto/base distinta de ``DATABASE_URL``.
    """

    candidate = raw_url if raw_url is not None else os.getenv(EVAL_DATABASE_ENV, "")
    candidate = candidate.strip()
    if not candidate:
        raise ValueError(f"{EVAL_DATABASE_ENV} no puede estar vacía")

    eval_identity = _parse_eval_url(candidate)
    operative_identity = _operative_identity()
    if operative_identity is not None and eval_identity == operative_identity:
        raise ValueError(
            "EVAL_DATABASE_URL apunta a la misma base que DATABASE_URL; "
            "use el contenedor aislado db-eval"
        )
    return candidate


def _table_exists(conn: Any, table: str) -> bool:
    row = conn.execute(
        "SELECT to_regclass(%s) AS table_name", (f"public.{table}",)
    ).fetchone()
    if row is None:
        return False
    if isinstance(row, dict):
        return row.get("table_name") is not None
    return row[0] is not None


def reset_eval_tables(
    eval_dsn: str, *, connect_func: Callable[..., Any] | None = None
) -> list[str]:
    """Trunca solo ``incident_embeddings`` e ``incidents`` si existen.

    La URL se valida antes de conectar y se revalida inmediatamente antes de
    truncar. No se usa ``CASCADE`` para no alcanzar tablas ajenas a la eval.
    """

    validated_dsn = resolve_eval_database_url(eval_dsn)
    connector = connect_func or psycopg.connect
    truncated: list[str] = []

    with connector(validated_dsn, row_factory=dict_row, connect_timeout=3) as conn:
        # Revalidación obligatoria justo antes de cualquier TRUNCATE.
        resolve_eval_database_url(validated_dsn)
        for table in EVAL_TABLES:
            if _table_exists(conn, table):
                conn.execute(f"TRUNCATE TABLE {table}")
                truncated.append(table)
    return truncated


def load_seed_corpus(sample_path: str | Path | None = None) -> list[dict[str, Any]]:
    """Carga exactamente los 8 incidentes base, excluyendo 1006 y 1008."""

    path = Path(sample_path) if sample_path is not None else SAMPLE_PATH
    raw = json.loads(path.read_text(encoding="utf-8"))
    by_id = {item["id"]: item for item in raw}

    missing = [incident_id for incident_id in SEED_INCIDENT_IDS if incident_id not in by_id]
    if missing:
        raise ValueError(f"Faltan incidentes en el corpus semilla: {missing}")

    corpus: list[dict[str, Any]] = []
    for incident_id in SEED_INCIDENT_IDS:
        source = by_id[incident_id]
        metadata = CANONICAL_SEED_METADATA[incident_id]
        corpus.append(
            {
                "incident_id": incident_id,
                "title": metadata["title"],
                "component": metadata["component"],
                "severity": metadata["severity"],
                "recommended_team": metadata["recommended_team"],
                "duplicate_group_key": normalize_eval_duplicate_group_key(
                    metadata["duplicate_group_key"]
                ),
                "status": "OPEN",
                "created_at": datetime.fromisoformat(source["created_at"]),
                "raw_text": source["raw_text"],
            }
        )
    return corpus


def seed_eval_corpus(
    repository: Any,
    semantic_store: Any | None = None,
    sample_path: str | Path | None = None,
) -> list[str]:
    """Persiste los 8 incidentes en la base aislada y los indexa si hay store."""

    seeded_ids: list[str] = []
    for item in load_seed_corpus(sample_path):
        incident = Incident(
            incident_id=item["incident_id"],
            title=item["title"],
            component=item["component"],
            severity=item["severity"],
            status=item["status"],
            created_at=item["created_at"],
            recommended_team=item["recommended_team"],
            duplicate_group_key=item["duplicate_group_key"],
        )
        repository.save_incident(incident)
        if semantic_store is not None:
            semantic_store.index_incident(
                incident.incident_id,
                incident.title,
                item["raw_text"],
                incident.component,
                incident.status,
            )
        seeded_ids.append(incident.incident_id)
    return seeded_ids


def _require_gemini_api_key() -> None:
    if not os.getenv(GEMINI_API_KEY_ENV, "").strip():
        raise ValueError(
            f"{GEMINI_API_KEY_ENV} es obligatoria para embeddings e inferencia "
            "durante la evaluación"
        )


def prepare_eval_environment() -> EvalEnvironment:
    """Valida la clave antes de resetear, aísla la BD y siembra el corpus."""

    # La clave se valida primero: un fallo de credenciales no debe borrar tablas.
    _require_gemini_api_key()
    eval_dsn = resolve_eval_database_url()
    reset_eval_tables(eval_dsn)

    repository = create_repository(eval_dsn)
    semantic_store = PgVectorIncidentSemanticStore(dsn=eval_dsn)
    incident_ids = seed_eval_corpus(repository, semantic_store)
    return EvalEnvironment(
        database_url=eval_dsn,
        repository=repository,
        semantic_store=semantic_store,
        incident_ids=incident_ids,
    )


def main() -> None:
    environment = prepare_eval_environment()
    print(
        "Corpus de evaluación sembrado en db-eval "
        f"({len(environment.incident_ids)} incidentes): "
        + ", ".join(environment.incident_ids)
    )


if __name__ == "__main__":
    main()
