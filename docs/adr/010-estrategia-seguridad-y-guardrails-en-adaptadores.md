> Correspondencia de entrega: el enunciado de la Semana 5 identifica esta decisión
> como ADR-007. Ese número ya pertenece al agente de triaje LangGraph (H005), el 008
> a la plataforma de evaluación MLflow (H006) y el 009 a la observabilidad opt-in.
> El registro canónico, nuevo e inmutable, es ADR-010. No se reemplaza ni se
> reescribe ninguno de los ADR anteriores.

# ADR-010: Estrategia de seguridad y guardrails en adaptadores
- **Estado**: Aceptado
- **Fecha**: 2026-12-12
- **Autor(es)**: Alvaro Fabian Valderrama Fonseca
- **Reemplaza a**: Ninguno. Complementa ADR-003 (hexagonal), ADR-007 (agente de triaje) y ADR-009 (observabilidad opt-in) sin sustituir sus decisiones.

---
## 1. Contexto y Problema

IncidentOps interpreta texto externo no confiable en dos fronteras distintas. En la
frontera de salida, `LangGraphTriageAgent` combina el reporte del usuario con
incidentes recuperados desde pgvector; una directiva maliciosa puede intentar que el
modelo degrade un incidente P0 de fuga multi-tenant (IDOR) o de caída total de pagos
hacia P3 o hacia un equipo equivocado. En la frontera de entrada, la API HTTP no
exige autenticación opcional, no acota estrictamente la longitud de sus campos y
puede exponer detalles internos ante un fallo no controlado; el contenedor ya usa un usuario sin privilegios, pero falta verificar ese control
en ejecución y el pipeline aún no incorpora análisis estático de seguridad.

La decisión estructural es **dónde vive la estrategia de seguridad y guardrails** y
cómo se relaciona con el núcleo determinista. Las restricciones vigentes son: el
dominio debe permanecer puro; REST, CLI y MCP deben compartir el mismo resultado de
negocio; la suite debe seguir siendo ejecutable sin red ni servicios externos; y los
controles no pueden depender de que un modelo obedezca el prompt. La evaluación
comparativa y la observabilidad ya tienen decisiones propias en ADR-008 y ADR-009;
este ADR no las reabre.

---
## 2. Opciones Consideradas

1. **Opción A — Modelo guardia o proxy externo tipo Llama Guard delante de cada agente**:
   - *Ventajas*: puede reconocer paráfrasis y ataques novedosos mejor que patrones
     deterministas; centraliza la política en un único punto de decisión; permite
     actualizar el clasificador de seguridad sin tocar el código de los agentes.
   - *Desventajas*: añade una dependencia de red, credenciales, cuota y latencia en
     todas las rutas; envía reportes y contexto recuperado a otro proveedor; su
     veredicto es probabilístico y no garantiza que el agente principal deje de
     obedecer la directiva; no funciona en la suite offline ni cuando el proveedor
     no está disponible; el coste y el punto único de fallo son difíciles de revertir.
2. **Opción B — Validaciones de prompts y guardrails dentro de `src/domain/`**:
   - *Ventajas*: la política queda junto a las reglas de negocio y es fácil de
     encontrar; evita una capa adicional en los adaptadores; permite reutilizar
     constantes de severidad y equipo ya existentes.
   - *Desventajas*: el dominio importaría conceptos de prompting, XML, roles y
     contenido no confiable que no son reglas de negocio; acopla el núcleo a la
     forma de los canales y de los modelos; rompe la pureza y las prohibiciones de
     importación de ADR-003; cada cambio de proveedor o de formato de reporte
     obligaría a editar el dominio.
3. **Opción C — Guardrails deterministas y controles de frontera en los adaptadores**:
   - *Ventajas*: mantiene `src/domain/` puro y conserva las reglas como autoridad de
     negocio; sanea y delimita el contenido no confiable justo donde se interpreta;
     aplica una política determinista posterior a la inferencia, de modo que un
     modelo que obedezca el ataque no pueda publicar una degradación; funciona
     offline; permite defensa en profundidad entre agente, API, contenedor y CI sin
     introducir un proveedor externo obligatorio.
   - *Desventajas*: los patrones son una defensa limitada y no una inmunidad ante
     ataques desconocidos; hay que mantener etiquetas, patrones y límites; parte de
     la política se repite como control de frontera en más de un adaptador; la
     efectividad debe demostrarse con casos benignos para evitar over-blocking.

---
## 3. Decisión Arquitectónica

Se adopta la **Opción C**. La estrategia de seguridad se concentra en los
adaptadores, no en el dominio ni en un proxy externo obligatorio. El contenido
externo se inspecciona, se sanea y se delimita con etiquetas XML
`<untrusted_incident_report>` y `<untrusted_similar_incident>` antes de llegar al
modelo. Después de la inferencia, un guardrail determinista de triaje restaura los
invariantes críticos —P0/Security-IAM ante señales de fuga multi-tenant o IDOR y
P0/Backend-Core ante caída total de pagos— cuando una directiva intentó degradarlos,
sin modificar reportes benignos. La frontera HTTP aplica mínimo privilegio mediante
autenticación opcional, límites estrictos de entrada y errores opacos; el contenedor
se ejecuta sin privilegios y el pipeline incorpora análisis estático de seguridad.
La observabilidad de esos controles sigue confinada a outbound conforme a ADR-009.

```mermaid
flowchart LR
    subgraph EXTERNO["Contenido no confiable"]
        REPORTE["Reporte del usuario"]
        RAG["Incidentes recuperados (pgvector)"]
    end
    subgraph IN["Adaptadores primarios"]
        API["API HTTP: auth opcional, límites, error opaco"]
        MCP["MCP: solo lectura y etiquetado"]
    end
    subgraph APP["Aplicación"]
        SERVICIO["IncidentService"]
    end
    subgraph OUT["Adaptadores secundarios"]
        GUARDRAIL["Guardrails deterministas + XML"]
        AGENTE["LangGraphTriageAgent"]
        OBS["Observabilidad opt-in"]
    end
    subgraph CORE["Dominio puro"]
        REGLAS["Reglas de triaje, SLA y equipos"]
    end
    REPORTE --> IN
    IN --> SERVICIO
    SERVICIO --> CORE
    SERVICIO --> AGENTE
    RAG --> GUARDRAIL
    GUARDRAIL --> AGENTE
    AGENTE --> GUARDRAIL
    GUARDRAIL --> SERVICIO
    AGENTE -.-> OBS
```

El dominio no importa guardrails, modelos, XML ni SDK de inferencia. La aplicación
coordina el caso de uso y valida la propuesta contra las reglas; los adaptadores
materializan los controles de seguridad. Un fallo de un control de frontera no
puede convertir contenido no confiable en una instrucción de sistema.

---
## 4. Consecuencias y Trade-offs

- **Positivas**: el núcleo permanece puro y verificable; la política de seguridad es
  determinista y ejecutable offline; un modelo que obedezca una inyección no puede
  publicar por sí solo una degradación de severidad o un cambio de equipo; la API,
  el contenedor y el pipeline ganan controles de mínimo privilegio; la estrategia
  es sustituible sin reescribir el dominio.
- **Negativas / Trade-offs**: los patrones y delimitadores son una defensa limitada,
  no una garantía de inmunidad; mantener patrones, etiquetas y límites exige
  revisión continua y casos benignos de no-regresión; la defensa en profundidad
  añade complejidad en los adaptadores y puede producir falsos positivos si se
  relajan los controles; la autenticación opcional conserva compatibilidad abierta
  cuando no existe clave, por lo que el despliegue debe configurarla explícitamente.
