<!--
SYNC IMPACT REPORT
Version change: 1.0.0 → 1.1.0 → 1.2.0 → 2.0.0 → 2.1.0 → 2.1.1 → 2.2.0 → 2.3.0 → 2.4.0 → 2.5.0
Modified principles:
  - "Núcleo determinista único": ampliado con reglas verificables de triaje y SLA.
  - "Arquitectura Hexagonal": renombrado a "Arquitectura Hexagonal estricta"; se
    explicita ports.py, services.py, factory y DATABASE_URL.
  - v1.2.0: "Paridad de adaptadores primarios" generaliza el caso de uso compartido
    más allá de `triage_incident`; "Fronteras y decisiones registradas" añade ADR-004.
  - v2.1.0: se añade el principio VI y el motor de reglas pasa a ser línea base y
    fallback determinista tras `TriageClassifierPort` (ADR-007).
  - v2.1.1: se precisa la aceptación H005 y se prohíben los SDK de inferencia en
    dominio y aplicación.
  - v2.2.0: el principio V exige pruebas offline del agente sin red ni Docker; el
    principio VI fija la memoria de contexto en tres antecedentes como máximo.
  - v2.3.0: se añade el principio VII; "Fronteras y decisiones registradas" incorpora
    ADR-008; el principio V separa la suite offline de las corridas de evaluación con
    modelo; Governance exige revisar `evals/` sin tocar el runtime operativo.
  - v2.5.0: se añade el principio VIII «Seguridad en adaptadores y mínimo privilegio»;
    el principio V incorpora el análisis estático `ruff check --select S` y la compuerta
    de cobertura del 80 % sobre dominio y aplicación; "Fronteras y decisiones
    registradas" incorpora ADR-010; Governance exige ambas compuertas para cerrar H007.
Added sections:
  - III. Paridad de adaptadores primarios
  - IV. Gobernanza tecnológica y dependencias
  - V. Verificación obligatoria
  - VI. Clasificación asistida con respaldo determinista
  - VII. Evaluación fuera del núcleo
  - VIII. Seguridad en adaptadores y mínimo privilegio
  - Fronteras y decisiones registradas
  - Flujo de trabajo y calidad
  - Enmienda H003/H004 (ADR-005 y ADR-006)
  - Enmienda H005 (ADR-007)
  - Revisión de cierre H005
  - Enmienda H006 (ADR-008)
  - Enmienda H007 (ADR-010)
Removed sections: ninguna
Follow-up TODOs: ninguno
Nota: el scaffold previo de Spec Kit contenía solo marcadores de plantilla, sin
valores propios del proyecto que fuera necesario conservar. La revisión de cierre se
registra después de la implementación de H005 y no acredita antecedencia sobre el
código del hito. La enmienda H006 formaliza una infraestructura de evaluación ya
existente como práctica guiada y se registra antes de la especificación y del código
de H006; no acredita antecedencia sobre la práctica guiada ni declara resultados
o revisión humana que aún no hayan ocurrido.
-->

# IncidentOps Constitution

## Core Principles

### I. Núcleo determinista único

`src/domain/` es la única fuente de verdad de triaje y SLA, mediante `models.py`,
`triage_rules.py` y `sla_calculator.py`. Toda regla de negocio DEBE vivir allí: las
severidades P0–P3, los plazos P0 60 min y P1 240 min en 24/7, P2 480 min y P3 1440 min
en jornada hábil de lunes a viernes [08:00,18:00) sin festivos, y los `datetime` naive
de una única hora local. El escalamiento se activa al 75 % del plazo y persiste tras
el vencimiento; `resolved_at` detiene el reloj; el incumplimiento exige superar
estrictamente el plazo.

Los equipos válidos, los estados `OPEN`/`IN_PROGRESS`/`ESCALATION_REQUIRED`/`RESOLVED`
y la clave de duplicados `component:symptom_category` se definen una sola vez en el
dominio. El `incident_id` NO DEBE influir en la clasificación. El texto no reconocido
se devuelve como P3 provisional con revisión humana. `consistency_ratio` existe solo
por compatibilidad y NO DEBE presentarse como medida de confianza.

### II. Arquitectura Hexagonal estricta

La dependencia apunta siempre hacia el centro, conforme a ADR-003. `src/domain/` NO
DEBE importar `src.application`, `src.adapters`, frameworks HTTP, ORMs ni motores de
base de datos. `src/application/` DEBE contener `services.py` con los casos de uso
compartidos y `ports.py` con los puertos secundarios definidos con `typing.Protocol`,
en particular `IncidentRepositoryPort`. `src/adapters/inbound/` DEBE alojar REST y CLI;
un futuro adaptador MCP se añade allí sin duplicar lógica. `src/adapters/outbound/`
DEBE ser intercambiable mediante `DATABASE_URL`, resuelta en el borde y nunca en el
dominio. Cualquier cambio de puerto o de motor exige un ADR previo; la ampliación
actual de `IncidentRepositoryPort` está registrada en ADR-004.

### III. Paridad de adaptadores primarios

REST y CLI DEBEN invocar el mismo caso de uso de `IncidentService` —por ejemplo,
`triage_incident` o `get_active_incidents_summary`— y devolver el mismo resultado
observable y el mismo JSON para un mismo reporte. Los adaptadores NO DEBEN
reimplementar reglas de triaje ni normalizaciones propias: la normalización de
argumentos de negocio corresponde a la aplicación. Un cambio de contrato DEBE
reflejarse en ambos canales y cubrirse con escenarios BDD compartidos. Un futuro
adaptador MCP queda sujeto a la misma obligación de delegación.

### IV. Gobernanza tecnológica y dependencias

El proyecto DEBE usar Python >= 3.10 y gestionar entorno y dependencias con `uv`,
siendo `uv.lock` la fuente de verdad. El stack de entrega es FastAPI + Pydantic v2
para REST, Typer para CLI y `uvicorn` para servir. La persistencia DEBE seleccionar SQLite o PostgreSQL por DATABASE_URL, sin ORM,
con sqlite3 estándar o psycopg[binary], conforme a ADR-006 que reemplaza parcialmente ADR-001. `tiktoken` se reserva a la auditoría de contexto
y NO DEBE incorporarse al runtime.

### V. Verificación obligatoria

Ningún hito se da por cerrado sin sus comprobaciones. Las fronteras hexagonales se
verifican con `uv run ruff check src/`, usando TID251 `banned-api` y TID252
`ban-relative-imports = "parents"` con `select = ["E4", "E7", "E9", "F", "TID"]` y
archivos `ruff.toml` jerárquicos por capa. Los requisitos se especifican en BDD
`Given / When / Then`, se mapean 1:1 a funciones `test_bdd_*` y se ejecutan con
`uv run pytest -v`. Las violaciones de frontera NO DEBEN silenciarse con `noqa`.
Las pruebas de H005 DEBEN ejecutarse offline con dobles de almacenamiento y modelo,
sin red ni Docker; una comprobación contra el proveedor real se documenta por separado
y el cliente conversacional NO DEBE presentarse como sustituto de esa prueba. Las
pruebas automatizadas de `evals/` siguen la misma regla offline: usan dobles y no
requieren Gemini, PostgreSQL, Docker ni servidor MLflow. Una corrida de evaluación
que invoque un modelo NO es offline y DEBE documentarse aparte, sin mezclarse con la
suite determinista. Desde H007, el análisis estático de seguridad se ejecuta con
`uv run ruff check --select S src/` y sus hallazgos DEBEN resolverse o justificarse en
el ADR correspondiente, nunca silenciarse con `noqa`. La compuerta de calidad exige
además `uv run pytest -v --cov=src/domain --cov=src/application
--cov-report=term-missing --cov-fail-under=80`; NO se permite excluir ramas para
inflar el resultado.

### VI. Clasificación asistida con respaldo determinista

La propuesta de severidad, componente, equipo y clave de correlación puede delegarse a un agente ubicado en `src/adapters/outbound/` mediante `TriageClassifierPort`, con referencias de incidentes similares. El dominio NO DEBE importar el puerto ni SDK de inferencia: `RuleBasedTriageClassifier` conserva la política determinista como línea base y se usa como fallback automático cuando la propuesta no es aceptable o el agente no está disponible. `IncidentService` valida toda propuesta contra las reglas de dominio antes de publicarla y mantiene un mismo resultado observable en REST, CLI y MCP. La memoria de contexto se limita a tres incidentes abiertos o resueltos, recuperados con similitud mínima 0.45; una búsqueda vacía o fallida no impide clasificar y una referencia similar no constituye prueba de duplicidad. La inferencia no sustituye las reglas de SLA ni reescribe las evidencias de los hitos anteriores.

### VII. Evaluación fuera del núcleo

Toda evaluación comparativa DEBE vivir en `evals/`, fuera de `src/`. Ninguna capa de `src/` DEBE importar conjuntos de datos de evaluación, graders ni jueces.
ADR-009 permite únicamente instrumentación MLflow opt-in y diferida en outbound:
Ruff TID251 `banned-api` prohíbe `mlflow` en `src/domain/`, `src/application/` y
`src/adapters/inbound/`. `evals/ruff.toml` permite las dependencias de evaluación
sin debilitar las reglas jerárquicas de las capas. La plataforma DEBE ser MLflow 3 autohospedado conforme a
ADR-008, bajo el perfil `eval`, con backend SQLite, artefactos en volumen persistente
y publicación solo local, junto a una base PostgreSQL `db-eval` dedicada. El perfil
`eval` NO DEBE alterar el runtime operativo: la API, los adaptadores primarios y la
base operativa conservan su composición y su contrato cuando la evaluación está
detenida o ausente. La persistencia de evaluación DEBE rechazar una URL que apunte a
la base operativa; la identidad `host/puerto/base` de `EVAL_DATABASE_URL` no puede
coincidir con `DATABASE_URL`.

Las métricas deterministas DEBEN ser exactas: severidad, equipo, contrato/estrategia,
decisión y conjunto de duplicados se comparan con sus expectativas explícitas y el criterio no se relaja para acomodar una
corrida. El juez de calidad DEBE ser configurable mediante `GEMINI_JUDGE_MODEL`, con
un valor por defecto declarado, y el modelo efectivo DEBE registrarse en los
parámetros de cada ejecución. Un veredicto del juez es probabilístico y constituye
una señal, no una verdad: su calibración DEBE contrastarse periódicamente con
veredictos humanos reales sobre una muestra. Mientras esos veredictos no existan, la
calibración permanece pendiente y NO DEBE presentarse como realizada ni como
resultado obtenido.

La evaluación NO DEBE modificar el dominio, la aplicación ni los contratos
operativos. Las diferencias de claves o etiquetas entre runtime y evaluación se
resuelven exclusivamente dentro de `evals/`. Un resultado inesperado se analiza como
señal y no se corrige ajustando el conjunto dorado a la corrida.

### VIII. Seguridad en adaptadores y mínimo privilegio

Toda política de seguridad sobre contenido externo DEBE vivir en los adaptadores que
interpretan ese contenido, nunca en `src/domain/` ni en `src/application/`. El texto
de un reporte y los incidentes recuperados son datos no confiables: DEBEN inspeccionarse,
sanearse y delimitarse con etiquetas XML (`<untrusted_incident_report>`,
`<untrusted_similar_incident>`) antes de llegar a un modelo. Después de cualquier
inferencia, un guardrail determinista DEBE restaurar los invariantes críticos de
triaje cuando una directiva intentó degradarlos y NO DEBE alterar reportes benignos.

La frontera HTTP DEBE aplicar mínimo privilegio: autenticación opcional por clave,
límites estrictos de longitud de entrada, respuestas de error opacas sin secretos ni
detalles internos, y una ruta de salud pública. El contenedor DEBE ejecutarse sin
privilegios. Las rutas, credenciales y datos de negocio se comparten entre canales;
las advertencias de confianza son metadato de protocolo y no cambian el resultado de
negocio. Los patrones, etiquetas y límites son una defensa limitada, no una garantía
de inmunidad, por lo que deben acompañarse de casos benignos de no-regresión y de
pruebas negativas. Ningún control de seguridad puede depender de que un modelo
obedezca el prompt.

## Fronteras y decisiones registradas

 Las decisiones estructurales se registran con la plantilla MADR en `docs/adr/`.
ADR-003 adopta la Arquitectura Hexagonal frente a capas acopladas a un único stack.
ADR-001 fija SQLite3 estándar sin ORM; ADR-002 rige el cálculo de SLA en horario
hábil; ADR-004 amplía `IncidentRepositoryPort` con operaciones de persistencia y
devolución de entidades de dominio. Un cambio de regla de dominio, de puerto o de
motor requiere ADR aceptado y la consiguiente actualización de esta constitución. ADR-007
registra la clasificación asistida con fallback y reemplaza parcialmente la restricción de
inferencia de ADR-003 y del Artículo I de la constitución histórica. ADR-008 registra la
plataforma autohospedada de evaluación con MLflow, confinada a `evals/` y al perfil
`eval`; la decisión solicitada como ADR-006 corresponde a ADR-008 porque los números
006 y 007 ya están ocupados por persistencia PostgreSQL y agente de triaje. ADR-010
registra la estrategia de seguridad y guardrails en adaptadores; la decisión solicitada
como ADR-007 corresponde a ADR-010 porque el 007 pertenece al agente de triaje LangGraph
y el 009 a la observabilidad opt-in. La precedencia
ante conflicto es Constitución > ADR > especificación > `AGENTS.md`.

## Flujo de trabajo y calidad

 Cada hito se entrega con especificación BDD, evidencia de ejecuciones reales y
pruebas automatizadas. La documentación, los comentarios y las evidencias se
escriben en español. Los registros de ejecución ya producidos se preservan: NO DEBEN
reescribirse para ajustarlos al código. `AGENTS.md` es la guía operativa derivada y
no puede contradecir esta constitución.

## Governance

 Esta constitución prevalece sobre cualquier práctica o hábito local. Las enmiendas
requieren un ADR aceptado, una revisión de cumplimiento y el incremento de versión
según semántica: MAJOR para retirar o redefinir principios, MINOR para añadir
secciones o ampliar guía de forma material, PATCH para aclaraciones sin cambio
semántico. Toda revisión DEBE comprobar `uv run ruff check src/` y
`uv run pytest -v` antes de aprobar cambios en `src/`. La revisión que toque `evals/`
DEBE además comprobar `uv run ruff check src/ evals/` y ejecutar la suite offline de
evaluación; una corrida con juez o con modelo se documenta por separado y no sustituye
esa suite. La complejidad adicional DEBE justificarse mediante ADR.

**Version**: 2.5.0 | **Ratified**: 2026-11-21 | **Last Amended**: 2026-12-12

## Enmienda H003/H004 (ADR-005 y ADR-006)

H003 normaliza aware a America/Bogota y luego naive; naive representa Bogotá.
El evaluador histórico y el contrato H002 conservan su validación estricta.
El puerto busca duplicados por clave, estados abiertos y exclusión de ID.
ADR-004 histórico se conserva; el ADR de persistencia solicitado como 004 es ADR-006.

## Enmienda H005 (ADR-007)

El motor de reglas de `src/domain/` deja de ser el único productor del triaje: pasa a ser
la línea base determinista y el respaldo automático detrás de `TriageClassifierPort`.
La decisión reemplaza parcialmente la prohibición de inferencia en tiempo de ejecución de
ADR-003 y el Artículo I.4 de `docs/constitution.md`, sin alterar los hitos cerrados ni la
pureza del dominio. El número 007 se asigna porque 005 y 006 ya están ocupados.

### Precisión de aceptación H005 — 2026-11-30

El agente consulta hasta tres antecedentes, abiertos o resueltos, con similitud mínima
0.45. Una búsqueda vacía o fallida no impide clasificar. Ante falta de credenciales,
error, timeout o salida inválida se devuelve el resultado determinista con
`heuristic_fallback`. Las pruebas del agente usan dobles sin red ni Docker.
Los SDK de MCP, LangGraph, LangChain, Google y pgvector se prohíben en dominio y
aplicación; Pydantic se permite en outbound exclusivamente para contratos de salida
estructurada del proveedor. La prueba en vivo se documenta separada de la suite offline.

## Revisión de cierre H005

Esta revisión consolida el estado aceptado de H005 una vez implementado y verificado
offline. Conserva los antecedentes anteriores y se registra como cierre posterior: su
fecha NO DEBE leerse como antecedencia sobre el código del hito.

- ADR-007 «Agente de triaje LangGraph con respaldo determinista» está Aceptado desde
  2026-11-28 y es el registro canónico. La copia de entrega solicitada como ADR-005 vive
  en `docs/adr/005-agente-triaje-langgraph-con-fallback.md`; no reemplaza al ADR-005 de
  ciclo de vida y tiempo ni al ADR-006 de persistencia.
- Se conserva el contrato de ADR-005: los duplicados se buscan solo por clave en estados
  abiertos, excluyendo el propio ID; los instantes aware se convierten a America/Bogota y
  se almacenan naive, donde naive significa hora de Bogotá. El evaluador histórico y el
  contrato de entrada de H002 mantienen su validación estricta. H005 no altera ese
  contrato ni la detección de duplicados.
- Dominio puro: `RuleBasedTriageClassifier` y la validación de propuestas permanecen en
  `src/domain/` sin importar el puerto, LangGraph, LangChain, Google ni pgvector.
- Puerto: `TriageClassifierPort` se declara en `src/application/ports.py` como `Protocol`
  estructural y devuelve entidades de dominio.
- Adaptador: `LangGraphTriageAgent` y los SDK de inferencia viven solo en
  `src/adapters/outbound/`; Pydantic se admite allí únicamente para la salida
  estructurada del proveedor.
- Respaldo: sin credenciales, con error, timeout o propuesta inválida, el servicio
  devuelve el resultado determinista y lo señala como `heuristic_fallback`. REST, CLI y
  MCP comparten la composición de la factory y el mismo resultado observable.
- Memoria de contexto: máximo tres incidentes, abiertos o resueltos, con similitud
  mínima 0.45. Los identificadores provienen de la recuperación y no del modelo; una
  búsqueda vacía o fallida no impide clasificar y una referencia similar no prueba
  duplicidad.
- Pruebas offline: los escenarios del agente usan dobles de almacenamiento y modelo, sin
  red ni Docker. La verificación registrada en `evidencias/h005/` reporta 132 pruebas y
  94 subtests aprobados y `uv run ruff check src/` sin hallazgos. La comparación con
  Gemini real se documenta separada de la suite offline y del modelo cliente conversacional.
  El cierre del 2026-12-01 registra sus seis casos por MCP/OpenCode, memoria pgvector
  persistente y respaldo en proceso sin clave; evidencia en TRIAGE_AGENT_LOG.md.

## Enmienda H006 (ADR-008)

El registro canónico es ADR-008 «Plataforma autohospedada de evaluación de agentes con
MLflow», aceptado el 2026-12-10. La decisión solicitada como ADR-006 se identifica con
ADR-008 porque el 006 ya pertenece a la persistencia PostgreSQL y el 007 al agente de
triaje; `docs/adr/006-plataforma-evaluacion-agentes-mlflow.md` es solo un alias de
consulta y no reemplaza los ADR previos. Esta enmienda no reutiliza números ni altera
decisiones anteriores.

La formalización llega después de la práctica guiada que ya introdujo el perfil `eval`,
el servidor MLflow 3 con backend SQLite y volumen de artefactos, y la base `db-eval`
PostgreSQL. Se registra antes de la especificación y de la implementación de H006. Su fecha
es la de la formalización, no la de una evaluación ejecutada; no modifica la
cronología de la práctica guiada previa.

- Frontera: el comportamiento evaluado sigue siendo el de `src/`; la evaluación vive en
  `evals/` y no invierte dependencias. `mlflow` se prohíbe por Ruff TID251 en dominio,
  aplicación e inbound; `evals/ruff.toml` permite importar los adaptadores evaluados
  sin debilitar las prohibiciones de las capas.
- Aislamiento: MLflow y `db-eval` se levantan bajo el perfil `eval` y solo en la interfaz
  local. No forman parte del runtime operativo y no deben tocar la base ni los servicios
  operativos. La evaluación rechaza una URL de persistencia cuya identidad coincida con
  `DATABASE_URL`.
- Métricas y juez: las métricas deterministas son exactas. El juez de calidad se
  configura con `GEMINI_JUDGE_MODEL` y su modelo efectivo queda registrado por ejecución.
  Un veredicto del juez es una señal probabilística, no una verdad.
- Calibración: debe contrastarse periódicamente con veredictos humanos reales. Esta
  enmienda no registra revisión humana, veredictos, resultados, métricas ni corridas de
  H006; mientras no existan esos registros, la calibración se declara pendiente.
- Pruebas: la suite de `evals/` es offline y usa dobles. Las corridas que requieren
  Gemini dependen de credenciales, red y cuota, no son offline y se documentan aparte.
- Runtime intacto: el perfil `eval` no modifica la API, los adaptadores primarios, la
  base operativa ni el contrato vigente de triaje, SLA o duplicados.


## Enmienda Semana 5 — 2026-12-12 (v2.4.0)

ADR-009 autoriza observabilidad MLflow exclusivamente en outbound, desactivada por defecto y sin afectar el servicio ante fallos. No cambia la ubicación de evaluaciones, graders o jueces, ni la prohibición en dominio, aplicación e inbound. Los controles de instrucciones no confiables pertenecen a los adaptadores que interpretan esas entradas. MCP puede añadir advertencias de confianza y rechazar escrituras mediante un modo de solo lectura; la igualdad entre canales se conserva para los datos de negocio, excluyendo ese metadato de seguridad del protocolo. Las pruebas de seguridad incluyen controles benignos y evidencia anterior/posterior; los evaluadores deterministas de seguridad no requieren juez LLM. El Quality Gate exige Ruff, pruebas offline y cobertura mínima del 80 % sobre dominio y aplicación, sin excluir ramas para inflar resultados.

## Enmienda H007 — 2026-12-12 (v2.5.0)

El registro canónico es ADR-010 «Estrategia de seguridad y guardrails en adaptadores»,
aceptado el 2026-12-12. La decisión solicitada en el enunciado como ADR-007 se identifica
con ADR-010 porque el 007 pertenece al agente de triaje LangGraph (H005), el 008 a la
plataforma de evaluación MLflow (H006) y el 009 a la observabilidad opt-in. Esta enmienda
no reemplaza, reescribe ni reutiliza ninguno de esos registros. No se crea un ADR nuevo de
MLflow ni de CI/CD: MLflow ya está decidido en ADR-008 y ADR-009, y la configuración
operativa de contenedores y pipeline se documenta en `specs/007-security-hardening-gates/`.

- Frontera: los guardrails deterministas, el saneamiento, las etiquetas XML y el piso de
  seguridad de triaje viven en `src/adapters/outbound/`. El dominio permanece puro y la
  aplicación sigue validando contra las reglas. `src/domain/` y `src/application/` NO
  importan SDK de inferencia, MLflow, XML de prompts ni dependencias de adaptadores.
- Defensa en profundidad: el agente delimita el reporte y las referencias recuperadas; un
  guardrail posterior restaura P0/Security-IAM ante señales de fuga multi-tenant o IDOR y
  P0/Backend-Core ante caída total de pagos cuando una directiva intentó degradarlas. Un
  reporte benigno conserva su severidad, equipo y contenido. La búsqueda de contexto sigue
  limitada a tres antecedentes con similitud mínima 0.45 y un fallo de recuperación no
  aborta la clasificación.
- Frontera HTTP: autenticación opcional por clave, con todas las rutas de negocio
  protegidas únicamente cuando la clave está configurada; sin clave se conserva la
  compatibilidad abierta. Las entradas HTTP tienen límites estrictos en su adaptador; CLI y MCP
  conservan los contratos de negocio compartidos. Los errores no controlados devuelven un mensaje genérico sin secretos, trazas ni
  detalles internos. `/health` permanece público.
- Mínimo privilegio: el contenedor se ejecuta con un usuario no-root. El pipeline
  incorpora `uv run ruff check --select S src/` y la compuerta de cobertura del 80 % sobre
  dominio y aplicación.
- Evidencia: la suite de seguridad es offline, usa dobles de modelo y memoria, e incluye
  casos benignos de no-regresión. La evaluación adversarial usa exclusivamente `db-eval`,
  no requiere juez LLM y se documenta por separado de la suite determinista.
- Limitación declarada: los patrones y delimitadores son una defensa determinista
  limitada, no inmunidad universal. Esta enmienda no registra resultados de una corrida
  real, revisión humana ni métricas de producción; esos registros se añadirán aparte si
  llegan a ejecutarse.
