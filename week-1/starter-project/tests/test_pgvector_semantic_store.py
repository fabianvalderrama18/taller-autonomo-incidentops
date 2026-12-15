"""Pruebas aisladas del almacén semántico pgvector sin BD ni red reales."""

import pytest
from pgvector import Vector

from src.adapters.outbound import pgvector_semantic_store as modulo
from src.adapters.outbound.pgvector_semantic_store import (
    EMBEDDING_DIMENSION,
    PgVectorIncidentSemanticStore,
)
from src.application.ports import IncidentSemanticSearchPort
from src.domain.models import SimilarIncidentMatch

DSN = "postgresql://incidentops:incidentops@localhost:5432/incidentops"


class EmbeddingsFalsos:
    """Proveedor determinista para no contactar a Gemini."""

    def __init__(self) -> None:
        self.textos: list[str] = []

    def embed_query(self, text: str) -> list[float]:
        self.textos.append(text)
        return [0.01] * EMBEDDING_DIMENSION


class ConexionFalsa:
    """Registra SQL y eventos para comprobar el orden crítico de inicialización."""

    def __init__(self, filas=()) -> None:
        self.eventos: list[tuple] = []
        self.sentencias: list[tuple[str, tuple | None]] = []
        self.filas = filas

    def execute(self, sql, parametros=None):
        self.eventos.append(("execute", " ".join(sql.split())))
        self.sentencias.append((sql, parametros))
        return self

    def commit(self) -> None:
        self.eventos.append(("commit",))

    def fetchall(self):
        return self.filas

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> bool:
        self.eventos.append(("exit",))
        return False


@pytest.fixture
def conexion(monkeypatch):
    falsa = ConexionFalsa()
    monkeypatch.setattr(modulo.psycopg, "connect", lambda *args, **kwargs: falsa)
    monkeypatch.setattr(
        modulo,
        "register_vector",
        lambda conn: conn.eventos.append(("register_vector",)),
    )
    return falsa


def test_orden_de_inicializacion_y_esquema_pgvector(conexion):
    """La extensión se confirma antes de registrar el tipo vector y crear la tabla."""
    almacen = PgVectorIncidentSemanticStore(DSN, embeddings=EmbeddingsFalsos())

    almacen.index_incident("INC-1", "Pago caído", "HTTP 502", "payments-gateway", "OPEN")

    sql = [evento[1] for evento in conexion.eventos if evento[0] == "execute"]
    tipos = [evento[0] for evento in conexion.eventos if evento[0] != "execute"]
    assert sql[0] == "CREATE EXTENSION IF NOT EXISTS vector;"
    assert tipos[0] == "commit"
    assert tipos[1] == "register_vector"
    assert any("CREATE TABLE IF NOT EXISTS incident_embeddings" in sentencia for sentencia in sql)
    assert any(f"vector({EMBEDDING_DIMENSION}) NOT NULL" in sentencia for sentencia in sql)
    assert any(
        "USING hnsw (embedding vector_cosine_ops)" in sentencia for sentencia in sql
    )
    assert isinstance(almacen, IncidentSemanticSearchPort)


def test_index_incident_vectoriza_titulo_y_texto_y_hace_upsert(conexion):
    """El índice guarda un vector de 768 dimensiones con clave primaria por incidente."""
    proveedor = EmbeddingsFalsos()
    almacen = PgVectorIncidentSemanticStore(DSN, embeddings=proveedor)

    almacen.index_incident("INC-1", "Pago caído", "HTTP 502", "payments-gateway", "OPEN")

    assert proveedor.textos == ["Pago caído\nHTTP 502"]
    sentencias = [sql for sql, _ in conexion.sentencias if sql.strip().startswith("INSERT")]
    assert len(sentencias) == 1
    assert "ON CONFLICT (incident_id) DO UPDATE" in sentencias[0]
    parametros = [
        parametros for sql, parametros in conexion.sentencias if sql.strip().startswith("INSERT")
    ][0]
    assert parametros[:5] == ("INC-1", "Pago caído", "HTTP 502", "payments-gateway", "OPEN")
    assert isinstance(parametros[5], Vector)


def test_search_similar_aplica_coseno_filtros_y_limite(conexion):
    """La búsqueda usa distancia coseno, estado abierto, exclusión y umbral."""
    filas = [
        {
            "incident_id": "INC-9",
            "title": "Pago caído",
            "component": "payments-gateway",
            "status": "OPEN",
            "snippet": "HTTP 502",
            "similarity_score": 0.91,
        }
    ]
    conexion.filas = filas
    proveedor = EmbeddingsFalsos()
    almacen = PgVectorIncidentSemanticStore(DSN, embeddings=proveedor)

    resultado = almacen.search_similar(
        "no puedo pagar",
        limit=3,
        only_open=True,
        exclude_incident_id="INC-1",
        min_similarity=0.6,
    )

    assert resultado == [
        SimilarIncidentMatch(
            "INC-9", "Pago caído", "payments-gateway", "OPEN", 0.91, "HTTP 502"
        )
    ]
    assert proveedor.textos == ["no puedo pagar"]
    sql = next(
        sql for sql, _ in conexion.sentencias if sql.strip().startswith("SELECT")
    )
    for esperado in (
        "1 - (embedding <=> %s::vector) AS similarity_score",
        "status IN ('OPEN','IN_PROGRESS','ESCALATION_REQUIRED')",
        "incident_id <> %s",
        "ORDER BY embedding <=> %s::vector",
        "LIMIT %s",
    ):
        assert esperado in sql
    parametros = next(
        parametros for sql, parametros in conexion.sentencias if sql.strip().startswith("SELECT")
    )
    assert parametros[0] == 300
    assert isinstance(parametros[1], Vector)
    assert isinstance(parametros[2], Vector)
    assert parametros[3:7] == (0.6, True, "INC-1", "INC-1")
    assert isinstance(parametros[7], Vector)
    assert parametros[8] == 3


def test_search_similar_puede_incluir_incidentes_resueltos(conexion):
    """Cuando only_open es falso no se añade el filtro de estados abiertos."""
    conexion.filas = []
    almacen = PgVectorIncidentSemanticStore(DSN, embeddings=EmbeddingsFalsos())

    assert almacen.search_similar("consulta", only_open=False) == []
    sql = next(
        sql for sql, _ in conexion.sentencias if sql.strip().startswith("SELECT")
    )
    assert "NOT %s OR status IN" in sql
    parametros = next(params for query, params in conexion.sentencias
                      if query.strip().startswith("SELECT"))
    assert parametros[4] is False
    assert parametros[5:7] == (None, None)


def test_embeddings_por_defecto_usa_las_variables_gemini(monkeypatch):
    """Sin proveedor inyectado se configura el modelo y la dimensionalidad pedidos."""
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")
    monkeypatch.setenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")
    capturado = {}

    class GoogleFalso:
        def __init__(self, **kwargs):
            capturado.update(kwargs)

    monkeypatch.setattr(modulo, "GoogleGenerativeAIEmbeddings", GoogleFalso)
    PgVectorIncidentSemanticStore(DSN)

    assert capturado == {
        "model": "gemini-embedding-001",
        "api_key": "clave-de-prueba",
        "output_dimensionality": 768,
    }


def test_embeddings_por_defecto_exigen_clave(monkeypatch):
    """La ausencia de GEMINI_API_KEY se informa antes de abrir conexión o red."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        PgVectorIncidentSemanticStore(DSN)


@pytest.mark.parametrize(
    ("kwargs", "mensaje"),
    [
        ({"limit": 0}, "limit"),
        ({"min_similarity": 1.1}, "min_similarity"),
    ],
)
def test_search_valida_entradas(monkeypatch, kwargs, mensaje):
    """Los límites inválidos se rechazan sin invocar embeddings ni BD."""
    proveedor = EmbeddingsFalsos()
    almacen = PgVectorIncidentSemanticStore(DSN, embeddings=proveedor)
    monkeypatch.setattr(modulo.psycopg, "connect", lambda *a, **k: pytest.fail("conectó"))

    with pytest.raises(ValueError, match=mensaje):
        almacen.search_similar("consulta", **kwargs)
    assert proveedor.textos == []
