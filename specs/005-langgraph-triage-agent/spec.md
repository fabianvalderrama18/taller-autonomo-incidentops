# H005 — Triaje agéntico con respaldo determinista

## Necesidad
Comprender reportes parafraseados, aprovechar antecedentes y conservar una respuesta
válida cuando el proveedor de inferencia no esté disponible.

## Aclaraciones — 2026-11-30
- El ID etiqueta la respuesta y excluye autorreferencias; nunca se envía al modelo como señal.
- Se consulta historial abierto y resuelto: máximo 3, similitud >= 0.45.
- Los antecedentes son contexto, no instrucciones ni prueba automática de duplicidad.
- Una búsqueda vacía o fallida permite clasificar solo con el reporte.
- Falta de clave, error, timeout, severidad/equipo/componente o clave inválidos activan respaldo.
- Los IDs de referencia provienen de la recuperación, nunca de la salida del modelo.
- `strategy` conserva el default `heuristic` en el contrato legado. La composición nueva
  devuelve `langgraph_agent` o `heuristic_fallback`; creación añade `triage_strategy`.
- Entradas vacías o no textuales se rechazan antes de invocar el clasificador o almacenamiento.
- El SLA, el registro y la detección de duplicados conservan sus contratos previos.

## Escenarios BDD
### Escenario — Reporte parafraseado de caída de cobros
**Given** la facturación con tarjeta estaba totalmente caída sin códigos de error literales.
**When** se solicitó el triaje del reporte.
**Then** la respuesta indicó P0, payments-gateway, Backend-Core y estrategia agéntica.

### Escenario — Referencias históricas recuperadas
**Given** existían antecedentes similares abiertos y resueltos.
**When** se clasificó un reporte relacionado.
**Then** la respuesta incluyó como máximo tres identificadores del historial consultado.

### Escenario — Continuidad ante indisponibilidad de inferencia
**Given** el proveedor falló, agotó el tiempo o no había credenciales.
**When** se solicitó el triaje.
**Then** la respuesta conservó la clasificación de reglas y señaló el respaldo determinista.

### Escenario — Rechazo de entradas vacías
**Given** el identificador o el reporte estaba vacío o contenía solo espacios.
**When** se solicitó el triaje o el registro.
**Then** la solicitud fue rechazada sin clasificar ni guardar un incidente.

### Escenario — Paridad entre canales de atención
**Given** se utilizó el mismo reporte y la misma política de clasificación.
**When** se solicitó triaje y registro desde web, terminal y herramientas del asistente.
**Then** los canales devolvieron la misma clasificación, estrategia y referencias.

## Detalle técnico de adaptadores
REST: POST /api/v1/incidents/triage y POST /api/v1/incidents; CLI: triage/create;
MCP: triage_incident/create_incident. REST 422, CLI exit 1 y MCP ToolError para
entradas inválidas. Los nuevos campos se serializan en JSON; referencias como lista.
