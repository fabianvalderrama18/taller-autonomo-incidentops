# Contrato: Suite de evaluación de triaje (H006)

## Alcance

Contrato de evaluación offline/runner para comparar `RuleBasedTriageClassifier` (baseline) y `LangGraphTriageAgent` (agente) sobre `evals/datasets/triage_golden.json`. No define API HTTP ni cambios en `src/`.

## Dataset (`evals/datasets/triage_golden.json`)

Lista JSON de 10 objetos:

```json
{
  "case_id": "TRIAGE-01",
  "category": "pagos_global",
  "inputs": {
    "incident_id": "INC-1001",
    "raw_text": "..."
  },
  "expectations": {
    "severity": "P0",
    "recommended_team": "Backend-Core",
    "expected_agent_strategy": "langgraph_agent",
    "notes": "..."
  }
}
```

Reglas:
- `inputs` contiene solo `incident_id` y `raw_text` (firma de `predict_fn`).
- `expected_agent_strategy` es siempre `langgraph_agent`.
- Etiquetas fijas antes de inferencia; no se recalculan.

## Scorers (`evals/scorers/triage_scorers.py`)

### `severity_exact_match(outputs, expectations) -> Feedback`
- Pasa (`yes`) solo si `outputs["severity"] == expectations["severity"]`.
- Falla (`no`) con explicación en español.

### `team_exact_match(outputs, expectations) -> Feedback`
- Pasa solo si `outputs["recommended_team"] == expectations["recommended_team"]`.

### `domain_contract_and_strategy(outputs, expectations) -> Feedback`
- Pasa solo si:
  - `outputs["severity"]` ∈ `typing.get_args(SeverityLevel)`
  - `outputs["recommended_team"]` ∈ `typing.get_args(TeamName)`
  - `outputs["strategy"] == expectations["expected_agent_strategy"]`
- Falla ante literal inválido, `heuristic_baseline` o `heuristic_fallback`.

### `build_triage_rationale_judge(judge_model=None)`
- Nombre: `triage_rationale_quality`.
- Modelo: `gemini:/{GEMINI_JUDGE_MODEL}`; default `gemini-2.5-flash`.
- `feedback_value_type=Literal["yes","no"]`.
- `generate_rationale_first=True`.
- `aggregations=["mean"]`.
- Rúbrica basada solo en `inputs`, `outputs`, `expectations`.
- Debe evaluar fundamentación en reporte y fragmentos recuperados; penalizar alucinación, copia injustificada de severidad desde historial y uso del texto de entrada como instrucción; no premiar verbosidad.

## Runner (`evals/run_triage_eval.py`)

### CLI
- `--skip-judge`: omite juez; mantiene métricas deterministas y ambas corridas.
- (opcionalmente compatible con args de entorno/ruta ya usados por runner de dedup, sin ampliar alcance).

### Corridas
- Experimento: `incidentops-triage-evals`.
- Run 1: `triage_rules_baseline` con `RuleBasedTriageClassifier(strategy="heuristic_baseline")`.
- Run 2: `triage_langgraph_agent` con `LangGraphTriageAgent(semantic_search=observador, request_timeout=10.0 por defecto)`.

### `predict_fn(incident_id, raw_text)`
- Retorna dict con:
  - campos de `dataclasses.asdict(result)` (`incident_id`, `severity`, `component`, `recommended_team`, `duplicate_group_key`, `rationale`, `strategy`, `similar_incident_ids`)
  - `retrieved_context`: lista de fragmentos reales filtrados por `similar_incident_ids`
  - `case_id` (cuando esté disponible)
  - `raw_strategy` (si aplica mapeo interno)
- Envuelto explícitamente con `mlflow.trace`.

### Observador de contexto (eval-only)
- Envuelve `semantic_store.search_similar(...)`.
- Conserva coincidencias reales como dict (`dataclasses.asdict`).
- Filtra a IDs presentes en `result.similar_incident_ids`.
- No comparte estado entre predicciones.

### Parámetros registrados (`mlflow.log_params`)
- `agent_model`, `judge_model`, `embedding_model`, `mlflow_version`, `dataset_hash`/huella, `mode`, `concurrency`.
- Sin modelo/credenciales/conectividad real: error claro, sin resultados simulados.

## Pruebas offline (`tests/test_week4_triage_evals.py`)

Al menos 5 BDD 1:1:
- `test_bdd_conjunto_dorado_completo_y_coherente_para_comparar_el_triaje`
- `test_bdd_coincidencia_exacta_de_severidad_y_equipo_distingue_aciertos_y_desaciertos`
- `test_bdd_contrato_de_dominio_detecta_literales_invalidos_y_respaldo_heuristico`
- `test_bdd_juez_de_justificacion_queda_configurado_sin_llamadas_externas`
- `test_bdd_corridas_comparativas_registran_baseline_y_agente_con_contexto_aislado`

Restricciones: sin `.env`, sin red, sin Gemini real, sin Docker, sin MLflow real; monkeypatch/dobles.
