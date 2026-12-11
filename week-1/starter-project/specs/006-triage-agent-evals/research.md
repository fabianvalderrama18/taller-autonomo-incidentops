# Research: Evaluación comparativa del agente de triaje

## Decisión 1: Contrato del baseline por reglas

- **Decision**: Instanciar `RuleBasedTriageClassifier(strategy="heuristic_baseline")` usando el contrato real del repositorio.
- **Rationale**: `src/domain/triage_classifier.py` define `strategy` como parámetro real; el PDF menciona `strategy_name`, pero cambiar la API o inventar un constructor rompería compatibilidad y violaría el alcance (sin tocar `src/`).
- **Alternatives considered**: Usar `strategy_name` (rechazado: no existe en API real); agregar wrapper en `src/` (rechazado: fuera de alcance).

## Decisión 2: Contrato esperado de estrategia en el golden dataset

- **Decision**: Todos los casos del golden dataset declaran `expected_agent_strategy="langgraph_agent"`. La corrida `triage_rules_baseline` se evalúa contra esa misma expectativa y debe fallar `domain_contract_and_strategy`; la corrida `triage_langgraph_agent` solo pasa cuando la estrategia observada es `langgraph_agent`.
- **Rationale**: Hace explícita la diferencia entre baseline determinista y agente. Cualquier degradación a `heuristic_fallback` o salida `heuristic_baseline` queda marcada como no cumplimiento del contrato de agente.
- **Alternatives considered**: Dataset con expectativas por corrida (rechazado: complica el formato y oculta la degradación); aceptar fallback (rechazado: contradice el requisito).

## Decisión 3: Captura de contexto recuperado real por predicción

- **Decision**: Implementar un observador eval-only en `evals/` que envuelve `semantic_store.search_similar`, guarda copias `dataclasses.asdict()` de las coincidencias reales retornadas y, tras la predicción, expone solo las coincidencias cuyos `incident_id` están en `result.similar_incident_ids`. Cada predicción crea un observador nuevo y una instancia nueva de `LangGraphTriageAgent`.
- **Rationale**: El juez debe ver fragmentos realmente recuperados y no IDs sueltos; además, el agente puede ejecutar herramientas con concurrencia interna y compartir estado contaminaría el contexto entre casos.
- **Alternatives considered**: Reusar un agente global (rechazado: mezcla contexto); registrar solo IDs (rechazado: juez no ve evidencia recuperada); leer desde DB por ID (rechazado: puede no corresponder al fragmento recuperado real).

## Decisión 4: Trazabilidad MLflow y forma de `predict_fn`

- **Decision**: `predict_fn` recibe solo `incident_id` y `raw_text` (kwargs del dataset), ejecuta la predicción dentro de un wrapper explícito con `mlflow.trace` y retorna `asdict(result)` más `retrieved_context`, `case_id` y `raw_strategy` cuando exista mapeo interno.
- **Rationale**: La evaluación necesita capturar salida estructurada aunque el autolog no cubra el flujo completo; el contrato de entrada debe coincidir con el dataset. `retrieved_context` permite al juez evaluar fundamentación.
- **Alternatives considered**: Depender solo de autotracing (rechazado: puede perder salida); incluir campos extra en firma (rechazado: rompe contrato de inputs).

## Decisión 5: Juez LLM configurable y seguro

- **Decision**: `build_triage_rationale_judge(judge_model=None)` crea `make_judge(name="triage_rationale_quality", model=f"gemini:/{model_name}", feedback_value_type=Literal["yes","no"], generate_rationale_first=True)`, seguido de `judge.aggregations=["mean"]`. `model_name` proviene de `judge_model` o `GEMINI_JUDGE_MODEL` o default `gemini-2.5-flash`.
- **Rationale**: Cumple ADR-008/constitución v2.3.0: juez configurable, modelo efectivo registrable, veredicto probabilístico. `aggregations=["mean"]` evita lista vacía en MLflow 3.18.1.
- **Alternatives considered**: Hardcodear modelo (rechazado); omitir aggregations (rechazado por requisito/bug conocido); usar juez sin racionalización previa (rechazado: menor auditabilidad).

## Decisión 6: Aislamiento de datos y seguridad operativa

- **Decision**: Reusar `evals/seed_corpus.py` (`prepare_eval_environment`, `resolve_eval_database_url`, `reset_eval_tables`) sin modificarlo. El runner solo usa `EVAL_DATABASE_URL` resuelta por el módulo seguro y nunca toca `DATABASE_URL` operativa.
- **Rationale**: El seed ya implementa guarda contra colisión con DB operativa y truncado controlado solo de tablas de evaluación.
- **Alternatives considered**: Crear conexión propia (rechazado: duplica riesgo); usar DB operativa (rechazado: prohibido).

## Decisión 7: Ajuste mínimo de `evals/inspect_eval.py`

- **Decision**: Limitar cambio a compatibilidad de lectura: reconocer campos de expectativa de triaje (`severity`, `recommended_team`, `expected_agent_strategy`) y leer expectativa desde `assessment.expectation` cuando aplique, manteniendo el comportamiento actual de deduplicación.
- **Rationale**: El inspector existente asume nombres de dedup; la spec permite ajuste mínimo para inspección de triaje sin romper historial.
- **Alternatives considered**: Crear inspector nuevo (rechazado innecesario); no ajustar (rechazado: no mostraría expectativas de triaje).

## Decisión 8: Pruebas offline y calibración humana

- **Decision**: `tests/test_week4_triage_evals.py` será 100% offline con monkeypatch/mocks/stubs para MLflow, modelo Gemini, semantic store y entorno. Cubre 5 BDD 1:1. La calibración humana (10 veredictos yes/no) se recogerá después de corrida real y no se autocompleta ni se simula.
- **Rationale**: Constitución v2.3.0 y FR-017 exigen offline; FR-019 y restricción de usuario impiden fabricar calibración.
- **Alternatives considered**: Tests con llamadas reales (rechazado); generar EVALS_LOG en esta fase (rechazado).
