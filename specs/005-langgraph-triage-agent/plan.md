# Implementation Plan: Triaje agéntico con respaldo determinista

**Branch**: `005-langgraph-triage-agent` | **Date**: 2026-12-01 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/005-langgraph-triage-agent/spec.md`

**Note**: este plan documenta una revisión de cierre del desarrollo H005 ya existente. Se
registra el 2026-12-01 y no atribuye estas ejecuciones a fechas anteriores. Los hitos
cerrados y sus evidencias no se reescriben.

## Summary

H005 permite que el triaje directo y el registro comprendan reportes parafraseados
consultando el historial de incidentes, y que respondan con una clasificación determinista
cuando la inferencia no está disponible. `TriageResult` incorpora de forma aditiva
`strategy` (por defecto `heuristic`) y `similar_incident_ids` (tupla vacía por defecto).
El dominio conserva las reglas y la validación pura; `IncidentService` depende de
`TriageClassifierPort`; `LangGraphTriageAgent` vive en `src/adapters/outbound/` y compila un
`StateGraph` con los nodos `retrieve_similar_incidents`, `reason_triage` y
`fallback_rule_based`. REST, CLI y MCP comparten la composición de `factory.py`, y la
recuperación de antecedentes se limita a tres, abiertos o resueltos, con similitud mínima
0.45 y exclusión del propio identificador. Las pruebas de aceptación se ejecutan offline con
dobles de almacenamiento y modelo.

## Technical Context

**Language/Version**: Python >= 3.11 (`requires-python` en `pyproject.toml`; entorno
gestionado con `uv` y `uv.lock`).

**Primary Dependencies**: FastAPI + Pydantic v2 (REST), Typer (CLI), `uvicorn` (servidor),
`mcp[cli]` (adaptador primario MCP), `langgraph` y `langchain-google-genai` (inferencia solo
en outbound), `pgvector` y `psycopg[binary]` (búsqueda semántica y persistencia PostgreSQL),
`sqlite3` estándar (persistencia SQLite), `tzdata`; pytest + httpx + Ruff en desarrollo.
`tiktoken` sigue reservado a la auditoría de contexto.

**Storage**: SQLite3 estándar o PostgreSQL sin ORM según `DATABASE_URL`, resuelta solo en
`src/adapters/outbound/factory.py` con default `sqlite:///:memory:` (ADR-006). El historial
semántico usa el índice vectorial de pgvector cuando hay URL PostgreSQL y credenciales; su
ausencia no bloquea el triaje.

**Testing**: `uv run pytest -v` con `TestClient`, `CliRunner` y llamadas directas a las
herramientas MCP; cinco funciones `test_bdd_*` mapeadas 1:1 a las historias de la spec
(`tests/test_spec_005_triage_agent.py`), más pruebas de contrato de recuperación,
independencia del identificador, salida inválida, espera acotada y composición. Fronteras
con `uv run ruff check src/`. Los escenarios usan dobles sin red ni Docker.

**Target Platform**: servicio HTTP, terminal y servidor MCP por stdio sobre el mismo
hexágono; contenedores y PostgreSQL ya verificados en H003/H004.

**Project Type**: web-service + CLI + MCP sobre Arquitectura Hexagonal
(`domain` → `application` → `adapters`).

**Performance Goals**: responder el triaje con respaldo en menos de 10 s por etapa cuando el
proveedor no responde; acotar la concurrencia externa a 8 trabajadores; recuperar como
máximo 3 antecedentes por consulta.

**Constraints**: dominio y aplicación sin SDK de inferencia; Pydantic solo en outbound para
la salida estructurada del proveedor; identificador sin influencia en la clasificación;
entradas vacías rechazadas antes de clasificar o almacenar; claves y equipos canónicos del
dominio; SLA, registro y duplicados sin cambios funcionales; sin playbooks externos; sin
`# noqa` para eludir fronteras; documentación y evidencias en español.

**Scale/Scope**: cinco historias de aceptación, tres canales (REST, CLI, MCP), un proveedor
de inferencia sustituible y hasta tres referencias por triaje. La validación con Gemini real
se realizó como batería de integración separada el 2026-12-01; véase TRIAGE_AGENT_LOG.md.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principio / restricción | Gate verificable | Estado |
| --- | --- | --- |
| I. Núcleo determinista único | `RuleBasedTriageClassifier` y `valid_triage` en `src/domain/`; reglas de SLA y clave canónica intactas; `incident_id` no influye | PASS |
| II. Arquitectura Hexagonal estricta | `TriageClassifierPort` en `src/application/ports.py`; agente en `src/adapters/outbound/`; inbound usa `factory`; dominio sin imports de aplicación/adaptadores | PASS |
| III. Paridad de adaptadores primarios | REST, CLI y MCP invocan los mismos casos de uso de `IncidentService`; misma estructura observable | PASS |
| IV. Gobernanza tecnológica | Dependencias añadidas solo para outbound; `uv.lock` como fuente de verdad; sin ORM | PASS (ADR-007) |
| V. Verificación obligatoria | Ruff jerárquico con SDK de inferencia prohibidos en dominio/aplicación; cinco BDD ↔ cinco `test_bdd_*`; suite offline | PASS |
| VI. Clasificación asistida con respaldo | Agente propone, aplicación valida, reglas como línea base y fallback; memoria acotada a 3 referencias con similitud 0.45 | PASS |
| Preservación de evidencias | Hitos, evidencias y bitácoras anteriores se conservan sin reescritura | PASS |

**Resultado del gate**: no hay violaciones. ADR-007 (Aceptado, copia de entrega en la ruta
ADR-005) autoriza la inferencia en outbound detrás del puerto y establece el respaldo
determinista; el ADR-005 de ciclo de vida y tiempo y el ADR-006 de persistencia siguen
vigentes para sus contratos.

### Re-evaluación tras Fase 1

| Principio | Estado post-diseño | Evidencia en el diseño |
| --- | --- | --- |
| I | PASS | `TriageResult` y `valid_triage` permanecen en dominio; el agente devuelve entidades de dominio (`data-model.md`) |
| II | PASS | Puerto estructural y adaptador sustituible; `contracts/triage-classifier-port.md` |
| III | PASS | Contratos REST, CLI y MCP con los mismos campos y errores (`contracts/`) |
| IV | PASS | SDK de inferencia solo en outbound; Ruff por capa lo verifica |
| V | PASS | Cinco historias ↔ cinco `test_bdd_*`; suite offline y evidencia separada de la prueba real |
| VI | PASS | Retrieval máx. 3, `only_open=False`, similitud 0.45, exclusión propia y fallback ante error/vacío |

## Project Structure

### Documentation (this feature)

```text
specs/005-langgraph-triage-agent/
├── spec.md              # fuente de aceptación revisada
├── plan.md              # este archivo
├── research.md          # Fase 0: decisiones técnicas
├── data-model.md        # Fase 1: entidades y validaciones
├── quickstart.md        # Fase 1: validación ejecutable
├── contracts/
│   ├── triage-api.md
│   ├── create-api.md
│   ├── triage-cli.md
│   ├── mcp-tools.md
│   └── triage-classifier-port.md
├── checklists/
│   └── requirements.md
├── analysis.md          # revisión de consistencia
└── tasks.md             # Fase 2
```

### Source Code (repository root)

```text
src/
├── domain/
│   ├── models.py                 # TriageResult, SimilarIncidentMatch
│   ├── triage_rules.py           # reglas canónicas y EXPECTED de verificación
│   └── triage_classifier.py      # RuleBasedTriageClassifier y valid_triage
├── application/
│   ├── ports.py                  # TriageClassifierPort, IncidentSemanticSearchPort
│   └── services.py               # triaje, registro y validación de propuestas
└── adapters/
    ├── inbound/
    │   ├── api/                  # REST (app.py, schemas.py)
    │   ├── cli.py                # Typer
    │   └── mcp_server.py         # herramientas MCP
    └── outbound/
        ├── factory.py            # composición compartida
        ├── langgraph_triage_agent.py
        └── pgvector_semantic_store.py

tests/
├── test_spec_005_triage_agent.py # cinco BDD + contratos del agente
└── ...                           # regresiones de hitos anteriores
```

**Structure Decision**: se mantiene el hexágono único existente. El dominio no conoce el
puerto ni los SDK; la aplicación orquesta y valida; los adaptadores primarios delegan en los
casos de uso y el adaptador secundario implementa inferencia y recuperación.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
| --- | --- | --- |
| Dos implementaciones del clasificador (reglas y agente) | ADR-007 busca comprensión de paráfrasis sin perder disponibilidad ni pureza del dominio | Reemplazar las reglas por el SDK en dominio acoplaría el núcleo a red, credenciales y proveedor, y rompería ADR-003 y las fronteras estáticas |
| Dependencias de inferencia y vectoriales | La recuperación semántica y la propuesta estructurada requieren SDK especializados | Implementar embeddings y clientes propios añade superficie, mantenimiento y riesgo sin beneficio para el hito |
| Watchdog con trabajadores acotados | Los SDK externos pueden no cancelar una llamada al agotarse el tiempo | Esperar indefinidamente rompería la promesa de respuesta determinista |
