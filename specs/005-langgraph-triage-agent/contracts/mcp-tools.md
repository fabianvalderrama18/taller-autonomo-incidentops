# Contrato — Herramientas MCP

Servidor: `src.adapters.inbound.mcp_server` (stdio). Los diagnósticos van a `stderr` para no
corromper el protocolo. Ambas herramientas delegan en `IncidentService` mediante la factory.

## `triage_incident(incident_id, raw_text)`

- Devuelve JSON con `incident_id`, `severity`, `component`, `rationale`,
  `recommended_team`, `duplicate_group_key`, `consistency_ratio`, `strategy` y
  `similar_incident_ids` (máximo 3; puede ser `[]`).
- No persiste ni modifica estado.
- `strategy` es `langgraph_agent` o `heuristic_fallback`; el identificador solo etiqueta.
- Errores: `ToolError` si `incident_id` o `raw_text` están vacíos o solo espacios
  (equivalente al `422` de REST).

## `create_incident(title, raw_text, incident_id=None, created_at=None)`

- Persiste un incidente `OPEN` y devuelve los campos del triaje más `title`, `status`,
  `created_at`, `resolved_at`, `is_duplicate`, `duplicate_of`, `triage_strategy` y
  `similar_incident_ids`.
- `created_at` acepta ISO 8601; naive se interpreta en Bogotá y aware se normaliza.
- Errores: `ToolError` para título o texto vacíos, fecha inválida, identificador existente
  (equivalente al `409`) o fallo de almacenamiento.

## Garantías

- Misma clasificación, estrategia y referencias que REST y CLI para el mismo reporte.
- Las referencias se toman de la recuperación, no de la salida del modelo.
- La herramienta documenta el contrato para el modelo que la invoca; no se añaden
  playbooks externos.
