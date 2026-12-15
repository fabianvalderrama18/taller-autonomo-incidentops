# Roadmap — IncidentOps

Hitos planificados, en orden incremental. Cada cierre se documenta con evidencia de ejecución.

| Hito | Objetivo de producto y operación |
| --- | --- |
| H001 — Triaje multi-interfaz | Clasificación y enrutamiento determinista de reportes, sin persistencia, disponibles de inmediato desde web y terminal. |
| H002 — Resumen de incidentes activos | Consulta de incidentes activos e incumplimientos de SLA, con filtrado por componente, desde web y terminal. |
| H003 — Ciclo de vida, duplicados y SLA | Registro persistente de incidentes entrantes, aviso cuando ya exista otro equivalente abierto y auditoría del SLA en cualquier instante de referencia. |
| H004 — Persistencia relacional y contenedores | Ejecución reproducible en contenedores con base de datos relacional dedicada y comprobación real de conectividad operativa. |
| H005 — Triaje agéntico con respaldo determinista | Sustituir las reglas literales de severidad, componente, equipo y clave de correlación por un agente que consulta incidentes similares, conservando el motor determinista como respaldo automático en REST, CLI y MCP. |
| H006 — Evaluación Sistemática de Agentes (Graders & Evals) | Comparar de forma reproducible los clasificadores deterministas y los agentes LangGraph mediante métricas exactas y calidad de justificación con juez LLM, en una plataforma autohospedada y aislada; calibrar sus veredictos contra revisión humana. |
| H007 — Endurecimiento de seguridad en adaptadores y Quality Gates | Cerrar los vectores V1 (inyección directa y RAG poisoning en el agente de triaje) y V4 (autenticación opcional, límites de entrada, errores opacos, contenedor no-root y análisis estático S) mediante guardrails deterministas y controles de frontera, sin mover lógica de seguridad al dominio ni alterar los contratos de negocio. |

Secuencia: H001–H002 cubren la consulta sin persistencia · H003 introduce el ciclo de vida · H004 cubre el entorno de ejecución y la operabilidad · H005 incorpora inferencia con respaldo determinista en todos los canales · H006 formaliza la evaluación de agentes · H007 endurece las fronteras de confianza y las compuertas de calidad.

**Correspondencia de numeración H007**: el enunciado de la Semana 5 solicita un «ADR-007» de estrategia de seguridad. El número 007 ya pertenece al agente de triaje LangGraph (H005), el 008 a la plataforma MLflow (H006) y el 009 a la observabilidad opt-in (práctica guiada). Por eso el registro canónico de este hito es **ADR-010 — Estrategia de seguridad y guardrails en adaptadores**. No se crea un ADR nuevo de MLflow ni de CI/CD: MLflow ya está decidido en ADR-008/ADR-009 y la configuración operativa de CI y contenedores se documenta en `specs/007-security-hardening-gates/`.

Estado H007 (2026-12-15): implementación y compuertas locales verificadas; corridas RED/GREEN reales preservadas, con indisponibilidad 503 y límite de utilidad documentados en QA_SECURITY_LOG.md. Revisión humana de los dos ejemplos de la sección 5 confirmada el 2026-12-15.
