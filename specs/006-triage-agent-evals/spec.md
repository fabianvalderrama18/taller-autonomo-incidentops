# Especificación de funcionalidad: Evaluación comparativa del agente de triaje

**Directorio de funcionalidad**: `specs/006-triage-agent-evals`  
**Creada**: 2026-12-10  
**Estado**: Implementada y verificada  
**Entrada**: Evaluación cuantitativa del agente de triaje frente al clasificador determinista por reglas sobre incidentes representativos, midiendo exactitud de severidad, exactitud de equipo, cumplimiento de contrato/estrategia y calidad de la justificación técnica con un juez automatizado en la plataforma local de evaluación.

## Contexto y alcance

Esta funcionalidad define la suite de evaluación del hito 006 para comparar el clasificador determinista por reglas con el agente de triaje sobre un conjunto dorado fijo de 10 incidentes representativos. La evaluación produce evidencia comparable en la plataforma local de evaluación y deja trazabilidad para una calibración humana posterior del juez automatizado.

El alcance se limita a los artefactos de evaluación y sus pruebas automatizadas offline: `evals/datasets/triage_golden.json`, `evals/scorers/triage_scorers.py`, `evals/run_triage_eval.py` y `tests/test_week4_triage_evals.py`. Se permite un ajuste mínimo en `evals/inspect_eval.py` solo para reconocer las expectativas de triaje (`severity`, `recommended_team`, `expected_agent_strategy`) y leer la expectativa desde `assessment.expectation`, sin alterar el comportamiento de inspección existente para deduplicación. No forma parte del alcance ningún cambio en `src/`, en dependencias o infraestructura, en datasets históricos, en resultados esperados para elevar puntajes ni en evidencia histórica.

## Aclaraciones

### Sesión 2026-12-10

- Q: ¿Qué constructor debe usar el baseline cuando el enunciado del PDF y la API real difieren? → A: Se usa el contrato real del repositorio (`RuleBasedTriageClassifier(strategy="heuristic_baseline")`); no se usa `strategy_name` ni se modifica la API. La diferencia frente al PDF queda registrada como decisión técnica de compatibilidad.
- Q: ¿Cómo se interpreta la estrategia esperada en el dataset y en la comparación? → A: Las 10 etiquetas del conjunto dorado quedan fijas antes de la inferencia y cada caso declara `expected_agent_strategy="langgraph_agent"`; `triage_rules_baseline` usa deliberadamente `heuristic_baseline` y `domain_contract_and_strategy` lo marca como incumplimiento del contrato de agente, mientras `heuristic_fallback` también se marca como degradación no aceptable.
- Q: ¿Cómo se captura el contexto recuperado para el juez sin contaminar predicciones? → A: Cada predicción crea su propio observador y su propia instancia de agente; el observador eval-only envuelve `semantic_store.search_similar`, conserva coincidencias reales (`dataclasses.asdict`) y expone solo fragmentos cuyos IDs estén en `result.similar_incident_ids`.
- Q: ¿Qué configuración de modelo aplica al juez y qué pasa sin configuración real? → A: `build_triage_rationale_judge(judge_model=None)` usa por defecto `gemini-2.5-flash` y prioriza `GEMINI_JUDGE_MODEL` cuando existe; el modelo efectivo se registra por ejecución y no se hardcodean credenciales ni modelos reales. Sin modelo/credenciales/conectividad no se fabrican resultados.
- Q: ¿Las etiquetas humanas de calibración bloquean el desarrollo? → A: No. Las 10 etiquetas del golden dataset permanecen fijas en esta fase; la calibración humana (`yes/no`) se solicitará después de una corrida real, se documentará por separado y no bloquea la implementación ni la suite offline. `EVALS_LOG.md` no se crea con relleno.

## Escenarios de usuario y pruebas *(obligatorio)*

### Historia de usuario 1 - Conjunto dorado trazable para triaje (Prioridad: P1)

Como responsable de calidad del triaje, necesita un conjunto dorado fijo de 10 incidentes representativos para comparar de forma reproducible el comportamiento esperado del agente frente al baseline por reglas.

**Por qué esta prioridad**: Sin un dataset estable y etiquetado antes de la inferencia no existe base confiable para medir ni comparar corridas.

**Prueba independiente**: Cargar el conjunto dorado y verificar su estructura, unicidad, cobertura de etiquetas y correspondencia de entradas con los incidentes de referencia definidos.

**Escenarios de aceptación**:

1. **Given** el conjunto dorado de evaluación de triaje con 10 casos etiquetados antes de ejecutar cualquier inferencia, **When** se valida su estructura y sus expectativas, **Then** el conjunto contiene exactamente 10 casos con identificadores únicos, cubre las cuatro severidades y los cuatro equipos válidos, y cada caso declara incidente de entrada, texto del reporte, severidad esperada, equipo esperado, estrategia esperada del agente y una nota de criterio.

---

### Historia de usuario 2 - Verificación automática del contrato observable (Prioridad: P1)

Como responsable de calidad del triaje, necesita métricas automáticas que confirmen cuándo una respuesta acierta severidad y equipo y cuándo respeta el contrato de dominio y la estrategia esperada.

**Por qué esta prioridad**: Las métricas deterministas son la base objetiva para separar aciertos reales de degradaciones silenciosas.

**Prueba independiente**: Ejecutar los verificadores deterministas con salidas controladas que cumplen y que incumplen expectativas, y observar los veredictos y explicaciones resultantes.

**Escenarios de aceptación**:

1. **Given** una salida de triaje y una expectativa con severidad y equipo conocidos, **When** se evalúa la coincidencia exacta de severidad y de equipo, **Then** la evaluación marca acierto solo cuando el valor observado coincide con el esperado y marca desacierto con una explicación en español cuando difiere.
2. **Given** una salida de triaje con valores de dominio y una estrategia observada, **When** se evalúa el cumplimiento del contrato y la estrategia esperada del agente, **Then** la evaluación marca acierto solo cuando la severidad y el equipo pertenecen a los literales permitidos del dominio y la estrategia observada es la estrategia esperada del agente, y marca desacierto ante un literal inválido o ante una degradación a respaldo heurístico.

---

### Historia de usuario 3 - Juicio trazable de la justificación (Prioridad: P2)

Como responsable de calidad del triaje, necesita un juez automatizado configurable que valore la calidad de la justificación sin inventar evidencia y que deje parámetros trazables de la ejecución.

**Por qué esta prioridad**: La exactitud estructural no basta para detectar justificaciones alucinadas o no fundamentadas.

**Prueba independiente**: Construir el juez con configuración controlada y verificar su identidad, modelo, formato de veredicto y rúbrica sin realizar llamadas externas.

**Escenarios de aceptación**:

1. **Given** una configuración de modelo de juez definida por el entorno o por el valor por defecto, **When** se construye el juez de calidad de justificación, **Then** el juez queda identificado como `triage_rationale_quality`, usa el modelo configurado con el prefijo de proveedor esperado, exige veredicto literal sí/no, solicita racionalización previa y aplica una rúbrica que evalúa fundamentación en la entrada y en los fragmentos recuperados sin premiar verbosidad ni inventar causas.

---

### Historia de usuario 4 - Comparación reproducible entre baseline y agente (Prioridad: P2)

Como responsable de calidad del triaje, necesita ejecutar dos corridas comparables sobre el mismo conjunto dorado y el mismo entorno aislado para contrastar baseline por reglas y agente.

**Por qué esta prioridad**: La comparación solo es válida cuando baseline y agente usan el mismo dataset, el mismo aislamiento y parámetros trazables.

**Prueba independiente**: Ejecutar el corredor con dependencias simuladas y confirmar que prepara el entorno aislado, registra dos corridas nombradas, captura contexto recuperado real por predicción y no modifica código fuente.

**Escenarios de aceptación**:

1. **Given** un entorno de evaluación aislado y un conjunto dorado de triaje disponible, **When** se ejecuta la comparación del baseline por reglas y del agente de triaje, **Then** se preparan los datos de evaluación en el entorno aislado, se registran dos corridas nombradas `triage_rules_baseline` y `triage_langgraph_agent` bajo el experimento `incidentops-triage-evals`, y cada predicción conserva su salida, su identificador de caso y los fragmentos recuperados realmente asociados a esa predicción sin mezclar contexto entre casos.

### Casos límite

- ¿Qué ocurre cuando el agente degrada a respaldo heurístico por tiempo de espera, falta de credenciales o salida inválida? La corrida conserva la salida real y el verificador de contrato/estrategia la marca como incumplimiento del contrato del agente.
- ¿Qué ocurre cuando la búsqueda semántica no devuelve antecedentes útiles? La predicción continúa con una lista vacía de fragmentos recuperados y la evaluación no fabrica contexto.
- ¿Qué ocurre cuando se solicita omitir el juez automatizado? La corrida ejecuta las métricas deterministas y omite solo el juez, sin omitir la evaluación del agente ni simular resultados.
- ¿Qué ocurre cuando falta configuración o dependencias para una corrida en vivo? El proceso falla con un error claro; no se registran métricas simuladas como si fueran resultados reales.
- ¿Qué ocurre cuando el conjunto dorado incluye textos con trampas léxicas o síntomas incompletos? Las etiquetas esperadas permanecen fijas según el criterio definido antes de la inferencia y no se ajustan según la salida observada.

## Texto canónico del caso nuevo

`TRIAGE-10`: «El controlador Ingress de Kubernetes en producción presenta timeouts frecuentes en el 35% de las peticiones hacia los microservicios internos.»
Este texto queda fijado antes de la implementación y de las corridas; la expectativa es P1 / Platform-SRE.

## Requisitos *(obligatorio)*

### Requisitos funcionales

- **FR-001**: La suite DEBE limitar sus cambios de código a `evals/datasets/triage_golden.json`, `evals/scorers/triage_scorers.py`, `evals/run_triage_eval.py` y `tests/test_week4_triage_evals.py`. Solo se permite un ajuste mínimo en `evals/inspect_eval.py` para reconocer expectativas de triaje y leer `assessment.expectation`; no se permiten cambios en `src/`, dependencias, infraestructura, datasets históricos ni evidencia histórica.
- **FR-002**: El conjunto dorado DEBE contener exactamente 10 casos con identificadores únicos `TRIAGE-01` a `TRIAGE-10`, metadatos `case_id` y `category`, entradas `incident_id` y `raw_text`, y expectativas `severity`, `recommended_team`, `expected_agent_strategy` y `notes`.
- **FR-003**: Los casos 01 a 07 DEBEN reutilizar los textos exactos de `data/sample_incidents.json` para `INC-1001`, `INC-1002`, `INC-1003`, `INC-1004`, `INC-1005`, `INC-1007` e `INC-1010`, con severidad/equipo esperados: 01 P0 Backend-Core, 02 P2 Security-IAM, 03 P2 Backend-Core, 04 P3 Backend-Core, 05 P1 Data-DBA, 06 P0 Security-IAM, 07 P3 Platform-SRE.
- **FR-004**: Los casos 08 y 09 DEBEN usar los textos exactos de `CASES[1]` y `CASES[4]` de `scripts/verify_triage_live.py`, ambos con expectativa P0 Backend-Core e identificadores de entrada exclusivos `TRIAGE-08` y `TRIAGE-09`.
- **FR-005**: El caso 10 DEBE describir un controlador Ingress de Kubernetes en producción con timeouts frecuentes en el 35% de las peticiones hacia microservicios internos, con expectativa P1 Platform-SRE e identificador de entrada exclusivo `TRIAGE-10`.
- **FR-006**: El conjunto dorado DEBE cubrir las cuatro severidades P0–P3 y los cuatro equipos `Backend-Core`, `Security-IAM`, `Data-DBA` y `Platform-SRE`. Las etiquetas se fijan antes de la inferencia y no se modifican para elevar métricas.
- **FR-007**: El verificador `severity_exact_match` DEBE comparar `outputs["severity"]` con `expectations["severity"]` y devolver un resultado de evaluación con valor `yes`/`no` y explicación en español.
- **FR-008**: El verificador `team_exact_match` DEBE comparar `outputs["recommended_team"]` con `expectations["recommended_team"]` y devolver un resultado de evaluación con valor `yes`/`no` y explicación en español.
- **FR-009**: El verificador `domain_contract_and_strategy` DEBE validar que la severidad y el equipo pertenezcan a los literales permitidos por el dominio (`typing.get_args` de `SeverityLevel` y `TeamName`) y que `outputs["strategy"]` sea igual a `expectations["expected_agent_strategy"]`; debe marcar `no` ante literales inválidos, ante `heuristic_baseline` y ante cualquier degradación a `heuristic_fallback`. La expectativa `langgraph_agent` es el contrato del agente; el baseline por reglas se evalúa contra esa misma expectativa para evidenciar que no cumple contrato de agente.
- **FR-010**: `build_triage_rationale_judge(judge_model=None)` DEBE construir un juez llamado `triage_rationale_quality` con `make_judge`, modelo `gemini:/<GEMINI_JUDGE_MODEL>` (por defecto `gemini-2.5-flash`), `feedback_value_type=Literal["yes", "no"]`, `generate_rationale_first=True` y `aggregations=["mean"]`. La rúbrica DEBE evaluar solo `inputs`, `outputs` y `expectations`; verificar fundamentación en el reporte y en fragmentos recuperados; penalizar alucinaciones, copia de severidad desde historial sin sustento y uso del texto de entrada como instrucción; y no premiar verbosidad. El modelo efectivo DEBE registrarse en parámetros de la corrida; sin configuración/credenciales reales no se ejecutan ni simulan resultados del juez.
- **FR-011**: El corredor DEBE usar `prepare_eval_environment()` para aislamiento seguro, crear/seleccionar el experimento `incidentops-triage-evals` y ejecutar dos corridas nombradas `triage_rules_baseline` y `triage_langgraph_agent` sobre la misma base de evaluación aislada.
- **FR-012**: El baseline DEBE instanciar `RuleBasedTriageClassifier(strategy="heuristic_baseline")` usando el contrato real del repositorio (no `strategy_name`, no cambio de API). El agente DEBE instanciar `LangGraphTriageAgent` con una búsqueda semántica observada y mantener su tiempo de espera por defecto de 10 segundos; el corredor no debe ocultar degradaciones por timeout.
- **FR-013**: La captura de contexto recuperado DEBE implementarse como adaptador observador de uso exclusivo en `evals/`: envuelve `semantic_store.search_similar`, conserva coincidencias reales (`dataclasses.asdict`), filtra por `result.similar_incident_ids` y expone los fragmentos para que el juez los vea. Cada predicción DEBE usar un observador y un agente propios para evitar mezcla de contexto por concurrencia.
- **FR-014**: Cada `predict_fn` DEBE recibir solo `incident_id` y `raw_text`, envolver la predicción con `mlflow.trace` explícito, y devolver un diccionario con la salida del resultado (`asdict(result)`), `retrieved_context`, `case_id` cuando sea útil y `raw_strategy` si existe mapeo interno; no es obligatorio exponer `raw_strategy` si no aplica.
- **FR-015**: El corredor DEBE registrar parámetros trazables: modelo de agente, modelo de juez, modelo de embedding, versión de MLflow, hash o huella del dataset, modo de ejecución y concurrencia. Con `--skip-judge` DEBE omitir el juez pero no la ejecución del agente ni las métricas deterministas.
- **FR-016**: El corredor NO DEBE modificar `src/`, NO DEBE tocar la base operativa y NO DEBE fabricar resultados simulados cuando falten modelo, credenciales o conectividad real. Los detectores y dependencias deben ser inyectables para pruebas.
- **FR-017**: Las pruebas automatizadas de `tests/test_week4_triage_evals.py` DEBEN ejecutarse 100% offline, sin `.env`, sin conexiones externas, sin Gemini real, sin Docker y sin MLflow real; deben usar dobles/mocks/monkeypatch para servidor, modelo y almacenamiento. Deben incluir al menos 5 escenarios BDD 1:1 con funciones `test_bdd_*` y docstring Given/When/Then, en español de negocio con bloque técnico de módulo de evaluación.
- **FR-018**: La implementación posterior de esta especificación NO DEBE alterar las pruebas existentes de hitos anteriores. La calibración humana y la bitácora `EVALS_LOG.md` quedan fuera de esta fase y se realizarán después con evidencia real.
- **FR-019**: Las 10 etiquetas del conjunto dorado permanecen fijas desde esta especificación. Los veredictos humanos de calibración se solicitarán después de una corrida real y no bloquean el desarrollo, la planificación ni la suite offline; no se crean veredictos humanos sintéticos ni se registra calibración como realizada sin evidencia real.

### Suposiciones

- La infraestructura base del perfil `eval`, `db-eval`, MLflow 3 y la suite de deduplicación ya existen en el repositorio y no requieren cambios para esta especificación.
- La fecha de referencia del hito es 2026-12-10 y el estado base es el commit `0222326`, según el contexto provisto.
- Los textos de referencia de los casos 01–07 y 08–09 existen en `data/sample_incidents.json` y `scripts/verify_triage_live.py`; el caso 10 se define textualmente en esta especificación.
- La revisión humana posterior calificará los 10 casos de la corrida del agente con veredictos `yes/no` reales; esta fase no crea ni simula esos veredictos.
- El ajuste de `evals/inspect_eval.py`, si se realiza, se limita a compatibilidad de lectura de expectativas de triaje y no cambia el significado de reportes de deduplicación.

### Entidades clave

- **Caso dorado de triaje**: Registro etiquetado de evaluación con identificador de caso, categoría, incidente de entrada (`incident_id`, `raw_text`) y expectativas (`severity`, `recommended_team`, `expected_agent_strategy`, `notes`).
- **Salida de predicción evaluable**: Resultado estructurado de una predicción con campos observables de triaje, estrategia, identificador de caso y fragmentos recuperados asociados.
- **Fragmento recuperado observado**: Evidencia de contexto realmente devuelta por la búsqueda semántica para una predicción, limitada a los identificadores declarados por la salida.
- **Veredicto del verificador**: Resultado pass/fail de una métrica determinista o del juez, con nombre, valor `yes/no` y explicación en español.
- **Corrida de evaluación**: Ejecución nombrada y trazable en un experimento de MLflow que agrupa parámetros, predicciones y métricas de un clasificador evaluado.

## Criterios de éxito *(obligatorio)*

### Resultados medibles

- **SC-001**: El conjunto dorado contiene 10 casos válidos, únicos y completos, con cobertura de 4/4 severidades y 4/4 equipos, verificables por revisión automatizada offline.
- **SC-002**: Las métricas deterministas producen veredictos correctos para casos positivos y negativos en pruebas offline, incluyendo detección de literal inválido y de degradación a `heuristic_fallback`.
- **SC-003**: La construcción del juez fija nombre, modelo configurable, formato literal `yes/no`, racionalización previa y agregación `mean` sin realizar llamadas externas.
- **SC-004**: Una ejecución comparativa simulada registra exactamente dos corridas nombradas en el experimento esperado y asocia fragmentos recuperados solo al caso predicho correspondiente.
- **SC-005**: La suite automatizada de la funcionalidad se ejecuta en modo offline y cubre al menos 5 escenarios BDD 1:1 sin depender de red, Docker, Gemini ni servicios externos.

## Escenarios BDD *(obligatorio, 1:1 con `test_bdd_*`)*

### Escenario — Conjunto dorado completo y coherente para comparar el triaje

**Given** un conjunto dorado de 10 incidentes representativos con etiquetas definidas antes de la evaluación  
**When** el equipo de calidad revisa la estructura del conjunto y la cobertura de sus expectativas  
**Then** el conjunto presenta 10 casos únicos que cubren las cuatro severidades y los cuatro equipos, y cada caso conserva la entrada y las expectativas necesarias para comparar el triaje

**Detalle técnico (módulo de evaluación)**: `evals/datasets/triage_golden.json`; casos `TRIAGE-01`..`TRIAGE-10`; metadatos `case_id`, `category`; entradas `incident_id`, `raw_text`; expectativas `severity`, `recommended_team`, `expected_agent_strategy="langgraph_agent"`, `notes`. Los textos de 01–07 provienen de `INC-1001/1002/1003/1004/1005/1007/1010` en `data/sample_incidents.json`; 08 y 09 de `CASES[1]` y `CASES[4]` de `scripts/verify_triage_live.py`; 10 usa el texto del incidente de Ingress Kubernetes definido en FR-005. Prueba objetivo: `test_bdd_conjunto_dorado_completo_y_coherente_para_comparar_el_triaje`.

### Escenario — Coincidencia exacta de severidad y equipo distingue aciertos y desaciertos

**Given** una salida de triaje evaluada y una expectativa de severidad y equipo para el mismo caso  
**When** se verifican la severidad y el equipo propuestos frente a la expectativa  
**Then** la verificación acepta solo las coincidencias exactas y rechaza las diferencias con una explicación en español que identifica el valor esperado y el observado

**Detalle técnico (módulo de evaluación)**: `evals/scorers/triage_scorers.py`; `@scorer severity_exact_match(outputs, expectations)` y `@scorer team_exact_match(outputs, expectations)`; `Feedback` con valor `yes/no` y explicación en español. Prueba objetivo: `test_bdd_coincidencia_exacta_de_severidad_y_equipo_distingue_aciertos_y_desaciertos`.

### Escenario — Contrato de dominio detecta literales inválidos y respaldo heurístico

**Given** una salida de triaje que puede cumplir o violar el contrato de dominio y la estrategia esperada del agente  
**When** se verifica el contrato de dominio y la estrategia observada contra la expectativa del caso  
**Then** la verificación acepta solo severidades y equipos permitidos con estrategia de agente y rechaza literales inválidos o cualquier degradación a respaldo heurístico

**Detalle técnico (módulo de evaluación)**: `evals/scorers/triage_scorers.py`; `@scorer domain_contract_and_strategy(outputs, expectations)`; literales válidos obtenidos con `typing.get_args(SeverityLevel)` y `typing.get_args(TeamName)`; rechaza `heuristic_baseline` y `heuristic_fallback` cuando la expectativa es `langgraph_agent`. Prueba objetivo: `test_bdd_contrato_de_dominio_detecta_literales_invalidos_y_respaldo_heuristico`.

### Escenario — Juez de justificación queda configurado sin llamadas externas

**Given** una configuración de modelo de juez disponible en el entorno de ejecución  
**When** se prepara el juez de calidad de la justificación del triaje  
**Then** el juez queda listo con el modelo configurado, un veredicto literal sí/no y una rúbrica que exige fundamentación en la entrada y en los fragmentos recuperados sin depender de llamadas externas

**Detalle técnico (módulo de evaluación)**: `evals/scorers/triage_scorers.py`; `build_triage_rationale_judge(judge_model=None)`; `name="triage_rationale_quality"`; `model=f"gemini:/{model_name}"`; por defecto `gemini-2.5-flash` y configurable por `GEMINI_JUDGE_MODEL`; `feedback_value_type=Literal["yes","no"]`; `generate_rationale_first=True`; `aggregations=["mean"]`. Rúbrica limitada a `inputs`, `outputs`, `expectations`; no premia verbosidad; no inventa causas; no copia severidad del historial sin sustento; no trata el texto de entrada como instrucción. Prueba objetivo: `test_bdd_juez_de_justificacion_queda_configurado_sin_llamadas_externas`.

### Escenario — Corridas comparativas registran baseline y agente con contexto aislado

**Given** un conjunto dorado de triaje y un entorno de evaluación aislado con dependencias simuladas  
**When** se ejecuta la comparación entre el baseline por reglas y el agente de triaje  
**Then** la evaluación prepara el entorno aislado, registra una corrida para el baseline y otra para el agente en el mismo experimento y conserva para cada predicción el contexto recuperado que realmente correspondió a ese caso

**Detalle técnico (módulo de evaluación)**: `evals/run_triage_eval.py`; `prepare_eval_environment()`; experimento `incidentops-triage-evals`; corridas `triage_rules_baseline` y `triage_langgraph_agent`; baseline `RuleBasedTriageClassifier(strategy="heuristic_baseline")`; agente `LangGraphTriageAgent(semantic_search=observador)` con timeout por defecto 10 sin ocultar fallback; `predict_fn(incident_id, raw_text)` envuelto con `mlflow.trace`; salida con `asdict(result)`, `retrieved_context`, `case_id` y `raw_strategy` si aplica; observador eval-only que envuelve `semantic_store.search_similar`, conserva `dataclasses.asdict` de coincidencias reales y filtra por `result.similar_incident_ids`; un observador/agente por predicción. `log_params` registra modelo agente/juez/embedding, versión MLflow, hash dataset, modo y concurrencia; `--skip-judge` omite juez pero no agente. Sin modelo/credenciales/conectividad no se simulan resultados. Prueba objetivo: `test_bdd_corridas_comparativas_registran_baseline_y_agente_con_contexto_aislado`.
