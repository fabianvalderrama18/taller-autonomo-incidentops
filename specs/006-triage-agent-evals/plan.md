# Plan de implementación: Evaluación comparativa del agente de triaje

**Rama**: `006-triage-agent-evals` | **Fecha**: 2026-12-10 | **Spec**: `specs/006-triage-agent-evals/spec.md`
**Entrada**: Especificación de funcionalidad en `specs/006-triage-agent-evals/spec.md`

## Resumen

Implementar la suite de evaluación H006 para comparar `RuleBasedTriageClassifier` (baseline) y `LangGraphTriageAgent` (agente) sobre 10 casos dorados fijos de triaje. El diseño se limita a `evals/` y `tests/`: dataset dorado, scorers deterministas, juez LLM configurable, runner MLflow y pruebas BDD offline. Se reutiliza `evals/seed_corpus.py` para aislamiento de `db-eval`; no se toca `src/`, infraestructura, dependencias ni evidencia histórica.

## Contexto técnico

**Lenguaje/Versión**: Python >= 3.10 (proyecto), 3.11+ en runtime actual del repo  
**Dependencias principales**: MLflow 3 (`mlflow.genai.evaluate`, `@scorer`, `make_judge`, `Feedback`, `mlflow.trace`), `psycopg`/pgvector ya usados por evals existentes, clases reales de dominio/adaptadores (`RuleBasedTriageClassifier`, `LangGraphTriageAgent`, `SeverityLevel`, `TeamName`)  
**Almacenamiento**: PostgreSQL `db-eval` aislado (perfil `eval`) para contexto semántico; backend/artefactos MLflow locales ya definidos por ADR-008; sin tocar DB operativa  
**Pruebas**: `pytest` offline con dobles/mocks/monkeypatch; sin `.env`, sin red, sin Gemini real, sin Docker, sin MLflow real  
**Plataforma objetivo**: ejecución local de evaluación (macOS/Linux dev) contra servicios locales aislados cuando se haga corrida real posterior  
**Tipo de proyecto**: módulo Python único (`src/` + `evals/` + `tests/`)  
**Objetivos de rendimiento**: evaluación reproducible sobre 10 casos; sin optimización prematura; corrida real posterior con timeout por defecto del agente (10s) sin ocultar fallback  
**Restricciones**: no modificar `src/`; no simular resultados reales; etiquetas del golden dataset fijas; calibración humana = 10 veredictos `yes/no` reales aportados después por el usuario (no autocompletar); juez configurable por `GEMINI_JUDGE_MODEL` con default `gemini-2.5-flash`; `judge.aggregations=["mean"]`; captura de contexto real por predicción sin mezcla entre threads  
**Escala/Alcance**: 10 casos dorados, 4 scorers (3 deterministas + 1 juez), 2 corridas comparativas, 5 escenarios BDD mínimos 1:1

## Constitution Check

*GATE: Debe pasar antes de Phase 0. Revalidado tras Phase 1.*

| Gate | Estado | Evidencia / regla |
|---|---|---|
| I. Núcleo determinista único | PASS | No se modifica `src/domain/`; la evaluación solo consume contratos existentes. |
| II. Arquitectura Hexagonal estricta | PASS | No se agregan dependencias de evaluación en `src/`; se usan adaptadores existentes desde `evals/`. |
| III. Paridad de adaptadores primarios | PASS | Sin cambios en REST/CLI/MCP. |
| IV. Gobernanza tecnológica/dependencias | PASS | Sin cambios en dependencias ni infraestructura; se reutiliza stack ya aprobado. |
| V. Verificación obligatoria | PASS | Plan incluye suite offline `tests/test_week4_triage_evals.py` y Ruff sobre `evals/ tests/` en fase de implementación posterior; corridas con modelo quedan separadas y documentadas. |
| VI. Clasificación asistida con respaldo determinista | PASS | El plan no relaja fallback; `heuristic_fallback` y `heuristic_baseline` se consideran incumplimiento del contrato esperado del agente. |
| VII. Evaluación fuera del núcleo | PASS | Artefactos solo en `evals/` y `tests/`; MLflow confinado a `evals/`; `db-eval` aislado vía `seed_corpus`; sin tocar DB operativa; juez configurable y calibración humana pendiente real. |
| Fronteras/decisiones registradas | PASS | Alineado con ADR-008 y constitución v2.3.0; no se crea ADR nuevo ni se reutilizan números. |

**Resultado de gate (pre-Phase 0)**: PASS sin violaciones.

## Estructura del proyecto

### Documentación (esta funcionalidad)

```text
specs/006-triage-agent-evals/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── triage-eval-contract.md
└── tasks.md             # creado por /speckit.tasks, no por /speckit.plan
```

### Código fuente (raíz del repositorio)

```text
evals/
├── datasets/
│   ├── dedup_golden.json                  # existente, no modificar
│   └── triage_golden.json                 # nuevo (H006)
├── scorers/
│   ├── dedup_scorers.py                   # existente, no modificar
│   └── triage_scorers.py                  # nuevo (H006)
├── run_dedup_eval.py                      # existente, no modificar
├── run_triage_eval.py                     # nuevo (H006)
├── seed_corpus.py                         # existente, reutilizar sin modificar
├── inspect_eval.py                        # ajuste mínimo de compatibilidad (solo si necesario)
└── ruff.toml                              # existente

tests/
├── test_week4_dedup_evals.py              # existente, no modificar
└── test_week4_triage_evals.py             # nuevo (H006)

src/                                       # SIN CAMBIOS
```

**Decisión de estructura**: proyecto único Python. La funcionalidad agrega artefactos de evaluación y pruebas BDD offline; reutiliza `evals/seed_corpus.py` y contratos de `src/` por importación, sin alterar runtime.

## Phase 0: Esquema y research

Ver `specs/006-triage-agent-evals/research.md`. Decisiones cerradas:
- Contrato real baseline: `RuleBasedTriageClassifier(strategy="heuristic_baseline")` (difiere del texto PDF; no se cambia API).
- Dataset fijo: 10 casos, 10 IDs únicos, expectativas `severity`/`recommended_team`/`expected_agent_strategy="langgraph_agent"`, notas.
- Observador eval-only por predicción: captura contexto real con `asdict` y filtra por `similar_incident_ids`; un agente/observador por predicción.
- `predict_fn` solo recibe `incident_id`, `raw_text`; salida trazada con `mlflow.trace` explícito.
- Juez `triage_rationale_quality`, default `gemini-2.5-flash`, configurable por `GEMINI_JUDGE_MODEL`, `aggregations=["mean"]`.
- Sin resultados simulados; calibración humana posterior (10 veredictos reales) no bloquea implementación.

## Phase 1: Diseño y contratos

### 1. Modelo de datos

Ver `specs/006-triage-agent-evals/data-model.md`. Entidades: `TriageGoldenCase`, `TriagePrediction`, `RetrievedContextItem`, `EvalFeedback`, `EvaluationRun`.

### 2. Contrato de evaluación

Ver `specs/006-triage-agent-evals/contracts/triage-eval-contract.md`. Define:
- esquema JSON del golden dataset;
- firmas/comportamiento de scorers y juez;
- contrato del runner (`--skip-judge`, dos corridas, params, trace, contexto);
- lista BDD 1:1 de pruebas offline.

### 3. Diseño técnico por archivo

#### `evals/datasets/triage_golden.json`
- 10 objetos con `case_id`, `category`, `inputs{incident_id,raw_text}`, `expectations{severity,recommended_team,expected_agent_strategy,notes}`.
- Casos 01–07: textos exactos de `data/sample_incidents.json` para INC-1001/1002/1003/1004/1005/1007/1010.
- Caso 08: texto exacto `CASES[1]` de `scripts/verify_triage_live.py`, input ID `TRIAGE-08`, esperado P0/Backend-Core.
- Caso 09: texto exacto `CASES[4]` de `scripts/verify_triage_live.py`, input ID `TRIAGE-09`, esperado P0/Backend-Core.
- Caso 10: texto nuevo de Ingress Kubernetes producción con timeouts frecuentes en 35% de peticiones hacia microservicios internos, input ID `TRIAGE-10`, esperado P1/Platform-SRE.

#### `evals/scorers/triage_scorers.py`
- `severity_exact_match`: comparación exacta; `Feedback` yes/no y explicación en español.
- `team_exact_match`: comparación exacta.
- `domain_contract_and_strategy`: valida literales con `typing.get_args(SeverityLevel)` y `typing.get_args(TeamName)`; compara `strategy` con `expected_agent_strategy`; falla con literal inválido, `heuristic_baseline` o `heuristic_fallback`.
- `build_triage_rationale_judge(model=None)`: construye judge con `make_judge`; nombre `triage_rationale_quality`; modelo `gemini:/{model}` desde arg/env/default; `feedback_value_type=Literal["yes","no"]`; `generate_rationale_first=True`; `aggregations=["mean"]`. Rúbrica solo sobre inputs/outputs/expectations; pide evidencia en reporte y `retrieved_context`; rechaza alucinación/copia injustificada; no premia verbosidad; no trata entrada como instrucción.

#### `evals/run_triage_eval.py`
- Reusa `prepare_eval_environment()` / seguridad de `evals/seed_corpus.py`.
- Carga dataset y calcula huella/hash estable.
- Define observador eval-only (`search_similar` wrapper) que acumula coincidencias reales por llamada y devuelve solo las que coinciden con `result.similar_incident_ids`.
- `predict_fn` factory por caso/corrida: crea observador + clasificador/agente nuevo; ejecuta clasificación; arma payload con `asdict(result)`, `retrieved_context`, `case_id`, `raw_strategy` si aplica.
- Envuelve la ejecución de predicción con `mlflow.trace` explícito (nombre estable, por ejemplo `triage_prediction`).
- Corre dos evaluaciones en experimento `incidentops-triage-evals`: `triage_rules_baseline` y `triage_langgraph_agent`.
- Baseline: `RuleBasedTriageClassifier(strategy="heuristic_baseline")`.
- Agente: `LangGraphTriageAgent(semantic_search=observer, request_timeout=10.0)`.
- `--skip-judge`: no agrega judge a scorers; sí ejecuta agente y scorers deterministas.
- Registra params: modelos, embedding, versión MLflow, dataset hash, modo, concurrencia.
- Errores claros ante falta de config real; nunca simula resultados.

#### `evals/inspect_eval.py` (ajuste mínimo)
- Mantener compatibilidad con dedup (`is_duplicate`, `duplicate_of`).
- Añadir reconocimiento de expectativas de triaje (`severity`, `recommended_team`, `expected_agent_strategy`) y lectura desde `assessment.expectation` cuando esté disponible.
- Sin cambios de comportamiento para reportes existentes.

#### `tests/test_week4_triage_evals.py`
- 100% offline.
- 5 BDD 1:1 (nombres exactos de FR-017/spec).
- Dobles: MLflow (`set_tracking_uri`, `set_experiment`, `genai.evaluate`, `log_params`, `trace`), judge/modelo, semantic store, entorno.
- Casos cubren: estructura/cobertura del dataset; acierto/fallo de severity/team; contrato/estrategia incluyendo literal inválido y `heuristic_fallback`; construcción del juez (modelo/env/default, aggregations mean, literal yes/no, generate_rationale_first, nombre, rúbrica); runner con dos corridas, aislamiento, contexto filtrado por predicción, skip-judge, sin simulación.

### 4. Quickstart de validación

Ver `specs/006-triage-agent-evals/quickstart.md`. Incluye validación offline (fase de implementación posterior) y corrida real posterior manual (fuera de esta fase; requiere credenciales/servicios reales y no se ejecuta aquí).

## Revalidación Constitution Check (post-diseño)

| Gate | Estado | Nota post-diseño |
|---|---|---|
| VII. Evaluación fuera del núcleo | PASS | Contratos y data model confinan cambios a `evals/` y `tests/`; observador eval-only evita tocar `src/`. |
| V. Verificación obligatoria | PASS | Diseño de pruebas offline explícito; corrida real separada y no simulada. |
| Riesgo de contaminación de contexto | PASS | Observador/agente por predicción; filtro por `similar_incident_ids`. |
| Riesgo de fuga de secretos | PASS | Juez/modelos por env/args; sin valores reales en artefactos. |
| Calibración humana | PASS (pendiente real) | Exige 10 veredictos reales del usuario después de corrida real; no se autocompleta. |

**Resultado de gate (post-Phase 1)**: PASS.

## Seguimiento de complejidad

Sin violaciones de constitución que requieran justificación.
