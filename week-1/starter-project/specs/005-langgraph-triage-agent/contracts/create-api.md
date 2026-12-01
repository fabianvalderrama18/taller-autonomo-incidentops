# Contrato — Registro REST

**Endpoint**: `POST /api/v1/incidents` · **Éxito**: `201` · **Caso de uso**:
`IncidentService.create_incident` (persiste y aplica triaje).

## Solicitud

| Campo | Tipo | Requerido | Regla |
| --- | --- | --- | --- |
| `title` | string | sí | No vacío; se guarda sin espacios extremos |
| `raw_text` | string | sí | No vacío; única fuente de clasificación |
| `incident_id` | string \| null | no | Si se omite se genera `INC-XXXXXXXX`; si existe, `409` |
| `created_at` | string \| null | no | ISO 8601; naive se interpreta en Bogotá y aware se normaliza |
| `status` | string | no | Por defecto `OPEN`; estados del dominio |

## Respuesta

Incluye los campos de `TriageResult` (`severity`, `component`, `rationale`,
`recommended_team`, `duplicate_group_key`, `consistency_ratio`, `strategy`,
`similar_incident_ids`) y los de la entidad `Incident` (`incident_id`, `title`, `status`,
`created_at`, `resolved_at`), más:

| Campo | Tipo | Nota |
| --- | --- | --- |
| `triage_strategy` | string | Igual a `strategy`; campo aditivo |
| `is_duplicate` | boolean | Informativo; no bloquea la creación |
| `duplicate_of` | string[] | Identificadores ordenados de duplicados abiertos |

## Errores

- `422` para título, reporte, estado o fecha inválidos, o identificador vacío.
- `409` cuando el `incident_id` ya existe; no se sobrescribe.
- La detección de duplicados conserva el contrato de ADR-005 y no cambia en H005.

## Garantías

- Mismo resultado observable que la creación por CLI (código de salida `0` y salida JSON)
  y MCP (`create_incident`).
- El SLA y la entidad `Incident` no cambian; los campos nuevos son aditivos.
