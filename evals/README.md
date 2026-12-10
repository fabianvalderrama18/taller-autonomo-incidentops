# Evaluaciones de deduplicación — Semana 4

Este directorio contiene una suite experimental para comparar
`HeuristicDuplicateDetector` contra `LangGraphDuplicateDetector` con MLflow 3.
Todo el código de evaluación vive fuera de `src/`; producción no importa MLflow.

## Comandos

```bash
# Dependencias y fronteras hexagonales
uv sync
uv run ruff check src/ evals/ tests/

# Servicios aislados del perfil eval (db-eval :5433 y MLflow :5000)
docker compose --profile eval up -d db-eval mlflow
docker compose --profile eval ps

# Sembrar el corpus aislado y ejecutar la comparación completa
uv run --env-file .env python -m evals.seed_corpus
uv run --env-file .env python -m evals.run_dedup_eval

# Corrida rápida solo con graders deterministas (sin juez LLM)
uv run --env-file .env python -m evals.run_dedup_eval --skip-judge

# Inspección por consola o exportación Markdown
uv run --env-file .env python -m evals.inspect_eval \
  --experiment incidentops-dedup-evals
uv run --env-file .env python -m evals.inspect_eval \
  --experiment incidentops-dedup-evals --output evals/dedup_report.md

# Pruebas offline: no usan Gemini, PostgreSQL, Docker ni servidor MLflow
uv run pytest -v tests/test_week4_dedup_evals.py
```

El runner y el seed requieren `GEMINI_API_KEY` para embeddings, inferencia y,
opcionalmente, el juez. `--skip-judge` elimina solo la llamada al juez; el
agente de duplicados sigue necesitando clave para recuperar candidatos
vectoriales y verificar con Gemini. Las pruebas automatizadas no requieren
clave ni red.

## Aislamiento

- La evaluación usa `EVAL_DATABASE_URL`, típicamente
  `postgresql://incidentops:incidentops@localhost:5433/incidentops_eval`.
- `resolve_eval_database_url()` exige esquema PostgreSQL, base terminada en
  `_eval`, host declarado y prohíbe cualquier query string o fragmento.
- La identidad `host/puerto/base` se compara con `DATABASE_URL`; se normalizan
  `localhost`, `127.0.0.1` y `::1`. Si coincide, la ejecución se rechaza.
- `prepare_eval_environment()` valida `GEMINI_API_KEY` **antes** de resetear,
  para que un fallo de credenciales no borre tablas.
- `reset_eval_tables()` revalida la URL antes del `TRUNCATE`, trunca únicamente
  `incident_embeddings` e `incidents` si existen y no usa `CASCADE`.
- El corpus sembrado son exactamente `INC-1001`, `INC-1002`, `INC-1003`,
  `INC-1004`, `INC-1005`, `INC-1007`, `INC-1009` e `INC-1010`, todos `OPEN`.
  `INC-1006` e `INC-1008` se reservan como consultas del golden y no se siembran.
- El golden tiene 8 casos balanceados: 2 léxicos, 2 parafraseados, 2 trampas de
  falso positivo y 2 incidentes únicos.

## Mapeos exclusivos de evals

Producción conserva sus valores; las diferencias se aplican solo al ejecutar
este directorio:

| Producción (`src/`) | Evaluación (`evals/`) |
|---|---|
| `payments-gateway:payment_http_502` | `payments-gateway:http-502-outage` |
| `semantic_llm_verified` | `langgraph_semantic_agent` |

`predict_fn` devuelve `strategy` con la etiqueta de evaluación y conserva el
valor original en `raw_strategy`. El golden usa la clave canónica
`payments-gateway:http-502-outage` y expectativas `expected_agent_strategy` con
`langgraph_semantic_agent` o `semantic_short_circuit`.

## Graders

- `duplicate_decision_exact`: exige coincidencia exacta de `is_duplicate` y del
  conjunto `duplicate_of`.
- `short_circuit_strategy`: falla siempre en `heuristic_fallback`; exige
  `semantic_short_circuit` para únicos y `langgraph_semantic_agent` en el resto.
- `dedup_rationale_groundedness`: juez `make_judge` con
  `gemini:/${GEMINI_JUDGE_MODEL}` (por defecto `gemini-2.5-flash`),
  `feedback_value_type=Literal["yes", "no"]` y
  `generate_rationale_first=True`. Sus instrucciones usan únicamente
  `{{ inputs }}`, `{{ outputs }}` y `{{ expectations }}`.

La puntuación de estrategia contrasta el comportamiento del agente con su ruta
esperada; el baseline heurístico no usa el grafo, por lo que no debe interpretarse
su cero en esa métrica como un fallo de su implementación.

## Límites

- Las métricas y los detalles de cada ejecución se conservan en MLflow. Los
  reportes exportados son archivos locales y no se versionan.
- Un juez LLM es probabilístico y puede tener sesgo de auto-preferencia o de
  verbosidad. la justificación previa al veredicto permite revisar su razonamiento,
  pero no garantiza ausencia de sesgos; la revisión humana sigue siendo necesaria.
- El cortocircuito semántico demuestra ausencia de candidatos cercanos, no una
  verdad absoluta sobre duplicidad.
- La suite no instrumenta producción ni cambia contratos de `src/`; cualquier
  discrepancia entre la clave de pagos de runtime y la canónica de evals se
  resuelve aquí, nunca en el dominio o la aplicación.
- Los casos trampa dependen de la calidad de los embeddings y del juez; un
  resultado distinto al esperado debe analizarse como señal, no ajustando el
  golden a la corrida.

## Configuración local

Copiar `.env.example` a `.env` y configurar la clave sin versionarla. Si el puerto
5000 está ocupado en macOS, establecer `MLFLOW_PORT=5001` y
`MLFLOW_TRACKING_URI=http://localhost:5001` antes de iniciar Compose. Cambiar
`GEMINI_JUDGE_MODEL` por un modelo habilitado en la cuenta cuando el modelo
sugerido por la guía no esté disponible. Preferir un modelo distinto del agente. El ejemplo utiliza `gemini-3.5-flash`
como juez y `gemini-3.5-flash-lite` como agente; la función del juez conserva
el valor predeterminado sugerido por la guía cuando no hay variable configurada.
El runner procesa un caso a la vez por defecto; `MLFLOW_GENAI_EVAL_MAX_WORKERS`
permite ajustar esa concurrencia. Registra modelos, versión de MLflow y hash del
dataset para identificar la configuración de cada comparación.
