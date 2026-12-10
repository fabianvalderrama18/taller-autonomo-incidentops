# Quickstart: Evaluación comparativa del agente de triaje (H006)

## Propósito

Guía de validación para la suite H006. No contiene implementación completa; sirve para comprobar el diseño y, en la fase posterior de implementación, ejecutar verificaciones en el orden correcto.

## Prerrequisitos

- Rama de trabajo actual del repositorio (sin cambiar rama).
- Dependencias ya sincronizadas (`uv sync`) en un entorno donde las ruedas estén disponibles.
- Para validación offline: no se requiere `.env`, Docker, Gemini ni servidor MLflow.
- Para corrida real posterior (fuera de esta fase): `db-eval` y MLflow levantados en perfil `eval`, `EVAL_DATABASE_URL` válida, `GEMINI_API_KEY`/`GEMINI_MODEL`/`GEMINI_EMBEDDING_MODEL`/`GEMINI_JUDGE_MODEL` configurados en entorno real.

## Validación offline (fase de implementación posterior)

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

## Validación de artefactos de diseño (esta fase)

- `specs/006-triage-agent-evals/spec.md` contiene 5 escenarios BDD y clarificaciones.
- `specs/006-triage-agent-evals/plan.md` no contiene `NEEDS CLARIFICATION`.
- `specs/006-triage-agent-evals/research.md`, `data-model.md`, `quickstart.md` y `contracts/triage-eval-contract.md` existen.
- Ningún archivo en `src/` fue modificado.

## Corrida real posterior (manual, no ejecutar en esta fase)

> Requiere credenciales reales y servicios locales aislados. No ejecutar en sesiones sin red/credenciales/Docker/Gemini. No simular resultados.

```bash
docker compose --profile eval up -d db-eval mlflow
uv run --env-file .env python -m evals.run_triage_eval
# opcional: solo deterministas
uv run --env-file .env python -m evals.run_triage_eval --skip-judge
```

Evidencia esperada (cuando se ejecute realmente):
- Experimento MLflow `incidentops-triage-evals`.
- Corridas `triage_rules_baseline` y `triage_langgraph_agent`.
- Métricas: `severity_exact_match/mean`, `team_exact_match/mean`, `domain_contract_and_strategy/mean`, `triage_rationale_quality/mean` (excepto cuando se omita juez).

## Calibración humana (posterior, obligatoria antes de cerrar H006)

- Revisar los 10 casos de `triage_langgraph_agent`.
- El usuario aporta 10 veredictos humanos reales `yes/no` sobre `triage_rationale_quality`.
- No autocompletar, no inferir ni fabricar veredictos.
- Registrar matriz 2x2, acuerdo simple y análisis en `EVALS_LOG.md` solo con evidencia real.

## Criterio de salida de esta fase

Diseño técnico completo y coherente con constitución v2.3.0, ADR-008 y spec aclarada; sin código de runtime/evals/tests modificado.
