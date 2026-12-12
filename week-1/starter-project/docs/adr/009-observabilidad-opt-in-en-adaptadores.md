# ADR-009: Observabilidad opcional en adaptadores de salida
- **Estado**: Aceptado
- **Fecha**: 2026-12-12
- **Autor(es)**: Alvaro Fabian Valderrama Fonseca
- **Reemplaza a**: ADR-008 parcialmente, solo la exclusión de instrumentación MLflow en todo `src/`.

## 1. Contexto y Problema

La evaluación externa registra entradas y resultados, pero la auditoría de instrucciones maliciosas necesita observar qué antecedentes recuperó el agente y qué controles aplicó. El confinamiento absoluto de MLflow a `evals/` impide instrumentar esas decisiones también fuera de una evaluación. Deben preservarse el dominio puro, los puertos y el funcionamiento sin servidor de trazas.

## 2. Opciones Consideradas

1. **Instrumentación exclusivamente en evaluadores**: mantiene toda dependencia fuera del runtime y evita exposición accidental de reportes; limita la auditoría de peticiones REST, CLI y MCP y exige reconstruir el comportamiento interno desde fuera.
2. **Instrumentación opcional en outbound**: permite observar los mismos agentes usados por todos los canales, sin añadir dependencia al dominio ni a la aplicación; introduce configuración global, coste de telemetría y necesidad de controlar el destino y los datos registrados.

## 3. Decisión Arquitectónica

Se adopta la segunda opción. Solo los adaptadores outbound pueden importar MLflow de forma diferida para instrumentación, activada explícitamente por `MLFLOW_TRACING_ENABLED`. El valor predeterminado es false; sin activación no se importa ni configura el cliente de telemetría. Un fallo de observabilidad no cambia el resultado del servicio. Los constructores comparten una configuración idempotente y respetan el experimento seleccionado por el evaluador.

Datasets, graders y jueces siguen exclusivamente en `evals/`; dominio, aplicación e inbound conservan la prohibición Ruff de MLflow. Los controles de confianza de prompts viven en outbound y los permisos MCP en inbound. La advertencia MCP es metadato del protocolo, añadido al resultado común sin cambiar la lógica de negocio. Las corridas adversariales usan exclusivamente `db-eval`, separada de la base operativa.

## 4. Consecuencias y Trade-offs

- **Positivas**: trazas internas auditables en todos los canales, sin acoplar el núcleo ni exigir servicios externos para pruebas offline.
- **Negativas / Trade-offs**: al activar trazas se registran reportes y contexto, por lo que se debe controlar el servidor y su acceso. La inicialización global requiere sincronización. Los patrones de inyección y etiquetas son defensas limitadas; no prueban inmunidad ante ataques desconocidos.
