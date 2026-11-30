# Plan H005

Base: main 23107f2, Roadmap H005 y ADR-007 (copia de entrega ADR-005), Constitución 2.1.1.
1. Extender el contrato sin cambiar orden de campos existentes; política de validación pura.
2. Incorporar TriageClassifierPort e inyección opcional en IncidentService.
3. Implementar StateGraph con retrieve_similar_incidents, reason_triage y fallback_rule_based.
4. Componer un mismo clasificador para REST, CLI y MCP sin abrir BD en triaje sin clave.
5. Probar con store y modelo falsos, incluyendo resultados inválidos y fallos de infraestructura.
6. Verificar MCP stdio y pgvector reales; capturar separadamente los seis casos con Gemini.

La salida estructurada se valida en outbound y nuevamente en aplicación. El dominio
no importa el puerto. Timeout del proveedor sin reintentos automáticos; un watchdog
acota también la espera de recuperación/modelo sin bloquear la respuesta de respaldo.
Los diagnósticos no incluyen credenciales ni texto de excepciones del proveedor.
