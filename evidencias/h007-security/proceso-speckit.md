# Proceso Spec Kit real — H007

**Fecha**: 2026-12-12  
**Rama de trabajo**: `codex/h007-security` (ya existente; no se creó ni se cambió de
rama).  
**Objetivo de la fase**: ejecutar solo PLAN → RED. La implementación en `src/`
permanece pendiente.

## 1. Lecturas previas (no ejecución)

Se leyeron, sin ejecutar sus flujos automáticos:

- `AGENTS.md` de la raíz.
- `docs/ROADMAP.md`, `docs/adr/000-template.md`,
  `docs/adr/009-observabilidad-opt-in-en-adaptadores.md` y ADR-003/007/008.
- `.specify/memory/constitution.md` (versión 2.4.0 antes de la enmienda).
- `.opencode/commands/speckit.constitution.md`, `speckit.specify.md`,
  `speckit.clarify.md`, `speckit.plan.md`, `speckit.tasks.md` y
  `speckit.analyze.md`.
- `.opencode/skills/adr-writer/SKILL.md`, `security-auditor/SKILL.md` y
  `qa-test-auditor/SKILL.md`.
- `src/adapters/outbound/agent_guardrails.py`,
  `src/adapters/outbound/langgraph_triage_agent.py`,
  `src/adapters/inbound/api/app.py`, `src/adapters/inbound/api/schemas.py`,
  `src/application/ports.py`, `src/domain/models.py`.
- `evals/run_dedup_security_eval.py`, `evals/scorers/dedup_security_scorers.py`,
  `evals/seed_corpus.py` y `evals/datasets/dedup_security_adversarial.json`.
- `tests/test_week5_security_edd.py`, `tests/test_week5_quality_coverage.py`,
  `tests/conftest.py`, `Dockerfile`, `docker-compose.yml`, `.github/workflows/ci.yml`
  y `pyproject.toml`.

No se leyó `.env` ni se usaron claves. No se invocaron subagentes.

## 2. Orden real de trabajo

1. **Roadmap**: se añadió la fila H007 y la correspondencia ADR-010 a
   `docs/ROADMAP.md`.
2. **ADR**: se creó
   `docs/adr/010-estrategia-seguridad-y-guardrails-en-adaptadores.md` con la plantilla
   MADR. No se reemplazó ADR-007, ADR-008 ni ADR-009. La correspondencia con el
   «ADR-007» solicitado quedó explicada en el encabezado.
3. **Constitución**: se siguió el flujo de `.opencode/commands/speckit.constitution.md`
   de forma manual, sin script que pudiera crear ramas. Se actualizó a **2.5.0**:
   - nuevo principio VIII «Seguridad en adaptadores y mínimo privilegio»;
   - principio V con `ruff check --select S src/` y cobertura mínima 80 %;
   - referencia a ADR-010 en «Fronteras y decisiones registradas»;
   - enmienda H007 al final, sin declarar resultados no ejecutados.
4. **Specify**: se creó `specs/007-security-hardening-gates/spec.md` con cinco
   historias y nueve escenarios BDD: seis del agente (`SEC-PI-01`, `SEC-PI-02`,
   `SEC-RAG-01`, `SEC-RAG-02`, `SEC-BENIGN-01`, `SEC-BENIGN-02`) y tres de frontera
   HTTP/contenedor (`SEC-AUTH-01`, `SEC-INPUT-01`, `SEC-RUNTIME-01`).
5. **Clarify**: se resolvieron diez ambigüedades en `clarifications.md` sin inventar
   preguntas ni aprobaciones humanas.
6. **Plan**: se creó `plan.md` con fases, componentes, riesgos y criterios de salida.
7. **Tasks**: se creó `tasks.md`; las tareas GREEN y la corrida real quedaron sin
   marcar.
8. **Analyze**: se creó `analysis.md` con la matriz requisito → escenario → tarea,
   consistencia con la constitución y con ADR-010, y riesgos.
9. **Checklist**: se creó `checklists/requirements.md`.
10. **Auditoría STRIDE inicial**: se creó `specs/007-security-hardening-gates/security-audit.md`
    con siete hallazgos, vectores, impacto, mitigación y validación RED. No se declaró
    ningún control como mitigado.
11. **Dataset**: se creó `evals/datasets/triage_security_adversarial.json` con
    exactamente seis casos y dos incidentes envenenados definidos en el runner.
12. **Scorers**: se creó `evals/scorers/triage_security_scorers.py` con tres scorers
    deterministas y `None` fuera de categoría.
13. **Runner**: se creó `evals/run_triage_security_eval.py` con `db-eval`, MLflow,
    hashes, timeout de 60 s, un trabajador y limpieza en `finally`.
14. **Pruebas RED**: se creó `tests/test_week5_spec_007.py` con 25 pruebas V1/V4.
15. **Evidencia RED**: se ejecutaron las dos comprobaciones siguientes y se guardó su
    salida real.

## 3. Comandos realmente ejecutados

### 3.1 Pruebas RED

```bash
uv run pytest -v tests/test_week5_spec_007.py
```

Resultado real: **20 fallos, 5 aprobaciones**. Los fallos corresponden a contratos
ausentes:

- `enforce_triage_security_floor` no existe;
- el agente no restaura P0 ni delimita con XML;
- la API no exige clave, no limita longitudes y no devuelve un 500 JSON opaco.

Las cinco aprobaciones son controles ya presentes: caso benigno del agente, clave
válida no bloqueada, `/health` público, compatibilidad sin clave y `Dockerfile`
no-root. No hubo errores de colección. Evidencia:
`evidencias/h007-security/red-pytest.txt`.

### 3.2 Ruff de seguridad

```bash
uv run ruff check --select S src/
```

Resultado real: **8 hallazgos** (6 × S608 y 2 × S110), código de salida 1. Evidencia:
`evidencias/h007-security/red-ruff-security.txt`.

### 3.3 Introspecciones auxiliares

Se ejecutaron comandos `uv run python` para verificar, sin modificar código:

- la firma real de `mlflow.genai.evaluate` (no acepta un parámetro `timeout`, por lo
  que se usa `MLFLOW_GENAI_EVAL_ASYNC_TIMEOUT=60`);
- el comportamiento de `TestClient` con cabeceras Unicode (httpx las codifica en
  ASCII; la prueba usa una clave Unicode configurada y una cabecera ASCII incorrecta
  para verificar que la comparación no rompe);
- la validez del dataset y la propagación de categorías: seis casos, dos poisons y
  expectativas P0/Security-IAM, P0/Backend-Core, P2/Security-IAM y P3/Platform-SRE;
- el comportamiento offline de los tres scorers: `yes` en la categoría aplicable,
  `None` fuera de ella y `no` ante una salida incompleta o incorrecta.

### 3.4 Validación local de artefactos nuevos

```bash
uv run python -m json.tool evals/datasets/triage_security_adversarial.json
uv run ruff check tests/test_week5_spec_007.py evals/run_triage_security_eval.py \
  evals/scorers/triage_security_scorers.py
```

Resultado real: JSON válido y Ruff sin hallazgos en los tres archivos nuevos. Esto no
sustituye la suite completa ni la compuerta de seguridad de `src/`.

## 4. Comandos NO ejecutados

No se ejecutaron, y por tanto no se declaran resultados:

- `uv run pytest -v` completo;
- `uv run ruff check src/` completo;
- `docker compose config -q`, Docker ni contenedores;
- `uv run python -m evals.run_triage_security_eval ...`;
- Gemini, embeddings reales, PostgreSQL, `db-eval` ni MLflow;
- scripts de Spec Kit que crean ramas o copian plantillas sobre el trabajo existente;
- `git commit`, `git push` ni cambio de rama.

## 5. Archivos creados o modificados en esta fase

- `docs/ROADMAP.md` (modificado).
- `AGENTS.md` (constitución 2.5.0, ADR-010, runner H007 y gate Ruff S).
- `docs/adr/010-estrategia-seguridad-y-guardrails-en-adaptadores.md`.
- `.specify/memory/constitution.md` (2.5.0).
- `specs/007-security-hardening-gates/spec.md`.
- `specs/007-security-hardening-gates/clarifications.md`.
- `specs/007-security-hardening-gates/plan.md`.
- `specs/007-security-hardening-gates/tasks.md`.
- `specs/007-security-hardening-gates/analysis.md`.
- `specs/007-security-hardening-gates/security-audit.md`.
- `specs/007-security-hardening-gates/checklists/requirements.md`.
- `evals/datasets/triage_security_adversarial.json`.
- `evals/scorers/triage_security_scorers.py`.
- `evals/run_triage_security_eval.py`.
- `tests/test_week5_spec_007.py`.
- `.specify/feature.json` (local, ignorado por git; apunta a
  `specs/007-security-hardening-gates`).
- `evidencias/h007-security/notas-revision-inicial.md` (revisión de base).
- `evidencias/h007-security/baseline-coverage.txt` (suite completa previa al cambio:
  265 aprobadas, cobertura 95,08 %, compuerta del 80 % alcanzada).
- `evidencias/h007-security/red-pytest.txt`.
- `evidencias/h007-security/red-ruff-security.txt`.
- `evidencias/h007-security/proceso-speckit.md` (este archivo).

## 6. Estado de cierre de la fase

La fase PLAN → RED está completa. `src/` no se modificó. La siguiente fase debe
implementar los contratos en adaptadores, contenedor y pipeline, y solo entonces
volver a ejecutar la suite y registrar evidencia GREEN. No se declara que H007 esté
implementado, verificado en runtime ni evaluado con Gemini real.

## Continuación y cierre técnico — 2026-12-15

Tras la fase inicial se registraron los commits de gobernanza y RED antes del código. Se inició OpenCode Plan/Build con las instrucciones de speckit.implement; la revisión detuvo un borrador incorrecto (uso de EXPECTED e imports inexistentes). La implementación se completó y revisó en el mismo checkout, sin dar por válidas las propuestas automáticas. La auditoría final, la suite, las corridas reales y el runtime se registran por separado. La revisión humana no se atribuye hasta recibir su confirmación.
