# Tasks: Triaje agéntico con respaldo determinista

**Input**: Design documents from `specs/005-langgraph-triage-agent/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: incluidas porque la especificación exige cinco escenarios BDD trazables 1:1 y la
verificación offline es un requisito de aceptación.

**Organization**: tareas agrupadas por historia para conservar la trazabilidad y permitir
validación independiente. La revisión se registra el 2026-12-01 como cierre posterior; no
atribuye estas ejecuciones a fechas anteriores.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: puede ejecutarse en paralelo (archivos distintos, sin dependencias pendientes)
- **[Story]**: US1–US5 según `spec.md`
- Rutas exactas desde la raíz del repositorio

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Confirmar que la base del hito existe y que las dependencias son las aceptadas.

- [x] T001 Verificar `requires-python` y dependencias de H005 en `pyproject.toml` y `uv.lock` con `uv lock --check`
- [x] T002 [P] Confirmar las prohibiciones de SDK de inferencia en `src/domain/ruff.toml`, `src/application/ruff.toml` y `src/adapters/outbound/ruff.toml`
- [x] T003 [P] Confirmar que `specs/005-langgraph-triage-agent/` conserva spec, plan, research, data-model, contracts y quickstart sin crear otra carpeta de hito

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Contrato de dominio, puerto y composición que todas las historias necesitan.

**⚠️ CRITICAL**: ninguna historia puede validarse sin esta fase.

- [x] T004 Confirmar los campos aditivos de `TriageResult` en `src/domain/models.py` (`data-model.md` → `TriageResult.strategy`, `TriageResult.similar_incident_ids`)
- [x] T005 Declarar `TriageClassifierPort.classify(incident_id, raw_text)` en `src/application/ports.py` (`data-model.md` → `TriageResult.incident_id`; contrato `triage-classifier-port.md`)
- [x] T006 Confirmar `valid_triage` en `src/domain/triage_classifier.py`: severidad, equipo, componente, clave y justificación (`data-model.md` → `TriageResult.severity`, `TriageResult.component`, `TriageResult.recommended_team`, `TriageResult.duplicate_group_key`, `TriageResult.rationale`)
- [x] T007 Confirmar `RuleBasedTriageClassifier` en `src/domain/triage_classifier.py` como línea base y respaldo sin importar el puerto (`data-model.md` → `TriageResult.strategy`)
- [x] T008 Confirmar `TriageClassifierPort` inyectable en `src/application/services.py` (`data-model.md` → `TriageResult.similar_incident_ids`)
- [x] T009 [P] Confirmar `IncidentSemanticSearchPort.search_similar` en `src/application/ports.py` (`data-model.md` → `SimilarIncidentMatch.incident_id`)

**Checkpoint**: dominio puro, puerto estructural y servicio listo para recibir el adaptador.

---

## Phase 3: User Story 1 - Reporte parafraseado de caída de cobros (Priority: P1) 🎯 MVP

**Goal**: comprender un reporte parafraseado y proponer P0, `payments-gateway` y
`Backend-Core` con estrategia agéntica.

**Independent Test**: `uv run pytest -v tests/test_spec_005_triage_agent.py::test_bdd_reporte_parafraseado_de_caida_de_cobros`

### Tests for User Story 1

- [x] T010 [P] [US1] Verificar el escenario BDD de paráfrasis en `tests/test_spec_005_triage_agent.py::test_bdd_reporte_parafraseado_de_caida_de_cobros`

### Implementation for User Story 1

- [x] T011 [US1] Confirmar el `StateGraph` y el nodo `retrieve_similar_incidents` en `src/adapters/outbound/langgraph_triage_agent.py`
- [x] T012 [US1] Confirmar el nodo `reason_triage`, el modelo estructurado y la estrategia `langgraph_agent` en `src/adapters/outbound/langgraph_triage_agent.py` (`data-model.md` → `TriageResult.strategy`; contrato `TriageProposal.severity`, `TriageProposal.component`, `TriageProposal.recommended_team`, `TriageProposal.duplicate_group_key`, `TriageProposal.rationale`); comprobar que las instrucciones viven en el adaptador y no se cargan playbooks externos (FR-016)
- [x] T013 [US1] Confirmar la validación de la propuesta en `src/application/services.py` y el rechazo de valores fuera del dominio (`data-model.md` → `TriageResult.similar_incident_ids`)
- [x] T014 [US1] Confirmar que REST, CLI y MCP invocan `IncidentService.triage_incident` desde `src/adapters/outbound/factory.py` (`contracts/triage-api.md`, `contracts/triage-cli.md`, `contracts/mcp-tools.md`)

**Checkpoint**: la paráfrasis produce la clasificación esperada sin depender del historial.

---

## Phase 4: User Story 2 - Referencias históricas recuperadas (Priority: P2)

**Goal**: aportar hasta tres antecedentes abiertos o resueltos como contexto verificable.

**Independent Test**: `uv run pytest -v tests/test_spec_005_triage_agent.py::test_bdd_referencias_historicas_recuperadas tests/test_spec_005_triage_agent.py::test_retrieval_contract_and_id_independence`

### Tests for User Story 2

- [x] T015 [P] [US2] Verificar el escenario BDD de referencias en `tests/test_spec_005_triage_agent.py::test_bdd_referencias_historicas_recuperadas`
- [x] T016 [P] [US2] Verificar el contrato `limit=3`, `only_open=False`, `min_similarity=0.45` y exclusión del propio ID en `tests/test_spec_005_triage_agent.py::test_retrieval_contract_and_id_independence`

### Implementation for User Story 2

- [x] T017 [US2] Confirmar la consulta de recuperación y el recorte a tres referencias en `src/adapters/outbound/langgraph_triage_agent.py` (`data-model.md` → `SimilarIncidentMatch.similarity_score`, `SimilarIncidentMatch.status`)
- [x] T018 [US2] Confirmar que los IDs provienen del almacén y no del modelo en `src/adapters/outbound/langgraph_triage_agent.py` (`data-model.md` → `TriageResult.similar_incident_ids`)
- [x] T019 [US2] Confirmar que una búsqueda vacía o fallida produce referencias vacías sin abortar el triaje en `src/adapters/outbound/langgraph_triage_agent.py`

**Checkpoint**: el historial enriquece el contexto y nunca bloquea ni prueba duplicidad.

---

## Phase 5: User Story 3 - Continuidad ante indisponibilidad de inferencia (Priority: P1)

**Goal**: responder con reglas deterministas ante falta de clave, error, timeout o salida
inválida.

**Independent Test**: `uv run pytest -v tests/test_spec_005_triage_agent.py::test_bdd_continuidad_ante_indisponibilidad_de_inferencia tests/test_spec_005_triage_agent.py::test_invalid_model_output_falls_back tests/test_spec_005_triage_agent.py::test_blocking_provider_has_bounded_wait`

### Tests for User Story 3

- [x] T020 [P] [US3] Verificar el escenario BDD de fallback para `sin_clave`, `error` y `timeout` en `tests/test_spec_005_triage_agent.py::test_bdd_continuidad_ante_indisponibilidad_de_inferencia`
- [x] T021 [P] [US3] Verificar la salida inválida y la espera acotada en `tests/test_spec_005_triage_agent.py::test_invalid_model_output_falls_back` y `tests/test_spec_005_triage_agent.py::test_blocking_provider_has_bounded_wait`

### Implementation for User Story 3

- [x] T022 [US3] Confirmar el nodo `fallback_rule_based` y la estrategia `heuristic_fallback` en `src/adapters/outbound/langgraph_triage_agent.py` (`data-model.md` → `TriageResult.strategy`, `TriageState.failed`)
- [x] T023 [US3] Confirmar `bounded_call`, el límite de 10 s por etapa y el máximo de 8 trabajadores en `src/adapters/outbound/langgraph_triage_agent.py`
- [x] T024 [US3] Confirmar el respaldo de la aplicación ante excepción o propuesta inválida en `src/application/services.py` y `src/domain/triage_classifier.py`

**Checkpoint**: el servicio sigue clasificando aunque el proveedor no responda.

---

## Phase 6: User Story 4 - Rechazo de entradas vacías (Priority: P2)

**Goal**: rechazar identificador o reporte vacíos antes de clasificar o almacenar.

**Independent Test**: `uv run pytest -v tests/test_spec_005_triage_agent.py::test_bdd_rechazo_de_entradas_vacias`

### Tests for User Story 4

- [x] T025 [P] [US4] Verificar el escenario BDD de rechazo para las cuatro combinaciones de vacío en `tests/test_spec_005_triage_agent.py::test_bdd_rechazo_de_entradas_vacias`

### Implementation for User Story 4

- [x] T026 [US4] Confirmar la validación temprana de `triage_incident` y `create_incident` en `src/application/services.py` (`data-model.md` → `TriageResult.incident_id`)
- [x] T027 [US4] Confirmar los equivalentes de error `422`, código `1` y `ToolError` en `src/adapters/inbound/api/app.py`, `src/adapters/inbound/cli.py` y `src/adapters/inbound/mcp_server.py`

**Checkpoint**: las entradas vacías no invocan al modelo ni crean registros.

---

## Phase 7: User Story 5 - Paridad entre canales de atención (Priority: P2)

**Goal**: REST, CLI y MCP devuelven la misma clasificación, estrategia y referencias.

**Independent Test**: `uv run pytest -v tests/test_spec_005_triage_agent.py::test_bdd_paridad_entre_canales_de_atencion`

### Tests for User Story 5

- [x] T028 [P] [US5] Verificar el escenario BDD de paridad para triaje y registro en `tests/test_spec_005_triage_agent.py::test_bdd_paridad_entre_canales_de_atencion`

### Implementation for User Story 5

- [x] T029 [US5] Confirmar la composición compartida en `src/adapters/outbound/factory.py` (`contracts/triage-classifier-port.md`)
- [x] T030 [US5] Confirmar los campos de respuesta `strategy`, `similar_incident_ids` y el heredado `consistency_ratio` en `src/adapters/inbound/api/schemas.py` (`data-model.md` → `TriageResult.strategy`, `TriageResult.similar_incident_ids`, `TriageResult.consistency_ratio`)
- [x] T031 [US5] Confirmar `triage_strategy` aditivo en la creación y la conservación de `is_duplicate` y `duplicate_of` en `src/application/services.py` (`data-model.md` → `IncidentCreatedResponse.triage_strategy`, `IncidentCreatedResponse.is_duplicate`, `IncidentCreatedResponse.duplicate_of`)

**Checkpoint**: los tres canales entregan el mismo contrato observable.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: verificación de cierre, evidencia y documentación de integración real.

- [x] T032 [P] Ejecutar `uv run ruff check src/` y registrar la salida en `evidencias/h005/cierre/`
- [x] T033 Ejecutar `uv run pytest -v` y registrar la salida en `evidencias/h005/cierre/`
- [x] T034 [P] Revisar que `specs/005-langgraph-triage-agent/analysis.md` y `quickstart.md` coincidan con la ejecución real
- [x] T035 Confirmar que `evidencias/h005/` y los registros históricos de H003/H004 no se sobrescriben
- [x] T036 Registrar los resultados de la validación con Gemini real y sus evidencias en `specs/005-langgraph-triage-agent/quickstart.md`
- [x] T037 [P] Confirmar que `AGENTS.md` y la Constitución 2.2.0 siguen siendo coherentes con el contrato entregado

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: sin dependencias.
- **Foundational (Phase 2)**: depende de Setup y bloquea las historias.
- **User Stories (Phase 3–7)**: dependen de Foundational; pueden validarse en paralelo entre sí.
- **Polish (Phase 8)**: depende de las historias que se quieran cerrar.

### User Story Dependencies

- **US1 (P1)**: requiere contrato de dominio, puerto y servicio.
- **US2 (P2)**: requiere el nodo de recuperación de US1; se valida con dobles.
- **US3 (P1)**: requiere el grafo de US1; no depende de la recuperación.
- **US4 (P2)**: requiere la validación del servicio; independiente del agente.
- **US5 (P2)**: requiere los tres adaptadores y la composición compartida.

### Within Each User Story

- Verificar la prueba BDD antes de dar la implementación por completa.
- Entidades y validación antes del caso de uso; caso de uso antes de los adaptadores.
- Una historia debe quedar verificable antes de pasar a la siguiente.

### Parallel Opportunities

- T002 y T003 en paralelo.
- T009 en paralelo con el resto de Fundacional.
- Las pruebas BDD de cada historia pueden prepararse en paralelo, pero su verificación
  depende de la implementación correspondiente.
- T032 y T034 pueden ejecutarse en paralelo; T033 requiere el código estable.

---

## Parallel Example: User Story 3

```bash
Task: "Verificar fallback sin_clave/error/timeout en tests/test_spec_005_triage_agent.py"
Task: "Verificar salida inválida y espera acotada en tests/test_spec_005_triage_agent.py"
```

---

## Implementation Strategy

### MVP First (User Story 1)

1. Completar Setup y Foundational.
2. Validar US1 de forma independiente.
3. Detenerse y comprobar la clasificación de la paráfrasis.

### Incremental Delivery

1. Fundación lista → contrato, puerto y servicio.
2. US1 → clasificación agéntica.
3. US2 → contexto histórico acotado.
4. US3 → continuidad determinista.
5. US4 → rechazo de entradas vacías.
6. US5 → paridad de canales.
7. Polish → Ruff, suite, evidencia e integración real.

---

## Notes

- [P] implica archivos distintos y ninguna dependencia pendiente.
- Cada historia conserva su función `test_bdd_*` original.
- La verificación con Gemini real no forma parte del cierre offline y no se marca completa.
- No se modifican evidencias históricas ni `TRIAGE_AGENT_LOG.md` en esta revisión.

## Integración con el proveedor

- [x] V001 Ejecutar los casos 1–5 con Gemini real y comprobar referencias históricas en el caso 5. Verificado el 2026-12-01 con credenciales locales, reintento del caso 4 registrado y caso 6 sin clave. Respuestas en TRIAGE_AGENT_LOG.md.
