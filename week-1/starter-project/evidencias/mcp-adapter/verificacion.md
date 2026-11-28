# Verificación real del adaptador primario MCP

Fecha: 2026-11-28. Punto de ejecución: `/Users/alvaro/Documents/week-1/starter-project`. Entorno: Python 3.15.0, `mcp==2.3.0` (SDK oficial v2), `uv.lock` actualizado. Todo el trabajo se trasladó a esta carpeta y la raíz `/Users/alvaro/Documents` quedó restaurada a su estado anterior.

Nota de alcance: este registro corresponde al adaptador primario MCP añadido en esta entrega. El H005 de `docs/ROADMAP.md` es el triaje agéntico con respaldo determinista de ADR-007 y no ha sido implementado en `src/`.

## Comandos ejecutados y resultados observados

```text
$ uv add "mcp[cli]>=2"
+ mcp==2.3.0 (+ mcp-types, anyio, jsonschema, sse-starlette, etc.)
```

`requires-python` se elevó a `>=3.11` porque el SDK v2 exige esa versión mínima.

```text
$ uv run pytest tests/test_spec_mcp_adapter.py -v
9 passed

$ uv run pytest tests/test_mcp_server.py -v
2 passed
```

Los nueve casos del primer archivo son ocho escenarios BDD del spec del adaptador MCP y una comprobación de que las cinco docstrings expuestas al modelo contienen funcionamiento, argumentos, salida y errores. Los dos del segundo son la prueba unitaria inicial encadenando las cinco funciones con `sqlite:///:memory:` y la comprobación estática de ausencia de `print(`/`sys.stdout` en el módulo.

La construcción del servicio con repositorio quedó centralizada en `create_incident_service()` dentro de `src/adapters/outbound/factory.py`; el adaptador solo la invoca y la cachea.

```text
$ uv run ruff check src/
All checks passed!
```

Incluye las nuevas prohibiciones de `pgvector`, `langchain`, `langgraph` y `google.genai` en `src/adapters/inbound/ruff.toml`, además de las ya vigentes sobre drivers y repositorios concretos.

```text
$ uv sync --frozen
Instalados mcp==2.3.0 y dependencias en el entorno de esta carpeta

$ uv run ruff check src/
All checks passed!

$ uv run pytest -v
73 passed, 94 subtests passed
```

Estas tres comprobaciones se repitieron dentro de `/Users/alvaro/Documents/week-1/starter-project` después de trasladar todo. La ejecución anterior en la raíz dio 71 passed antes de añadir la prueba unitaria en memoria; la cifra vigente en la carpeta de entrega es 73. Sin regresiones en los hitos 001 a 004 ni en las demos heredadas.

```text
$ uv lock --check
Resolved 57 packages

$ uv run python -m src.adapters.inbound.mcp_server < /dev/null > /tmp/mcp_stdout.txt 2>/tmp/mcp_stderr.txt
stdout_bytes=0
stderr_bytes=0
```

El arranque real por `stdio` no escribió nada en `stdout` antes de cerrar stdin, de modo que el cable del protocolo queda limpio.

## Comprobación de errores observada con el cliente in-memory del SDK

- `triage_incident(incident_id="", raw_text="reporte")` devolvió `is_error=True` con el texto `incident_id no puede estar vacío`; el diagnóstico apareció en el log de stderr y no en stdout.
- `evaluate_incident_sla` con identificador ausente devolvió `is_error=True` y el mensaje de ausencia; con fecha anterior a la creación devolvió el mensaje de entrada inválida.
- `check_health` con una ruta SQLite inalcanzable devolvió `{"status": "error", "database": "unavailable"}` y registró la excepción en stderr sin exponerla al modelo.

## Descubrimiento del servidor en OpenCode

El `opencode.json` inicial declaraba el servidor como `mcp.incidentops`, una forma marcada como obsoleta en el esquema V2. Se migró a `mcp.servers.incidentops` con `type`, `command`, `cwd`, `environment` y `enabled`. Además, la sesión estaba abierta con `/Users/alvaro/Documents` como workspace, por lo que no cargaba el `opencode.json` anidado. Tras mover la sesión a `/Users/alvaro/Documents/week-1/starter-project`, el catálogo de herramientas expuso los cinco `tools.incidentops.*` sin reiniciar.

Comprobación real dentro de la sesión ya ubicada en la carpeta de entrega:

```text
tools.incidentops.check_health()
→ {"status": "ok", "database": "connected"}

tools.incidentops.triage_incident(
    incident_id="INC-MCP-1",
    raw_text="La pasarela de pagos devuelve HTTP 502 en todas las transacciones",
)
→ severity="P0", component="payments-gateway",
  duplicate_group_key="payments-gateway:payment_http_502"
```

No se pudo ejecutar `opencode mcp list` desde la terminal de esta sesión porque el binario `opencode` no está en el `PATH`; la verificación se hizo con el catálogo vivo de herramientas de la propia sesión.

## Configuración de entorno local (.env / OpenCode)

Se crearon `.env.example` (versionable, sin claves reales) y `.env` (ignorado) con `DATABASE_URL`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_EMBEDDING_MODEL` y `POSTGRES_PASSWORD=incidentops`. Esta última variable se añadió para que `docker-compose.yml` use la misma contraseña que la `DATABASE_URL` entregada, porque su valor por defecto era `incidentops-local`.

`.gitignore` ya contenía `.env`, `.env.*` y `*.db`; se añadió `!.env.example` para que la plantilla no quede ignorada por `.env.*`. Comprobación real:

```text
$ git check-ignore -q .env.example; echo $?
1                      # no ignorado

$ git check-ignore -q .env; echo $?
0                      # ignorado

$ git check-ignore -q incidentops_dev.db; echo $?
0                      # ignorado

$ uv run python -m json.tool opencode.json >/dev/null && echo JSON_OK
JSON_OK
```

El bloque `environment` de `opencode.json` quedó con interpolación, sin valores literales:

```json
"environment": {
  "DATABASE_URL": "{env:DATABASE_URL}",
  "GEMINI_API_KEY": "{env:GEMINI_API_KEY}",
  "GEMINI_MODEL": "{env:GEMINI_MODEL}",
  "GEMINI_EMBEDDING_MODEL": "{env:GEMINI_EMBEDDING_MODEL}"
}
```

La carga en una terminal nueva se comprobó con:

```text
$ set -a; source .env; set +a; env | grep -E '^(DATABASE_URL|GEMINI_)'
DATABASE_URL=postgresql://incidentops:incidentops@localhost:5432/incidentops
GEMINI_API_KEY=tu_api_key_de_google_ai_studio
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_EMBEDDING_MODEL=gemini-embedding-001
```

Estado observable después de cambiar `opencode.json`:

```text
tools.incidentops.check_health()
→ {"status": "error", "database": "unavailable"}
```

La causa es que la sesión de OpenCode ya estaba iniciada antes de exportar las variables: la documentación V2 indica que una variable no definida se sustituye por cadena vacía, y `factory.py` rechaza una `DATABASE_URL` vacía. Para que el servidor MCP use PostgreSQL hay que reiniciar OpenCode desde una terminal con `set -a; source .env; set +a` y con el contenedor `db` arrancado (`docker compose up -d db`). No se reinició OpenCode ni se levantó Docker durante esta comprobación.

También se actualizó `docker-compose.yml`: la imagen de `db` pasó de `postgres:16-alpine` a `pgvector/pgvector:pg16`, se publicó `5432:5432` para que la API en contenedor y el MCP local usen el mismo PostgreSQL, y el servicio `api` recibe `GEMINI_API_KEY`, `GEMINI_MODEL` y `GEMINI_EMBEDDING_MODEL` desde `.env`. Verificación real con el entorno cargado:

```text
$ set -a; source .env; set +a; docker compose config -q && echo COMPOSE_OK
COMPOSE_OK

$ docker compose config | sed -n '/^  db:/,/^  api:/p'
...
image: pgvector/pgvector:pg16
ports:
  - mode: ingress
    target: 5432
    published: "5432"
    protocol: tcp

$ docker compose config | grep -E 'GEMINI_|DATABASE_URL'
DATABASE_URL: postgresql://incidentops:incidentops@db:5432/incidentops
GEMINI_API_KEY: tu_api_key_de_google_ai_studio
GEMINI_EMBEDDING_MODEL: gemini-embedding-001
GEMINI_MODEL: gemini-3.5-flash-lite
```

## Contratos semánticos y almacén pgvector (ADR-007)

Se añadieron los modelos puros `SimilarIncidentMatch` y `DuplicateDetectionResult` en `src/domain/models.py`, los puertos `IncidentSemanticSearchPort` y `DuplicateDetectorPort` en `src/application/ports.py`, y la implementación outbound `PgVectorIncidentSemanticStore` en `src/adapters/outbound/pgvector_semantic_store.py`. El orden crítico de inicialización es: `CREATE EXTENSION IF NOT EXISTS vector;` → `commit()` → `register_vector(conn)` → tabla `incident_embeddings vector(768)` → índice HNSW `vector_cosine_ops`. La búsqueda usa `1 - (embedding <=> %s::vector)`, filtra `status IN ('OPEN','IN_PROGRESS','ESCALATION_REQUIRED')` cuando `only_open=True` y aplica `incident_id <> %s` cuando se exclude un identificador.

Verificación real (pruebas aisladas con proveedor de embeddings y conexión falsos, sin PostgreSQL ni Gemini reales):

```text
$ uv run pytest tests/test_contracts_semantic_duplicates.py -v
4 passed

$ uv run pytest tests/test_pgvector_semantic_store.py -v
8 passed

$ uv run pytest -q
85 passed, 94 subtests passed

$ uv run ruff check src/ tests/test_contracts_semantic_duplicates.py tests/test_pgvector_semantic_store.py tests/test_spec_004_runtime_health.py
All checks passed!

$ uv lock --check
Resolved 84 packages in 3ms
```

No se indexaron ni buscaron incidentes reales en pgvector: no se levantó el contenedor `db` ni se usó una clave Gemini real. Las pruebas comprueban el SQL, el orden de inicialización, los parámetros, los defaults del puerto y la conformidad estructural, pero no sustituyen una integración real.

## Detector de duplicados con LangGraph (ADR-007)

Se creó `src/adapters/outbound/langgraph_duplicate_detector.py`. `HeuristicDuplicateDetector` implementa el puerto con `IncidentRepositoryPort.find_open_duplicates(duplicate_group_key, exclude_incident_id=...)`. `LangGraphDuplicateDetector` compila un `StateGraph` con estado `TypedDict`, tres nodos (`retrieve_candidates`, `verify_duplicates`, `fallback_heuristic`) y un único enrutador condicional `route_after_retrieval`. La recuperación pide `search_similar(..., limit=5, only_open=True, exclude_incident_id=..., min_similarity=0.50)`. Sin candidatos termina en END con `strategy="semantic_short_circuit"` y cero llamadas al modelo. Con candidatos, `ChatGoogleGenerativeAI.with_structured_output(DuplicateVerdict)` valida cuáles son duplicados reales y descarta IDs fuera de la lista; ante error del store, excepción/timeout o ausencia de `GEMINI_API_KEY` se reutiliza el nodo de fallback con `strategy="heuristic_fallback"`. El modelo Pydantic `DuplicateVerdict` es interno del adaptador y su importación lleva `noqa: TID251` justificado, porque las reglas jerárquicas de Ruff prohíben Pydantic en persistencia.

Verificación real, sin PostgreSQL ni Gemini reales:

```text
$ uv run pytest tests/test_langgraph_duplicate_detector.py -v
10 passed

$ uv run pytest -q
95 passed, 94 subtests passed

$ uv run ruff check src/ tests/test_langgraph_duplicate_detector.py
All checks passed!

$ uv lock --check
Resolved 84 packages in 3ms
```

Las pruebas cubren estrategia de short circuit sin LLM, error del store semántico, veredicto estructurado con filtrado de IDs alucinados, excepción y timeout del modelo, ausencia de clave, construcción por defecto del modelo y forma del grafo (tres nodos, un solo origen de aristas condicionales). No se ejecutó una verificación real contra Gemini.

## Inyección en el servicio, factory y sexta herramienta MCP

`IncidentService.__init__` acepta ahora `semantic_store` y `duplicate_detector` opcionales. `create_incident` usa el detector inyectado cuando existe; si no, conserva literalmente `find_open_duplicates(clave, identificador)` de la Semana 2. Con store configurado indexa tras `save_incident` y, si `index_incident` falla, escribe un aviso en `sys.stderr` sin abortar el registro. El nuevo método `search_similar_incidents(query, limit=5, only_open=True)` valida `query` y `limit` y delega en el puerto semántico.

`create_incident_service()` compone `PostgresIncidentRepository` + `PgVectorIncidentSemanticStore` + `LangGraphDuplicateDetector` solo cuando `DATABASE_URL` apunta a PostgreSQL y existe `GEMINI_API_KEY`. Con SQLite o sin clave usa `HeuristicDuplicateDetector`, manteniendo el comportamiento determinista previo.

`src/adapters/inbound/mcp_server.py` añade la sexta herramienta `search_similar_incidents`, con docstring extensa sobre similitud coseno, argumentos `query`/`limit`/`only_open`, campos devueltos y errores. Sigue delegando en `IncidentService`; inbound no importa psycopg, pgvector ni SDK de agentes.

Verificación real, sin base ni Gemini reales:

```text
$ uv run pytest tests/test_semantic_service_and_mcp.py -v
8 passed

$ uv run pytest -q
103 passed, 94 subtests passed

$ uv run ruff check src/ tests/test_semantic_service_and_mcp.py
All checks passed!
```

Las pruebas nuevas comprueban las dos rutas de duplicados, la indexación posterior al guardado, el aviso en stderr ante fallo de cuota, las validaciones de búsqueda, las tres ramas de la factory y el registro/docstring de la herramienta MCP. La sesión de OpenCode en curso debe reiniciarse para cargar la sexta herramienta.

## No ejecutado

No se ejecutó `uv run mcp dev src/adapters/inbound/mcp_server.py`: requiere `npx` para el Inspector. La inspección de herramientas se realizó con el cliente in-memory del propio SDK sobre el objeto `mcp`.
