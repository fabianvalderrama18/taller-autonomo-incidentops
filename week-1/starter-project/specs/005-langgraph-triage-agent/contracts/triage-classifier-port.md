# Contrato — TriageClassifierPort

**Ubicación**: `src/application/ports.py` · **Tipo**: `typing.Protocol` con
`@runtime_checkable` y conformidad estructural.

## Operación

```python
class TriageClassifierPort(Protocol):
    def classify(self, incident_id: str, raw_text: str) -> TriageResult: ...
```

- Entradas: identificador no vacío y reporte no vacío (la aplicación los valida antes).
- Salida: entidad de dominio `TriageResult`; nunca diccionarios ni tipos del proveedor.
- El identificador se devuelve en el resultado y sirve para excluir autorreferencias; no
  puede influir en severidad, componente, equipo ni clave.

## Implementaciones

| Implementación | Capa | Estrategia |
| --- | --- | --- |
| `RuleBasedTriageClassifier` | `src/domain/` | `heuristic` (contrato legado) o `heuristic_fallback` |
| `LangGraphTriageAgent` | `src/adapters/outbound/` | `langgraph_agent`; degrada a `heuristic_fallback` |

## Obligaciones del adaptador

- Recuperar como máximo 3 antecedentes abiertos o resueltos con similitud >= 0.45,
  excluyendo el propio identificador.
- Aceptar búsqueda vacía o fallida y clasificar solo con el reporte.
- Respetar 10 s configurables por etapa y un máximo de 8 trabajadores externos.
- No incluir credenciales ni texto de excepciones del proveedor en diagnóstico o respuesta.

## Obligaciones de la aplicación

- Validar toda propuesta con `valid_triage` antes de publicarla.
- Sustituir por `RuleBasedTriageClassifier` cualquier propuesta inválida o excepción.
- Mantener el mismo resultado observable en REST, CLI y MCP.

## Prohibiciones

- `src/domain/` no importa el puerto, LangGraph, LangChain, Google ni pgvector.
- `src/application/` no importa adaptadores ni SDK de inferencia.
- Pydantic solo se admite en outbound para el contrato de salida estructurada.
