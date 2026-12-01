# Data Model H005 — Triaje agéntico con respaldo determinista

**Fecha**: 2026-12-01 | **Fuente**: `spec.md`, `research.md` y contrato vigente en
`src/domain/models.py`. Los campos nuevos son aditivos; el orden previo se conserva.

## TriageResult (entidad de dominio)

| Campo | Tipo | Regla |
| --- | --- | --- |
| `incident_id` | `str` | Etiqueta la respuesta; no influye en la clasificación |
| `severity` | `P0 \| P1 \| P2 \| P3` | Valor admitido por el dominio |
| `component` | `str` | Uno de los componentes canónicos de `src/domain/triage_classifier.py` |
| `rationale` | `str` | No vacío; justificación en español |
| `recommended_team` | `str` | `Backend-Core`, `Security-IAM`, `Data-DBA` o `Platform-SRE` |
| `duplicate_group_key` | `str` | `component:symptom_category` en minúsculas con guiones bajos |
| `consistency_ratio` | `float` | Compatibilidad heredada; no es medida de confianza |
| `strategy` | `str` | `heuristic` por defecto; `langgraph_agent` o `heuristic_fallback` en la composición nueva |
| `similar_incident_ids` | `tuple[str, ...]` | Tupla vacía por defecto; máximo 3; solo IDs recuperados |

**Invariancias**: el orden de los campos previos no cambia; `len(similar_incident_ids) <= 3`;
ningún identificador vacío; los IDs no pueden provenir del modelo. Un resultado con
`strategy="heuristic"` representa el contrato legado sin clasificador inyectado.

## SimilarIncidentMatch (referencia histórica)

| Campo | Tipo | Regla |
| --- | --- | --- |
| `incident_id` | `str` | Identificador del antecedente; se excluye el propio |
| `title` | `str` | Título del antecedente |
| `component` | `str` | Componente del antecedente |
| `status` | `OPEN \| IN_PROGRESS \| ESCALATION_REQUIRED \| RESOLVED` | Se admiten abiertos y resueltos |
| `similarity_score` | `float` | Debe ser >= 0.45 para incorporarse al contexto |
| `snippet` | `str` | Fragmento breve del antecedente |

**Relación**: un `TriageResult` puede referenciar hasta tres `SimilarIncidentMatch` por
identificador. La referencia es contexto y no implica duplicidad.

## TriageProposal (contrato de salida del proveedor)

| Campo | Tipo | Regla |
| --- | --- | --- |
| `severity` | `P0 \| P1 \| P2 \| P3` | Obligatorio |
| `component` | `str` | Obligatorio; se valida contra el catálogo del dominio |
| `recommended_team` | `str` | Obligatorio; se valida contra los equipos canónicos |
| `duplicate_group_key` | `str` | Obligatorio; se valida la forma canónica |
| `rationale` | `str` | Longitud mínima 1; español |

**Regla**: se prohíben campos adicionales (`extra="forbid"`). La propuesta nunca incluye
identificadores de referencia ni el `incident_id` como señal.

## TriageState (estado interno del grafo)

| Campo | Tipo | Uso |
| --- | --- | --- |
| `incident_id` | `str` | Etiqueta y exclusión de autorreferencia |
| `raw_text` | `str` | Reporte a clasificar |
| `references` | `list[dict]` | Antecedentes recuperados para el contexto |
| `result` | `TriageResult \| None` | Resultado de la propuesta o del respaldo |
| `failed` | `bool` | Activa la transición a `fallback_rule_based` |

**Transiciones**: `START → retrieve_similar_incidents`; si `failed`, a
`fallback_rule_based`; si no, a `reason_triage`; si `failed` o la propuesta es inválida, a
`fallback_rule_based`; en caso contrario, fin. `fallback_rule_based` siempre termina.

## IncidentCreatedResponse (respuesta de creación)

Incluye los campos de `TriageResult` y de la entidad `Incident`, más:

| Campo | Tipo | Regla |
| --- | --- | --- |
| `triage_strategy` | `str` | Igual a `strategy`; aditivo |
| `is_duplicate` | `bool` | Resultado de la detección vigente |
| `duplicate_of` | `list[str]` | IDs ordenados; contrato de duplicados sin cambios |

**Invariantes heredadas**: el registro conserva `title`, `status`, `created_at`,
`resolved_at` y las reglas de duplicados de ADR-005. H005 no modifica el SLA ni la entidad
`Incident`.

## Validaciones

1. `incident_id` y `raw_text` no vacíos ni solo espacios, antes de clasificar o almacenar.
2. Severidad, equipo, componente, clave y justificación según el dominio.
3. Estrategia dentro de `heuristic`, `heuristic_fallback` o `langgraph_agent`.
4. Máximo tres referencias, todas con identificador no vacío y distintas del propio ID.
5. La propuesta se valida en el adaptador y otra vez en la aplicación.
6. Un fallo de recuperación produce referencias vacías, no un error de triaje.
