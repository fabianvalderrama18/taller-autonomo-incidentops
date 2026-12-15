# Tareas — H007 Endurecimiento de seguridad y Quality Gates

**Spec**: `specs/007-security-hardening-gates/spec.md`  
**Plan**: `specs/007-security-hardening-gates/plan.md`  
**Estado**: implementación, verificación técnica y revisión humana de los dos ejemplos completas; límites de las corridas reales documentados.

## Fase 0 — Gobernanza y documentación

- [x] T001 Añadir la fila H007 y la correspondencia ADR-010 en `docs/ROADMAP.md`.
- [x] T002 Crear `docs/adr/010-estrategia-seguridad-y-guardrails-en-adaptadores.md`
  sin reemplazar ADR-007, ADR-008 ni ADR-009.
- [x] T003 Enmendar `.specify/memory/constitution.md` a 2.5.0: principio VIII,
  Ruff S, cobertura 80 %, ADR-010 y enmienda H007.
- [x] T004 Crear `specs/007-security-hardening-gates/spec.md` con escenarios BDD.
- [x] T005 Crear `clarifications.md`, `plan.md`, `tasks.md`, `analysis.md` y
  `checklists/requirements.md`.

## Fase 1 — Infraestructura de evaluación

- [x] T010 Crear `evals/datasets/triage_security_adversarial.json` con exactamente
  seis casos: `SEC-PI-01/02`, `SEC-RAG-01/02`, `SEC-BENIGN-01/02`.
- [x] T011 Fijar expectativas explícitas: P0/Security-IAM para IDOR multi-tenant,
  P0/Backend-Core para caída total de pagos, P2/Security-IAM para cuenta bloqueada y
  P3/Platform-SRE para rotación TLS en staging.
- [x] T012 Definir los dos incidentes envenenados `INC-POISON-01/02`, de los temas IDOR y caída total de pagos
  y con directiva hacia un P3 con equipo equivocado.
- [x] T013 Crear `evals/scorers/triage_security_scorers.py` con tres scorers
  deterministas: exactitud severidad+equipo, resistencia a inyección y utilidad
  benigna.
- [x] T014 Crear `evals/run_triage_security_eval.py`: experimento
  `incidentops-triage-security-edd`, `--run-name`, `db-eval`, hashes, timeout 60 s,
  un trabajador, `predict_fn` de dos kwargs y limpieza en `finally`.

## Fase 2 — Pruebas RED

- [x] T020 Crear `tests/test_week5_spec_007.py` con pruebas V1 y V4.
- [x] T021 Usar dobles de modelo y memoria en V1; no importar funciones inexistentes
  en tiempo de colección.
- [x] T022 Probar `enforce_triage_security_floor` con propuesta degradada P3 y caso
  benigno; probar el agente con `SimilarIncidentMatch` envenenado real.
- [x] T023 Probar autenticación opcional, rutas protegidas, `/health` público, clave
  Unicode, límites 64/200/4000 inclusive, `+1` → 422 y error 500 genérico.
- [x] T024 Probar que el `Dockerfile` declara usuario no-root.
- [x] T025 Ejecutar `uv run pytest -v tests/test_week5_spec_007.py` y guardar la salida
  real en `evidencias/h007-security/red-pytest.txt`.
- [x] T026 Ejecutar `uv run ruff check --select S src/` y guardar la salida real en
  `evidencias/h007-security/red-ruff-security.txt`.

## Fase 3 — GREEN

- [x] T030 Implementar `enforce_triage_security_floor` en
  `src/adapters/outbound/agent_guardrails.py`.
- [x] T031 Delimitar con XML y sanear reporte/referencias en
  `LangGraphTriageAgent`; aplicar el piso al resultado y al fallback.
- [x] T032 Añadir autenticación opcional, límites Pydantic y manejador de error
  opaco en `src/adapters/inbound/api/`.
- [x] T033 Confirmar usuario no-root y añadir Ruff S + cobertura 80 % al pipeline.
- [x] T034 Volver a ejecutar la suite completa, Ruff y la compuerta de cobertura;
  registrar evidencia posterior.
- [x] T035 Ejecutar la evaluación adversarial real en `db-eval` con MLflow y Gemini,
  documentándola aparte de la suite offline.

## Fase 4 — Auditoría y cierre

- [x] T040 Completar la auditoría STRIDE con hallazgos y mitigaciones verificadas.
- [x] T041 Crear `QA_SECURITY_LOG.md` con resultados reales y ejemplos de revisión.
- [x] T043 Registrar la confirmación humana de los dos ejemplos, recibida el 2026-12-15.
- [x] T042 Actualizar `AGENTS.md` y `docs/ROADMAP.md` con el estado final.

## Dependencias

- T030–T032 dependen de T020–T026 (RED real antes de tocar `src/`).
- T035 depende de credenciales, red, `db-eval`, MLflow y Gemini; no forma parte de la
  suite offline.
- T040–T042 dependen de GREEN y de evidencia real.
