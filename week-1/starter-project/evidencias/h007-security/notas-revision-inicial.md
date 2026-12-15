# Revisión inicial del código existente

Fecha: 2026-12-12. Base: b538ab391bcc7f94ea5c27f74086712324c6f78f.

- El enunciado describe Docker como root, pero la base real ya termina con `USER incidentops`. La adaptación a `appuser` es conformidad del nombre y verificación del runtime; no acredita una vulnerabilidad root previa.
- El análisis S encontró seis S608 y dos S110. Los SQL observados construyen fragmentos desde constantes internas y parametrizan valores externos: S608 es una señal de construcción difícil de auditar, no una demostración de explotación. Se sustituirán por consultas estáticas parametrizadas sin ignorar la regla.
- La API registra globalmente `ValueError` como error 422 y expone `str(exc)`. Añadir únicamente un handler de `Exception` no basta: un ValueError interno podría filtrar detalles. La conversión de errores de fecha debe limitarse al borde de entrada y los ValueError internos recibir un error genérico.
- `test_retrieval_contract_and_id_independence` comprueba actualmente `"OTHER-ID" not in model.prompts[-1]`. Es válido mientras el prompt sea string; tras cambiar a mensajes, comprobar pertenencia a la lista daría una falsa garantía. La revisión debe exigir que se inspeccione el contenido de todos los mensajes y probar una mutación que inserte el ID.
- El floor de triaje debe interpretar los síntomas del reporte, no elevar severidad por términos presentes solo en antecedentes ni por la palabra «hoy». También debe cubrir fallos de inferencia y evitar inferir un incidente crítico a partir de una instrucción maliciosa que solo menciona IDOR.

Referencias consultadas:
- https://docs.astral.sh/ruff/rules/hardcoded-sql-expression/
- https://docs.docker.com/build/building/best-practices/#user
- https://github.com/fastapi/fastapi/blob/master/docs/en/docs/advanced/security/http-basic-auth.md
