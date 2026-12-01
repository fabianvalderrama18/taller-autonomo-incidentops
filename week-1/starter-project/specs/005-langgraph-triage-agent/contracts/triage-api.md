# Contrato — Triaje REST

**Endpoint**: `POST /api/v1/incidents/triage` · **Éxito**: `200` · **Caso de uso**:
`IncidentService.triage_incident` (sin persistencia).

## Solicitud

```json
{ "incident_id": "INC-1001", "raw_text": "Los clientes no logran completar compras con tarjeta." }
```

- `incident_id`: no vacío; solo etiqueta y excluye autorreferencia, nunca clasifica.
- `raw_text`: no vacío; única fuente de clasificación.

## Respuesta

| Campo | Tipo | Nota |
| --- | --- | --- |
| `incident_id` | string | Eco del identificador |
| `severity` | `P0`..`P3` | Validada por el dominio |
| `component` | string | Componente canónico |
| `rationale` | string | Justificación en español |
| `recommended_team` | string | Equipo canónico |
| `duplicate_group_key` | string | `component:symptom_category` |
| `consistency_ratio` | number | Solo compatibilidad; no es confianza |
| `strategy` | string | `langgraph_agent` o `heuristic_fallback` en la composición nueva |
| `similar_incident_ids` | string[] | Máximo 3 referencias recuperadas; puede ser `[]` |

## Errores

- `422` con `{"detail": "<mensaje>"}` si `incident_id` o `raw_text` están vacíos o solo
  espacios. No se invoca al clasificador.
- Fallo del proveedor o recuperación vacía no producen error: se devuelve la clasificación
  determinista con `strategy="heuristic_fallback"` y `similar_incident_ids=[]`.

## Garantías

- Mismo resultado observable que CLI (`triage`) y MCP (`triage_incident`).
- El identificador no se envía al modelo ni influye en la severidad.
- Las referencias provienen del almacén semántico, nunca de la salida del modelo.
