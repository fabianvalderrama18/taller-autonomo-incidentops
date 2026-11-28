# Adaptador primario MCP

Estado: implementado como entrega complementaria (ADR-003, ADR-007). No debe confundirse con el H005 de `docs/ROADMAP.md`, que es el triaje agéntico con respaldo determinista de ADR-007 y continúa pendiente en `src/`.

## Contrato y clarificaciones

Un cliente de lenguaje puede invocar seis herramientas sobre el mismo caso de uso que ya usan la web y la terminal: clasificar un reporte, registrar un incidente, resumir los activos, auditar el SLA, comprobar la salud del almacenamiento y buscar incidentes similares por similitud coseno. El triaje, el resumen, la auditoría, la salud y la búsqueda solo consultan; el registro sí persiste y, si hay store configurado, indexa el incidente sin abortar ante fallo de red o cuota. Los identificadores, fechas, severidades y duplicados siguen las reglas ya definidas por los hitos 001 a 004: las fechas de resumen son ISO naive estrictas, las de ciclo de vida aceptan offset y se normalizan a Bogotá. La detección de duplicados conserva la búsqueda por clave entre estados abiertos como fallback y puede usar el verificador semántico con respaldo determinista cuando la factory compone PostgreSQL con `GEMINI_API_KEY`.

Las entradas inválidas se devuelven como errores de herramienta legibles para el modelo, con el mismo significado que los 422/404/409 de la web. La indisponibilidad del almacenamiento se informa en la respuesta de salud sin credenciales ni trazas. Los diagnósticos del servidor van a stderr porque stdout pertenece al protocolo.

## Escenarios BDD

### Triaje sin persistencia ofrece la misma propuesta en los tres canales

**Given** un reporte canónico de pagos.
**When** se solicita el triaje por MCP, web y terminal.
**Then** los tres canales devuelven la misma propuesta de severidad, componente y equipo.

**Detalle técnico (adaptador)**: `triage_incident` frente a `POST /api/v1/incidents/triage` y `cli triage`; se compara el JSON completo.

### Registro de incidente informa duplicados abiertos sin impedir la creación

**Given** equivalentes abiertos y un equivalente resuelto.
**When** se registra otro reporte equivalente por MCP.
**Then** el incidente queda registrado y solo se enumeran los equivalentes abiertos.

**Detalle técnico (adaptador)**: `create_incident` con `incident_id` explícito; `is_duplicate` es `true` y `duplicate_of` contiene solo los estados abiertos.

### Resumen de activos coincide entre canales

**Given** los mismos incidentes activos y el mismo instante de referencia.
**When** se pide el resumen por MCP, web y terminal.
**Then** los tres canales devuelven el mismo total, el mismo número de vencidos y el mismo detalle.

**Detalle técnico (adaptador)**: `get_active_incidents_summary` con `component` y `reference_time` ISO naive frente a `GET /api/v1/incidents/summary` y `cli summary`.

### Auditoría de SLA coincide con la auditoría web

**Given** un P2 creado el viernes 2026-11-06 a las 17:00.
**When** se audita el lunes 2026-11-09 a las 09:00 por MCP y por web.
**Then** ambos canales informan 120 minutos transcurridos de 480 permitidos, sin vencimiento ni escalamiento.

**Detalle técnico (adaptador)**: `evaluate_incident_sla` frente a `GET /api/v1/incidents/{id}/sla`.

### Auditoría rechaza incidentes ausentes y fechas anteriores

**Given** un identificador inexistente y una fecha anterior a la creación de un incidente real.
**When** se solicitan ambas auditorías por MCP.
**Then** cada solicitud se rechaza con un mensaje que permite corregir la llamada, sin cambiar datos.

**Detalle técnico (adaptador)**: `evaluate_incident_sla` produce `is_error=true`; el texto menciona la ausencia del incidente y la entrada inválida, equivalentes a 404 y 422 de REST.

### Salud operativa se refleja en el canal

**Given** almacenamiento disponible.
**When** se comprueba la salud por MCP, web y terminal.
**Then** los tres canales informan conectividad disponible.

**Detalle técnico (adaptador)**: `check_health` devuelve `{"status": "ok", "database": "connected"}`.

### Almacenamiento caído se informa como indisponible

**Given** una ruta SQLite que no puede abrirse.
**When** se comprueba la salud por MCP.
**Then** se informa indisponibilidad sin exponer credenciales ni trazas del driver.

**Detalle técnico (adaptador)**: `check_health` devuelve `{"status": "error", "database": "unavailable"}` y registra la excepción en stderr.

### Búsqueda semántica devuelve coincidencias explicables

**Given** un store vectorial inyectado con un incidente parecido abierto.
**When** se solicita `search_similar_incidents` con una consulta no vacía y `limit` positivo.
**Then** se devuelven `incident_id`, `title`, `component`, `status`, `similarity_score` y `snippet`, sin crear ni modificar datos.

**Detalle técnico (adaptador)**: `query` vacía o `limit <= 0` se traducen a error legible; sin store configurado o con fallo de disponibilidad también se informa como `ToolError`. Ante fallo de indexación durante `create_incident`, el aviso va a stderr y el registro se conserva.

### Los diagnósticos no contaminan el canal de herramientas

**Given** una herramienta MCP que rechaza una entrada inválida.
**When** se ejecuta la llamada.
**Then** el adaptador no escribe nada en stdout y deja el diagnóstico en stderr.

**Detalle técnico (adaptador)**: `capsys.readouterr().out` queda vacío y `caplog` captura el mensaje de validación.
