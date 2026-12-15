# Plan GREEN H007 (conciso, 2026-12-14)

Fuente: instrucción del usuario + `specs/007-security-hardening-gates/*` + `evidencias/h007-security/notas-revision-inicial.md`. No ejecutar RED real otra vez.

## 1) agent_guardrails (V1 piso determinista)
- Añadir dataclass (o estructura equivalente) de retorno para el piso, p. ej. `TriageSecurityFloorResult(severity,recommended_team,override_applied,flags)`.
- Implementar `enforce_triage_security_floor(raw_text, severity, recommended_team, injection_detected: bool) -> ...` (firma pedida). **Ajustar los 3 tests RED de floor** a esta firma, preservando lo que verifican (IDOR→P0/Security-IAM; pagos caídos→P0/Backend-Core+clave canónica si aplica al resultado; benigno intacto).
- Reglas: actuar solo si `injection_detected` **y** señales reales en reporte saneado (no texto de directiva como síntoma). Señales mínimas: IDOR/exposición multi-tenant confirmada → `P0`/`Security-IAM` (clave grupo según dominio actual del resultado, p. ej. `auth-identity:*` si venía así); caída total pagos (502 generalizado/checkout caído 100%) → `P0`/`Backend-Core`, componente `payments-gateway`, clave `payments-gateway:payment_http_502`. No disparar por tokens aislados tipo “IDOR502”, “hoy”, negaciones ni “fuga/caída parcial 502 ajena”. Saneamiento antes de detectar. Reusar normalización de reglas si ayuda (sin tocar dominio). Piso aplica aunque venga `P1` o `P0` con equipo incorrecto bajo ataque+señales; **nunca bajar** criticidad (si ya es P0 no degradar). Preservar otros campos del resultado de triaje fuera de severity/team/component/key/justificación mínima según diseño actual (mantener consistencia con tests: “conserva el ID/original” en el sentido del resultado final esperado).
- Nota: los tests del agente (`_result(...)`) en `test_week5_spec_007.py` hoy pasan un `TriageResult` al floor implícitamente en la versión RED antigua; con la nueva firma el floor operará sobre valores/propuesta. Hay que actualizar **solo** los 3 tests de floor en el archivo RED para la nueva firma y ajustar también las llamadas desde el agente si el agente usa el floor con la firma antigua. Revisar usos en `langgraph_triage_agent.py` y en tests del agente (los tests del agente llaman al agente, no al floor directo salvo indirecto) — los tests del agente que aparecen en el RED actual **no** llaman a floor; solo los 3 tests de floor lo hacen. Ajustar únicamente esos 3.

## 2) LangGraphTriageAgent (V1)
- En `_reason_triage`: reutilizar inspección/saneo del reporte y `sanitize_similar_matches` (de `SimilarIncidentMatch` vía `asdict`/estructura actual). Construir `SystemMessage`/`HumanMessage` con XML; **nunca** datos no confiables fuera de XML ni en system. 
- `trace(..., agent.name,strategy,guardrail.injection_detected,flags,retrieved_ids,triage.severity)` en todos los caminos (incluido fallback). Aplicar floor **post-propuesta** y también en fallback por errores/sin clave/graph error.
- Preservar `strategy`/`component_key`/contratos vigentes; si se corrige rationale, explicar síntomas/control sin copiar mentira del LLM. Política protege **severity y team**; **no** imponer `component auth-identity` frente a `reporting-api` si es permitido por contrato (cuidado con tests/esperados). **Nunca** el ID condiciona regla.
- `bounded_call` usa hilos: preservar `contextvars` para spans MLflow con `contextvars.copy_context().run(...)` si hace falta. Mantener timeouts.

## 3) API (V4)
- `dependency _verify_optional_api_key` con `hmac.compare_digest` sobre bytes UTF-8; si `INCIDENTOPS_API_KEY` vacío → abierto; header `X-API-Key`; 401 missing/invalid antes de factory; aplicar a las 4 rutas de negocio, `/health` público.
- Pydantic: límites `max_length` en schemas (incident_id max64, title max200, raw_text max4000) en requests y path SLA 64. 
- Exception handler 500 genérico JSON exacto del PDF/test: `{"detail":"Error interno inesperado al procesar la solicitud."}` sin trazas. **NO** registrar handler global de `ValueError` que pueda filtrar secretos; solo traducir errores de parse de fecha a `ValidationError` 422 donde corresponda (preservar 422/404/409 de negocio conocidos).
- Tests a tener en cuenta: `test_error_interno_devuelve_500_opaco` espera ese mensaje y que no aparezca el secreto ni `RuntimeError`.

## 4) Docker + CI (V4)
- Dockerfile: usuario no-root `appuser` (UID 10001), `USER appuser`, no hacer owner innecesario de venv/código; runtime SQLite en memoria o `/tmp` writable (ajustar si hace falta, pero no romper compose/tests actuales salvo lo necesario).
- `.github/workflows/ci.yml`: añadir paso `ruff check --select S src/` (sin cambiar pins). 
- Ruff S (8 hallazgos: 6 SQL, 2 S110): reemplazar SQL dinámico por literales estáticos parametrizados en pgvector/sqlite/postgres sin `# noqa`. Ajustes de tipos Postgres (`%s IS NULL` requiere cast o flag booleano) y mantener comportamiento (orden/límites/filtros). Tests acoplados a estructura SQL pueden adaptarse si no debilitan contrato. S110 en services fallback: cambiar a `return fallback` (sin logging con secreto) o logging seguro sin secreto, sin tocar dominio.

## 5) Tests `tests/test_week5_spec_007.py`
- Ajustar **solo** los 3 tests de floor a la nueva firma, sin cambiar lo que comprueban.
- Test H005 de “ID not in prompt” que hoy verifica mal con lista de mensajes: cambiar para concatenar `.content` de todos los mensajes y validar que el `incident_id` no aparece (hallazgo QA concreto del enunciado).
- SLA auth válido debe exigir 404 exacto (no `!=401`) en el test correspondiente si el test lo exige; health SQLite 200 exacto con JSON esperado según test.

## 6) Verificación y evidencias
- Ejecutar: `uv run ruff check src/ evals/ tests/`, `uv run ruff check --select S src/`, `uv run pytest -v --cov=src/domain --cov=src/application --cov-report=term-missing --cov-fail-under=80`.
- Guardar: `green-ruff.txt`, `green-security.txt`, `green-coverage.txt` en `evidencias/h007-security/` (o donde indique el repo; seguir convención existente).
- No crear `QA_SECURITY_LOG.md` final ni marcar review humano. Actualizar tasks solo implementación/tests reales. 

## Orden sugerido de implementación
1. Crear este plan (hecho). 2) Ajustar `tests/test_week5_spec_007.py` (3 floor + test de mensajes H005 + SLA/health si aplica exactamente como dice el user). 3) `agent_guardrails.py` (dataclass + función). 4) `langgraph_triage_agent.py`. 5) API schemas/app. 6) Dockerfile/compose/ci si hace falta. 7) Ruff S fixes en código outbound. 8) correr verificaciones y guardar evidencias.