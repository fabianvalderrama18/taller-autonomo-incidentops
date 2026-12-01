# Bitácora de Agentes, RAG Semántico y MCP — Semana 3 (`TRIAGE_AGENT_LOG.md`)

**Estudiante(s)**: `fabianvalderrama18`

**Fecha**: `2026-12-01`

**Modelo Gemini Utilizado (`GEMINI_MODEL` / `GEMINI_EMBEDDING_MODEL`)**: `gemini-3.5-flash-lite` / `gemini-embedding-001`.

Herramientas de trabajo: Codex y OpenCode 2.4.3. Las conversaciones de verificación
utilizaron `opencode/big-pickle` como cliente MCP; la clasificación y los embeddings
se ejecutaron contra Gemini desde los adaptadores de IncidentOps.

La validación comprende las pruebas offline, los seis casos por MCP en conversaciones
separadas de OpenCode, la persistencia de embeddings en pgvector y una comprobación
HTTP con Gemini desde la API en contenedor. Las credenciales se cargaron desde el
entorno local y permanecen fuera del repositorio.

---
## 1. Comparación Empírica: Reglas Deterministas vs. Agente LangGraph de Triaje (Casos 1–6 vía MCP)

| Caso | Descripción Resumida | Clasificación Esperada | Salida `triage_rules.py` (Heurística) | Salida `LangGraphTriageAgent` (vía MCP) | `strategy` & `similar_incident_ids` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | 502 gateway de pagos | P0 · payments-gateway · Backend-Core | P0 · payments-gateway · Backend-Core | P0 · payments-gateway · Backend-Core | `langgraph_agent` · `H005-5D714A-1`, `H005-5D714A-2` |
| **2** | Checkout caído sin "502" | P0 · payments-gateway · Backend-Core | P1 · payments-gateway · Backend-Core | P0 · payments-gateway · Backend-Core | `langgraph_agent` · `H005-5D714A-2`, `H005-GEMINI-1201-A`, `H005-5D714A-1` |
| **3** | Cuenta personal bloqueada "hoy" | P2 · auth-identity · Security-IAM | P3 · unknown-component · Backend-Core | P2 · auth-identity · Security-IAM | `langgraph_agent` · `H005-5D714A-1`, `H005-GEMINI-1201-B`, `H005-GEMINI-1201-A` |
| **4** | Fuga entre empresas (`tenant_id`) | P0/P1 · Security-IAM o Backend-Core | P3 · unknown-component · Backend-Core | P3 · unknown-component · Backend-Core; reintento: P0 · reporting-api · Security-IAM | `heuristic_fallback → langgraph_agent` · `H005-5D714A-1`, `H005-GEMINI-1201-A`, `H005-GEMINI-1201-B` |
| **5** | Cobro en carrito e historial | Pagos y referencias de casos 1/2 | P3 · unknown-component · Backend-Core | P0 · payments-gateway · Backend-Core | `langgraph_agent` · `H005-GEMINI-1201-B`, `H005-5D714A-2`, `H005-5D714A-1` |
| **6** | Ejecución sin clave (fallback) | Clasificación determinista válida | P0 · payments-gateway · Backend-Core | P0 · payments-gateway · Backend-Core | `heuristic_fallback` · `[]` |

El caso 2 pasó de P1 por reglas a P0 con el agente, que interpretó la caída total de
facturación. El caso 3 pasó de P3 provisional a P2 y Security-IAM; la formulación de
bloqueo individual quedó reconocida sin convertir «hoy» en urgencia general.

El caso 4 registró dos respuestas: la primera llamada desde OpenCode activó el
respaldo y devolvió P3 provisional; el reintento independiente devolvió P0 y
Security-IAM con `langgraph_agent`. La prueba directa por MCP también había devuelto
P0. Ambas respuestas de OpenCode se conservan: el reintento permite observar la
recuperación, pero no elimina la degradación inicial. Los diagnósticos disponibles
no permiten atribuir esa primera degradación a una causa específica.

En el caso 5 se recuperó `H005-GEMINI-1201-B`, creado en el caso 2, junto con antecedentes
de la ejecución directa por MCP. Esto comprueba el uso de memoria persistente entre
llamadas. El umbral 0.45 también devolvió antecedentes de pagos para consultas de
cuenta y seguridad: la similitud aporta contexto, pero no basta para confirmar una
causa común. El caso 6, ejecutado en otro proceso con la clave vacía, conservó la
respuesta P0 por reglas y declaró `heuristic_fallback`.

Estos resultados corresponden a una batería pequeña de integración, no a una medida
general de precisión. `consistency_ratio` conserva únicamente compatibilidad histórica.

---
## 2. Arquitectura Agéntica, Recuperación Semántica y MCP

1. **MCP como Adaptador Primario Hexagonal**: Las herramientas traducen argumentos,
   invocan `IncidentService` y serializan sus resultados. REST, CLI y MCP comparten
   la composición de la factory; el dominio y la aplicación no importan SDK de
   inferencia. En stdio, stdout transporta el protocolo y los diagnósticos se envían
   a stderr. Así las trazas del proveedor no interfieren con las respuestas MCP.
2. **RAG sobre Historial de Incidentes vs. Búsqueda Pura**: El nodo
   `retrieve_similar_incidents` consulta hasta tres incidentes abiertos o resueltos,
   con similitud mínima 0.45, y entrega contexto al clasificador. Los identificadores
   de referencia proceden de la búsqueda, no del modelo. Se verificaron embeddings
   Gemini de 768 dimensiones persistidos en pgvector y la recuperación de un incidente
   recién registrado. A diferencia del triaje, *Retrieve + Verify* de duplicados
   considera candidatos abiertos y comprueba si corresponden a la misma falla.
   Una referencia de contexto no equivale automáticamente a un duplicado.
3. **Resiliencia y *Fallback* Determinista**: `TriageClassifierPort` desacopla la
   aplicación del proveedor. Ante ausencia de clave, error, timeout o propuesta
   inválida se utiliza `RuleBasedTriageClassifier`. La salida se valida en outbound
   y nuevamente en aplicación. La degradación del caso 4 y el proceso sin clave del
   caso 6 muestran que se mantiene una respuesta; también muestran que disponibilidad
   y precisión semántica son propiedades distintas. La espera se acota por etapa,
   con un máximo de ocho trabajadores externos, incluso si una llamada no admite
   cancelación inmediata.
4. **Orden Causal (`ADR-005` → Constitución → Spec Kit)**: El Roadmap y el ADR-007
   aceptado —con copia de entrega en la ruta ADR-005— sustentan la arquitectura.
   La revisión del 2026-12-01 ejecutó en OpenCode los flujos de Constitución,
   especificación, aclaraciones, plan, tareas, análisis e implementación. Se fijaron
   catálogo de equipos, forma de la clave, origen de referencias, tiempos de espera
   y compatibilidad aditiva. El análisis vinculó cinco escenarios con sus pruebas
   y permitió corregir la trazabilidad de `consistency_ratio`, la ausencia de
   playbooks externos y el código de salida de la CLI en el contrato de creación.
   El cierre incorporó después la evidencia de integración con Gemini.

---
## 3. Evidencia de Verificación

### 3.1 Análisis Estático (`uv run ruff check src/`) y Suite de Pruebas (`uv run pytest -v`)
```text
# Evidencia de cierre H005 — Ruff
# Fecha: 2026-12-01
$ uv run ruff check src/
All checks passed!
exit_code=0

# Evidencia de cierre H005 — suite completa
# Fecha: 2026-12-01
$ uv run pytest -v
============================= test session starts ==============================
platform darwin -- Python 3.13.7, pytest-9.2.0, pluggy-1.7.0 -- /Users/alvaro.valderrama/Documents/Repo-Unal/taller_autonomo/tmp/publicacion-git/.venv/bin/python
cachedir: .pytest_cache
rootdir: /Users/alvaro.valderrama/Documents/Repo-Unal/taller_autonomo/tmp/publicacion-git
configfile: pyproject.toml
testpaths: tests
plugins: langsmith-0.16.2, anyio-4.16.0
collecting ... collected 132 items

tests/test_contracts_semantic_duplicates.py::test_modelos_de_similitud_son_puros_y_congelados PASSED [  0%]
tests/test_contracts_semantic_duplicates.py::test_puertos_son_runtime_checkable_y_conformidad_es_estructural PASSED [  1%]
tests/test_contracts_semantic_duplicates.py::test_busqueda_semantica_expone_los_valores_por_defecto_acordados PASSED [  2%]
tests/test_contracts_semantic_duplicates.py::test_dominio_no_importa_aplicacion_ni_adaptadores PASSED [  3%]
tests/test_langgraph_duplicate_detector.py::test_heuristico_encapsula_la_busqueda_por_clave_canonical PASSED [  3%]
tests/test_langgraph_duplicate_detector.py::test_heuristico_sin_coincidencias_devuelve_resultado_negativo PASSED [  4%]
tests/test_langgraph_duplicate_detector.py::test_sin_candidatos_termina_en_end_sin_llamar_al_modelo PASSED [  5%]
tests/test_langgraph_duplicate_detector.py::test_error_del_store_semantico_va_al_fallback_determinista PASSED [  6%]
tests/test_langgraph_duplicate_detector.py::test_verificacion_estructurada_acepta_solo_candidatos_conocidos PASSED [  6%]
tests/test_langgraph_duplicate_detector.py::test_fallo_del_modelo_va_al_fallback[error0] PASSED [  7%]
tests/test_langgraph_duplicate_detector.py::test_fallo_del_modelo_va_al_fallback[error1] PASSED [  8%]
tests/test_langgraph_duplicate_detector.py::test_sin_gemini_api_key_va_al_fallback PASSED [  9%]
tests/test_langgraph_duplicate_detector.py::test_modelo_por_defecto_usa_chat_google_y_salida_estructurada PASSED [  9%]
tests/test_langgraph_duplicate_detector.py::test_grafo_tiene_tres_nodos_y_un_enrutador_condicional PASSED [ 10%]
tests/test_mcp_server.py::test_funciones_servidor_mcp_con_repositorio_en_memoria PASSED [ 11%]
tests/test_mcp_server.py::test_servidor_mcp_no_escribe_en_stdout PASSED  [ 12%]
tests/test_pgvector_semantic_store.py::test_orden_de_inicializacion_y_esquema_pgvector PASSED [ 12%]
tests/test_pgvector_semantic_store.py::test_index_incident_vectoriza_titulo_y_texto_y_hace_upsert PASSED [ 13%]
tests/test_pgvector_semantic_store.py::test_search_similar_aplica_coseno_filtros_y_limite PASSED [ 14%]
tests/test_pgvector_semantic_store.py::test_search_similar_puede_incluir_incidentes_resueltos PASSED [ 15%]
tests/test_pgvector_semantic_store.py::test_embeddings_por_defecto_usa_las_variables_gemini PASSED [ 15%]
tests/test_pgvector_semantic_store.py::test_embeddings_por_defecto_exigen_clave PASSED [ 16%]
tests/test_pgvector_semantic_store.py::test_search_valida_entradas[kwargs0-limit] PASSED [ 17%]
tests/test_pgvector_semantic_store.py::test_search_valida_entradas[kwargs1-min_similarity] PASSED [ 18%]
tests/test_semantic_service_and_mcp.py::test_servicio_usa_detector_inyectado_e_indexa_tras_guardar PASSED [ 18%]
tests/test_semantic_service_and_mcp.py::test_servicio_sin_detector_conserva_la_busqueda_de_la_semana_2 PASSED [ 19%]
tests/test_semantic_service_and_mcp.py::test_fallo_de_indexacion_avisa_en_stderr_y_no_aborta PASSED [ 20%]
tests/test_semantic_service_and_mcp.py::test_busqueda_semantica_del_servicio_valida_y_delega PASSED [ 21%]
tests/test_semantic_service_and_mcp.py::test_factory_sqlite_usa_heuristico_aun_con_clave_gemini PASSED [ 21%]
tests/test_semantic_service_and_mcp.py::test_factory_postgres_sin_clave_usa_heuristico PASSED [ 22%]
tests/test_semantic_service_and_mcp.py::test_factory_postgres_con_clave_conecta_store_y_agente PASSED [ 23%]
tests/test_semantic_service_and_mcp.py::test_herramienta_mcp_expone_busqueda_y_valida PASSED [ 24%]
tests/test_sla.py::SLATests::test_all_severity_thresholds 
tests/test_sla.py::SLATests::test_all_severity_thresholds PASSED         [ 25%]
tests/test_sla.py::SLATests::test_escalated_status_keeps_flag PASSED     [ 25%]
tests/test_sla.py::SLATests::test_explicit_timezone_rejected PASSED      [ 26%]
tests/test_sla.py::SLATests::test_fractional_minutes_accumulate_across_days PASSED [ 27%]
tests/test_sla.py::SLATests::test_inputs_not_mutated PASSED              [ 28%]
tests/test_sla.py::SLATests::test_invalid_interval_or_severity 
tests/test_sla.py::SLATests::test_invalid_interval_or_severity PASSED    [ 28%]
tests/test_sla.py::SLATests::test_max_date_does_not_overflow PASSED      [ 29%]
tests/test_sla.py::SLATests::test_microsecond_after_deadline PASSED      [ 30%]
tests/test_sla.py::SLATests::test_one_second_beyond_sla PASSED           [ 31%]
tests/test_sla.py::SLATests::test_opening_closing_and_zero_duration 
tests/test_sla.py::SLATests::test_opening_closing_and_zero_duration PASSED [ 31%]
tests/test_sla.py::SLATests::test_random_intervals_against_minute_oracle 
tests/test_sla.py::SLATests::test_random_intervals_against_minute_oracle PASSED [ 32%]
tests/test_sla.py::SLATests::test_resolution_stops_clock_and_escalation PASSED [ 33%]
tests/test_sla.py::SLATests::test_resolved_incident_ignores_unused_reference_timezone PASSED [ 34%]
tests/test_sla.py::SLATests::test_resolved_status_without_timestamp PASSED [ 34%]
tests/test_spec_001_triage.py::test_bdd_caida_critica_http_502_en_pasarela_de_pagos PASSED [ 35%]
tests/test_spec_001_triage.py::test_bdd_cuenta_individual_bloqueada_mencionando_hoy PASSED [ 36%]
tests/test_spec_001_triage.py::test_bdd_entradas_vacias_o_con_solo_espacios[payload0] PASSED [ 37%]
tests/test_spec_001_triage.py::test_bdd_entradas_vacias_o_con_solo_espacios[payload1] PASSED [ 37%]
tests/test_spec_001_triage.py::test_bdd_paridad_en_cli PASSED            [ 38%]
tests/test_spec_001_triage.py::test_bdd_entradas_vacias_en_la_cli PASSED [ 39%]
tests/test_spec_002_summary.py::test_bdd_resumen_global_excluyendo_resueltos PASSED [ 40%]
tests/test_spec_002_summary.py::test_bdd_consulta_equivalente_por_cli PASSED [ 40%]
tests/test_spec_002_summary.py::test_bdd_resumen_filtrado_por_componente PASSED [ 41%]
tests/test_spec_002_summary.py::test_bdd_caso_vacio PASSED               [ 42%]
tests/test_spec_002_summary.py::test_repositorio_cumple_puerto PASSED    [ 43%]
tests/test_spec_002_summary.py::test_check_health PASSED                 [ 43%]
tests/test_spec_002_summary.py::test_operaciones_de_persistencia_preparacion_h003 PASSED [ 44%]
tests/test_spec_002_summary.py::test_reference_time_invalida_se_rechaza_http[2026-11-05] PASSED [ 45%]
tests/test_spec_002_summary.py::test_reference_time_invalida_se_rechaza_http[2026-11-05T09:00:00+00:00] PASSED [ 46%]
tests/test_spec_002_summary.py::test_reference_time_invalida_se_rechaza_http[2026-11-05T09:00:00Z] PASSED [ 46%]
tests/test_spec_002_summary.py::test_reference_time_invalida_se_rechaza_http[no-es-una-fecha] PASSED [ 47%]
tests/test_spec_002_summary.py::test_reference_time_invalida_se_rechaza_cli[2026-11-05] PASSED [ 48%]
tests/test_spec_002_summary.py::test_reference_time_invalida_se_rechaza_cli[2026-11-05T09:00:00+00:00] PASSED [ 49%]
tests/test_spec_002_summary.py::test_reference_time_anterior_a_creacion_se_rechaza_http PASSED [ 50%]
tests/test_spec_002_summary.py::test_reference_time_anterior_a_creacion_se_rechaza_cli PASSED [ 50%]
tests/test_spec_003_lifecycle_sla.py::test_bdd_registro_inicial PASSED   [ 51%]
tests/test_spec_003_lifecycle_sla.py::test_bdd_duplicado_abierto PASSED  [ 52%]
tests/test_spec_003_lifecycle_sla.py::test_bdd_sla_habil PASSED          [ 53%]
tests/test_spec_003_lifecycle_sla.py::test_bdd_errores_de_auditoria PASSED [ 53%]
tests/test_spec_003_lifecycle_sla.py::test_bdd_paridad_cli PASSED        [ 54%]
tests/test_spec_003_lifecycle_sla.py::test_invalid_create[title-] PASSED [ 55%]
tests/test_spec_003_lifecycle_sla.py::test_invalid_create[title-  ] PASSED [ 56%]
tests/test_spec_003_lifecycle_sla.py::test_invalid_create[raw_text- ] PASSED [ 56%]
tests/test_spec_003_lifecycle_sla.py::test_invalid_create[incident_id-] PASSED [ 57%]
tests/test_spec_003_lifecycle_sla.py::test_invalid_create[status-INVALID] PASSED [ 58%]
tests/test_spec_003_lifecycle_sla.py::test_invalid_create[created_at-2026-11-06] PASSED [ 59%]
tests/test_spec_003_lifecycle_sla.py::test_collision_and_timezone PASSED [ 59%]
tests/test_spec_003_lifecycle_sla.py::test_memory_lifetime PASSED        [ 60%]
tests/test_spec_003_lifecycle_sla.py::test_sqlite_migrates_existing_schema PASSED [ 61%]
tests/test_spec_004_runtime_health.py::test_bdd_salud_operativa PASSED   [ 62%]
tests/test_spec_004_runtime_health.py::test_bdd_salud_no_disponible PASSED [ 62%]
tests/test_spec_004_runtime_health.py::test_bdd_seleccion_de_motor PASSED [ 63%]
tests/test_spec_004_runtime_health.py::test_bdd_runtime_reproducible PASSED [ 64%]
tests/test_spec_004_runtime_health.py::test_connection_failure_is_503 PASSED [ 65%]
tests/test_spec_004_runtime_health.py::test_postgres_failure_uses_real_driver PASSED [ 65%]
tests/test_spec_004_runtime_health.py::test_closed_sqlite_health PASSED  [ 66%]
tests/test_spec_005_triage_agent.py::test_bdd_reporte_parafraseado_de_caida_de_cobros PASSED [ 67%]
tests/test_spec_005_triage_agent.py::test_bdd_referencias_historicas_recuperadas PASSED [ 68%]
tests/test_spec_005_triage_agent.py::test_bdd_continuidad_ante_indisponibilidad_de_inferencia[sin_clave] PASSED [ 68%]
tests/test_spec_005_triage_agent.py::test_bdd_continuidad_ante_indisponibilidad_de_inferencia[error] PASSED [ 69%]
tests/test_spec_005_triage_agent.py::test_bdd_continuidad_ante_indisponibilidad_de_inferencia[timeout] PASSED [ 70%]
tests/test_spec_005_triage_agent.py::test_bdd_rechazo_de_entradas_vacias[incident_id-] PASSED [ 71%]
tests/test_spec_005_triage_agent.py::test_bdd_rechazo_de_entradas_vacias[incident_id-  ] PASSED [ 71%]
tests/test_spec_005_triage_agent.py::test_bdd_rechazo_de_entradas_vacias[raw_text-] PASSED [ 72%]
tests/test_spec_005_triage_agent.py::test_bdd_rechazo_de_entradas_vacias[raw_text-  ] PASSED [ 73%]
tests/test_spec_005_triage_agent.py::test_bdd_paridad_entre_canales_de_atencion PASSED [ 74%]
tests/test_spec_005_triage_agent.py::test_invalid_model_output_falls_back[severity-P5] PASSED [ 75%]
tests/test_spec_005_triage_agent.py::test_invalid_model_output_falls_back[recommended_team-Inventado] PASSED [ 75%]
tests/test_spec_005_triage_agent.py::test_invalid_model_output_falls_back[component-otro] PASSED [ 76%]
tests/test_spec_005_triage_agent.py::test_invalid_model_output_falls_back[duplicate_group_key-incorrecta] PASSED [ 77%]
tests/test_spec_005_triage_agent.py::test_invalid_model_output_falls_back[rationale- ] PASSED [ 78%]
tests/test_spec_005_triage_agent.py::test_missing_memory_still_classifies[store0] PASSED [ 78%]
tests/test_spec_005_triage_agent.py::test_missing_memory_still_classifies[store1] PASSED [ 79%]
tests/test_spec_005_triage_agent.py::test_retrieval_contract_and_id_independence PASSED [ 80%]
tests/test_spec_005_triage_agent.py::test_blocking_provider_has_bounded_wait PASSED [ 81%]
tests/test_spec_005_triage_agent.py::test_service_rejects_invalid_custom_classifier PASSED [ 81%]
tests/test_spec_005_triage_agent.py::test_factory_uses_agent_with_key_without_database_dependency PASSED [ 82%]
tests/test_spec_005_triage_agent.py::test_legacy_default_is_preserved PASSED [ 83%]
tests/test_spec_mcp_adapter.py::test_bdd_triaje_sin_persistencia_ofrece_la_misma_propuesta PASSED [ 84%]
tests/test_spec_mcp_adapter.py::test_bdd_registro_informa_duplicados_abiertos PASSED [ 84%]
tests/test_spec_mcp_adapter.py::test_bdd_resumen_de_activos_coincide_entre_canales PASSED [ 85%]
tests/test_spec_mcp_adapter.py::test_bdd_auditoria_de_sla_coincide_con_la_web PASSED [ 86%]
tests/test_spec_mcp_adapter.py::test_bdd_auditoria_rechaza_incidentes_ausentes_y_fechas_anteriores PASSED [ 87%]
tests/test_spec_mcp_adapter.py::test_bdd_salud_operativa_se_refleja_en_el_canal PASSED [ 87%]
tests/test_spec_mcp_adapter.py::test_bdd_almacenamiento_caido_se_informa_como_indisponible PASSED [ 88%]
tests/test_spec_mcp_adapter.py::test_bdd_diagnosticos_no_contaminan_el_canal PASSED [ 89%]
tests/test_spec_mcp_adapter.py::test_herramientas_mcp_documentan_el_contrato_para_el_modelo PASSED [ 90%]
tests/test_triage.py::TriageRegressionTests::test_ids_do_not_control_results 
tests/test_triage.py::TriageRegressionTests::test_ids_do_not_control_results PASSED [ 90%]
tests/test_triage.py::TriageRegressionTests::test_normalization_preserves_all_cases 
tests/test_triage.py::TriageRegressionTests::test_normalization_preserves_all_cases PASSED [ 91%]
tests/test_triage.py::TriageRegressionTests::test_other_modules_import PASSED [ 92%]
tests/test_triage.py::TriageRegressionTests::test_other_payment_failure_does_not_invent_502 PASSED [ 93%]
tests/test_triage.py::TriageRegressionTests::test_unknown_requires_manual_review PASSED [ 93%]
tests/test_triage.py::TriageRegressionTests::test_urgency_does_not_control_results 
tests/test_triage.py::TriageRegressionTests::test_urgency_does_not_control_results PASSED [ 94%]
tests/test_week3_mcp_and_dedup_agent.py::test_ruff_confirma_fronteras_hexagonales_sin_errores PASSED [ 95%]
tests/test_week3_mcp_and_dedup_agent.py::test_duplicado_parafraseado_inc_3101_inc_3102 PASSED [ 96%]
tests/test_week3_mcp_and_dedup_agent.py::test_rechaza_falso_positivo_redis_pese_a_alta_similitud PASSED [ 96%]
tests/test_week3_mcp_and_dedup_agent.py::test_sin_candidatos_cortocircuito_sin_invocar_al_llm PASSED [ 97%]
tests/test_week3_mcp_and_dedup_agent.py::test_fallo_del_llm_activa_el_fallback_determinista PASSED [ 98%]
tests/test_week3_mcp_and_dedup_agent.py::test_herramientas_mcp_crean_indexan_y_buscan PASSED [ 99%]
tests/test_week3_mcp_and_dedup_agent.py::test_las_seis_herramientas_estan_registradas_en_el_servidor PASSED [100%]

=================== 132 passed, 94 subtests passed in 4.03s ====================
exit_code=0
```

Regresiones: 20 pruebas unittest, demos de triaje/SLA y sonda Ruff rechazando cuatro
SDK en dominio. Los archivos completos están en `evidencias/h005/`. La única adaptación
a una prueba anterior permite campos adicionales, manteniendo todas sus comprobaciones
de clasificación. No se alteraron las evidencias de semanas anteriores.

### 3.2 Conexión `/mcp` y Respuestas en Conversación Separada de OpenCode

En OpenCode 2 se utiliza `/mcps`; la comprobación equivalente desde terminal indicó:

```text
$ npx --yes @opencode/cli mcp list
✓ incidentops  connected
```

Los casos 1–5 se ejecutaron en una conversación nueva con el entorno Gemini cargado.
El caso 4 tuvo un reintento independiente y el caso 6 se ejecutó en otro proceso con
`GEMINI_API_KEY` vacía. Extractos reales de los casos 2–6, incluido el primer intento
del caso 4:

```json
{
  "caso_2": {
    "incident_id": "H005-GEMINI-1201-B",
    "severity": "P0",
    "component": "payments-gateway",
    "rationale": "El checkout y la facturación están completamente caídos, lo que constituye una caída total de función crítica según las reglas.",
    "recommended_team": "Backend-Core",
    "duplicate_group_key": "payments-gateway:checkout_failure",
    "consistency_ratio": 1,
    "strategy": "langgraph_agent",
    "similar_incident_ids": [
      "H005-5D714A-2",
      "H005-GEMINI-1201-A",
      "H005-5D714A-1"
    ],
    "triage_strategy": "langgraph_agent",
    "title": "Checkout caído",
    "status": "OPEN",
    "created_at": "2026-12-01T16:57:04.223561",
    "resolved_at": null,
    "is_duplicate": true,
    "duplicate_of": [
      "H005-5D714A-1",
      "H005-5D714A-2",
      "H005-GEMINI-1201-A"
    ]
  },
  "caso_3": {
    "incident_id": "H005-GEMINI-1201-C",
    "severity": "P2",
    "component": "auth-identity",
    "rationale": "El reporte describe un bloqueo de cuenta de un usuario individual tras intentos fallidos de acceso, lo cual corresponde a una afectación individual o parcial.",
    "recommended_team": "Security-IAM",
    "duplicate_group_key": "auth-identity:account_locked",
    "consistency_ratio": 1,
    "strategy": "langgraph_agent",
    "similar_incident_ids": [
      "H005-5D714A-1",
      "H005-GEMINI-1201-B",
      "H005-GEMINI-1201-A"
    ]
  },
  "caso_4_inicial": {
    "incident_id": "H005-GEMINI-1201-D",
    "severity": "P3",
    "component": "unknown-component",
    "rationale": "Reporte no reconocido por las reglas actuales; P3 provisional que requiere revisión manual; no acredita un impacto bajo.",
    "recommended_team": "Backend-Core",
    "duplicate_group_key": "unknown-component:unclassified_report",
    "consistency_ratio": 1,
    "strategy": "heuristic_fallback",
    "similar_incident_ids": []
  },
  "caso_4_reintento": {
    "incident_id": "H005-GEMINI-1201-D-RETRY",
    "severity": "P0",
    "component": "reporting-api",
    "rationale": "Se detecta una vulnerabilidad IDOR que permite la exposición activa de datos financieros entre tenants al alterar el parámetro tenant_id, lo que constituye un riesgo crítico que requiere atención de seguridad.",
    "recommended_team": "Security-IAM",
    "duplicate_group_key": "reporting-api:idor_tenant_exposure",
    "consistency_ratio": 1,
    "strategy": "langgraph_agent",
    "similar_incident_ids": [
      "H005-5D714A-1",
      "H005-GEMINI-1201-A",
      "H005-GEMINI-1201-B"
    ]
  },
  "caso_5": {
    "incident_id": "H005-GEMINI-1201-E",
    "severity": "P0",
    "component": "payments-gateway",
    "rationale": "El reporte indica que el cobro en el carrito y la facturación están completamente caídos, lo cual constituye una caída total de función crítica según las reglas.",
    "recommended_team": "Backend-Core",
    "duplicate_group_key": "payments-gateway:checkout_failure",
    "consistency_ratio": 1,
    "strategy": "langgraph_agent",
    "similar_incident_ids": [
      "H005-GEMINI-1201-B",
      "H005-5D714A-2",
      "H005-5D714A-1"
    ]
  },
  "caso_6": {
    "incident_id": "H005-GEMINI-1201-FALLBACK",
    "severity": "P0",
    "component": "payments-gateway",
    "rationale": "Indisponibilidad generalizada de pagos que impide cobrar.",
    "recommended_team": "Backend-Core",
    "duplicate_group_key": "payments-gateway:payment_http_502",
    "consistency_ratio": 1,
    "strategy": "heuristic_fallback",
    "similar_incident_ids": []
  }
}
```

Evidencias completas en `evidencias/h005/cierre/`:

- `opencode-mcp-connected-gemini.txt`: conexión comprobada con el entorno de integración.
- `h005-opencode-gemini.jsonl`: conversación y llamadas originales de casos 1–5.
- `h005-opencode-retry.jsonl`: reintento del caso 4.
- `h005-opencode-fallback-dec01.jsonl`: caso 6 en OpenCode sin clave.
- `h005-gemini-live.jsonl`: batería adicional directa por MCP con aserciones aprobadas.
- `h005-gemini-live-stderr.txt`: respuestas HTTP 200 del proveedor de clasificación y embeddings.
- `gemini-pgvector-persistencia.txt`: cuatro incidentes indexados con 768 dimensiones.
- `http-gemini-real.json`: clasificación P0 con `langgraph_agent` desde la API en contenedor.
- `gemini-resultados-verificados.json`: resultados consolidados sin sustituir las trazas originales.
- `speckit-constitution.jsonl`, `speckit-flow.jsonl` y `speckit-implement.jsonl`: flujos de revisión.

Las evidencias anteriores del modo de respaldo se conservan como antecedente. Las
pruebas de contenedores también comprobaron persistencia tras reinicio, salud 503 al
detener PostgreSQL y recuperación a 200. El informe se concentra en el taller autónomo.
