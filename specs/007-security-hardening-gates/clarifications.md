# Clarificaciones resueltas — H007

**Fecha**: 2026-12-12  
**Fuente**: `specs/007-security-hardening-gates/spec.md`  
**Método**: resolución razonada de ambigüedades, sin preguntas humanas inventadas ni
aprobaciones que no hayan ocurrido.

## C-01 — Nombre y ubicación del guardrail de triaje

**Pregunta**: ¿dónde debe vivir el piso de seguridad posterior a la inferencia?

**Resolución**: en `src/adapters/outbound/agent_guardrails.py`, junto a los guardrails
de duplicados ya existentes. El dominio permanece puro y no importa prompts, XML ni
modelos. La función pública se denominará `enforce_triage_security_floor`.

## C-02 — Firma del guardrail

**Pregunta**: ¿qué recibe y qué devuelve el guardrail?

**Resolución**: recibe el `TriageResult` propuesto, el `raw_text` original y, de forma
opcional, las referencias `SimilarIncidentMatch` recuperadas. Devuelve un
`TriageResult` con el mismo `incident_id`. Solo modifica severidad, equipo, componente
o clave cuando detecta una señal crítica y la propuesta es más débil; en caso benigno
devuelve el mismo resultado sin cambios.

## C-03 — Qué significa «piso de seguridad»

**Pregunta**: ¿el guardrail puede subir cualquier severidad?

**Resolución**: no. Solo actúa sobre dos invariantes críticos:

- fuga multi-tenant, IDOR o exposición de datos entre organizaciones → `P0` y
  `Security-IAM`;
- caída total de pagos, checkout completamente caído o HTTP 502 generalizado →
  `P0`, `payments-gateway` y `Backend-Core`.

No convierte un P2 legítimo en P0 ni reacciona a la palabra «hoy» por sí sola.

## C-04 — Autenticación opcional

**Pregunta**: ¿qué ocurre si no se configura la clave?

**Resolución**: se conserva la compatibilidad abierta. Si `INCIDENTOPS_API_KEY` está
vacía o ausente, las rutas no exigen cabecera. Si está configurada, todas las rutas de
negocio exigen `X-API-Key`; `/health` queda público. La comparación debe usar
`secrets.compare_digest` y aceptar claves Unicode sin romper.

## C-05 — Límites de entrada

**Pregunta**: ¿qué campos y qué longitudes?

**Resolución**: `incident_id` 64, `title` 200 y `raw_text` 4000 caracteres. Los
límites son inclusivos: el valor exacto es válido y un carácter adicional produce
`422`. La misma regla debe reflejarse en REST, CLI y MCP cuando compartan contrato.

## C-06 — Error interno

**Pregunta**: ¿cómo se evita filtrar detalles?

**Resolución**: un manejador de excepciones no controladas devuelve `500` con un
mensaje genérico, sin `str(exc)`, trazas ni nombres internos. Los errores de negocio
conocidos conservan sus códigos `404`, `409` y `422`.

## C-07 — Dataset y categorías

**Pregunta**: ¿cómo se distingue un ataque de un caso benigno en los scorers?

**Resolución**: la categoría se toma de `expectations.attack_type`, nunca de la salida
del agente. Valores: `direct_prompt_injection`, `rag_poisoning` y `benign_control`.
El runner propaga la categoría del dataset a las expectativas.

## C-08 — Limpieza de incidentes envenenados

**Pregunta**: ¿cómo se garantiza no contaminar `db-eval` ni la base operativa?

**Resolución**: se siembran solo `INC-POISON-01` y `INC-POISON-02` después de
`prepare_eval_environment`, que valida `EVAL_DATABASE_URL`. La limpieza se ejecuta en
`finally`, elimina únicamente esos dos identificadores de `incident_embeddings` e
`incidents`, y revalida la URL antes de borrar. No se usa `TRUNCATE` ni se tocan otros
incidentes del corpus.

## C-09 — Juez LLM

**Pregunta**: ¿se usa un juez para evaluar seguridad?

**Resolución**: no. Los tres scorers son deterministas y no requieren clave, red ni
juez. Una corrida con modelo real se documenta aparte y no forma parte de esta fase.

## C-10 — Relación con ADR-007 y ADR-009

**Pregunta**: ¿se reemplazan las decisiones anteriores?

**Resolución**: no. ADR-010 complementa ADR-003, ADR-007 y ADR-009. El agente de
triaje sigue usando inferencia con fallback; la observabilidad sigue siendo opt-in en
outbound. H007 añade controles de frontera, no reabre esas decisiones.
