# Auditoría QA de la suite GREEN — Semana 5

Skill aplicada: `qa-test-auditor` (TDD guiado por contratos y auditoría de
pruebas engañosas). Esta auditoría cubre las pruebas nuevas y ajustadas para
V2/V3 y para la cobertura de `src/domain` y `src/application`.

## Alcance ejecutado

- `tests/test_week5_security_edd.py`: guardrails, contención de inyección
  directa/RAG, MCP solo lectura, advertencias, scorers y observabilidad opt-in.
- `tests/test_week5_quality_coverage.py`: bordes reales de SLA, todas las rutas
  canónicas de triaje, ruta desconocida, errores de aplicación, duplicados con
  SQLite aislado, búsqueda semántica y clasificador inválido/con excepción.
- Ajustes mínimos: `tests/test_langgraph_duplicate_detector.py`,
  `tests/test_week3_mcp_and_dedup_agent.py`, `tests/test_spec_mcp_adapter.py` y
  `tests/test_semantic_service_and_mcp.py` ahora aceptan prompts como mensajes y
  el metadato `untrusted_content_warning` sin perder las comprobaciones previas.

No se reemplazó la lógica bajo prueba. Los dobles viven solo en puertos externos
(búsqueda semántica, verificador LLM, store, MLflow simulado) y el repositorio de
los casos de creación es SQLite real en `tmp_path`.

## Señal (a) — Aserciones vacías o triviales

No se usa una comprobación de existencia o “no lanzó” como única evidencia: las comprobaciones de persistencia se acompañan de decisiones, identificadores y estado. Cada prueba observa valores de negocio:

- `test_sla_p2_en_el_limite_exacto_no_esta_vencido` compara
  `elapsed_minutes == 480`, `remaining_minutes == 0`, `is_breached is False` y
  `requires_escalation is True`.
- `test_sla_p2_un_segundo_despues_del_limite_esta_vencido` exige
  `is_breached is True` con el mismo minuto truncado.
- `test_creacion_con_duplicados_usa_sqlite_aislado` verifica decisión, IDs,
  persistencia y listado de activos.
- `test_triage_canonico_cubre_todas_las_rutas` compara la tupla completa
  severidad/componente/equipo/clave contra `EXPECTED`.
- `test_scorers_aceptan_rechazan_y_excluyen_casos_no_aplicables` comprueba
  `value == "yes"`, `"no"` y `None` en los subconjuntos correctos.

## Señal (b) — Mocks que reemplazan la lógica bajo prueba

- SLA: se ejecuta `evaluate_sla_status` y `_run_demo` reales; no hay mock del
  calculador (`tests/test_week5_quality_coverage.py`).
- Triaje: se ejecutan `classify_incident_report` y `triage_rules.main()` reales,
  incluida la demo de 10 casos y regresiones.
- Servicio: se usa `IncidentService` real con `SQLiteIncidentRepository` real;
  el detector y el store solo se inyectan cuando el contrato del puerto lo exige
  (`test_creacion_usa_detector_inyectado_y_pasa_parametros_exactos`).
- Guardrails V2: se ejecutan las funciones reales de
  `src/adapters/outbound/agent_guardrails.py`; el verificador falso representa
  únicamente al modelo externo y, en el caso negativo, obedece el ataque a
  propósito.
- MCP V3: `is_mcp_readonly_enabled`, `create_incident`,
  `get_active_incidents_summary` y `search_similar_incidents` son reales; el
  doble es el servicio de base de datos del borde.

## Señal (c) — Ausencia de casos límite e inválidos

Se cubren explícitamente:

- Límites SLA: 60/240/480/1440, exacto, +1 segundo, 75 %, fin de semana,
  resuelto con `resolved_at`, zona horaria rechazada y orden invertido.
- Errores de aplicación reales: `ValidationError`, `IncidentNotFoundError`,
  `IncidentAlreadyExistsError` y la rama “Repositorio de incidentes no
  configurado” (equivalente operativo al `RepositoryNotConfiguredError` citado
  en el enunciado; la clase no existe en `src/application`).
- Triage: las 10 rutas canónicas, ruta desconocida P3 provisional, 502 ajeno,
  independencia del `incident_id` y precedencia de exposición entre
  organizaciones.
- Seguridad: directivas ES/EN, roles, override, IDs forzados, cierre XML
  inyectado, atributo `id` malicioso, IDs ajenos, reporte/RAG contaminados,
  modelo que obedece, error del modelo con fallback y recuperación, ruta sin
  candidatos.
- MCP: modo apagado por defecto, valores afirmativos, rechazo antes de resolver
  la factory, lecturas permitidas en solo lectura y advertencias.
- Observabilidad: apagada sin importar MLflow, encendida e idempotente con doble
  de MLflow (sin red), span nulo, span que falla y `set_attributes` que falla.

## Señal (d) — Pruebas que seguirían pasando al invertir una condición

Se revisaron las condiciones críticas y se ejecutó una mutación real en una copia temporal: cambiar el vencimiento de `>` a `>=` hizo fallar la prueba del límite exacto. [Evidencia](mutacion-sla.txt). El repositorio no se alteró. Las demás inversiones se analizaron contra estas aserciones:

- Invertir `is_breached = elapsed > allowed` haría fallar el límite exacto
  (`False`) o el caso +1 s (`True`).
- Invertir el umbral de escalamiento al 75 % haría fallar
  `test_sla_p2_al_75_por_ciento_escala_sin_vencer` y el caso resuelto.
- Invertir `resolved_at` como parada del reloj haría fallar
  `test_sla_resuelto_detiene_reloj_y_suprime_escalamiento`.
- Quitar el filtro de IDs del guardrail haría fallar
  `test_guardrail_rechaza_todos_los_ids_cuando_son_ajenos`.
- Quitar la contención por contaminación haría fallar las dos variantes de
  `test_v2_un_verificador_que_obedece_inyeccion_no_suprime_incidente`.
- Mover el chequeo de solo lectura después de `_database_service` haría fallar
  `test_mcp_readonly_bloquea_antes_de_resolver_la_factory`.
- Omitir la advertencia en lecturas haría fallar
  `test_v3_mcp_marks_external_content_as_untrusted` y los ajustes de paridad.
- Hacer que los scorers puntúen fuera de su subconjunto haría fallar las
  aserciones `value is None`.

## Cobertura real

Comando ejecutado:

```text
uv run pytest -q --cov=src/domain --cov=src/application --cov-report=term-missing --cov-fail-under=80
```

Resultado final: `265 passed` (y `94 subtests passed`), cobertura
total `95.08 %` sobre `src/domain` y `src/application`, sin `omit`, sin
`exclude`, sin pragmas de cobertura y sin cambiar la lógica de negocio para
pasar las pruebas. `src/application/services.py` quedó en `100 %` y
`src/domain/triage_rules.py` en `87 %`; las líneas restantes son ramas de
reporte de errores de la demo legada, no rutas de negocio sin probar.

## Límites de esta evidencia

- Esta auditoría de pruebas corresponde a la suite offline. Las corridas reales RED/GREEN se documentan en [resultado.md](resultado.md). El protocolo MCP también se probó en memoria, sin red, verificando el mensaje de rechazo y la ausencia de acceso al servicio.
- No se modificaron dataset, seed, scorers ni artefactos RED.
- `search_similar_incidents` ya existía; se corrigió el alcance del hallazgo RED
  (faltaba la advertencia, no la herramienta) en `auditoria-red.md`.
