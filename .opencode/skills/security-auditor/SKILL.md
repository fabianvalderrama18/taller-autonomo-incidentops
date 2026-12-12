---
name: security-auditor
description: Audita código, agentes, APIs y servidores MCP con enfoque STRIDE/OWASP para identificar vectores de abuso y proponer mitigaciones y pruebas negativas antes/después.
---

# Security Auditor (general, reutilizable)

Usa esta skill cuando debas revisar seguridad de un módulo, servicio, agente LLM, endpoint o integración MCP, sin acoplarte a un dominio específico.

## Objetivo
Identificar riesgos explotables en fronteras de confianza y producir hallazgos accionables que permitan validar el sistema en fase RED (reproducir) y GREEN (remediar) sin romper comportamiento benigno.

## Proceso
1. **Mapea fronteras de confianza**: entradas externas (usuarios, archivos, red, DB, RAG, webhooks, MCP/LLM), salidas, secretos, permisos, herramientas con efectos secundarios.
2. **Modela amenazas** con STRIDE (Spoofing, Tampering, Repudiation, Information Disclosure, DoS, Elevation of Privilege) y OWASP Top 10 / OWASP LLM Top 10 cuando aplique (p. ej. LLM01 Prompt Injection directo/indirecto, LLM06 Excessive Agency, manejo de secretos/errores).
3. **Revisa puntos concretos**:
   - Prompts/agentes: datos no confiables mezclados con instrucciones, falta de delimitación/saneamiento, tool use sin límites, RAG poisoning.
   - APIs/MCP: authz/authn, mínimo privilegio, validación/tamaño de entrada, errores opacos, acciones de escritura expuestas, etiquetado de contenido no confiable.
   - Datos/operación: exposición de secretos, logs sin datos sensibles pero con trazabilidad suficiente, rutas de DoS/costo.
4. **Propón mitigaciones por capa** respetando la arquitectura del proyecto (no mover lógica de seguridad a dominio si el dominio debe ser puro; preferir adaptadores/guardrails/controles de frontera). No inventes controles que no encajen con el diseño.
5. **Define escenarios de abuso reproducibles** (entradas maliciosas/no autorizadas) para pruebas negativas antes y después de remediar.

## Formato de hallazgo (obligatorio)
Para cada hallazgo reporta:
- **Vector / categoría**: STRIDE + OWASP/LLM (si aplica).
- **Severidad**: Alta/Media/Baja (con justificación breve).
- **Ubicación**: archivo, función/componente, línea o punto de entrada.
- **Escenario de abuso**: entrada/acción concreta y resultado inseguro observable.
- **Impacto**: qué puede lograr el atacante.
- **Mitigación recomendada**: control específico, compatible con la arquitectura/capas.
- **Validación**: prueba negativa RED y criterio GREEN (y control benigno para evitar over-blocking).

## Reglas
- Sé preciso y basado en evidencia del código; no especules sobre componentes inexistentes.
- Prioriza exploits realistas y de bajo costo.
- Incluye siempre al menos un caso benigno de no-regresión por cada control propuesto.
- No expongas secretos; si aparecen, recomienda rotación y externalización.
