# Contrato — CLI Typer

Módulo: `src.adapters.inbound.cli`. Salida JSON por `stdout`; diagnósticos por `stderr`.

## `triage`

```bash
uv run python -m src.adapters.inbound.cli triage \
  --incident-id INC-1001 --raw-text "..."
```

- Éxito: código `0` y un objeto JSON con los campos de `TriageResponse`
  (incluidos `strategy` y `similar_incident_ids`).
- Entrada vacía o solo espacios: código `1`; no se invoca al clasificador.
- Usa `create_triage_service`, la misma composición que REST y MCP.

## `create`

```bash
uv run python -m src.adapters.inbound.cli create \
  --title "Cobros caídos" --raw-text "..." \
  [--incident-id INC-1001] [--created-at 2026-11-28T10:30:00] [--status OPEN]
```

- Éxito: código `0` y un objeto JSON con los campos de `IncidentCreatedResponse`,
  incluidos `strategy`, `triage_strategy` y `similar_incident_ids`.
- Error de validación o conflicto: código `1`; mensaje legible en `stderr`.
- Persiste según `DATABASE_URL`; el triaje sin clave no depende del repositorio.

## Paridad

Para el mismo reporte y la misma política, `triage` y `create` devuelven la misma
clasificación, estrategia y referencias que sus equivalentes REST y MCP. Las referencias se
presentan como lista en JSON.
