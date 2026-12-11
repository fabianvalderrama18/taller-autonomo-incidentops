# Evidencias H006 — evaluación del triaje

El estado de la entrega y el análisis están en [EVALS_LOG.md](../../EVALS_LOG.md).
Los documentos `speckit-*.txt` son registros de cada fase en el momento en que
terminó; sus referencias a tareas posteriores no describen el estado final.
La auditoría se resolvió antes de implementar en
[audit-resolution.md](../../specs/006-triage-agent-evals/audit-resolution.md).

- `spec-kit-ejecuciones.json`: secuencia y fechas de las etapas realizadas.
- `ruff.txt` y `pytest.txt`: salida completa de la verificación local.
- `contenedores.txt`: servicios de evaluación observados en ejecución.
- `dedup-mlflow.json`, `dedup-resumen.txt`, `dedup-consola-original.txt`: corridas completas conservadas de deduplicación.
- `dedup-ejecucion.txt` y `dedup-intento-cuota.txt`: intento posterior interrumpido por cuota, excluido de las métricas finales.
- `triage-ejecucion.txt`, `triage-mlflow.json`, `triage-inspeccion.md`: consola, parámetros, métricas y trazas evaluadas de triaje.
- `revision-humana.md` y `veredictos-humanos.json`: casos revisados y confirmación de las diez valoraciones.
- `calibracion.json`: matriz, acuerdo y Kappa calculados con esas valoraciones y los veredictos persistidos del juez.

Las predicciones se ejecutan una sola vez por fila antes de puntuarse. MLflow
conserva las trazas de predicción y las trazas de evaluación por separado; la
exportación incluye las diez filas con feedback de cada corrida, evitando
contar ambas trazas como casos distintos. No se incluyen claves ni bases locales.
