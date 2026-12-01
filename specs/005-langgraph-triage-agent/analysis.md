# Revisión previa a implementación — H005

- Gobernanza previa presente en main: Roadmap H005, ADR-007 aceptado y Constitución 2.1.0.
- Se conserva la numeración histórica: la ruta ADR-005 del enunciado remite al ADR-007.
- La factory existente compone semántica solo para MCP; REST y CLI aún instancian
  servicios deterministas. Deben compartir la composición para evitar falsa paridad.
- TeamName era str sin catálogo comprobable; se fijarán literales válidos de los equipos
  existentes sin alterar los valores de las reglas.
- Ruff de dominio/aplicación no bloqueaba todos los SDK de inferencia: ampliar prohibiciones.
- No se confunde una prueba con dobles con una llamada real a Gemini o sesión OpenCode.
- No se modifica el contenido histórico de evidencias ni SDD_LOG.md.

## Revisión de consistencia de cierre — 2026-12-01

Esta revisión se practica después de la implementación existente y no acredita que los
artefactos hayan precedido al código. Conserva el registro previo como antecedente.

### Hallazgos y remediación

- **C1 (HIGH, cobertura de campo)**: `TriageResult.consistency_ratio` no tenía cita
  `data-model.md` → `Entity.field` en una tarea implementadora. Remediado en T030, que ahora
  cita el campo heredado junto con `strategy` y `similar_incident_ids`.
- **C2 (MEDIUM, cobertura de requisito)**: FR-016 («sin playbooks externos») solo tenía
  cobertura implícita. Remediado en T012, que ahora exige comprobar que las instrucciones
  viven en el adaptador y no se cargan playbooks externos.
- **I1 (LOW, inconsistencia de contrato)**: `contracts/create-api.md` atribuía un `201` a la
  CLI. Remediado: la creación por CLI se describe con código de salida `0` y salida JSON.

### Resultado de la verificación

- Cobertura: 16/16 requisitos funcionales y 5/5 criterios de éxito con al menos una tarea.
- Sin hallazgos CRITICAL; sin tareas huérfanas; sin duplicaciones ni ambigüedades abiertas.
- `uv run ruff check src/`: sin hallazgos (`evidencias/h005/cierre/ruff-2026-12-01.txt`).
- `uv run pytest -v`: 132 pruebas y 94 subtests aprobados
  (`evidencias/h005/cierre/pytest-2026-12-01.txt`).
- `uv lock --check`: resuelto sin cambios (`evidencias/h005/cierre/uv-lock-check-2026-12-01.txt`).
- Las cinco historias BDD se ejecutaron parametrizadas y trazadas 1:1 a sus funciones
  `test_bdd_*`.
- **Pendiente externo**: la inferencia con Gemini real requiere credenciales y no se marca
  completa. Los seis casos por MCP en OpenCode usaron el respaldo determinista; no se
  presentan dobles como resultados reales del modelo.
