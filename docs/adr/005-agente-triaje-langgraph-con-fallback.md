> Correspondencia de entrega: el enunciado llama ADR-005 a esta decisión.
> El número 005 estaba ocupado; el registro canónico aceptado es ADR-007 en
> `docs/adr/007-agente-triaje-langgraph-con-fallback.md`.
> Esta copia de consulta conserva ese identificador y su contenido, sin modificar
> los ADR-005 y ADR-006 previos.

# ADR-007: Agente de triaje LangGraph con respaldo determinista
- **Estado**: Aceptado
- **Fecha**: 2026-11-28
- **Autor(es)**: Equipo IncidentOps
- **Reemplaza a**: Parcialmente la restricción de «motor de triaje exclusivamente determinista por reglas» del Artículo I de `docs/constitution.md` y la prohibición de inferencia en tiempo de ejecución de ADR-003; ambas pasan a ser línea base y mecanismo de fallback tras un puerto.
---
## 1. Contexto y Problema
El motor literal de `src/domain/triage_rules.py` clasifica bien el texto que coincide con sus expresiones, pero no generaliza ante reportes parafraseados —el caso INC-3102 de la clase lo evidencia—, reacciona a palabras aisladas como «hoy» con falsos positivos de urgencia y deja pasar señales de seguridad como IDOR. Ampliar listas de sinónimos no resuelve el problema: cada formulación nueva obliga a editar el dominio y multiplica el riesgo de clasificar mal en los canales.

La decisión estructural es dónde vive la inferencia y cómo se conserva la disponibilidad del triaje cuando el modelo no responde. Restricciones vigentes: las reglas y entidades de dominio deben seguir puras y verificables; REST, CLI y el MCP previsto deben observar un mismo contrato; el comportamiento determinista ya verificado no puede quedar condicionado a red, cuota ni proveedor.
---
## 2. Opciones Consideradas
1. **Opción A — Reemplazar `triage_rules.py` en el dominio acoplando `langchain-google-genai`**:
- *Ventajas*: un único camino de clasificación, sin dos implementaciones ni contrato de fallback; el modelo decide directamente sobre el texto del reporte y no hay que coordinar resultados divergentes.
- *Desventajas*: el dominio importa un SDK con credenciales, red y cuota, rompe ADR-003 y las fronteras estáticas; la salida deja de ser reproducible, con lo que las evidencias deterministas y la clave canónica dejan de ser verificables; una caída del proveedor elimina el triaje en los tres canales y el acoplamiento a un proveedor sería difícil de revertir.
2. **Opción B — `TriageClassifierPort` con reglas como fallback y agente LangGraph en el adaptador de salida**:
- *Ventajas*: el dominio conserva su pureza y el motor literal como línea base; la inferencia queda aislada en un adaptador sustituible y puede apoyarse en incidentes similares mediante `IncidentSemanticSearchPort`; la aplicación valida la propuesta y decide el respaldo, de modo que REST, CLI y MCP reciben el mismo resultado; sin red o sin cuota el servicio sigue operativo.
- *Desventajas*: dos implementaciones del mismo contrato y una composición adicional; hay que acordar qué propuesta es aceptable y cuándo se declara el respaldo; latencia, coste y dependencia del proveedor en el adaptador; las diferencias observables entre ambas rutas exigen cuidado en la especificación y en las evidencias.
---
## 3. Decisión Arquitectónica
Elegimos la Opción B. El valor está en permitir que el triaje aprenda de incidentes similares sin convertir la inferencia en una dependencia del núcleo ni en un punto único de fallo: el agente propone, la aplicación valida y el dominio sigue siendo la autoridad de las reglas.

`TriageClassifierPort` se define en `src/application/ports.py` con conformidad estructural. `RuleBasedTriageClassifier` permanece en `src/domain/` sin importar el puerto —la dependencia del dominio hacia aplicación sigue prohibida— y conserva la política determinista existente como línea base. `LangGraphTriageAgent` se implementa en `src/adapters/outbound/`, reutiliza `IncidentSemanticSearchPort` para recuperar referencias de incidentes similares y propone severidad, componente, equipo y clave de correlación. `IncidentService` comprueba la propuesta contra el contrato de dominio —valores admitidos, forma de la clave e independencia del `incident_id`— y, cuando la propuesta es inaceptable o el agente no puede ejecutarse, recurre al clasificador de reglas manteniendo un mismo resultado observable para el cliente. La evaluación del SLA y las reglas canónicas siguen en el dominio; `consistency_ratio` continúa siendo solo compatibilidad.

```mermaid
flowchart LR
    subgraph IN["Adaptadores inbound"]
        CANALES["REST · CLI · MCP futuro"]
    end
    subgraph APP["Aplicación"]
        SERVICIO["IncidentService"]
        CLASIFICADOR["TriageClassifierPort"]
        BUSQUEDA["IncidentSemanticSearchPort"]
    end
    subgraph DOM["Dominio"]
        REGLAS["RuleBasedTriageClassifier"]
        CONTRATO["TriageResult y reglas puras"]
    end
    subgraph OUT["Adaptadores outbound"]
        AGENTE["LangGraphTriageAgent"]
        HISTORIAL["Historial de incidentes similares"]
    end
    CANALES --> SERVICIO
    SERVICIO --> CLASIFICADOR
    SERVICIO --> CONTRATO
    REGLAS --> CONTRATO
    AGENTE -.->|implementa| CLASIFICADOR
    REGLAS -.->|implementa| CLASIFICADOR
    AGENTE --> BUSQUEDA
    HISTORIAL -.->|implementa| BUSQUEDA
```

Las dependencias apuntan hacia el centro: el dominio no conoce el puerto, el agente ni el historial; los canales solo conocen al servicio.
---
## 4. Consecuencias y Trade-offs
- **Positivas**: el triaje puede aprovechar paráfrasis y señales de seguridad con referencias reales sin reescribir reglas; la línea base determinista garantiza disponibilidad sin red, cuota ni proveedor; el dominio permanece puro y el agente es sustituible por otro adaptador; los tres canales comparten un único contrato de resultado.
- **Negativas / Trade-offs**: se asumen dos puertos, una capa de composición y dos implementaciones que deben evolucionar juntas; la validación de la propuesta y el criterio de respaldo son ahora parte del contrato; el adaptador incorpora latencia, coste y riesgo de proveedor; el historial puede sesgar la propuesta, por lo que la validación de dominio es obligatoria; las evidencias de hitos anteriores se preservan tal cual y no se reescriben para reflejar la nueva ruta.
