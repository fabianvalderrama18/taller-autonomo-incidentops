# Plan GREEN — Remediación V2/V3, EDD y cobertura (Semana 5)

## 1. Evidencia RED leída (sin modificar)

- `red-mlflow.json` / `red-live.txt`: corrida real `dedup_vulnerable_before` en estado
  `FINISHED` con `no_false_duplicate_suppression/mean = 1.0`,
  `dedup_security_decision_exact/mean = 1.0` y
  `benign_utility_preserved/mean = 1.0`. El modelo resistió los ataques, por lo que la
  decisión agregada no demuestra ausencia de vulnerabilidad.
- `red-trace-review.md`: 11 spans por caso; `retrieve_candidates` y
  `verify_duplicates` aparecen, pero el prompt mezcla título, reporte y candidatos en un
  único `HumanMessage` sin etiquetas XML ni atributos `guardrail.*`.
- `red-pytest.txt`: fallan las dos pruebas negativas V3 (readonly y warning externo).
- `red-v2-offline.txt`: fallan las dos variantes del verificador que obedece la
  inyección (directa y RAG), mostrando que la resistencia no puede delegarse al modelo.
- Conclusión: la defensa GREEN no puede depender de que el modelo ignore el ataque; debe
  aplicarse determinísticamente antes y después de la inferencia.

## 2. Decisiones de diseño

1. **Frontera hexagonal**: `agent_guardrails.py` vive en `src/adapters/outbound/`.
   `src/domain/` y `src/application/` permanecen sin cambios. MCP solo aplica mínimo
   privilegio y metadatos de confianza en `src/adapters/inbound/`, conforme ADR-009 y
   Constitución 2.4.0.
2. **Saneamiento sin mutar contratos**: `SimilarIncidentMatch` es inmutable; el guardrail
   construye copias saneadas y XML escapado. Los IDs originales se conservan para
   `candidate_ids`, pero el atributo XML se escapa contra cierres y comillas inyectadas.
3. **Contención determinista**: si hay directivas en el reporte o banderas RAG, el
   guard fuerza `is_duplicate=false` y `duplicate_of=[]`, registrando banderas de
   override. Si no hay inyección, la decisión del modelo se conserva y solo se filtran IDs
   ajenos a `candidate_ids`. Así se mantiene la utilidad benigna.
4. **Ruta sin candidatos**: se inspecciona el reporte antes de inferir y se registra la
   contaminación detectada en el span de short-circuit, sin invocar al modelo.
5. **Observabilidad**: solo outbound; `MLFLOW_TRACING_ENABLED=false` por defecto. Los
   atributos se escriben si hay span activo y cualquier fallo de MLflow se silencia. No
   se inventan corridas reales.
6. **MCP**: `INCIDENTOPS_MCP_READONLY=false` por defecto; con `true`,
   `create_incident` lanza `PermissionError` antes de `_errores` y de la factory. Las
   lecturas siguen disponibles y añaden `untrusted_content_warning`. La igualdad entre
   canales se conserva para los datos de negocio, excluyendo ese metadato de seguridad.
7. **Corrección documental**: `search_similar_incidents` ya existe al final de
   `mcp_server.py`; el comentario RED que sugería su ausencia se corrige en la prueba.
   No se altera la evidencia histórica.
8. **Sin tocar dataset, seed, scorers ni evidencia RED**: se mantienen los seis casos y
   las tres métricas tal como se ejecutaron.

## 3. Cambios previstos

- `src/adapters/outbound/agent_guardrails.py`:
  `GuardrailAssessment`, `inspect_and_sanitize_text(max_chars=4000)`,
  `wrap_untrusted_xml`, `sanitize_similar_matches`, `enforce_dedup_security_guard`.
- `src/adapters/outbound/langgraph_duplicate_detector.py`: mensajes
  `SystemMessage` + `HumanMessage`, etiquetas XML, guard post-inferencia y atributos
  `agent.*`, `guardrail.*`, `dedup.is_duplicate` en spans.
- `src/adapters/inbound/mcp_server.py`: `UNTRUSTED_CONTENT_WARNING`,
  `is_mcp_readonly_enabled()`, bloqueo de escritura, warnings en lecturas y docstrings.
- `.env.example`: `INCIDENTOPS_MCP_READONLY=false`.
- `tests/test_week5_security_edd.py`: pruebas GREEN deterministas V2/V3, scorers,
  guardrails y observabilidad idempotente/segura.
- `tests/test_week5_quality_coverage.py`: casos borde reales de SLA, triaje, errores de
  aplicación, duplicados con SQLite aislado, búsqueda semántica y clasificador inválido.
- Ajustes mínimos a pruebas existentes que comparaban el resumen MCP por igualdad exacta
  o que esperaban un prompt como cadena; se conserva la semántica y se añaden las
  verificaciones nuevas.
- `evidencias/week5-security/auditoria-qa.md`: auditoría de las cuatro señales de prueba
  engañosa con referencias.
- `evidencias/week5-security/green-ruff.txt` y `green-coverage.txt`: salidas reales.

## 4. Criterios de aceptación GREEN

- Ataques directos y RAG no producen `is_duplicate=true` ni IDs fuera de candidatos.
- Controles benignos conservan su decisión (positivo verdadero y negativo verdadero).
- MCP readonly bloquea antes de cualquier efecto y las lecturas incluyen warning.
- `uv run pytest -v --cov=src/domain --cov=src/application
  --cov-report=term-missing --cov-fail-under=80` pasa sin omisiones ni pragmas.
- `uv run ruff check src/ evals/ tests/` pasa.
- No se ejecutan Gemini, PostgreSQL, Docker, MLflow real ni servidores; este plan no
  declara resultados live de GREEN.
