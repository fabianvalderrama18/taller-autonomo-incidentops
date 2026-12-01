# Quickstart H005 — Validación de cierre

**Fecha**: 2026-12-01. Guía de validación; no sustituye las pruebas ni reproduce sus
resultados. Ejecutar desde la raíz del repositorio.

## Prerrequisitos

- `uv lock && uv sync` con el entorno ya resuelto en `uv.lock`.
- Sin red, sin Docker y sin credenciales para la suite offline.
- Para reproducir la integración real, configurar `GEMINI_API_KEY` localmente; no subir `.env`.

## 1. Fronteras hexagonales

```bash
uv run ruff check src/
```

Esperado: `All checks passed!`. El dominio y la aplicación no importan SDK de inferencia.

## 2. Aceptación BDD

```bash
uv run pytest -v tests/test_spec_005_triage_agent.py
```

Esperado: las cinco historias aprueban, trazadas 1:1 a:

| Historia | Función |
| --- | --- |
| Caída de cobros parafraseada | `test_bdd_reporte_parafraseado_de_caida_de_cobros` |
| Hasta tres referencias históricas | `test_bdd_referencias_historicas_recuperadas` |
| Fallback por falta de clave/error/timeout | `test_bdd_continuidad_ante_indisponibilidad_de_inferencia` |
| Rechazo de entradas vacías | `test_bdd_rechazo_de_entradas_vacias` |
| Paridad REST/CLI/MCP | `test_bdd_paridad_entre_canales_de_atencion` |

## 3. Contratos del agente

```bash
uv run pytest -v \
  tests/test_spec_005_triage_agent.py::test_retrieval_contract_and_id_independence \
  tests/test_spec_005_triage_agent.py::test_invalid_model_output_falls_back \
  tests/test_spec_005_triage_agent.py::test_missing_memory_still_classifies \
  tests/test_spec_005_triage_agent.py::test_blocking_provider_has_bounded_wait \
  tests/test_spec_005_triage_agent.py::test_legacy_default_is_preserved
```

Esperado: aprobados; la recuperación usa `limit=3`, `only_open=False`,
`min_similarity=0.45` y excluye el propio ID; el contrato legado conserva sus aserciones.

## 4. Suite completa

```bash
uv run pytest -v
```

Esperado: suite verde, incluidas las regresiones de hitos anteriores. La evidencia real de
la última ejecución de cierre se guarda en `evidencias/h005/cierre/pytest-2026-12-01.txt`.
La verificación de fronteras se guarda en `evidencias/h005/cierre/ruff-2026-12-01.txt` y la
de dependencias en `evidencias/h005/cierre/uv-lock-check-2026-12-01.txt`.

## 5. Verificación con el proveedor real

Verificada el 2026-12-01: casos 1–5 con Gemini por MCP/OpenCode y caso 6 en un proceso
sin clave. El caso 4 tuvo una primera respuesta de respaldo y un reintento P0 con
Gemini; ambas se conservan. El caso 5 recuperó un incidente registrado en el caso 2.
También se comprobaron embeddings de 768 dimensiones en pgvector y triaje HTTP en
contenedor con `langgraph_agent`.

```bash
set -a; source .env; set +a
npx --yes @opencode/cli
# Abrir una conversación nueva y ejecutar los seis casos de TRIAGE_AGENT_LOG.md.
uv run python -m scripts.verify_triage_live --env-file .env
```

Resultados y transcripciones: `TRIAGE_AGENT_LOG.md` y `evidencias/h005/cierre/`.
La integración depende de la disponibilidad y cuota del proveedor; la suite offline
conserva su independencia de red y Docker.
