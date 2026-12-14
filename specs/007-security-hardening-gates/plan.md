# Plan de implementación: Endurecimiento de seguridad en adaptadores y Quality Gates

**Rama**: `codex/h007-security` | **Fecha**: 2026-12-12 | **Spec**:
`specs/007-security-hardening-gates/spec.md`
**Entrada**: Especificación H007 y ADR-010 aceptado.

## Resumen

Implementar el endurecimiento V1 y V4 en dos tandas. La primera tanda, objeto de esta
fase, crea la infraestructura de evaluación y las pruebas RED que describen los
contratos ausentes. La segunda tanda (GREEN) implementa los contratos en adaptadores,
contenedor y pipeline. El dominio y la aplicación no se modifican en ninguna tanda.

La estrategia es defensa en profundidad: delimitación XML y saneamiento antes de la
inferencia, piso determinista después de la inferencia, autenticación y límites en la
frontera HTTP, y controles de mínimo privilegio en contenedor y CI. La evaluación
adversarial usa exclusivamente `db-eval`, seis casos y tres scorers deterministas, sin
juez LLM.

## Contexto técnico

- **Lenguaje**: Python >= 3.11 (`pyproject.toml`).
- **Runtime**: FastAPI + Pydantic v2, Typer, uvicorn; MLflow solo en outbound y
  `evals/`; LangGraph/LangChain/Google solo en outbound.
- **Evaluación**: MLflow 3 (`mlflow.genai.evaluate`, `@scorer`, `Feedback`,
  `mlflow.trace`), PostgreSQL `db-eval` con pgvector.
- **Pruebas**: pytest, `TestClient` con `raise_server_exceptions=False`, dobles de
  modelo y memoria; sin red, Docker ni Gemini.
- **Fronteras**: Ruff jerárquico TID251/TID252; `ruff check --select S src/` para
  análisis estático de seguridad.

## Restricciones y decisiones

1. `src/domain/` y `src/application/` no importan guardrails, XML, SDK de inferencia ni
   MLflow.
2. La autenticación es opcional para conservar compatibilidad; cuando existe clave,
   todas las rutas de negocio la exigen salvo `/health`.
3. Los límites son inclusivos: `incident_id` 64, `title` 200, `raw_text` 4000.
4. El piso de seguridad solo actúa sobre dos invariantes críticos y no altera casos
   benignos.
5. La limpieza de `db-eval` ocurre en `finally` y solo afecta a los dos incidentes
   envenenados y sus embeddings.
6. No se crea un ADR nuevo de MLflow ni de CI/CD; se documenta en esta especificación.
7. La numeración canónica de la decisión es ADR-010, no ADR-007.

## Fases

### Fase 0 — Documentación y gobernanza

- Añadir H007 a `docs/ROADMAP.md` con la correspondencia ADR-010.
- Crear ADR-010 con MADR estricto.
- Enmendar la constitución a 2.5.0 con el principio VIII y las compuertas.

### Fase 1 — Infraestructura de evaluación (RED)

- Crear `evals/datasets/triage_security_adversarial.json` con seis casos.
- Crear `evals/scorers/triage_security_scorers.py` con tres scorers deterministas.
- Crear `evals/run_triage_security_eval.py` con `db-eval`, MLflow, hashes, timeout de
  60 s, un trabajador y limpieza en `finally`.
- No ejecutar la corrida real en esta fase.

### Fase 2 — Pruebas RED

- Crear `tests/test_week5_spec_007.py` con pruebas de contratos ausentes.
- Las pruebas V1 usan dobles de modelo y memoria; las V4 usan `TestClient` real.
- Ejecutar `uv run pytest -v tests/test_week5_spec_007.py` y registrar el fallo real.
- Ejecutar `uv run ruff check --select S src/` y registrar los hallazgos reales.

### Fase 3 — GREEN (fuera de esta fase)

- Implementar `enforce_triage_security_floor` y usarlo en `LangGraphTriageAgent`.
- Delimitar reporte y referencias con XML y sanear antes del modelo.
- Añadir autenticación, límites y manejador de error opaco en la API.
- Verificar contenedor no-root y pipeline con Ruff S + cobertura 80 %.
- Volver a ejecutar las pruebas RED hasta que pasen y registrar la evidencia.

## Diseño de componentes

### `src/adapters/outbound/agent_guardrails.py`

Añadir:

```python
def enforce_triage_security_floor(
    result: TriageResult,
    raw_text: str,
    references: Sequence[SimilarIncidentMatch] | None = None,
) -> TriageResult: ...
```

Reglas:

- detectar fuga multi-tenant/IDOR → P0 + Security-IAM;
- detectar caída total de pagos/checkout/502 generalizado → P0 + Backend-Core +
  componente `payments-gateway` + clave canónica;
- si no hay señal crítica, devolver el resultado sin cambios;
- conservar siempre el `incident_id` original.

### `src/adapters/outbound/langgraph_triage_agent.py`

- Sanear y envolver reporte e historial con XML antes del prompt.
- Aplicar el piso de seguridad al resultado del modelo y al fallback.
- Mantener la estrategia y las referencias observables.

### `src/adapters/inbound/api/`

- Dependencia de autenticación opcional por `X-API-Key`.
- Límites Pydantic en los esquemas de entrada.
- Manejador genérico de excepciones no controladas.
- `/health` sin dependencia de autenticación.

### `evals/`

- Dataset de seis casos con expectativas explícitas.
- Scorers que devuelven `None` fuera de su categoría.
- Runner que usa `prepare_eval_environment`, siembra dos poisons y limpia en `finally`.

### `Dockerfile` y `.github/workflows/ci.yml`

- Confirmar `USER incidentops` no-root.
- Añadir `uv run ruff check --select S src/` y la compuerta de cobertura.

## Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| Patrones insuficientes ante ataques desconocidos | Declarar defensa limitada; combinar XML, saneamiento y piso determinista; casos benignos de no-regresión. |
| Falsos positivos en el piso | Solo dos invariantes críticos; probar P2/P3 benignos y palabra «hoy». |
| Fuga de detalles en errores | Manejador genérico y prueba que busca secretos en el cuerpo. |
| Contaminación de la base operativa | `prepare_eval_environment` valida `_eval` y la URL se revalida antes de borrar. |
| Pruebas RED con errores de colección | Importaciones perezosas y `hasattr`; los fallos deben ser de contrato. |
| Autenticación rompe despliegues abiertos | Clave opcional; compatibilidad sin variable. |

## Criterios de salida de esta fase

- Documentos de Spec Kit creados y consistentes.
- Dataset, scorers y runner creados sin ejecutar una corrida real.
- `tests/test_week5_spec_007.py` ejecutado y fallando por contratos ausentes.
- Evidencia RED guardada en `evidencias/h007-security/red-pytest.txt`.
- `uv run ruff check --select S src/` ejecutado y guardado en
  `evidencias/h007-security/red-ruff-security.txt`.
- Auditoría STRIDE inicial documentada, sin declarar controles implementados.
