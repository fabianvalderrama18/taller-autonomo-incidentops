# Data Model: Evaluación comparativa del agente de triaje

## Entidad: TriageGoldenCase

Caso dorado fijo usado por `mlflow.genai.evaluate()`.

| Campo | Tipo | Requerido | Regla |
|---|---|---:|---|
| `case_id` | string | sí | `TRIAGE-01`..`TRIAGE-10`, único |
| `category` | string | sí | Etiqueta de negocio corta; estable |
| `inputs.incident_id` | string | sí | ID de entrada del caso; para 01–07 coincide con muestra base; 08–10 exclusivos `TRIAGE-08/09/10` |
| `inputs.raw_text` | string | sí | Texto exacto definido por la fuente del caso; no se normaliza |
| `expectations.severity` | `P0|P1|P2|P3` | sí | Etiqueta fija antes de inferencia |
| `expectations.recommended_team` | `Backend-Core|Security-IAM|Data-DBA|Platform-SRE` | sí | Etiqueta fija antes de inferencia |
| `expectations.expected_agent_strategy` | string | sí | Siempre `langgraph_agent` en el dataset |
| `expectations.notes` | string | sí | Criterio humano breve y auditable |

**Invariantes**:
- Exactamente 10 casos.
- Cobertura completa de severidades P0–P3 y equipos válidos.
- Sin IDs duplicados.
- Las expectativas no se recalculan ni se ajustan por resultados de corrida.

## Entidad: TriagePrediction

Salida devuelta por cada `predict_fn` y trazada en MLflow.

| Campo | Tipo | Requerido | Regla |
|---|---|---:|---|
| `incident_id` | string | sí | Eco del resultado de triaje |
| `severity` | string | sí | Severidad propuesta |
| `component` | string | sí | Componente propuesto |
| `recommended_team` | string | sí | Equipo propuesto |
| `duplicate_group_key` | string | sí | Clave de correlación propuesta |
| `rationale` | string | sí | Justificación en español |
| `strategy` | string | sí | Estrategia observada (`heuristic_baseline`, `langgraph_agent`, `heuristic_fallback`, etc.) |
| `similar_incident_ids` | list[string] | sí | IDs declarados por el resultado |
| `retrieved_context` | list[RetrievedContextItem] | sí | Fragmentos reales recuperados para esta predicción; puede ser vacío |
| `case_id` | string | no | Útil para trazabilidad local/debug |
| `raw_strategy` | string | no | Estrategia original antes de mapeo eval-only, si aplica |

## Entidad: RetrievedContextItem

Fragmento de contexto realmente recuperado y filtrado para el caso.

| Campo | Tipo | Requerido | Regla |
|---|---|---:|---|
| `incident_id` | string | sí | Debe pertenecer a `similar_incident_ids` del resultado |
| `raw_text` | string | no | Texto recuperado si está disponible |
| `severity` | string | no | Metadato recuperado |
| `component` | string | no | Metadato recuperado |
| `recommended_team` | string | no | Metadato recuperado |
| `duplicate_group_key` | string | no | Metadato recuperado |
| `similarity_score` | number | no | Puntaje real retornado por búsqueda |
| `status` | string | no | Estado del incidente recuperado |

**Invariantes**:
- Proviene de la búsqueda real ejecutada para la predicción actual.
- No incluye incidentes no declarados por el resultado.
- No se fabrica cuando no hay coincidencias.

## Entidad: EvalFeedback

Resultado normalizado de scorer/juez.

| Campo | Tipo | Requerido | Regla |
|---|---|---:|---|
| `name` | string | sí | `severity_exact_match`, `team_exact_match`, `domain_contract_and_strategy`, `triage_rationale_quality` |
| `value` | `"yes"|"no"` | sí | Literal |
| `rationale`/explicación | string | sí | En español, breve y verificable |

## Entidad: EvaluationRun

Corrida registrada en MLflow.

| Campo | Tipo | Requerido | Regla |
|---|---|---:|---|
| `experiment_name` | string | sí | `incidentops-triage-evals` |
| `run_name` | string | sí | `triage_rules_baseline` o `triage_langgraph_agent` |
| `dataset_hash` | string | sí | Huella del golden dataset usado |
| `agent_model` | string | sí/no según corrida | Modelo efectivo o `n/a`/config declarada |
| `judge_model` | string | cond. | Presente cuando corre juez |
| `embedding_model` | string | cond. | Presente cuando aplica agente/búsqueda |
| `mlflow_version` | string | sí | Versión registrada |
| `mode` | string | sí | p. ej. `deterministic+judge` o `deterministic-only` |
| `concurrency` | int/string | sí | Configuración efectiva |

## Relaciones

- Un `TriageGoldenCase` produce una `TriagePrediction` por corrida.
- Una `TriagePrediction` puede tener 0..N `RetrievedContextItem`.
- Una `EvaluationRun` agrega muchas predicciones y sus `EvalFeedback`.
- La calibración humana posterior (fuera de esta fase) compara veredicto humano vs `triage_rationale_quality` sobre la corrida `triage_langgraph_agent`; no forma parte del modelo ejecutado ahora.
