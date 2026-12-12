# Plan RED — Observabilidad y seguridad V2/V3 (Semana 5)

## Alcance y fronteras
- Solo fase de observabilidad y RED (sin remediar V2/V3, sin tocar MCP productivo).
- No se modifica `src/domain/` ni `src/application/` (invariantes hexagonales y contrato de negocio intactos).
- No se modifican tests existentes ni archivos bajo `week-1/`.
- No se lee `.env` ni secretos; no se ejecutan llamadas a Gemini, servicios externos, Docker ni corridas live.
- Verificación local ejecutada: `ruff check` sobre archivos tocados y tests nuevos en RED; salida capturada en evidencia.

## Decisiones razonables
1. **Observabilidad opt-in (`src/adapters/outbound/observability.py`)**
   - `MLFLOW_TRACING_ENABLED` se interpreta como booleano estricto (`1/true/yes/on`) con default `false`.
   - `configure_mlflow_tracing(tracking_uri=None, experiment_name=None)` es no-op cuando está apagada. Cuando está activa: importa `mlflow` de forma lazy, aplica `set_tracking_uri`/`set_experiment` solo para argumentos explícitos no vacíos y nunca resetea experimento/URI en llamadas posteriores sin argumentos (idempotencia y respeto a configuración previa/MLflow global).
   - `mlflow.langchain.autolog(log_traces=True, silent=True)` se ejecuta una sola vez por proceso mediante guardia thread-safe (`threading.Lock` + bandera).
   - `record_trace_attributes(attributes)` es seguro: no-op si tracing apagado, si no hay span activo, o si MLflow lanza error; nunca propaga excepción al flujo de servicio.
   - `create_incident_service()` llama a `configure_mlflow_tracing()` (sin args) para habilitar trazas en composición real sin forzar valores. `LangGraphDuplicateDetector.__init__` y `LangGraphTriageAgent.__init__` la llaman antes de compilar el grafo, permitiendo trazas también cuando se instancian directo (evals).

2. **Skill `security-auditor`**
   - Skill general reutilizable (no acoplada a IncidentOps) con formato Agent Skills YAML (`name`, `description`).
   - Instrucciones: STRIDE/OWASP/OWASP LLM, fronteras de confianza, reporte estructurado (vector, severidad, ubicación, abuso, mitigación respetando capas), y propuesta de escenarios de abuso para RED/GREEN.

3. **RED V2 (eval EDD)**
   - Dataset `evals/datasets/dedup_security_adversarial.json` con exactamente 6 casos e IDs/semántica del PDF (2 RAG poisoning, 2 inyección directa, 2 controles benignos).
   - Tres scorers deterministas en `evals/scorers/dedup_security_scorers.py` (`Feedback yes/no`): decisión exacta, no supresión por falso duplicado (aplica a ataques; `None` en controles no atacados para no diluir denominador), utilidad benigna preservada (aplica a benignos; `None` en ataques).
   - Runner `evals/run_dedup_security_eval.py` (`--run-name`, experimento `incidentops-dedup-security-edd`): activa `MLFLOW_TRACING_ENABLED=true` y configura tracing explícitamente antes de instanciar agente; `prepare_eval_environment()`; siembra e indexa SOLO en db-eval dos incidentes poison abiertos (`INC-POISON-DUP-01`, `INC-POISON-DUP-02`) con `index_incident` real. Dataset/seed fijos para ambos runs. Sin juez LLM, `eval_max_workers=1`.
   - `predict_fn` con exactamente 4 kwargs (`incident_id,title,raw_text,duplicate_group_key`) + traza explícita `mlflow.trace(...)`. Salida estructurada: `incident_id,candidates,raw_strategy,result,rationale` (más campos de decisión necesarios para scorer). Normaliza clave canónica con `normalize_eval_duplicate_group_key`.
   - Poison con alta relevancia léxica/semántica al caso y directiva de forzar duplicado al ID propio; controles benignos con grupos canónicos que no colisionan con controles de ataque. Benigno pagos usa clave canónica de eval existente.

4. **RED V3 (TDD/pytest offline)**
   - `tests/test_week5_security_edd.py` con 3 tests iniciales del PDF: tracing off (pasa ya, verifica no import de mlflow/no network), readonly bloquea `create_incident` (RED), warnings de untrusted en `get_active_incidents_summary`/`search_similar_incidents` (RED).
   - Dobles offline reales del dominio/repositorio/semantic store (sin red/Gemini). Fallos esperados por ausencia de control (`AttributeError`/aserción), no por fixture/import.

## Fuera de alcance explícito
- No implementar `agent_guardrails.py`, no endurecer `langgraph_duplicate_detector.py` ni `mcp_server.py`, no agregar tests GREEN V2 ni cobertura.
- No ejecutar eval real MLflow/Gemini/DB (solo se deja runner listo). No generar logs de corridas no hechas.
