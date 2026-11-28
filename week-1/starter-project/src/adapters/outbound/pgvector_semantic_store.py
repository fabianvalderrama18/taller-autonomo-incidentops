"""Búsqueda semántica de incidentes con PostgreSQL + pgvector (ADR-006, ADR-007)."""

import os
from typing import Any, Protocol

import psycopg
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from pgvector import Vector
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row

from src.domain.models import IncidentStatus, SimilarIncidentMatch

EMBEDDING_DIMENSION = 768
SNIPPET_LENGTH = 300
OPEN_STATUSES = "('OPEN','IN_PROGRESS','ESCALATION_REQUIRED')"


class EmbeddingsProvider(Protocol):
    """Contrato mínimo que necesita el adaptador para vectorizar texto."""

    def embed_query(self, text: str) -> list[float]: ...


class PgVectorIncidentSemanticStore:
    """Índice vectorial sustituible; la clase no hereda del puerto por conformidad estructural."""

    def __init__(self, dsn: str, embeddings: EmbeddingsProvider | None = None) -> None:
        self.dsn = dsn
        self.embeddings = embeddings or self._default_embeddings()

    @staticmethod
    def _default_embeddings() -> EmbeddingsProvider:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY es obligatoria para crear embeddings con Gemini")
        model = os.getenv("GEMINI_EMBEDDING_MODEL") or "gemini-embedding-001"
        return GoogleGenerativeAIEmbeddings(
            model=model,
            api_key=api_key,
            output_dimensionality=EMBEDDING_DIMENSION,
        )

    def _embed(self, text: str) -> Vector:
        values = self.embeddings.embed_query(text)
        if len(values) != EMBEDDING_DIMENSION:
            raise ValueError(
                f"El proveedor devolvió {len(values)} dimensiones; se esperaban {EMBEDDING_DIMENSION}"
            )
        return Vector(values)

    def _connect(self):
        return psycopg.connect(self.dsn, row_factory=dict_row, connect_timeout=3)

    @staticmethod
    def _ensure_schema(conn: Any) -> None:
        """La extensión debe confirmarse antes de registrar el adaptador ``vector``."""
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector;")
        conn.commit()
        register_vector(conn)
        conn.execute(
            f"""CREATE TABLE IF NOT EXISTS incident_embeddings (
                incident_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                raw_text TEXT NOT NULL,
                component TEXT NOT NULL,
                status TEXT NOT NULL,
                embedding vector({EMBEDDING_DIMENSION}) NOT NULL)"""
        )
        conn.execute(
            """CREATE INDEX IF NOT EXISTS idx_incident_embeddings_cosine_hnsw
               ON incident_embeddings USING hnsw (embedding vector_cosine_ops)"""
        )

    def index_incident(
        self,
        incident_id: str,
        title: str,
        raw_text: str,
        component: str,
        status: IncidentStatus,
    ) -> None:
        """Vectoriza título y texto, y guarda o actualiza el incidente en el índice."""
        vector = self._embed(f"{title}\n{raw_text}")
        with self._connect() as conn:
            self._ensure_schema(conn)
            conn.execute(
                """INSERT INTO incident_embeddings
                   (incident_id, title, raw_text, component, status, embedding)
                   VALUES (%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (incident_id) DO UPDATE SET
                       title=excluded.title, raw_text=excluded.raw_text,
                       component=excluded.component, status=excluded.status,
                       embedding=excluded.embedding""",
                (incident_id, title, raw_text, component, status, vector),
            )

    def search_similar(
        self,
        query_text: str,
        limit: int = 5,
        only_open: bool = True,
        exclude_incident_id: str | None = None,
        min_similarity: float = 0.45,
    ) -> list[SimilarIncidentMatch]:
        """Devuelve coincidencias por distancia coseno, de mayor a menor similitud."""
        if limit < 1:
            raise ValueError("limit debe ser mayor que cero")
        if not -1.0 <= min_similarity <= 1.0:
            raise ValueError("min_similarity debe estar entre -1 y 1")

        vector = self._embed(query_text)
        conditions = ["1 - (embedding <=> %s::vector) >= %s"]
        parametros: list[Any] = [vector, vector, min_similarity]
        if only_open:
            conditions.append(f"status IN {OPEN_STATUSES}")
        if exclude_incident_id is not None:
            conditions.append("incident_id <> %s")
            parametros.append(exclude_incident_id)

        sql = f"""SELECT incident_id, title, component, status,
                        LEFT(raw_text, {SNIPPET_LENGTH}) AS snippet,
                        1 - (embedding <=> %s::vector) AS similarity_score
                 FROM incident_embeddings
                 WHERE {' AND '.join(conditions)}
                 ORDER BY embedding <=> %s::vector
                 LIMIT %s"""
        parametros.extend([vector, limit])

        with self._connect() as conn:
            self._ensure_schema(conn)
            rows = conn.execute(sql, tuple(parametros)).fetchall()
        return [SimilarIncidentMatch(**dict(row)) for row in rows]
