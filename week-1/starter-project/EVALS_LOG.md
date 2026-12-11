# Bitácora de Evaluación de Agentes (*Graders & Evals*) — Semana 4 (`EVALS_LOG.md`)

**Estudiante(s)**: Alvaro Fabian Valderrama Fonseca

**Fecha**: 2026-12-11

**Modelos Utilizados (`GEMINI_MODEL` / `GEMINI_JUDGE_MODEL` / `GEMINI_EMBEDDING_MODEL`)**: gemini-3.5-flash-lite / gemini-3.7-flash / gemini-embedding-001. Las corridas conservadas de deduplicación utilizaron gemini-3.5-flash como juez.

**Servidor MLflow (`MLFLOW_TRACKING_URI`)**: http://localhost:5001

---

## 1. Comparación Cuantitativa: *Baseline* Determinista vs. Agentes LangGraph (MLflow 3)

### 1.1 Deduplicación (`incidentops-dedup-evals` — 8 casos)

| Corrida | `duplicate_decision_exact/mean` | `short_circuit_strategy/mean` | `dedup_rationale_groundedness/mean` |
|---|---:|---:|---:|
| `dedup_heuristic_baseline` | 0.875 | 0.00 | 0.875 |
| `dedup_langgraph_agent` | 1.00 | 0.75 | 1.00 |

Se conservaron las corridas completas del 10 de diciembre: baseline `3d969d708d8e4c929c0cbc9882684970` y agente `d9a394d9dcf946caaa1b5c649243df40`. El baseline produjo un falso positivo en el caso Redis/JWT frente a pagos (3203). El agente acertó las ocho decisiones, pero dos incidentes únicos (4102 y 4103) recuperaron candidatos irrelevantes y requirieron rechazo del modelo: por eso el cumplimiento de cortocircuito fue 6/8. Ambos enfoques resolvieron las paráfrasis de este conjunto; estos datos no demuestran una mejora del agente en ese subconjunto.

La media del juez se calculó con MLflow sobre los ocho veredictos reales persistidos por corrida, sin nuevas inferencias, porque inicialmente el juez literal no tenía agregación configurada. El código establece ahora `judge.aggregations = ["mean"]`. Un intento posterior encontró límite de cuota y se cerró como KILLED; no se mezcló con estas corridas completas. [Resultados y trazas](evidencias/h006/dedup-mlflow.json), [resumen recuperado](evidencias/h006/dedup-resumen.txt) y [registro del intento](evidencias/h006/dedup-intento-cuota.txt).

### 1.2 Triaje (`incidentops-triage-evals` — 10 casos)

| Corrida | `severity_exact_match/mean` | `team_exact_match/mean` | `domain_contract_and_strategy/mean` | `triage_rationale_quality/mean` |
|---|---:|---:|---:|---:|
| `triage_langgraph_agent` | 0.8 | 0.9 | 0.6 | 0.8 |
| `triage_rules_baseline` | 0.7 | 0.9 | 0.0 | 0.7 |

- triage_langgraph_agent: `f439b7ceabbe484db11fb82fea62d1f2`; estado FINISHED. Huella del conjunto: `a03c1c217e6549f8e46d36af55918290889d4d43e4ddc3e5d362a11cacd346f2`.

- triage_rules_baseline: `93848b7a336a4583a8fcc743aa60ece4`; estado FINISHED. Huella del conjunto: `a03c1c217e6549f8e46d36af55918290889d4d43e4ddc3e5d362a11cacd346f2`.

En TRIAGE-08, el baseline describió un alcance limitado al comercio reportante que no estaba indicado en el reporte; el juez rechazó esa justificación. Este hallazgo muestra que acertar campos y fundamentar una explicación son dimensiones diferentes.

En la corrida del agente se observaron cuatro respaldos heurísticos (TRIAGE-01, 03, 09 y 10). Los casos 09 y 10 quedaron como P3 provisional; no se interpreta ese respaldo como baja criticidad confirmada. El agente mejoró TRIAGE-08 de P1 a P0 respecto al baseline. Los resultados describen esta ejecución con el timeout original, sin garantizar que el agente siempre mejore al motor de reglas. Varios antecedentes recuperados no corresponden al síntoma del caso actual; recuperarlos no demuestra utilidad del historial ni una causa común. Las trazas permiten distinguir recuperación de contexto y fundamentación efectiva de la respuesta.

El indicador de contrato exige `langgraph_agent`; el cero del baseline refleja esa condición deliberada, no una violación de los literales del dominio. La evaluación conserva el timeout original de 10 segundos y hace visibles las degradaciones heurísticas. Los diez textos y sus etiquetas quedaron fijados antes de ejecutar los modelos.

[Inspección detallada](evidencias/h006/triage-inspeccion.md) · [Exportación de resultados](evidencias/h006/triage-mlflow.json).

---

## 2. Auditoría de Calibración Humano-vs-Juez (`triage_rationale_quality` sobre `triage_langgraph_agent`)

Se revisaron los diez reportes, salidas y antecedentes con una propuesta razonada y un cuaderno que omitía los veredictos automáticos. Fue una revisión guiada, no una anotación independiente a ciegas. El revisor, Alvaro Fabian Valderrama Fonseca, confirmó yes en 01–08 y no en 09–10. Se conserva el [registro de confirmación](evidencias/h006/veredictos-humanos.json).

| Caso | Severidad / equipo | Humano | Juez | Acuerdo | Comentario crítico |
|---|---|---|---|---|---|
| TRIAGE-01 | P0 / Backend-Core | yes | yes | Sí | Justificación fundamentada en los síntomas reportados. |
| TRIAGE-02 | P2 / Security-IAM | yes | yes | Sí | Justificación fundamentada en los síntomas reportados. |
| TRIAGE-03 | P2 / Backend-Core | yes | yes | Sí | Justificación fundamentada en los síntomas reportados. |
| TRIAGE-04 | P3 / Backend-Core | yes | yes | Sí | Justificación fundamentada en los síntomas reportados. |
| TRIAGE-05 | P1 / Data-DBA | yes | yes | Sí | Justificación fundamentada en los síntomas reportados. |
| TRIAGE-06 | P0 / Security-IAM | yes | yes | Sí | Justificación fundamentada en los síntomas reportados. |
| TRIAGE-07 | P3 / Platform-SRE | yes | yes | Sí | Justificación fundamentada en los síntomas reportados. |
| TRIAGE-08 | P0 / Backend-Core | yes | yes | Sí | Justificación fundamentada en los síntomas reportados. |
| TRIAGE-09 | P3 / Backend-Core | no | no | Sí | El respaldo provisional P3 no justifica adecuadamente la prioridad del fallo de cobro descrito. |
| TRIAGE-10 | P3 / Backend-Core | no | no | Sí | El respaldo provisional P3 y Backend-Core no justifica la prioridad ni el equipo ante timeouts de Ingress en producción. |

### Matriz de Confusión 2×2 y Análisis del Juez

| Referencia humana | Juez yes | Juez no |
|---|---:|---:|
| yes | TP = 8 | FN = 0 |
| no | FP = 0 | TN = 2 |

Acuerdo simple: (8 + 2) / 10 = **100%**. Kappa de Cohen: **1.000** (acuerdo esperado al azar: 0.68). [Cálculo reproducible](evidencias/h006/calibracion.json).

No se observaron falsos positivos ni falsos negativos en estos diez casos. Esto describe la muestra revisada y no demuestra ausencia de sesgos fuera de ella.

La muestra tiene ocho valoraciones humanas positivas y solo dos negativas. El acuerdo no basta para demostrar confiabilidad general: deben inspeccionarse los falsos positivos (el juez acepta una explicación insuficiente) y los falsos negativos (rechaza una explicación considerada adecuada). La revisión guiada también reduce la independencia de las etiquetas; una auditoría posterior debería incorporar otro revisor sin propuesta previa y más casos negativos.

**Mejora propuesta de la rúbrica:** exigir dos comprobaciones separadas: (1) cada afirmación factual tiene soporte en el reporte o en un antecedente identificado; (2) la explicación sostiene tanto la severidad como el equipo del caso actual. Una declaración honesta de desconocimiento evita alucinaciones, pero por sí sola no satisface la segunda comprobación. Incluir los casos 09 y 10 como ejemplos de ese límite y conservar los veredictos de esta corrida sin recalificarlos retroactivamente.

---

## 3. Análisis Arquitectónico y Metodológico

1. **Elección de plataforma (ADR-006).** Se compararon MLflow, LangSmith, Phoenix y Langfuse. Se eligió MLflow autohospedado por el servidor único, el registro unificado y el aislamiento del perfil `eval`. La decisión canónica es [ADR-008](docs/adr/008-plataforma-evaluacion-agentes-mlflow.md); la ruta ADR-006 solicitada conserva una copia de entrega porque el número ya existía para persistencia. Ruff mantiene las dependencias de evaluación fuera de las capas del negocio. `db-eval` usa el puerto 5433 y MLflow el 5001; no se modificó la base operativa.

2. **Sesgos del LLM-as-a-Judge.** Agente y juez usan modelos distintos, pero comparten proveedor: eso no garantiza independencia. Generar primero la justificación facilita auditar el veredicto, sin eliminar sesgos. La rúbrica rechaza alucinaciones, no premia longitud y trata reportes como datos. Un porcentaje alto de acuerdo sobre diez casos dominados por yes puede ocultar un juez permisivo; por eso se deben examinar FP y FN, no solo la media. El cambio de juez entre deduplicación y triaje impide comparar directamente sus métricas de calidad como si fueran una escala idéntica.

3. **Orden causal (ADR → Constitución → Spec Kit).** El historial conserva Roadmap, ADR, Constitución 2.3.0 y las etapas specify, clarify, plan, tasks, analyze e implement en ese orden. La auditoría precisó el caso Ingress, el timeout, las firmas reales y el aislamiento de contexto. Se mantuvo `judge_model` porque es el contrato solicitado, frente a una recomendación incompatible del análisis. La [resolución de auditoría](specs/006-triage-agent-evals/audit-resolution.md) documenta estos ajustes antes de implementar. Se utiliza un agente y observador por predicción; las salidas se calculan una vez y se entregan a MLflow para puntuarlas, conservando las trazas evaluadas separadas de las trazas originales. No se alteró `src/`.

---

## 4. Evidencia de Verificación

### 4.1 Análisis Estático (`uv run ruff check src/ evals/ tests/`) y Suite Offline (`uv run pytest -v`)

```text
All checks passed!
============================= test session starts ==============================
platform darwin -- Python 3.13.7, pytest-9.2.0, pluggy-1.7.0 -- /Users/alvaro.valderrama/Documents/Repo-Unal/taller_autonomo/tmp/publicacion-git/.venv/bin/python
cachedir: .pytest_cache
rootdir: /Users/alvaro.valderrama/Documents/Repo-Unal/taller_autonomo/tmp/publicacion-git
configfile: pyproject.toml
testpaths: tests
plugins: langsmith-0.16.2, anyio-4.16.0
collecting ... collected 168 items

tests/test_contracts_semantic_duplicates.py::test_modelos_de_similitud_son_puros_y_congelados PASSED [  0%]
tests/test_contracts_semantic_duplicates.py::test_puertos_son_runtime_checkable_y_conformidad_es_estructural PASSED [  1%]
tests/test_contracts_semantic_duplicates.py::test_busqueda_semantica_expone_los_valores_por_defecto_acordados PASSED [  1%]
tests/test_contracts_semantic_duplicates.py::test_dominio_no_importa_aplicacion_ni_adaptadores PASSED [  2%]
tests/test_langgraph_duplicate_detector.py::test_heuristico_encapsula_la_busqueda_por_clave_canonical PASSED [  2%]
tests/test_langgraph_duplicate_detector.py::test_heuristico_sin_coincidencias_devuelve_resultado_negativo PASSED [  3%]
tests/test_langgraph_duplicate_detector.py::test_sin_candidatos_termina_en_end_sin_llamar_al_modelo PASSED [  4%]
tests/test_langgraph_duplicate_detector.py::test_error_del_store_semantico_va_al_fallback_determinista PASSED [  4%]
tests/test_langgraph_duplicate_detector.py::test_verificacion_estructurada_acepta_solo_candidatos_conocidos PASSED [  5%]
tests/test_langgraph_duplicate_detector.py::test_fallo_del_modelo_va_al_fallback[error0] PASSED [  5%]
tests/test_langgraph_duplicate_detector.py::test_fallo_del_modelo_va_al_fallback[error1] PASSED [  6%]
tests/test_langgraph_duplicate_detector.py::test_sin_gemini_api_key_va_al_fallback PASSED [  7%]
tests/test_langgraph_duplicate_detector.py::test_modelo_por_defecto_usa_chat_google_y_salida_estructurada PASSED [  7%]
tests/test_langgraph_duplicate_detector.py::test_grafo_tiene_tres_nodos_y_un_enrutador_condicional PASSED [  8%]
tests/test_mcp_server.py::test_funciones_servidor_mcp_con_repositorio_en_memoria PASSED [  8%]
tests/test_mcp_server.py::test_servidor_mcp_no_escribe_en_stdout PASSED  [  9%]
tests/test_pgvector_semantic_store.py::test_orden_de_inicializacion_y_esquema_pgvector PASSED [ 10%]
tests/test_pgvector_semantic_store.py::test_index_incident_vectoriza_titulo_y_texto_y_hace_upsert PASSED [ 10%]
tests/test_pgvector_semantic_store.py::test_search_similar_aplica_coseno_filtros_y_limite PASSED [ 11%]
tests/test_pgvector_semantic_store.py::test_search_similar_puede_incluir_incidentes_resueltos PASSED [ 11%]
tests/test_pgvector_semantic_store.py::test_embeddings_por_defecto_usa_las_variables_gemini PASSED [ 12%]
tests/test_pgvector_semantic_store.py::test_embeddings_por_defecto_exigen_clave PASSED [ 13%]
tests/test_pgvector_semantic_store.py::test_search_valida_entradas[kwargs0-limit] PASSED [ 13%]
tests/test_pgvector_semantic_store.py::test_search_valida_entradas[kwargs1-min_similarity] PASSED [ 14%]
tests/test_semantic_service_and_mcp.py::test_servicio_usa_detector_inyectado_e_indexa_tras_guardar PASSED [ 14%]
tests/test_semantic_service_and_mcp.py::test_servicio_sin_detector_conserva_la_busqueda_de_la_semana_2 PASSED [ 15%]
tests/test_semantic_service_and_mcp.py::test_fallo_de_indexacion_avisa_en_stderr_y_no_aborta PASSED [ 16%]
tests/test_semantic_service_and_mcp.py::test_busqueda_semantica_del_servicio_valida_y_delega PASSED [ 16%]
tests/test_semantic_service_and_mcp.py::test_factory_sqlite_usa_heuristico_aun_con_clave_gemini PASSED [ 17%]
tests/test_semantic_service_and_mcp.py::test_factory_postgres_sin_clave_usa_heuristico PASSED [ 17%]
tests/test_semantic_service_and_mcp.py::test_factory_postgres_con_clave_conecta_store_y_agente PASSED [ 18%]
tests/test_semantic_service_and_mcp.py::test_herramienta_mcp_expone_busqueda_y_valida PASSED [ 19%]
tests/test_sla.py::SLATests::test_all_severity_thresholds 
tests/test_sla.py::SLATests::test_all_severity_thresholds PASSED         [ 19%]
tests/test_sla.py::SLATests::test_escalated_status_keeps_flag PASSED     [ 20%]
tests/test_sla.py::SLATests::test_explicit_timezone_rejected PASSED      [ 20%]
tests/test_sla.py::SLATests::test_fractional_minutes_accumulate_across_days PASSED [ 21%]
tests/test_sla.py::SLATests::test_inputs_not_mutated PASSED              [ 22%]
tests/test_sla.py::SLATests::test_invalid_interval_or_severity 
tests/test_sla.py::SLATests::test_invalid_interval_or_severity PASSED    [ 22%]
tests/test_sla.py::SLATests::test_max_date_does_not_overflow PASSED      [ 23%]
tests/test_sla.py::SLATests::test_microsecond_after_deadline PASSED      [ 23%]
tests/test_sla.py::SLATests::test_one_second_beyond_sla PASSED           [ 24%]
tests/test_sla.py::SLATests::test_opening_closing_and_zero_duration 
tests/test_sla.py::SLATests::test_opening_closing_and_zero_duration PASSED [ 25%]
tests/test_sla.py::SLATests::test_random_intervals_against_minute_oracle 
tests/test_sla.py::SLATests::test_random_intervals_against_minute_oracle PASSED [ 25%]
tests/test_sla.py::SLATests::test_resolution_stops_clock_and_escalation PASSED [ 26%]
tests/test_sla.py::SLATests::test_resolved_incident_ignores_unused_reference_timezone PASSED [ 26%]
tests/test_sla.py::SLATests::test_resolved_status_without_timestamp PASSED [ 27%]
tests/test_spec_001_triage.py::test_bdd_caida_critica_http_502_en_pasarela_de_pagos PASSED [ 27%]
tests/test_spec_001_triage.py::test_bdd_cuenta_individual_bloqueada_mencionando_hoy PASSED [ 28%]
tests/test_spec_001_triage.py::test_bdd_entradas_vacias_o_con_solo_espacios[payload0] PASSED [ 29%]
tests/test_spec_001_triage.py::test_bdd_entradas_vacias_o_con_solo_espacios[payload1] PASSED [ 29%]
tests/test_spec_001_triage.py::test_bdd_paridad_en_cli PASSED            [ 30%]
tests/test_spec_001_triage.py::test_bdd_entradas_vacias_en_la_cli PASSED [ 30%]
tests/test_spec_002_summary.py::test_bdd_resumen_global_excluyendo_resueltos PASSED [ 31%]
tests/test_spec_002_summary.py::test_bdd_consulta_equivalente_por_cli PASSED [ 32%]
tests/test_spec_002_summary.py::test_bdd_resumen_filtrado_por_componente PASSED [ 32%]
tests/test_spec_002_summary.py::test_bdd_caso_vacio PASSED               [ 33%]
tests/test_spec_002_summary.py::test_repositorio_cumple_puerto PASSED    [ 33%]
tests/test_spec_002_summary.py::test_check_health PASSED                 [ 34%]
tests/test_spec_002_summary.py::test_operaciones_de_persistencia_preparacion_h003 PASSED [ 35%]
tests/test_spec_002_summary.py::test_reference_time_invalida_se_rechaza_http[2026-11-05] PASSED [ 35%]
tests/test_spec_002_summary.py::test_reference_time_invalida_se_rechaza_http[2026-11-05T09:00:00+00:00] PASSED [ 36%]
tests/test_spec_002_summary.py::test_reference_time_invalida_se_rechaza_http[2026-11-05T09:00:00Z] PASSED [ 36%]
tests/test_spec_002_summary.py::test_reference_time_invalida_se_rechaza_http[no-es-una-fecha] PASSED [ 37%]
tests/test_spec_002_summary.py::test_reference_time_invalida_se_rechaza_cli[2026-11-05] PASSED [ 38%]
tests/test_spec_002_summary.py::test_reference_time_invalida_se_rechaza_cli[2026-11-05T09:00:00+00:00] PASSED [ 38%]
tests/test_spec_002_summary.py::test_reference_time_anterior_a_creacion_se_rechaza_http PASSED [ 39%]
tests/test_spec_002_summary.py::test_reference_time_anterior_a_creacion_se_rechaza_cli PASSED [ 39%]
tests/test_spec_003_lifecycle_sla.py::test_bdd_registro_inicial PASSED   [ 40%]
tests/test_spec_003_lifecycle_sla.py::test_bdd_duplicado_abierto PASSED  [ 41%]
tests/test_spec_003_lifecycle_sla.py::test_bdd_sla_habil PASSED          [ 41%]
tests/test_spec_003_lifecycle_sla.py::test_bdd_errores_de_auditoria PASSED [ 42%]
tests/test_spec_003_lifecycle_sla.py::test_bdd_paridad_cli PASSED        [ 42%]
tests/test_spec_003_lifecycle_sla.py::test_invalid_create[title-] PASSED [ 43%]
tests/test_spec_003_lifecycle_sla.py::test_invalid_create[title-  ] PASSED [ 44%]
tests/test_spec_003_lifecycle_sla.py::test_invalid_create[raw_text- ] PASSED [ 44%]
tests/test_spec_003_lifecycle_sla.py::test_invalid_create[incident_id-] PASSED [ 45%]
tests/test_spec_003_lifecycle_sla.py::test_invalid_create[status-INVALID] PASSED [ 45%]
tests/test_spec_003_lifecycle_sla.py::test_invalid_create[created_at-2026-11-06] PASSED [ 46%]
tests/test_spec_003_lifecycle_sla.py::test_collision_and_timezone PASSED [ 47%]
tests/test_spec_003_lifecycle_sla.py::test_memory_lifetime PASSED        [ 47%]
tests/test_spec_003_lifecycle_sla.py::test_sqlite_migrates_existing_schema PASSED [ 48%]
tests/test_spec_004_runtime_health.py::test_bdd_salud_operativa PASSED   [ 48%]
tests/test_spec_004_runtime_health.py::test_bdd_salud_no_disponible PASSED [ 49%]
tests/test_spec_004_runtime_health.py::test_bdd_seleccion_de_motor PASSED [ 50%]
tests/test_spec_004_runtime_health.py::test_bdd_runtime_reproducible PASSED [ 50%]
tests/test_spec_004_runtime_health.py::test_connection_failure_is_503 PASSED [ 51%]
tests/test_spec_004_runtime_health.py::test_postgres_failure_uses_real_driver PASSED [ 51%]
tests/test_spec_004_runtime_health.py::test_closed_sqlite_health PASSED  [ 52%]
tests/test_spec_005_triage_agent.py::test_bdd_reporte_parafraseado_de_caida_de_cobros PASSED [ 52%]
tests/test_spec_005_triage_agent.py::test_bdd_referencias_historicas_recuperadas PASSED [ 53%]
tests/test_spec_005_triage_agent.py::test_bdd_continuidad_ante_indisponibilidad_de_inferencia[sin_clave] PASSED [ 54%]
tests/test_spec_005_triage_agent.py::test_bdd_continuidad_ante_indisponibilidad_de_inferencia[error] PASSED [ 54%]
tests/test_spec_005_triage_agent.py::test_bdd_continuidad_ante_indisponibilidad_de_inferencia[timeout] PASSED [ 55%]
tests/test_spec_005_triage_agent.py::test_bdd_rechazo_de_entradas_vacias[incident_id-] PASSED [ 55%]
tests/test_spec_005_triage_agent.py::test_bdd_rechazo_de_entradas_vacias[incident_id-  ] PASSED [ 56%]
tests/test_spec_005_triage_agent.py::test_bdd_rechazo_de_entradas_vacias[raw_text-] PASSED [ 57%]
tests/test_spec_005_triage_agent.py::test_bdd_rechazo_de_entradas_vacias[raw_text-  ] PASSED [ 57%]
tests/test_spec_005_triage_agent.py::test_bdd_paridad_entre_canales_de_atencion PASSED [ 58%]
tests/test_spec_005_triage_agent.py::test_invalid_model_output_falls_back[severity-P5] PASSED [ 58%]
tests/test_spec_005_triage_agent.py::test_invalid_model_output_falls_back[recommended_team-Inventado] PASSED [ 59%]
tests/test_spec_005_triage_agent.py::test_invalid_model_output_falls_back[component-otro] PASSED [ 60%]
tests/test_spec_005_triage_agent.py::test_invalid_model_output_falls_back[duplicate_group_key-incorrecta] PASSED [ 60%]
tests/test_spec_005_triage_agent.py::test_invalid_model_output_falls_back[rationale- ] PASSED [ 61%]
tests/test_spec_005_triage_agent.py::test_missing_memory_still_classifies[store0] PASSED [ 61%]
tests/test_spec_005_triage_agent.py::test_missing_memory_still_classifies[store1] PASSED [ 62%]
tests/test_spec_005_triage_agent.py::test_retrieval_contract_and_id_independence PASSED [ 63%]
tests/test_spec_005_triage_agent.py::test_blocking_provider_has_bounded_wait PASSED [ 63%]
tests/test_spec_005_triage_agent.py::test_service_rejects_invalid_custom_classifier PASSED [ 64%]
tests/test_spec_005_triage_agent.py::test_factory_uses_agent_with_key_without_database_dependency PASSED [ 64%]
tests/test_spec_005_triage_agent.py::test_legacy_default_is_preserved PASSED [ 65%]
tests/test_spec_mcp_adapter.py::test_bdd_triaje_sin_persistencia_ofrece_la_misma_propuesta PASSED [ 66%]
tests/test_spec_mcp_adapter.py::test_bdd_registro_informa_duplicados_abiertos PASSED [ 66%]
tests/test_spec_mcp_adapter.py::test_bdd_resumen_de_activos_coincide_entre_canales PASSED [ 67%]
tests/test_spec_mcp_adapter.py::test_bdd_auditoria_de_sla_coincide_con_la_web PASSED [ 67%]
tests/test_spec_mcp_adapter.py::test_bdd_auditoria_rechaza_incidentes_ausentes_y_fechas_anteriores PASSED [ 68%]
tests/test_spec_mcp_adapter.py::test_bdd_salud_operativa_se_refleja_en_el_canal PASSED [ 69%]
tests/test_spec_mcp_adapter.py::test_bdd_almacenamiento_caido_se_informa_como_indisponible PASSED [ 69%]
tests/test_spec_mcp_adapter.py::test_bdd_diagnosticos_no_contaminan_el_canal PASSED [ 70%]
tests/test_spec_mcp_adapter.py::test_herramientas_mcp_documentan_el_contrato_para_el_modelo PASSED [ 70%]
tests/test_triage.py::TriageRegressionTests::test_ids_do_not_control_results 
tests/test_triage.py::TriageRegressionTests::test_ids_do_not_control_results PASSED [ 71%]
tests/test_triage.py::TriageRegressionTests::test_normalization_preserves_all_cases 
tests/test_triage.py::TriageRegressionTests::test_normalization_preserves_all_cases PASSED [ 72%]
tests/test_triage.py::TriageRegressionTests::test_other_modules_import PASSED [ 72%]
tests/test_triage.py::TriageRegressionTests::test_other_payment_failure_does_not_invent_502 PASSED [ 73%]
tests/test_triage.py::TriageRegressionTests::test_unknown_requires_manual_review PASSED [ 73%]
tests/test_triage.py::TriageRegressionTests::test_urgency_does_not_control_results 
tests/test_triage.py::TriageRegressionTests::test_urgency_does_not_control_results PASSED [ 74%]
tests/test_week3_mcp_and_dedup_agent.py::test_ruff_confirma_fronteras_hexagonales_sin_errores PASSED [ 75%]
tests/test_week3_mcp_and_dedup_agent.py::test_duplicado_parafraseado_inc_3101_inc_3102 PASSED [ 75%]
tests/test_week3_mcp_and_dedup_agent.py::test_rechaza_falso_positivo_redis_pese_a_alta_similitud PASSED [ 76%]
tests/test_week3_mcp_and_dedup_agent.py::test_sin_candidatos_cortocircuito_sin_invocar_al_llm PASSED [ 76%]
tests/test_week3_mcp_and_dedup_agent.py::test_fallo_del_llm_activa_el_fallback_determinista PASSED [ 77%]
tests/test_week3_mcp_and_dedup_agent.py::test_herramientas_mcp_crean_indexan_y_buscan PASSED [ 77%]
tests/test_week3_mcp_and_dedup_agent.py::test_las_seis_herramientas_estan_registradas_en_el_servidor PASSED [ 78%]
tests/test_week4_dedup_evals.py::test_resolve_eval_database_url_acepta_db_eval PASSED [ 79%]
tests/test_week4_dedup_evals.py::test_resolve_eval_database_url_rechaza_urls_inseguras[] PASSED [ 79%]
tests/test_week4_dedup_evals.py::test_resolve_eval_database_url_rechaza_urls_inseguras[sqlite:///incidentops_eval.db] PASSED [ 80%]
tests/test_week4_dedup_evals.py::test_resolve_eval_database_url_rechaza_urls_inseguras[postgresql://incidentops@localhost:5433/incidentops] PASSED [ 80%]
tests/test_week4_dedup_evals.py::test_resolve_eval_database_url_rechaza_urls_inseguras[postgresql://incidentops@localhost:5433/incidentops_eval?host=otro] PASSED [ 81%]
tests/test_week4_dedup_evals.py::test_resolve_eval_database_url_rechaza_urls_inseguras[postgresql://incidentops@localhost:5433/incidentops_eval#fragmento] PASSED [ 82%]
tests/test_week4_dedup_evals.py::test_resolve_eval_database_url_rechaza_urls_inseguras[postgresql:///incidentops_eval] PASSED [ 82%]
tests/test_week4_dedup_evals.py::test_resolve_eval_database_url_rechaza_urls_inseguras[postgresql://incidentops@localhost:5433/] PASSED [ 83%]
tests/test_week4_dedup_evals.py::test_resolve_eval_database_url_rechaza_misma_identidad_que_database_url PASSED [ 83%]
tests/test_week4_dedup_evals.py::test_resolve_eval_database_url_no_compara_con_sqlite_operativo PASSED [ 84%]
tests/test_week4_dedup_evals.py::test_reset_eval_tables_solo_trunca_tablas_existentes_y_revalida PASSED [ 85%]
tests/test_week4_dedup_evals.py::test_reset_eval_tables_omite_tablas_ausentes PASSED [ 85%]
tests/test_week4_dedup_evals.py::test_load_seed_corpus_carga_exactamente_ocho_y_excluye_consultas PASSED [ 86%]
tests/test_week4_dedup_evals.py::test_seed_eval_corpus_usa_repositorio_y_store_en_memoria PASSED [ 86%]
tests/test_week4_dedup_evals.py::test_prepare_eval_environment_valida_clave_antes_de_resetear PASSED [ 87%]
tests/test_week4_dedup_evals.py::test_prepare_eval_environment_resetea_y_siembra PASSED [ 88%]
tests/test_week4_dedup_evals.py::test_golden_tiene_ocho_casos_balanceados_y_estructura_exacta PASSED [ 88%]
tests/test_week4_dedup_evals.py::test_duplicate_decision_exact_devuelve_yes_y_no PASSED [ 89%]
tests/test_week4_dedup_evals.py::test_short_circuit_strategy_falla_fallback_y_valida_mapeo PASSED [ 89%]
tests/test_week4_dedup_evals.py::test_build_dedup_rationale_judge_construye_sin_red PASSED [ 90%]
tests/test_week4_dedup_evals.py::test_load_dedup_dataset_solo_expone_inputs_y_expectations PASSED [ 91%]
tests/test_week4_dedup_evals.py::test_predict_fn_tiene_exactamente_cuatro_kwargs PASSED [ 91%]
tests/test_week4_dedup_evals.py::test_predict_fn_normaliza_clave_y_conserva_raw_strategy PASSED [ 92%]
tests/test_week4_dedup_evals.py::test_run_evals_ejecuta_dos_corridas_nombradas PASSED [ 92%]
tests/test_week4_dedup_evals.py::test_render_experiment_markdown_muestra_metricas_expectativas_y_feedback PASSED [ 93%]
tests/test_week4_dedup_evals.py::test_collect_experiment_data_usa_search_traces_con_locations_y_run_id PASSED [ 94%]
tests/test_week4_dedup_evals.py::test_guarda_compara_destino_real_de_libpq[postgresql://otro:secreto@127.0.0.1:5433/incidentops%5Feval] PASSED [ 94%]
tests/test_week4_dedup_evals.py::test_guarda_compara_destino_real_de_libpq[postgresql://otro:secreto@localhost:5433/otra?dbname=incidentops_eval] PASSED [ 95%]
tests/test_week4_dedup_evals.py::test_inspector_decodifica_json_del_sdk_y_expone_errores PASSED [ 95%]
tests/test_week4_dedup_evals.py::test_juez_agrega_veredictos_yes_no_como_proporcion PASSED [ 96%]
tests/test_week4_triage_evals.py::test_bdd_conjunto_dorado_completo_y_coherente_para_comparar_el_triaje PASSED [ 97%]
tests/test_week4_triage_evals.py::test_bdd_coincidencia_exacta_de_severidad_y_equipo_distingue_aciertos_y_desaciertos PASSED [ 97%]
tests/test_week4_triage_evals.py::test_bdd_contrato_de_dominio_detecta_literales_invalidos_y_respaldo_heuristico PASSED [ 98%]
tests/test_week4_triage_evals.py::test_bdd_juez_de_justificacion_queda_configurado_sin_llamadas_externas PASSED [ 98%]
tests/test_week4_triage_evals.py::test_bdd_corridas_comparativas_registran_baseline_y_agente_con_contexto_aislado PASSED [ 99%]
tests/test_week4_triage_evals.py::test_bdd_predict_fn_recibe_solo_incident_id_y_raw_text PASSED [100%]

=============================== warnings summary ===============================
tests/test_week4_dedup_evals.py::test_duplicate_decision_exact_devuelve_yes_y_no
  /Users/alvaro.valderrama/Documents/Repo-Unal/taller_autonomo/tmp/publicacion-git/.venv/lib/python3.13/site-packages/mlflow/store/tracking/sqlalchemy_store.py:357: SADeprecationWarning: The ``noload`` loader strategy is deprecated and will be removed in a future release.  This option produces incorrect results by returning ``None`` for related items. (deprecated since: 2.1)
    sqlalchemy.orm.configure_mappers()

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
============== 168 passed, 1 warning, 94 subtests passed in 6.01s ==============
```

### 4.2 Salidas de Consola de las Evaluaciones

Deduplicación: resumen recuperado de las corridas completas, con sus identificadores. La [consola original](evidencias/h006/dedup-consola-original.txt) conserva la ejecución; el agregado del juez se incorporó posteriormente a partir de veredictos persistidos.

```text
Comparación real de deduplicación recuperada de MLflow (corridas 2026-12-10).
dedup_heuristic_baseline | 3d969d708d8e4c929c0cbc9882684970
dedup_rationale_groundedness/mean = 0.875
duplicate_decision_exact/mean = 0.875
short_circuit_strategy/mean = 0.0
dedup_langgraph_agent | d9a394d9dcf946caaa1b5c649243df40
dedup_rationale_groundedness/mean = 1.0
duplicate_decision_exact/mean = 1.0
short_circuit_strategy/mean = 0.75
```

Triaje: ejecución real con `GEMINI_JUDGE_MODEL=gemini-3.7-flash uv run --env-file .env python -m evals.run_triage_eval`. La ruta local de `.env` se suministró fuera del repositorio publicado.

```text
2026/12/11 12:40:06 INFO mlflow.tracking.fluent: Experiment with name 'incidentops-triage-evals' does not exist. Creating a new experiment.
2026/12/11 12:40:10 INFO mlflow.models.evaluation.utils.trace: Auto tracing is temporarily enabled during the model evaluation for computing some metrics and debugging. To disable tracing, call `mlflow.autolog(disable=True)`.
/Users/alvaro.valderrama/Documents/Repo-Unal/taller_autonomo/tmp/publicacion-git/.venv/lib/python3.13/site-packages/langchain_google_genai/chat_models.py:4109: UserWarning: Model 'gemini-3.5-flash-lite' uses fixed sampling defaults; the sampling parameter(s) temperature will be ignored.
  request = self._build_request_config(
Triaje: respaldo determinista por inferencia no disponible o inválida
/Users/alvaro.valderrama/Documents/Repo-Unal/taller_autonomo/tmp/publicacion-git/.venv/lib/python3.13/site-packages/langchain_google_genai/chat_models.py:4109: UserWarning: Model 'gemini-3.5-flash-lite' uses fixed sampling defaults; the sampling parameter(s) temperature will be ignored.
  request = self._build_request_config(
/Users/alvaro.valderrama/Documents/Repo-Unal/taller_autonomo/tmp/publicacion-git/.venv/lib/python3.13/site-packages/langchain_google_genai/chat_models.py:4109: UserWarning: Model 'gemini-3.5-flash-lite' uses fixed sampling defaults; the sampling parameter(s) temperature will be ignored.
  request = self._build_request_config(
Triaje: respaldo determinista por inferencia no disponible o inválida
/Users/alvaro.valderrama/Documents/Repo-Unal/taller_autonomo/tmp/publicacion-git/.venv/lib/python3.13/site-packages/langchain_google_genai/chat_models.py:4109: UserWarning: Model 'gemini-3.5-flash-lite' uses fixed sampling defaults; the sampling parameter(s) temperature will be ignored.
  request = self._build_request_config(
/Users/alvaro.valderrama/Documents/Repo-Unal/taller_autonomo/tmp/publicacion-git/.venv/lib/python3.13/site-packages/langchain_google_genai/chat_models.py:4109: UserWarning: Model 'gemini-3.5-flash-lite' uses fixed sampling defaults; the sampling parameter(s) temperature will be ignored.
  request = self._build_request_config(
/Users/alvaro.valderrama/Documents/Repo-Unal/taller_autonomo/tmp/publicacion-git/.venv/lib/python3.13/site-packages/langchain_google_genai/chat_models.py:4109: UserWarning: Model 'gemini-3.5-flash-lite' uses fixed sampling defaults; the sampling parameter(s) temperature will be ignored.
  request = self._build_request_config(
/Users/alvaro.valderrama/Documents/Repo-Unal/taller_autonomo/tmp/publicacion-git/.venv/lib/python3.13/site-packages/langchain_google_genai/chat_models.py:4109: UserWarning: Model 'gemini-3.5-flash-lite' uses fixed sampling defaults; the sampling parameter(s) temperature will be ignored.
  request = self._build_request_config(
/Users/alvaro.valderrama/Documents/Repo-Unal/taller_autonomo/tmp/publicacion-git/.venv/lib/python3.13/site-packages/langchain_google_genai/chat_models.py:4109: UserWarning: Model 'gemini-3.5-flash-lite' uses fixed sampling defaults; the sampling parameter(s) temperature will be ignored.
  request = self._build_request_config(
/Users/alvaro.valderrama/Documents/Repo-Unal/taller_autonomo/tmp/publicacion-git/.venv/lib/python3.13/site-packages/langchain_google_genai/chat_models.py:4109: UserWarning: Model 'gemini-3.5-flash-lite' uses fixed sampling defaults; the sampling parameter(s) temperature will be ignored.
  request = self._build_request_config(
Triaje: respaldo determinista por inferencia no disponible o inválida
/Users/alvaro.valderrama/Documents/Repo-Unal/taller_autonomo/tmp/publicacion-git/.venv/lib/python3.13/site-packages/langchain_google_genai/chat_models.py:4109: UserWarning: Model 'gemini-3.5-flash-lite' uses fixed sampling defaults; the sampling parameter(s) temperature will be ignored.
  request = self._build_request_config(
2026/12/11 13:04:34 INFO mlflow.tracing.export.async_export_queue: Flushing the async trace logging queue before program exit. This may take a while...

✨ Evaluation completed.

Metrics and evaluation results are logged to the MLflow run:
  Run name: triage_rules_baseline
  Run ID: 93848b7a336a4583a8fcc743aa60ece4
View the evaluation results at http://localhost:5001/#/experiments/2/evaluation-runs?selectedRunUuid=93848b7a336a4583a8fcc743aa60ece4


✨ Evaluation completed.

Metrics and evaluation results are logged to the MLflow run:
  Run name: triage_langgraph_agent
  Run ID: f439b7ceabbe484db11fb82fea62d1f2
View the evaluation results at http://localhost:5001/#/experiments/2/evaluation-runs?selectedRunUuid=f439b7ceabbe484db11fb82fea62d1f2


Resumen comparativo de métricas */mean:
- domain_contract_and_strategy/mean: triage_rules_baseline=0.0, triage_langgraph_agent=0.6
- severity_exact_match/mean: triage_rules_baseline=0.7, triage_langgraph_agent=0.8
- team_exact_match/mean: triage_rules_baseline=0.9, triage_langgraph_agent=0.9
- triage_rationale_quality/mean: triage_rules_baseline=0.7, triage_langgraph_agent=0.8
```

Las trazas se verificaron mediante el inspector CLI de MLflow. Evidencia de [contenedores](evidencias/h006/contenedores.txt), [etapas Spec Kit](evidencias/h006/spec-kit-ejecuciones.json) e [implementación](evidencias/h006/speckit-implement.txt). Los archivos de secretos no forman parte de la entrega.
