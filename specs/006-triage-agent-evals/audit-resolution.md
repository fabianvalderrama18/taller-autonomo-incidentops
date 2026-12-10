# Resolución de auditoría previa a la implementación

Fecha: 2026-12-10. Fuente: `evidencias/h006/speckit-analyze.txt` y revisión del SDK instalado.

| Hallazgo | Resolución comprobable |
| --- | --- |
| I1: firma del juez inconsistente | Se conserva `judge_model`, que es el nombre solicitado en el PDF, y se alinean plan, contrato y tareas. La sugerencia de cambiar la spec a `model` se descartó al contrastarla con el enunciado. |
| U1: texto del caso 10 no fijado | Se añadió una cadena literal canónica a spec.md antes de ejecutar inferencia. |
| C1: ajuste de inspector descrito como obligatorio | T041 queda condicionado a la cobertura real de expectativas; el inspector actual necesita reconocer severidad y equipo. |
| C2: aislamiento y traza implícitos | T031/T033 exigen instancia por predicción, filtro por IDs realmente utilizados y comprobación del wrapper de traza. |
| A1: contexto del juez ambiguo | El contrato utiliza `outputs.retrieved_context` con fragmentos observados, sin búsquedas reconstruidas después de la respuesta. |
| SDK: agregación del juez | `make_judge` no recibe `aggregations`; se asigna `judge.aggregations = ["mean"]` después de construirlo, como en la suite de deduplicación validada. |
| Metadatos técnicos | Se corrigen la ruta `src/domain/triage_classifier.py`, Python >=3.11, MLflow 3.18.1 y la rama real `codex/h006-triage-evals`. |

Los ajustes no modifican etiquetas esperadas ni contratos de producción. No quedan inconsistencias bloqueantes para implementar la suite offline. Las corridas reales y la calibración humana se verifican posteriormente y no se dan por ejecutadas en esta revisión.
