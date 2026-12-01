# Research H005 — Triaje agéntico con respaldo determinista

**Fecha**: 2026-12-01 | **Alcance**: revisión de cierre del desarrollo existente.
Estas decisiones ya están reflejadas en `spec.md`, `plan.md` y el código aceptado; el
documento las consolida sin atribuirlas a fechas anteriores y sin reescribir evidencias.

## R1 — Dónde vive la inferencia

- **Decisión**: `TriageClassifierPort` en `src/application/ports.py` como `Protocol`
  estructural; `LangGraphTriageAgent` en `src/adapters/outbound/`; `IncidentService`
  recibe el clasificador por inyección opcional.
- **Rationale**: conserva la pureza del dominio y permite sustituir el proveedor sin tocar
  reglas ni canales. La aplicación decide y valida; el adaptador solo propone.
- **Alternativas consideradas**: acoplar el SDK dentro de `src/domain/triage_rules.py`
  (rechazada: rompe ADR-003, introduce red y credenciales en el núcleo y hace irreproducible
  la evidencia determinista); un único camino agéntico sin puerto (rechazada: deja el
  triaje sin respaldo y sin contrato sustituible).

## R2 — Contrato aditivo del resultado

- **Decisión**: `TriageResult` conserva orden y campos previos y añade `strategy: str =
  "heuristic"` y `similar_incident_ids: tuple[str, ...] = ()`. El registro añade
  `triage_strategy` además de `strategy`.
- **Rationale**: los clientes antiguos siguen funcionando con el valor por defecto y las
  aserciones originales no se debilitan; la prueba heredada que permite campos aditivos se
  mantiene.
- **Alternativas consideradas**: reemplazar el contrato o hacer obligatorios los campos
  nuevos (rechazada: rompe consumidores y evidencias previas); inferir la estrategia por
  ausencia de campo (rechazada: ambigua e imposible de verificar en JSON).

## R3 — Contrato de recuperación de historial

- **Decisión**: `search_similar(text, limit=3, only_open=False, min_similarity=0.45,
  exclude_incident_id=<id>)`. Los identificadores de referencia se toman de las
  coincidencias recuperadas, nunca de la salida del modelo. Una búsqueda vacía o con error
  devuelve referencias vacías y permite clasificar solo con el reporte.
- **Rationale**: tres antecedentes acotan el contexto; incluir resueltos aporta reincidencias
  cerradas; 0.45 evita contexto irrelevante; excluir el propio ID impide autorreferencia.
  El historial es contexto, no prueba de duplicidad.
- **Alternativas consideradas**: solo incidentes abiertos (rechazada: pierde antecedentes
  resueltos relevantes); límite mayor o sin umbral (rechazada: ruido y coste de contexto);
  aceptar IDs propuestos por el modelo (rechazada: riesgo de alucinación y referencias
  inexistentes).

## R4 — Validación y activación del respaldo

- **Decisión**: se valida la propuesta en el adaptador (contrato estructurado del proveedor)
  y de nuevo en la aplicación (`valid_triage`: severidad, equipo, componente, forma
  `component:symptom_category`, justificación, estrategia y máximo de referencias). El
  respaldo se activa por falta de clave, error, timeout, salida inválida o propuesta
  inaceptable, y también cuando el clasificador inyectado lanza una excepción.
- **Rationale**: el proveedor no es autoridad del dominio; la doble validación evita
  publicar valores fuera del contrato y garantiza la misma respuesta válida en los tres
  canales.
- **Alternativas consideradas**: confiar en el esquema del proveedor (rechazada: no cubre
  componentes, clave ni reglas del dominio); fallar la petición ante salida inválida
  (rechazada: rompe disponibilidad y paridad).

## R5 — Espera acotada y concurrencia

- **Decisión**: 10 s configurables por etapa (`request_timeout`), ejecución en hilo con
  `BoundedSemaphore(8)`, sin reintentos automáticos del proveedor y con
  `max_retries=0` en el cliente. Una llamada externa que no admita cancelación no impide
  entregar la respuesta de respaldo.
- **Rationale**: evita que un proveedor bloqueado detenga el servicio y acota los
  trabajadores que podrían sobrevivir al timeout. Los diagnósticos no incluyen credenciales
  ni el texto de la excepción del proveedor.
- **Alternativas consideradas**: esperar sin límite (rechazada: incumple la continuidad);
  cancelar hilos forzosamente (no es seguro en Python); reintentos automáticos (rechazada:
  multiplican latencia y cuota sin mejorar la aceptación).

## R6 — Composición única para REST, CLI y MCP

- **Decisión**: `factory.create_triage_service` y `factory.create_incident_service` componen
  clasificador, almacén semántico y detector; los tres adaptadores primarios usan esas
  funciones. El triaje sin clave no abre base de datos ni depende del repositorio.
- **Rationale**: elimina la divergencia previa en la que solo MCP componía los adaptadores
  semánticos y garantiza paridad real de clasificación, estrategia y referencias.
- **Alternativas consideradas**: composición por adaptador (rechazada: produce resultados
  distintos según el canal); servicio global mutable (rechazada: dificulta aislamiento y
  pruebas).

## R7 — Verificación offline y límite de la evidencia

- **Decisión**: los escenarios y contratos del agente se prueban con dobles de modelo y de
  almacén, sin red ni Docker. La prueba con el proveedor real y embeddings Gemini se
  registra aparte: fue ejecutada el 2026-12-01 con credenciales locales, además de la
  comprobación del respaldo en un proceso sin clave.
- **Rationale**: la suite debe ser reproducible y determinista; la batería por MCP/OpenCode
  permite observar clasificación y recuperación reales, incluyendo una degradación
  inicial en el caso 4 y su reintento con inferencia. Las trazas preservan ambos resultados.
- **Alternativas consideradas**: exigir red en la suite (rechazada: no reproducible y
  dependiente de cuota); presentar los dobles como inferencia real (rechazada: evidencia
  falsa).

## R8 — Sin playbooks externos

- **Decisión**: las instrucciones de clasificación viven en el adaptador y las reglas
  canónicas en el dominio; no se cargan playbooks ni catálogos externos.
- **Rationale**: mantiene el comportamiento auditable, versionado y sin dependencias
  documentales en tiempo de ejecución.
- **Alternativas consideradas**: archivos de playbook por componente (rechazada: añade una
  fuente de verdad paralela y no solicitada).
