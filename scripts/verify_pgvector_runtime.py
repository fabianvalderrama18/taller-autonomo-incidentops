"""Comprueba pgvector real con vectores sintéticos; no demuestra inferencia Gemini."""

import os
from uuid import uuid4

import psycopg

from src.adapters.outbound.pgvector_semantic_store import PgVectorIncidentSemanticStore


class SyntheticEmbeddings:
    def embed_query(self, text):
        return [1.0] + [0.0] * 767


def main():
    dsn = os.environ["DATABASE_URL"]
    store = PgVectorIncidentSemanticStore(dsn, SyntheticEmbeddings())
    identifier = "VECTOR-PROBE-" + uuid4().hex[:8]
    try:
        store.index_incident(identifier, "Sonda vectorial", "Texto sintético", "reporting-api", "RESOLVED")
        result = store.search_similar("Sonda", limit=3, only_open=False, min_similarity=0.45)
        assert identifier in [r.incident_id for r in result]
        assert identifier not in [r.incident_id for r in store.search_similar("Sonda", only_open=True)]
        with psycopg.connect(dsn) as conn:
            version = conn.execute("SELECT extversion FROM pg_extension WHERE extname='vector'").fetchone()[0]
        print(f"pgvector {version}: vector(768), escritura, coseno y filtro abierto/resuelto OK.")
        print("Proveedor de embeddings sintético. No se invocó Gemini en esta comprobación.")
    finally:
        with psycopg.connect(dsn) as conn:
            conn.execute("DELETE FROM incident_embeddings WHERE incident_id=%s", (identifier,))


if __name__ == "__main__":
    main()
