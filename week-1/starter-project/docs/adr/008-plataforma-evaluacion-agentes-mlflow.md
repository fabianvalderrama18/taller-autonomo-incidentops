> Correspondencia de entrega: el enunciado solicita esta decisión como ADR-006.
> Ese número ya pertenece a la persistencia PostgreSQL y el 007 al agente de
> triaje; el registro canónico nuevo e inmutable es ADR-008. El archivo
> `docs/adr/006-plataforma-evaluacion-agentes-mlflow.md` remite a este documento
> sin alterar los antecedentes.

# ADR-008: Plataforma autohospedada de evaluación de agentes con MLflow
- **Estado**: Aceptado
- **Fecha**: 2026-12-10
- **Autor(es)**: fabianvalderrama18
- **Reemplaza a**: Ninguno

## 1. Contexto y Problema

H006 requiere comparar de forma reproducible el clasificador determinista y el agente LangGraph con métricas exactas y con un juez LLM que valore la calidad de la justificación, además de calibrar esos veredictos contra revisión humana. La comparación necesita un registro durable de ejecuciones, parámetros, métricas y artefactos, y un almacenamiento de evaluación que no contamine los datos operativos de incidentes. La restricción estructural es dónde alojar esa plataforma y cómo aislarla del runtime del servicio sin romper la Arquitectura Hexagonal ni introducir un proveedor administrado como dependencia del proyecto.

La infraestructura ya existe como material de práctica guiada: un perfil `eval` de Docker Compose con un servidor MLflow 3, backend SQLite y volumen de artefactos, junto con una base `db-eval` PostgreSQL separada, ambos publicados solo en la interfaz local. Esta decisión formaliza esa infraestructura y se registra antes de especificar Feature006; no acredita antecedencia sobre código o pruebas del hito que aún no se han escrito. El servidor MLflow no exige cuenta externa, pero la inferencia del agente y el juez LLM dependen de Gemini y, por tanto, de credenciales, red y cuota: las ejecuciones de evaluación no son offline.

## 2. Opciones Consideradas

1. **Opción A — MLflow 3 autohospedado, servidor único con backend SQLite y perfil `eval` con `db-eval` separado**:
   - *Ventajas*: licencia Apache 2.0; no requiere cuenta ni servicio externo para la plataforma; un solo servidor y SQLite reducen la operación al mínimo; registra experimentos, ejecuciones, parámetros, métricas y artefactos; el perfil `eval` y la base `db-eval` mantienen la evaluación aparte del runtime y de la base operativa; encaja con la infraestructura ya presente sin ampliar la topología.
   - *Desventajas*: SQLite limita la concurrencia de escritura y no ofrece alta disponibilidad; el servidor único es un punto de fallo y exige respaldo del volumen; la anotación humana y los graders deben resolverse con artefactos y convenciones propias, no con una suite administrada; la interfaz está orientada a experimentos, no a trazas de agentes tan detalladas como las de plataformas especializadas.
   - *Fuente*: *Self-Hosting MLflow* — https://mlflow.org/self-hosting
2. **Opción B — LangSmith autohospedado**:
   - *Ventajas*: integración profunda con el ecosistema LangChain/LangGraph; trazas, conjuntos de datos y evaluación de agentes en una sola herramienta; flujo de revisión y anotación más cercano a un producto administrado.
   - *Desventajas*: el autohospedaje requiere licencia Enterprise y despliegue sobre Helm, lo que añade dependencia contractual y una plataforma de orquestación de contenedores desproporcionada para una práctica local; la licencia y la operación dificultan la reproducibilidad sin acceso al proveedor; acopla la evaluación al mismo ecosistema que se quiere juzgar con independencia.
   - *Fuente*: *How do I obtain a self-hosted LangSmith license key?* — https://support.langchain.com/articles/7011309930-how-do-i-obtain-a-self-hosted-langsmith-license-key
3. **Opción C — Arize Phoenix autohospedado**:
   - *Ventajas*: autohospedaje sin cuenta y enfoque nativo en OpenTelemetry; útil para trazas y evaluación de aplicaciones con instrumentación abierta; menor peso operativo que una plataforma empresarial.
   - *Desventajas*: se distribuye bajo Elastic License 2.0, que no es una licencia de código abierto aprobada por OSI y restringe ciertos usos; el ecosistema OpenTelemetry obliga a convivir con paquetes e instrumentaciones separadas; la integración con el proyecto añade una superficie de dependencias y convenciones que hoy no existe.
   - *Fuente*: *Self-hosting license* — https://github.com/Arize-ai/phoenix/blob/main/docs/phoenix/self-hosting/license.mdx
4. **Opción D — Langfuse autohospedado**:
   - *Ventajas*: el núcleo es MIT y está orientado a observabilidad y evaluación de aplicaciones LLM; ofrece trazas, conjuntos de datos y anotación humana; es una alternativa madura para inspeccionar agentes.
   - *Desventajas*: la topología de referencia ronda los siete servicios —interfaz, trabajadores, PostgreSQL, ClickHouse, Redis, almacenamiento de objetos y componentes auxiliares—, con mayor consumo de memoria y disco; para una práctica local de un solo equipo, esa operación supera el valor que aporta frente a un servidor único; la licencia MIT del núcleo no elimina la complejidad de desplegar y respaldar todos sus componentes.
   - *Fuentes*: *Docker Compose deployment* — https://langfuse.com/self-hosting/deployment/docker-compose; *Open source* — https://langfuse.com/handbook/chapters/open-source

## 3. Decisión Arquitectónica

Se adopta la Opción A. MLflow 3 autohospedado es la plataforma de evaluación del proyecto: un servidor único con backend SQLite, artefactos en volumen persistente y exposición solo local, ejecutado bajo el perfil `eval`. La base `db-eval` PostgreSQL permanece como almacenamiento aislado de los escenarios y datos de evaluación. Ninguno de estos componentes forma parte del runtime de IncidentOps ni se importa desde `src/`; la plataforma consume los artefactos producidos por las capas existentes y registra sus resultados, sin invertir la dirección de dependencias.

La decisión separa tres fronteras. Las capas de `src/` —dominio puro, aplicación con puertos y clasificador determinista en dominio y agente LangGraph en adaptadores de salida— siguen siendo la única fuente de comportamiento evaluado. El perfil `eval` agrupa la plataforma MLflow y `db-eval`, de modo que ni las métricas ni los conjuntos de evaluación tocan la base operativa. La base operativa PostgreSQL y los adaptadores primarios continúan sirviendo REST, CLI y MCP con el contrato vigente. La evaluación puede invocar a Gemini como proveedor de inferencia y como juez, pero esa dependencia se declara explícitamente: sin credenciales o cuota, las ejecuciones que requieren modelo no pueden completarse y no se presentan como offline.

```mermaid
flowchart TB
    subgraph SRC["Capas src (comportamiento evaluado)"]
        DOM["domain: reglas y contrato"]
        APP["application: servicios y puertos"]
        OUT["adapters/outbound: agente y persistencia"]
    end
    RUN["Proceso evals/: ejecuciones, graders y juez LLM"]
    subgraph EVAL["Contenedores del perfil eval aislado"]
        MLF["MLflow 3 · servidor único · backend SQLite"]
        DBE["db-eval · PostgreSQL aislado"]
    end
    subgraph OPS["Runtime operativo"]
        API["Adaptadores inbound: REST · CLI · MCP"]
        DBO["db operativa PostgreSQL"]
    end
    GEM["Gemini · credenciales y cuota"]
    API --> APP
    APP --> DOM
    OUT -->|implementa puertos| APP
    RUN -.->|evalúa| DOM
    RUN -.->|evalúa| OUT
    RUN --> GEM
    RUN --> MLF
    RUN -->|instancia aislada de persistencia| DBE
    OUT -->|instancia operativa| DBO
```

La correspondencia solicitada como ADR-006 queda cubierta por este ADR-008 porque el 006 ya registra la persistencia PostgreSQL y el 007 el agente de triaje; los números no se reutilizan.

## 4. Consecuencias y Trade-offs

- **Positivas**: la evaluación queda aislada del runtime y de la base operativa; la plataforma es reproducible sin cuenta externa y con licencia Apache 2.0; el registro de experimentos, métricas y artefactos permite comparar determinista y agente LangGraph con el mismo criterio; la infraestructura existente se formaliza en lugar de duplicarse; el dominio y la aplicación permanecen puros y sin dependencias de la plataforma.
- **Negativas / Trade-offs**: SQLite y el servidor único no escalan a concurrencia alta ni ofrecen alta disponibilidad, y exigen respaldo explícito de datos y artefactos; la anotación humana y la calibración contra revisión humana siguen siendo un proceso externo a MLflow; la calidad de la evaluación depende de Gemini y de su cuota, por lo que las corridas con modelo no son offline; la comparación entre opciones muestra que LangSmith, Phoenix y Langfuse ofrecen funciones especializadas que aquí se sustituyen por convenciones y graders propios, asumiendo más trabajo de integración a cambio de menor dependencia y menor huella operativa.
