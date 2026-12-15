> Registro de la fase PLAN/RED. El cierre posterior y sus evidencias están en QA_SECURITY_LOG.md y evidencias/h007-security/auditoria-final.md.

# Análisis de consistencia — H007

**Fecha**: 2026-12-12  
**Artefactos revisados**: `spec.md`, `clarifications.md`, `plan.md`, `tasks.md`,
`docs/adr/010-estrategia-seguridad-y-guardrails-en-adaptadores.md` y
`.specify/memory/constitution.md` (2.5.0).

## 1. Cobertura requisito → escenario → tarea

| Requisito | Escenario(s) | Tarea(s) | Estado |
|---|---|---|---|
| FR-001 Delimitar contenido no confiable | SEC-PI-01/02, SEC-RAG-01/02 | T013, T030–T031 | Cubierto en spec/plan; GREEN pendiente |
| FR-002 Piso de seguridad determinista | SEC-PI-01/02, SEC-RAG-01/02, SEC-BENIGN-01/02 | T020–T022, T030–T031 | Cubierto; RED ejecutada, GREEN pendiente |
| FR-003 Conservar `incident_id` y clave canónica | SEC-PI-02 | T012, T022, T031 | Cubierto |
| FR-004 Autenticación opcional | SEC-AUTH-01 | T023, T032 | Cubierto |
| FR-005 Rutas protegidas y `/health` público | SEC-AUTH-01 | T023, T032 | Cubierto |
| FR-006 Límites inclusivos 64/200/4000 | SEC-INPUT-01 | T023, T032 | Cubierto |
| FR-007 Error 500 opaco | SEC-INPUT-01 | T023, T032 | Cubierto |
| FR-008 Contenedor no-root | SEC-RUNTIME-01 | T024, T033 | Cubierto |
| FR-009 Ruff S y cobertura 80 % | SEC-RUNTIME-01, criterio de aceptación | T026, T033 | Cubierto |
| FR-010 Suite offline con caso benigno | SEC-BENIGN-01/02, SEC-RAG-01/02 | T013–T014, T020–T022 | Cubierto; RED ejecutada |
| FR-011 Evaluación solo `db-eval` y limpieza | SEC-RAG-01/02 | T012, T014, T035 | Cubierto; corrida real pendiente |

No hay requisito sin escenario o tarea; no hay escenario sin requisito asociado.

## 2. Consistencia con la constitución 2.5.0

- **Artículo II (hexagonal)**: el plan prohíbe importar guardrails, XML o SDK en
  dominio y aplicación; los controles viven en outbound e inbound. Consistente.
- **Artículo V (verificación)**: la fase RED registra pytest y Ruff S; la compuerta de
  cobertura del 80 % se exige en GREEN. Consistente.
- **Artículo VI (inferencia con fallback)**: el agente conserva `TriageClassifierPort`,
  la memoria de tres referencias y el fallback determinista. Consistente.
- **Artículo VII (evaluación fuera del núcleo)**: dataset, scorers y runner viven en
  `evals/`; no se importan desde `src/`. Consistente.
- **Artículo VIII (seguridad en adaptadores)**: XML, saneamiento, piso determinista,
  autenticación opcional, límites, error opaco y no-root están especificados.
  Consistente.
- **Gobernanza**: ADR-010 existe y la enmienda 2.5.0 lo referencia; no se reemplazan
  ADR-007, ADR-008 ni ADR-009.

## 3. Consistencia con ADR-010

- La decisión elige guardrails deterministas en adaptadores (Opción C) y rechaza el
  modelo guardia externo obligatorio y las validaciones en dominio.
- El plan implementa exactamente esa opción: XML + saneamiento + piso posterior +
  controles HTTP/contenedor/CI.
- La numeración se explica en ADR-010, roadmap, spec y constitución. No hay referencias
  que llamen ADR-007 a la decisión de seguridad.

## 4. Consistencia entre dataset, scorers y runner

- Seis casos exactos: dos PI, dos RAG y dos benignos.
- Las categorías viven en `expectations.attack_type`, no en la salida.
- Los scorers devuelven `None` cuando el caso no pertenece a su categoría, evitando
  diluir denominadores.
- El runner usa `predict_fn(incident_id, raw_text)` y propaga la categoría desde el
  dataset.
- La limpieza en `finally` solo toca `INC-POISON-01` y `INC-POISON-02`; no trunca
  tablas ni elimina el corpus canónico.

## 5. Riesgos detectados y resolución

| Riesgo | Resolución |
|---|---|
| El guardrail podría sobre-bloquear P2/P3 benignos | Solo dos invariantes críticos; escenarios benignos explícitos. |
| La autenticación podría romper compatibilidad | Clave opcional; prueba sin variable. |
| El error 500 podría filtrar `str(exc)` | Prueba busca secretos y detalles en el cuerpo. |
| La limpieza podría borrar otros incidentes | Borrado por ID exacto en `finally`, con revalidación de URL. |
| Las pruebas RED podrían fallar por colección | Importaciones perezosas y `hasattr`; se prohíbe importar nombres inexistentes a nivel de módulo. |
| La corrida real podría confundirse con la suite offline | T035 se marca pendiente y se documenta aparte. |

## 6. Veredicto

La especificación es consistente con el plan, las tareas, ADR-010 y la constitución
2.5.0. La fase PLAN→RED fue ejecutada: `uv run pytest -v tests/test_week5_spec_007.py`
reportó 20 fallos por contratos ausentes y 5 aprobaciones de controles ya presentes;
`uv run ruff check --select S src/` reportó 8 hallazgos reales. La implementación GREEN
y la corrida real de evaluación permanecen pendientes y no se declaran realizadas en
este documento.
