# Tasks: Evaluación comparativa del agente de triaje

**Input**: Documentos de diseño en `specs/006-triage-agent-evals/`
**Prerequisites**: `plan.md` (requerido), `spec.md` (requerido), `research.md`, `data-model.md`, `contracts/triage-eval-contract.md`, `quickstart.md`

**Tests**: Incluidos (obligatorios por FR-017 y escenarios BDD 1:1 en `spec.md`). Las pruebas deben ser 100% offline (sin `.env`, sin red, sin Gemini real, sin Docker, sin MLflow real).

**Organization**: Tareas agrupadas por historia de usuario para implementación y verificación independiente. Se separan explícitamente: implementación offline, ejecución real, calibración humana y publicación.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Paralelizable (archivos distintos, sin dependencia incompleta)
- **[Story]**: Historia de usuario (`[US1]`..`[US4]`)
- Todas las tareas incluyen ruta de archivo o artefacto objetivo

## Path Conventions

- Código/evaluación: `evals/` en la raíz del repositorio
- Pruebas: `tests/` en la raíz del repositorio
- Documentación de feature: `specs/006-triage-agent-evals/`
- Sin cambios en `src/` (restricción de alcance)

---

## Phase 1: Setup (Documentación SpecKit ya creada)

**Purpose**: Dejar trazabilidad de artefactos de diseño efectivamente creados antes de implementar.

- [x] T001 Confirmar especificación base y checklist en `specs/006-triage-agent-evals/spec.md` y `specs/006-triage-agent-evals/checklists/requirements.md`
- [x] T002 Confirmar aclaraciones técnicas registradas en `specs/006-triage-agent-evals/spec.md` (sección `## Clarifications`)
- [x] T003 Confirmar plan técnico en `specs/006-triage-agent-evals/plan.md`
- [x] T004 [P] Confirmar research en `specs/006-triage-agent-evals/research.md`
- [x] T005 [P] Confirmar modelo de datos en `specs/006-triage-agent-evals/data-model.md`
- [x] T006 [P] Confirmar contrato de evaluación en `specs/006-triage-agent-evals/contracts/triage-eval-contract.md`
- [x] T007 [P] Confirmar quickstart de validación en `specs/006-triage-agent-evals/quickstart.md`
- [x] T008 Confirmar puntero de feature activo en `.specify/feature.json` para `specs/006-triage-agent-evals`

**Checkpoint**: Documentación de la feature creada. No hay tareas de implementación/corrida/calibración/publicación completadas.

---

## Phase 2: Foundational (Bloqueante para implementación offline)

**Purpose**: Preparar bases comunes sin tocar `src/` ni ejecutar servicios reales.

**⚠️ CRITICAL**: No iniciar historias de usuario hasta cerrar esta fase.

- [x] T009 Revisar contratos reales a reutilizar (sin modificarlos) en `src/domain/triage_classifier.py`, `src/adapters/outbound/langgraph_triage_agent.py` y `evals/seed_corpus.py`
- [x] T010 [P] Definir esqueleto de módulo de scorers de triaje en `evals/scorers/triage_scorers.py` (imports, firmas y `Feedback` en español)
- [x] T011 [P] Definir esqueleto del runner de triaje en `evals/run_triage_eval.py` (CLI, constantes de experimento/corridas, carga de dataset)
- [x] T012 [P] Definir esqueleto de pruebas BDD offline en `tests/test_week4_triage_evals.py` (5 funciones `test_bdd_*` con docstring Given/When/Then)
- [x] T013 Definir estrategia de dobles/mocks offline (MLflow, judge/modelo, semantic store, entorno) en `tests/test_week4_triage_evals.py` conforme a `specs/006-triage-agent-evals/research.md`

**Checkpoint**: Base técnica lista para implementar US1-US4 de forma trazable.

---

## Phase 3: User Story 1 - Conjunto dorado trazable para triaje (Priority: P1) 🎯 MVP

**Goal**: Crear el golden dataset fijo de 10 casos con expectativas estables y cobertura completa.
**Independent Test**: Validar offline estructura/IDs/cobertura/fuentes exactas del dataset (escenario BDD 1).
**Traceability**: FR-002..FR-006, FR-018, FR-019; Scenario 1; `data-model.md` (`TriageGoldenCase`); `contracts/triage-eval-contract.md`.

### Tests for User Story 1 (offline)

- [x] T014 [US1] Implementar `test_bdd_conjunto_dorado_completo_y_coherente_para_comparar_el_triaje` en `tests/test_week4_triage_evals.py` (Given/When/Then en español; valida 10 casos, IDs únicos, cobertura P0-P3 y 4 equipos)

### Implementation for User Story 1

- [x] T015 [US1] Crear `evals/datasets/triage_golden.json` con 10 casos (`TRIAGE-01`..`TRIAGE-10`), metadatos `case_id/category`, inputs `incident_id/raw_text` y expectativas `severity/recommended_team/expected_agent_strategy/notes` (campos de `data-model.md`: `TriageGoldenCase.*`)
- [x] T016 [US1] Cargar textos exactos de casos 01-07 desde `data/sample_incidents.json` (INC-1001/1002/1003/1004/1005/1007/1010) en `evals/datasets/triage_golden.json`
- [x] T017 [US1] Cargar textos exactos de casos 08-09 desde `scripts/verify_triage_live.py` (`CASES[1]`, `CASES[4]`) con IDs exclusivos `TRIAGE-08/09` en `evals/datasets/triage_golden.json`
- [x] T018 [US1] Redactar caso 10 (Ingress Kubernetes producción, 35% timeouts) con ID exclusivo `TRIAGE-10` y expectativa P1/Platform-SRE en `evals/datasets/triage_golden.json`
- [x] T019 [US1] Verificar coherencia de etiquetas fijas y notas de criterio (sin ajustar por resultados futuros) en `evals/datasets/triage_golden.json`

**Checkpoint**: US1 verificable de forma independiente con prueba offline del dataset.

---

## Phase 4: User Story 2 - Verificación automática del contrato observable (Priority: P1)

**Goal**: Implementar scorers deterministas para severidad, equipo y contrato/estrategia.
**Independent Test**: Ejecutar pruebas offline de scorers con salidas positivas/negativas (escenarios BDD 2 y 3).
**Traceability**: FR-007..FR-009; Scenarios 2-3; `data-model.md` (`EvalFeedback`, `TriagePrediction`); `contracts/triage-eval-contract.md`.

### Tests for User Story 2 (offline)

- [x] T020 [P] [US2] Implementar `test_bdd_coincidencia_exacta_de_severidad_y_equipo_distingue_aciertos_y_desaciertos` en `tests/test_week4_triage_evals.py` (cubre `severity_exact_match` y `team_exact_match`, valores yes/no y explicación en español)
- [x] T021 [P] [US2] Implementar `test_bdd_contrato_de_dominio_detecta_literales_invalidos_y_respaldo_heuristico` en `tests/test_week4_triage_evals.py` (cubre literal inválido, `heuristic_baseline` y `heuristic_fallback`)

### Implementation for User Story 2

- [x] T022 [P] [US2] Implementar scorer `severity_exact_match` en `evals/scorers/triage_scorers.py` usando `Feedback` yes/no con explicación en español
- [x] T023 [P] [US2] Implementar scorer `team_exact_match` en `evals/scorers/triage_scorers.py` usando `Feedback` yes/no con explicación en español
- [x] T024 [US2] Implementar scorer `domain_contract_and_strategy` en `evals/scorers/triage_scorers.py` validando literales con `typing.get_args(SeverityLevel)` y `typing.get_args(TeamName)` y comparando `strategy` contra `expected_agent_strategy`
- [x] T025 [US2] Asegurar mensajes de explicación en español para acierto/desacierto y casos de degradación en `evals/scorers/triage_scorers.py`

**Checkpoint**: US2 verificable de forma independiente sin runner ni juez.

---

## Phase 5: User Story 3 - Juicio trazable de la justificación (Priority: P2)

**Goal**: Construir juez LLM configurable y auditable para calidad de rationale.
**Independent Test**: Construcción offline del juez con dobles/inspección de parámetros (escenario BDD 4).
**Traceability**: FR-010, FR-016; Scenario 4; `data-model.md` (`EvalFeedback`, `EvaluationRun`); `contracts/triage-eval-contract.md`; `research.md` (Decisión 5).

### Tests for User Story 3 (offline)

- [x] T026 [US3] Implementar `test_bdd_juez_de_justificacion_queda_configurado_sin_llamadas_externas` en `tests/test_week4_triage_evals.py` (verifica nombre, modelo default/env, literal yes/no, `generate_rationale_first=True`, `aggregations=["mean"]`, rúbrica)

### Implementation for User Story 3

- [x] T027 [US3] Implementar `build_triage_rationale_judge(judge_model=None)` en `evals/scorers/triage_scorers.py` con `make_judge(name="triage_rationale_quality", model="gemini:/<modelo>")`
- [x] T028 [US3] Configurar resolución de modelo (`judge_model` arg > `GEMINI_JUDGE_MODEL` > `gemini-2.5-flash`) y `feedback_value_type=Literal["yes","no"]` en `evals/scorers/triage_scorers.py`
- [x] T029 [US3] Configurar `generate_rationale_first=True` y `aggregations=["mean"]` en `evals/scorers/triage_scorers.py`
- [x] T030 [US3] Redactar rúbrica en español basada solo en `inputs/outputs/expectations` (fundamentación, no alucinación, no copiar severidad sin sustento, no premiar verbosidad) en `evals/scorers/triage_scorers.py`

**Checkpoint**: US3 verificable offline sin llamadas externas.

---

## Phase 6: User Story 4 - Comparación reproducible entre baseline y agente (Priority: P2)

**Goal**: Implementar runner comparativo con aislamiento, trazas y contexto recuperado real por predicción.
**Independent Test**: Ejecución simulada/offline del runner con dobles que valida dos corridas, params y contexto filtrado (escenario BDD 5).
**Traceability**: FR-011..FR-016, FR-019; Scenario 5; `data-model.md` (`TriagePrediction`, `RetrievedContextItem`, `EvaluationRun`); `contracts/triage-eval-contract.md`; `research.md` (Decisiones 1,3,4,6,7).

### Tests for User Story 4 (offline)

- [x] T031 [US4] Implementar `test_bdd_corridas_comparativas_registran_baseline_y_agente_con_contexto_aislado` en `tests/test_week4_triage_evals.py` (dos corridas, experimento correcto, aserción del wrapper `mlflow.trace`, aislamiento, contexto filtrado por `similar_incident_ids` por predicción, `--skip-judge`, sin simulación de resultados reales)

### Implementation for User Story 4

- [x] T032 [US4] Implementar carga de dataset y huella/hash estable en `evals/run_triage_eval.py` para registrar `dataset_hash` en parámetros
- [x] T033 [US4] Implementar observador eval-only en `evals/run_triage_eval.py` con instancia nueva por predicción que envuelva `semantic_store.search_similar`, conserve `dataclasses.asdict` y filtre por `result.similar_incident_ids`
- [x] T034 [US4] Implementar factory de `predict_fn(incident_id, raw_text)` en `evals/run_triage_eval.py` que cree observador/agente por predicción y retorne `asdict(result)` + `retrieved_context` + `case_id` + `raw_strategy` (si aplica)
- [x] T035 [US4] Envolver predicción con `mlflow.trace` explícito en `evals/run_triage_eval.py` para capturar salida estructurada
- [x] T036 [US4] Implementar corrida `triage_rules_baseline` con `RuleBasedTriageClassifier(strategy="heuristic_baseline")` en `evals/run_triage_eval.py` (contrato real; no `strategy_name`)
- [x] T037 [US4] Implementar corrida `triage_langgraph_agent` con `LangGraphTriageAgent(semantic_search=observador, request_timeout=10.0)` en `evals/run_triage_eval.py` sin ocultar fallback
- [x] T038 [US4] Integrar `prepare_eval_environment()` y selección de experimento `incidentops-triage-evals` en `evals/run_triage_eval.py` sin tocar DB operativa ni `src/`
- [x] T039 [US4] Registrar parámetros trazables (`agent_model`, `judge_model`, `embedding_model`, `mlflow_version`, `dataset_hash`, `mode`, `concurrency`) y modo `--skip-judge` en `evals/run_triage_eval.py`
- [x] T040 [US4] Implementar manejo de errores claros cuando falte configuración real para corrida viva (sin fabricar métricas/resultados simulados) en `evals/run_triage_eval.py`
- [x] T041 [US4] Aplicar, si las expectativas de triaje no están cubiertas, ajuste mínimo de compatibilidad en `evals/inspect_eval.py` para leer `assessment.expectation` y reconocer `severity/recommended_team/expected_agent_strategy` sin romper deduplicación

**Checkpoint**: US4 verificable offline con dobles; no requiere Gemini/Docker/MLflow real.

---

## Phase 7: Verificación offline (Implementación completada, sin ejecución real)

**Purpose**: Confirmar calidad local de la implementación antes de cualquier corrida real.
**Traceability**: FR-016, FR-017, SC-002..SC-005; `quickstart.md`.

- [x] T042 Ejecutar `uv run ruff check src/ evals/ tests/` y corregir hallazgos solo en alcance permitido (`evals/` y `tests/`) registrando evidencia en terminal
- [x] T043 Ejecutar `uv run pytest -v tests/test_week4_triage_evals.py` y asegurar 5 BDD verdes en `tests/test_week4_triage_evals.py`
- [x] T044 Ejecutar `uv run pytest -v` completo y confirmar ausencia de regresiones en pruebas existentes del repositorio
- [x] T045 Verificar que no hubo cambios en `src/`, datasets históricos, ni evidencia histórica (`git status`/revisión de rutas) antes de pasar a ejecución real

**Checkpoint**: Implementación offline validada. Sigue pendiente ejecución real.

---

## Phase 8: Ejecución real con servicios dedicados

**Purpose**: Obtener corridas reales en MLflow/db-eval sin simular resultados.
**Traceability**: FR-011, FR-015, FR-016, SC-004; `quickstart.md`.
**Precondiciones**: T042-T045 completadas; perfil `eval` activo; `EVAL_DATABASE_URL` válida; credenciales/modelos reales disponibles.

- [x] T046 Levantar entorno real aislado `db-eval` y MLflow (`docker compose --profile eval up -d db-eval mlflow`) y capturar evidencia operativa en `EVALS_LOG.md` (sin secretos)
- [x] T047 Ejecutar corrida real comparativa `uv run --env-file .env python -m evals.run_triage_eval` y capturar salida en `EVALS_LOG.md`
- [x] T048 Verificar en MLflow UI/inspector las corridas `triage_rules_baseline` y `triage_langgraph_agent` del experimento `incidentops-triage-evals` y registrar métricas en `EVALS_LOG.md`
- [x] T049 Exportar/adjuntar evidencia de trazas y contexto recuperado (inspector/CLI) para los 10 casos en `EVALS_LOG.md` o artefacto referenciado desde `EVALS_LOG.md`

**Checkpoint**: Evidencia real disponible. No completar si falta configuración real.

---

## Phase 9: Calibración humana sobre respuestas reales

**Purpose**: Auditar el juez con veredictos humanos reales.
**Traceability**: FR-019, Constitución VII (calibración pendiente real), `quickstart.md`.
**Precondiciones**: T048-T049 completadas; usuario entrega 10 veredictos humanos reales.

- [x] T050 Solicitar al usuario los 10 veredictos humanos reales (`yes/no`) para los casos TRIAGE-01..TRIAGE-10 de `triage_langgraph_agent` y registrarlos en `EVALS_LOG.md`
- [x] T051 Comparar veredictos humanos vs juez `triage_rationale_quality` y completar matriz de confusión 2x2 en `EVALS_LOG.md`
- [x] T052 Calcular acuerdo simple `(TP+TN)/10` y análisis de falsos positivos/negativos (Kappa opcional) en `EVALS_LOG.md`
- [x] T053 Redactar propuesta concreta de mejora de rúbrica del juez basada en desacuerdos observados en `EVALS_LOG.md`

**Checkpoint**: Calibración humana real documentada; no autocompletada.

---

## Phase 10: Publicación y cierre

**Purpose**: Consolidar evidencia y entregar sin alterar histórico.
**Traceability**: `quickstart.md`, requisitos de entrega H006.

- [x] T054 Completar `EVALS_LOG.md` con datos reales (modelos, URI, métricas, observaciones, calibración humana y comandos ejecutados) sin secretos
- [x] T055 Revisar consistencia final de artefactos H006 (`docs/ROADMAP.md`, ADR-008, `.specify/memory/constitution.md`, `specs/006-triage-agent-evals/*`, `evals/*`, `tests/*`, `EVALS_LOG.md`) y preparar entrega/publicación

**Checkpoint**: H006 listo para cierre solo cuando exista evidencia real y calibración humana.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup docs)**: Completada (documentos ya creados).
- **Phase 2 (Foundational)**: Depende de Phase 1; bloquea US1-US4.
- **Phase 3 (US1)**: Depende de Phase 2; MVP del dataset.
- **Phase 4 (US2)**: Depende de Phase 2; puede avanzar en paralelo con US3 tras definir contrato de salida.
- **Phase 5 (US3)**: Depende de Phase 2; independiente de US2.
- **Phase 6 (US4)**: Depende de US1-US3 (dataset + scorers + juez/flag de juez).
- **Phase 7 (Verificación offline)**: Depende de US1-US4.
- **Phase 8 (Ejecución real)**: Depende de Phase 7 y de entorno/credenciales reales.
- **Phase 9 (Calibración humana)**: Depende de Phase 8 y de 10 veredictos reales del usuario.
- **Phase 10 (Publicación/cierre)**: Depende de Phases 8-9.

### User Story Dependencies

- **US1 (P1)**: Sin dependencia de otras historias; habilita comparación reproducible.
- **US2 (P1)**: Sin dependencia funcional de US3/US4; usa contrato de `data-model.md`.
- **US3 (P2)**: Sin dependencia funcional de US2; se integra en US4.
- **US4 (P2)**: Depende de US1 (dataset), US2 (scorers), US3 (juez opcional) y seed/eval infra existente.

### Within Each User Story

- Test BDD offline primero (debe fallar antes de implementar).
- Implementación mínima para pasar el escenario.
- Re-ejecutar prueba de la historia.
- No avanzar a ejecución real antes de verificación offline completa.

### Parallel Opportunities

- T004-T007 en paralelo (documentos ya creados, verificación de lectura).
- T010-T012 en paralelo (esqueletos en archivos distintos).
- T020 y T021 en paralelo (mismo archivo pero casos independientes; recomendable secuencial si hay conflicto de edición).
- T022 y T023 en paralelo (funciones independientes en `evals/scorers/triage_scorers.py`; coordinar merges).
- US2 y US3 pueden desarrollarse en paralelo tras Phase 2.

---

## Parallel Example: User Story 2

```bash
# BDD tests (offline) para US2:
Task: "T020 [US2] test_bdd_coincidencia_exacta_de_severidad_y_equipo_distingue_aciertos_y_desaciertos en tests/test_week4_triage_evals.py"
Task: "T021 [US2] test_bdd_contrato_de_dominio_detecta_literales_invalidos_y_respaldo_heuristico en tests/test_week4_triage_evals.py"

# Scorers deterministas:
Task: "T022 [US2] severity_exact_match en evals/scorers/triage_scorers.py"
Task: "T023 [US2] team_exact_match en evals/scorers/triage_scorers.py"
```

## Parallel Example: User Story 4

```bash
# Componentes del runner (coordinar por secciones del mismo archivo):
Task: "T033 [US4] observador eval-only en evals/run_triage_eval.py"
Task: "T034 [US4] factory de predict_fn en evals/run_triage_eval.py"
Task: "T039 [US4] log_params y --skip-judge en evals/run_triage_eval.py"
```

---

## Implementation Strategy

### MVP First (US1 + US2 offline)

1. Completar Phase 1 y Phase 2.
2. Completar US1 (dataset dorado) y validarlo con T014.
3. Completar US2 (scorers deterministas) y validarlo con T020-T021.
4. **STOP/VALIDATE**: confirmar valor objetivo mínimo (dataset + métricas deterministas offline).

### Incremental Delivery

1. Setup + Foundational → base lista.
2. US1 → dataset trazable.
3. US2 → métricas exactas.
4. US3 → juez configurable offline.
5. US4 → runner comparativo offline.
6. Phase 7 → verificación offline completa.
7. Phase 8 → ejecución real (cuando haya entorno/credenciales).
8. Phase 9 → calibración humana real (10 veredictos del usuario).
9. Phase 10 → publicación/cierre.

### Execution Constraints (obligatorias)

- No modificar `src/`, dependencias, infraestructura ni evidencia histórica.
- No usar `.env`/credenciales, red, Git/remotos, Gemini ni Docker durante implementación offline.
- No simular corridas reales ni veredictos humanos.
- La calibración humana requiere 10 veredictos `yes/no` reales proporcionados por el usuario después de la corrida real.

## Notes

- `[P]` = paralelizable sin conflicto de dependencia.
- Cada historia conserva prueba BDD 1:1 trazable al escenario del `spec.md`.
- Las tareas de ejecución real, calibración humana y publicación permanecen pendientes hasta evidencia real.

## Cierre verificado — 2026-12-11

T046–T055 completadas con servicios reales, dos corridas completas de triaje, diez veredictos humanos confirmados y matriz calculada. Evidencias y análisis en `EVALS_LOG.md`. La entrega del enlace en Classroom queda a cargo del estudiante.
