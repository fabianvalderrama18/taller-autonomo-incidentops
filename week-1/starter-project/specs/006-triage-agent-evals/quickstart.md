# Quickstart: Evaluación comparativa del agente de triaje (H006)

## Propósito

Guía de reproducción de la suite H006, sus pruebas offline y las corridas reales.

## Prerrequisitos

- Rama de trabajo actual del repositorio (sin cambiar rama).
- Dependencias ya sincronizadas (`uv sync`) en un entorno con las dependencias disponibles.
- Para validación offline: no se requiere `.env`, Docker, Gemini ni servidor MLflow.
- Para corrida real: `db-eval` y MLflow levantados en perfil `eval`, `EVAL_DATABASE_URL` válida, `GEMINI_API_KEY`/`GEMINI_MODEL`/`GEMINI_EMBEDDING_MODEL`/`GEMINI_JUDGE_MODEL` configurados en entorno real.

## Validación offline

Ejecutar desde la raíz del repositorio:

```bash
uv run ruff check src/ evals/ tests/
uv run pytest -v tests/test_week4_triage_evals.py
uv run pytest -v
```

Resultado esperado:
- Ruff sin hallazgos.
- Los 5 escenarios BDD de `tests/test_week4_triage_evals.py` pasan.
- No hay regresiones en pruebas existentes.

## Validación de artefactos de diseño

- `specs/006-triage-agent-evals/spec.md` contiene 5 escenarios BDD y clarificaciones.
- `specs/006-triage-agent-evals/plan.md` no contiene `NEEDS CLARIFICATION`.
- `specs/006-triage-agent-evals/research.md`, `data-model.md`, `quickstart.md` y `contracts/triage-eval-contract.md` existen.
- Ningún archivo en `src/` fue modificado.

## Corrida real

> Requiere credenciales reales y servicios locales aislados. No ejecutar en sesiones sin red/credenciales/Docker/Gemini. No simular resultados.

```bash
docker compose --env-file .env -p incidentops-week4-evals --profile eval up -d db-eval mlflow
uv run --env-file .env python -m evals.run_triage_eval
# opcional: omitir juez; el agente sigue requiriendo Gemini
uv run --env-file .env python -m evals.run_triage_eval --skip-judge
```

Evidencia de cada ejecución:
- Experimento MLflow `incidentops-triage-evals`.
- Corridas `triage_rules_baseline` y `triage_langgraph_agent`.
- Métricas: `severity_exact_match/mean`, `team_exact_match/mean`, `domain_contract_and_strategy/mean`, `triage_rationale_quality/mean` (excepto cuando se omita juez).

## Calibración humana (obligatoria antes de cerrar H006)

- Revisar los 10 casos de `triage_langgraph_agent`.
- El usuario aporta 10 veredictos humanos reales `yes/no` sobre `triage_rationale_quality`.
- No autocompletar, no inferir ni fabricar veredictos.
- Registrar matriz 2x2, acuerdo simple y análisis en `EVALS_LOG.md` solo con evidencia real.

## Criterio de cierre

Diseño e implementación coherentes con la constitución v2.3.0, ADR-008 y la especificación; pruebas aprobadas, dos corridas reales, diez veredictos humanos y bitácora respaldada por evidencia. El código de `src/` se conserva.

La ejecución registrada usa `MLFLOW_PORT=5001` y `MLFLOW_TRACKING_URI=http://localhost:5001`; estos valores deben coincidir.
