# Feature Specification: Triaje agéntico con respaldo determinista

**Feature Branch**: `codex/h005-cierre`

**Created**: 2026-11-30

**Revisión**: 2026-12-01

**Status**: Revisión de cierre

**Input**: Revisión del desarrollo H005 existente: ante triaje directo o registro, entender
reportes parafraseados consultando el historial de incidentes y responder aunque falle la IA.

## Clarifications

### Session 2026-12-01

- Q: ¿Qué equipos, componentes y clave de duplicados son válidos? → A: equipos
  `Backend-Core`, `Security-IAM`, `Data-DBA` y `Platform-SRE`; componentes definidos en el
  dominio; clave `component:symptom_category`.
- Q: ¿De dónde provienen las referencias históricas y qué devuelve el respaldo? → A: del
  almacén de recuperación, nunca del modelo; el respaldo devuelve referencias vacías.
- Q: ¿Qué límites de espera y concurrencia aplican? → A: 10 s configurables por etapa y
  máximo 8 trabajadores; una llamada externa no cancelable no anula la respuesta de respaldo.
- Q: ¿Cómo se conserva la compatibilidad del contrato previo? → A: con campos aditivos;
  `strategy` vale `heuristic` por defecto, `similar_incident_ids` inicia como tupla vacía y
  las aserciones antiguas se mantienen.
- Q: ¿Qué verificación se considera cerrada en esta revisión? → A: la suite offline con
  dobles, complementada por seis casos de integración real por MCP/OpenCode, embeddings Gemini y respaldo sin clave.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Reporte parafraseado de caída de cobros (Priority: P1)

Una persona de guardia reporta que la facturación con tarjeta está totalmente caída, sin
códigos de error literales. El sistema comprende el reporte y propone severidad, componente
y equipo sin exigir una formulación exacta.

**Why this priority**: es el valor central de H005; sin comprensión de paráfrasis no hay
mejora frente al motor de reglas y el triaje queda incompleto.

**Independent Test**: solicitar el triaje del reporte parafraseado y comprobar que la
respuesta indica P0, `payments-gateway`, `Backend-Core` y estrategia agéntica.

**Acceptance Scenarios**:

1. **Given** la facturación con tarjeta estaba totalmente caída sin códigos de error
   literales, **When** se solicitó el triaje del reporte, **Then** la respuesta indicó P0,
   `payments-gateway`, `Backend-Core` y estrategia agéntica.

**Trazabilidad**: `tests/test_spec_005_triage_agent.py::test_bdd_reporte_parafraseado_de_caida_de_cobros`.

---

### User Story 2 - Referencias históricas recuperadas (Priority: P2)

Quien atiende el incidente necesita ver antecedentes parecidos, abiertos o ya resueltos,
para reconocer recurrencias sin que el historial decida por él.

**Why this priority**: aporta contexto verificable y sustenta la memoria del agente, pero
la clasificación debe funcionar incluso sin historial.

**Independent Test**: clasificar un reporte con antecedentes disponibles y comprobar que
la respuesta incluye como máximo tres identificadores recuperados.

**Acceptance Scenarios**:

1. **Given** existían antecedentes similares abiertos y resueltos, **When** se clasificó un
   reporte relacionado, **Then** la respuesta incluyó como máximo tres identificadores del
   historial consultado.

**Trazabilidad**: `tests/test_spec_005_triage_agent.py::test_bdd_referencias_historicas_recuperadas`.

---

### User Story 3 - Continuidad ante indisponibilidad de inferencia (Priority: P1)

Quien reporta un incidente debe recibir una clasificación útil aunque el proveedor de
inferencia no esté disponible, falle o agote el tiempo de espera.

**Why this priority**: la indisponibilidad del proveedor no puede detener la operación; el
respaldo determinista preserva la continuidad del servicio.

**Independent Test**: provocar falta de clave, error y timeout, y comprobar que la respuesta
conserva la clasificación de reglas y señala el respaldo determinista.

**Acceptance Scenarios**:

1. **Given** el proveedor falló, agotó el tiempo o no había credenciales, **When** se
   solicitó el triaje, **Then** la respuesta conservó la clasificación de reglas y señaló
   el respaldo determinista.

**Trazabilidad**: `tests/test_spec_005_triage_agent.py::test_bdd_continuidad_ante_indisponibilidad_de_inferencia`
(casos `sin_clave`, `error` y `timeout`).

---

### User Story 4 - Rechazo de entradas vacías (Priority: P2)

El sistema no debe clasificar ni almacenar solicitudes sin identificador o sin reporte,
para evitar registros basura y resultados sin sentido.

**Why this priority**: protege la calidad del historial y evita que el agente o el
almacenamiento se invoquen con datos incompletos.

**Independent Test**: enviar identificador o reporte vacío o con solo espacios y comprobar
el rechazo sin clasificación ni persistencia.

**Acceptance Scenarios**:

1. **Given** el identificador o el reporte estaba vacío o contenía solo espacios, **When**
   se solicitó el triaje o el registro, **Then** la solicitud fue rechazada sin clasificar
   ni guardar un incidente.

**Trazabilidad**: `tests/test_spec_005_triage_agent.py::test_bdd_rechazo_de_entradas_vacias`.

---

### User Story 5 - Paridad entre canales de atención (Priority: P2)

Quien usa la web, la terminal o las herramientas del asistente debe obtener la misma
clasificación, estrategia y referencias para un mismo reporte.

**Why this priority**: evita decisiones divergentes según el canal y garantiza un contrato
único de triaje y registro.

**Independent Test**: ejecutar el mismo triaje y registro desde web, terminal y asistente y
comparar clasificación, estrategia y referencias.

**Acceptance Scenarios**:

1. **Given** se utilizó el mismo reporte y la misma política de clasificación, **When** se
   solicitó triaje y registro desde web, terminal y herramientas del asistente, **Then**
   los canales devolvieron la misma clasificación, estrategia y referencias.

**Trazabilidad**: `tests/test_spec_005_triage_agent.py::test_bdd_paridad_entre_canales_de_atencion`.

---

### Edge Cases

- El historial está vacío o la búsqueda falla: se clasifica solo con el reporte y las
  referencias devueltas son una tupla vacía.
- El proveedor responde con severidad, equipo, componente, clave o justificación inválidos:
  se aplica el respaldo determinista.
- El proveedor excede el tiempo configurado por etapa o no admite cancelación: la respuesta
  de respaldo se entrega igualmente y los trabajadores externos quedan acotados.
- La recuperación devuelve más de tres coincidencias o el propio incidente: se recortan a
  tres y se excluye la autorreferencia.
- El texto del reporte contiene el identificador del incidente: el identificador no se
  envía al modelo ni influye en la clasificación.
- Un cliente antiguo consume el contrato sin los campos nuevos: los campos son aditivos y
  las aserciones previas se conservan.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: El sistema MUST comprender reportes parafraseados y proponer severidad,
  componente, equipo y clave de correlación a partir del texto del reporte.
- **FR-002**: El sistema MUST consultar antecedentes del historial, abiertos o resueltos,
  con un máximo de tres referencias y similitud mínima 0.45, excluyendo el propio incidente.
- **FR-003**: El sistema MUST permitir clasificar cuando la búsqueda de historial está vacía
  o falla, sin referencias y sin bloquear la respuesta.
- **FR-004**: El sistema MUST devolver una clasificación determinista de reglas cuando falte
  la clave del proveedor, ocurra un error, se agote el tiempo o la salida sea inválida.
- **FR-005**: El sistema MUST validar en la aplicación toda propuesta antes de publicarla:
  severidad, equipo, componente, forma de la clave y justificación.
- **FR-006**: El sistema MUST tomar los identificadores de referencia de la recuperación y
  nunca de la salida del modelo.
- **FR-007**: El sistema MUST rechazar identificador o reporte vacíos o con solo espacios
  antes de clasificar o almacenar.
- **FR-008**: El sistema MUST garantizar que el identificador del incidente no influya en la
  clasificación ni se envíe al modelo como señal.
- **FR-009**: El sistema MUST exponer el mismo caso de uso de triaje y de registro en REST,
  CLI y MCP, con el mismo resultado observable.
- **FR-010**: El sistema MUST conservar el resultado de triaje con los campos previos y
  añadir `strategy` con valor por defecto `heuristic` y `similar_incident_ids` como tupla
  vacía en el contrato legado.
- **FR-011**: La composición nueva MUST informar `langgraph_agent` cuando la propuesta
  agéntica es aceptada y `heuristic_fallback` cuando se usa el respaldo.
- **FR-012**: El registro de un incidente MUST incluir `triage_strategy` además de
  `strategy`, sin alterar el orden de los campos existentes.
- **FR-013**: El sistema MUST acotar la espera del proveedor y de la recuperación a 10
  segundos por etapa y a un máximo de 8 trabajadores externos.
- **FR-014**: El sistema MUST preservar los contratos de SLA, registro y detección de
  duplicados vigentes, sin cambios funcionales.
- **FR-015**: El sistema MUST conservar la clave de duplicados `component:symptom_category`
  y los equipos `Backend-Core`, `Security-IAM`, `Data-DBA` y `Platform-SRE`.
- **FR-016**: El sistema MUST NOT depender de playbooks externos ni de reglas nuevas no
  registradas en el dominio.

### Key Entities

- **Resultado de triaje**: severidad, componente, equipo recomendado, clave de duplicados,
  justificación, identificador, estrategia y referencias históricas. Los campos nuevos son
  aditivos respecto del contrato previo.
- **Referencia histórica**: identificador de un incidente recuperado, con su estado y
  similitud; es contexto y no prueba de duplicidad.
- **Incidente registrado**: entidad de dominio con su resultado de triaje y la estrategia
  aplicada al crearlo.
- **Propuesta del agente**: valores candidatos de severidad, componente, equipo, clave y
  justificación, sujetos a validación de la aplicación.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: las cinco historias de aceptación de H005 se ejecutan y aprueban en la suite
  offline, cada una trazada a su función `test_bdd_*`.
- **SC-002**: el 100 % de los casos de falta de clave, error, timeout y salida inválida
  devuelve una clasificación determinista con estrategia `heuristic_fallback`.
- **SC-003**: para un mismo reporte, REST, CLI y MCP devuelven la misma clasificación,
  estrategia y referencias en el 100 % de las ejecuciones de paridad.
- **SC-004**: las solicitudes con identificador o reporte vacíos se rechazan en el 100 % de
  los casos, sin invocar al modelo ni persistir un incidente.
- **SC-005**: la suite completa y la verificación de fronteras permanecen en verde sin
  modificar los registros históricos de hitos anteriores.

## Assumptions

- La revisión se registra el 2026-12-01 como cierre posterior a la implementación; no se
  atribuyen estas ejecuciones a fechas anteriores.
- El historial disponible incluye incidentes abiertos y resueltos; la recuperación usa
  similitud semántica y no exige un formato específico de reporte.
- Los equipos válidos son `Backend-Core`, `Security-IAM`, `Data-DBA` y `Platform-SRE`, y los
  componentes válidos son los definidos en el dominio.
- La validación con el proveedor real se documenta separada de la suite offline;
  ambas fueron verificadas en el cierre del 2026-12-01.
- Las evidencias de hitos anteriores se preservan y no se reescriben para reflejar H005.

## Anexo: contratos observables por canal

- REST: `POST /api/v1/incidents/triage` y `POST /api/v1/incidents`; entradas inválidas
  responden `422`.
- CLI: `triage --incident-id ... --raw-text ...` y `create --title ... --raw-text ...`;
  entradas inválidas terminan con código 1.
- MCP: `triage_incident` y `create_incident`; entradas inválidas producen `ToolError`.
- Los campos nuevos se serializan en JSON y las referencias se presentan como lista.
