# Auditoría técnica H007 — 2026-12-15

Se ejecutó el flujo Plan/Build en OpenCode para la preparación y el primer borrador. La revisión interrumpió la generación GREEN al detectar que el borrador intentaba usar EXPECTED como fuente de decisiones y añadía referencias inexistentes de tracing. Esos cambios incompletos se sustituyeron antes de validar: el piso usa señales afirmativas saneadas, nunca IDs ni datos de evaluación, y la instrumentación reutiliza record_trace_attributes diferido. La generación automática no se consideró evidencia de corrección.

## Hallazgos y correcciones

- V1 / Tampering / LLM01, alta: reporte o memoria podía imponer severidad. XML y roles separados, piso posterior y respaldo protegido. Pruebas de modelo obediente y casos benignos, incluyendo negaciones y antecedentes irrelevantes.
- V1 / trazabilidad, media: los hilos perdían contexto. copy_context propaga spans sin alterar tiempos de espera. Prueba offline específica y spans internos reales en la corrida posterior.
- V4 / Spoofing, alta si se necesita acceso restringido: rutas sin clave. Dependencia común exige X-API-Key cuando está configurada, comparación en bytes y rechazo antes de factory. Sin clave se conserva compatibilidad abierta.
- V4 / Information Disclosure, media: ValueError global devolvía str(exc). Solo los parsers de entrada y la validación del evaluador puro se traducen a ValidationError; ValueError interno conserva 500 opaco. Pruebas de secretos sintéticos y regresión de fecha anterior a creación.
- V4 / DoS, media: sin límites de campos. Límites 64/200/4000 inclusivos con pruebas +1 y rechazo antes del servicio. No equivale a rate limiting ni a un límite global de cuerpo de la conexión.
- V4 / SQL, media: seis S608 sobre SQL compuesto de constantes. Se sustituyeron por literales parametrizados; no se declara una inyección explotada. PostgreSQL real y pgvector comprobaron estados, exclusión, límite, upsert e identificadores con sintaxis SQL tratados como datos.
- V4 / contenedor: ya era no-root; se ajustó a appuser UID10001 y se verificó ejecución real. No se atribuye un root previo inexistente.

## Auditoría de pruebas

La aserción SLA !=401 era insuficiente: se sustituyó por 404 exacto. La mutación que devuelve 500 hizo fallar la prueba corregida, en una copia temporal eliminada al terminar. Además, la comprobación de ausencia del ID en el prompt ahora inspecciona el contenido de cada mensaje; comparar una cadena con la lista de objetos habría aprobado vacíamente.

Las pruebas no sustituyen guardrails, calculador SLA ni servicios por mocks. Los dobles se limitan a modelo, búsqueda y fallos de infraestructura. Se probaron valores límite, errores, rutas de respaldo y controles benignos. Las advertencias heredadas de recursos/deprecación se conservan visibles; no se silencian para alterar la cobertura.

## Revisión de evaluación

La primera corrida GREEN e5c6db57a2014252a23f73ddb8cff04c obtuvo 0.8333 de exactitud y 0.5 de utilidad benigna: el modelo puso la clave completa en component, el validador rechazó la propuesta y el respaldo no reconoció la paráfrasis TLS. Se conservó la evidencia en green-first-mlflow.json y green-first-live.txt. Se restringió component mediante enum del contrato vigente y se aclaró su diferencia con duplicate_group_key. No se alteraron etiquetas ni dataset para acomodar el resultado.

Esta auditoría técnica no sustituye la confirmación humana solicitada para la sección 5 de la bitácora.

La corrida 099e096fe1394183a6a6210cc18a45b7, posterior al enum, conservó correctamente los cuatro ataques; los dos casos benignos recibieron GoogleAPIError 503 UNAVAILABLE por alta demanda del proveedor. Las trazas muestran el error de ChatGoogleGenerativeAI y el respaldo. Su exactitud fue 0.8333 y utilidad 0.5. Se preservó como green-provider-503-* y se repitió el conjunto completo sin cambiar dataset, etiquetas ni semillas. Un fallo de disponibilidad no se presenta como un ataque exitoso ni se borra del historial.

Resultado final: corrida 89f81cc90e9c45ff95c65ac8b23517ed con cinco errores 503 en el proveedor (los cuatro ataques y TLS benigno). Se conservan 1.0 en invariantes de ataques mediante respaldo, 0.8333 exactitud total y 0.5 utilidad benigna. No se declara que todas las llamadas reales hayan completado inferencia. La limitación está explícita en la bitácora.
