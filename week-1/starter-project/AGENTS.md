# AGENTS.md — IncidentOps (taller ISIA, semana 1)

## Scope
- La entrega vigente está en la raíz del repositorio (`src/`, `tests/`, `docs/`, `specs/`). `week-1/starter-project/` conserva la copia de trabajo del taller; la entrega de raíz contiene los mismos módulos H005. Other top-level dirs (`Lab_CI-CD/`, `mattermost/`, `lab2/`, `taller3/`, etc.) are untracked local material; `mattermost/` has its own AGENTS.md and is unrelated.
- Python 3.11+, one `src` package, `uv`/`uv.lock`. Runtime now uses FastAPI/Pydantic v2, uvicorn and Typer; `tiktoken` is only for the context-audit tool. Dev deps are pytest/httpx/ruff. Ruff enforces the hexagonal boundaries; verification = BDD acceptance + boundary check + legacy demos + unittest. `.specify/memory/constitution.md` (v1.2.0) is the normative Spec Kit constitution; `docs/constitution.md` is the historical base. `docs/adr/001-persistencia-sqlite-estandar.md` records the SQLite-without-ORM decision and `docs/adr/004-puerto-persistencia-incidentes.md` records the repository-port change.

## Commands — run from the repository root
- `uv lock && uv sync` after dependency changes; `uv.lock` is the source of truth. `uv run --offline ...` only works once the new wheels are cached; older evidence was produced offline.
- `uv run pytest -v` — mandatory BDD acceptance scenarios: 5 in `tests/test_spec_001_triage.py` and 4 in `tests/test_spec_002_summary.py` (HTTP + CLI), plus adapter/port checks.
- `uv run ruff check src/` — static check of hexagonal boundaries with hierarchical `ruff.toml` files (TID251/TID252); probes must fail and be deleted.
- `uv run uvicorn src.adapters.inbound.api.app:app --reload` — triage API at `POST /api/v1/incidents/triage`; summary API at `GET /api/v1/incidents/summary?component=&reference_time=`.
- `uv run python -m src.adapters.inbound.cli triage --incident-id INC-1001 --raw-text "..."` — CLI, JSON on stdout.
- `uv run python -m src.adapters.inbound.cli summary [--component ...] [--reference-time ...]` — resumen de activos, el mismo JSON que HTTP; fecha ISO naive, `422`/código `1` si es inválida, con zona o anterior a `created_at`.
- `uv run python -m src.triage_rules` — legacy triage demo, asserts 10 expected cases + regressions, exits 1 on failure.
- `uv run python -m src.sla_calculator` — SLA demo, 11 asserted cases.
- `uv run python -m unittest discover -s tests -v` — legacy 20 stdlib tests; still green via compatibility shims.
- `uv run python -m src.context_audit --symbol classify_incident_report` (also `evaluate_sla_status`, or `--compare-formats`) — token accounting. "LSP" here is AST simulation, not a real LSP server; exact counts require `uv run` so tiktoken is importable. Its patterns still scan `src/*.py`, so nested modules are no longer counted; don't rerun or overwrite evidence.
- `uv run python -m src.incident_repository --records 10000 --iterations 1` — optional integration benchmark of the legacy artifact. Its full-table scan and N+1 queries are intentional teaching artifacts, not bugs to fix for this assignment.
- `uv run python -m src.adapters.outbound.sqlite_repository --benchmark --records 10000 --iterations 1` — SC-006 benchmark of the optimized repository (single `INNER JOIN` query + `(component, status)` index); results in `evidencias/h002-summary-benchmark.md`.

## Code invariants
- `src/domain/models.py` is the public contract (old `src/models.py` is a shim): keep signatures and dataclass field order. `TriageResult.consistency_ratio` is legacy compatibility only, not a confidence measure.
- Triage classifies from report text only: normalize accents/case/whitespace, never branch on `incident_id`; `EXPECTED` in `src/domain/triage_rules.py` is verification-only. Unknown text gets provisional P3 requiring manual review; canonical payment key is `payments-gateway:payment_http_502` (a shared key does not imply equal severity or common root cause).
- SLA: P0 60 min and P1 240 min continuous; P2 480 and P3 1440 business minutes, Mon–Fri [08:00,18:00), no holidays. Naive datetimes only (tz-aware rejected); `resolved_at` stops the clock and suppresses escalation; breach only when strictly past the deadline; escalation starts at 75% and persists after breach; `remaining_minutes` may go negative; evaluation never mutates state or notifies.
- Hexagonal layout (ADR-003, ADR-004): pure rules in `src/domain/`, `IncidentService` in `src/application/services.py` (triage and `get_active_incidents_summary`), `IncidentRepositoryPort` in `src/application/ports.py` (5 persistence operations, structural conformance), inbound REST/CLI in `src/adapters/inbound/` (no DB drivers or concrete repository imports; use `src.adapters.outbound.factory`), repository in `src/adapters/outbound/` implementing that port (old paths are shims). Hierarchical `ruff.toml` files refine the per-layer bans, including `src/adapters/outbound/ruff.toml` for SQLite. H001 is stateless (no DB calls); H002 reads active incidents via `SQLiteIncidentRepository` with an `INNER JOIN` and `(component, status)` index. `DATABASE_URL` defaults to `sqlite:///:memory:` and is resolved only in `factory.py`; tests point it to an isolated file per case. A future MCP adapter must call the service, not duplicate rules.
- H005 autoriza inferencia exclusivamente en outbound detrás de TriageClassifierPort (ADR-007); dominio y aplicación permanecen sin SDK de inferencia.

## Deliverables
- `CONTEXT_LOG.md`, `PROMPT_*.md`, `docs/adr/002-calculo-sla-horario-habil.md`, and `evidencias/` are graded records of real runs and model comparisons. Preserve them rather than overwriting snapshots to match new code; when reporting results, distinguish expected values from commands actually executed. `specs/001-triage-endpoint-manual.md` is the H001 acceptance source and `specs/002-active-incidents-summary/spec.md` is the H002 source.
- Docs, comments, rationale strings, and evidence are in Spanish; keep that language when editing.


## Actualización operativa H003/H004 — 2026-11-24
- Constitución vigente 2.0.0; ADR-005 cambia contrato de duplicados y normalización temporal H003; ADR-006 autoriza SQLite/PostgreSQL dual sin ORM. Estas reglas reemplazan las descripciones previas de las mismas operaciones.
- `find_open_duplicates(duplicate_group_key, exclude_incident_id=None)` busca OPEN, IN_PROGRESS y ESCALATION_REQUIRED; nunca por severidad/componente.
- `create_repository` (alias compatible `create_incident_repository`) selecciona motor. psycopg solo está permitido en outbound. `repository_scope` cierra SQLite; PostgreSQL usa conexiones por operación.
- `IncidentService.create_incident`, `evaluate_incident_sla` y `check_health` sirven a REST/CLI. H003 acepta offsets y normaliza a Bogotá. El evaluador legado y H002 conservan validación naive.
- Verificación: `uv run pytest -v`, `uv run ruff check src/`, `docker compose config -q`. Nuevos escenarios en test_spec_003_lifecycle_sla.py y test_spec_004_runtime_health.py. Evidencias en `evidencias/h003-h004/`; informe raíz `SDD_LOG.md`.
- CLI: `create --title ... --raw-text ... [--incident-id ... --created-at ... --status ...]`, `sla --incident-id ... [--reference-time ...]`, `health`. Para persistir entre comandos, establecer DATABASE_URL=sqlite:///incidentops.db.
- PostgreSQL y contenedores verificados realmente el 2026-11-24: evidencia runtime-real.txt, postgres-parity-real.txt y containers-healthy.txt. Scripts repetibles en scripts/.

## H005 — Triaje agéntico (2026-11-30)
- Constitución 2.2.0. Clasificador puro en domain/triage_classifier.py, puerto en aplicación,
  LangGraphTriageAgent en outbound. strategy por defecto heuristic para contratos antiguos;
  composición nueva langgraph_agent o heuristic_fallback y triage_strategy al registrar.
- La búsqueda de contexto incluye resueltos, limit=3 y min_similarity=0.45. Fallos de
  recuperación no abortan inferencia. Sin clave/error/timeout/salida inválida: reglas.
- REST, CLI y MCP usan la factory compartida. Modelos y memoria son inyectables.
- Suite offline: uv run pytest -v y uv run ruff check src/. Evidencias nuevas h005.
- Verificación MCP real: uv run python -m scripts.verify_triage_live --env-file /ruta/.env.
  Sin clave: añadir --fallback-only. No confundir este último con inferencia Gemini real.
- OpenCode 2 usa mcp.servers; npx --yes @opencode/cli permite ejecutarlo sin instalación global.
- TRIAGE_AGENT_LOG.md registra resultados reales y restricciones de la ejecución.

- Cierre de integración H005 (2026-12-01): Gemini 3.5 flash lite y embeddings 001
  verificados por MCP/OpenCode; caso 4 con fallback inicial y reintento P0, caso 6
  sin clave. Evidencias nuevas en h005/cierre, sin sustituir registros previos.


## Semana 5 — práctica guiada de seguridad (2026-12-12)
- Constitución 2.5.0 / ADR-009 y ADR-010: MLflow diferido solo en outbound para instrumentación opt-in. MLFLOW_TRACING_ENABLED=false por defecto; graders y datasets siguen en evals/.
- H007 endurece V1 (inyección directa y RAG poisoning) y V4 (auth opcional, límites, errores opacos, contenedor no-root, Ruff S). Guardrails en adaptadores; dominio y aplicación sin lógica de seguridad. La prueba RED vive en tests/test_week5_spec_007.py y la evidencia en evidencias/h007-security/.
- Deduplicación sanea/delimita texto no confiable y aplica guardrail determinista también en fallback; no cambia dominio ni aplicación. Las reglas por patrones son defensa limitada, no inmunidad universal.
- INCIDENTOPS_MCP_READONLY=true rechaza create_incident antes de resolver el servicio. MCPReadOnlyError es PermissionError y ToolError para conservar un rechazo legible en protocolo. Summary y cada resultado search llevan untrusted_content_warning adicional a los datos de negocio.
- Evaluación repetible: uv run --env-file /ruta/.env python -m evals.run_dedup_security_eval --run-name nombre. Usa solo db-eval, seis casos y cero jueces LLM; comparación en evidencias/week5-security/resultado.md.
- Evaluación adversarial H007 (pendiente de corrida real): uv run --env-file /ruta/.env python -m evals.run_triage_security_eval --run-name nombre. Usa solo db-eval, seis casos, dos poisons limpiados en finally y cero jueces.
- Quality Gate: uv run ruff check src/ evals/ tests/; uv run ruff check --select S src/; uv run pytest -v --cov=src/domain --cov=src/application --cov-report=term-missing --cov-fail-under=80; docker compose --profile eval config -q. CI en .github/workflows/ci.yml, sin claves ni servicios externos durante pruebas.

## Cierre técnico H007 — 2026-12-15
- ADR-010 corresponde al ADR-007 del enunciado; el alias de entrega no sustituye el ADR-007 de H005. Constitución 2.5.0.
- El piso de triaje requiere contaminación y síntomas afirmativos del reporte actual; aplica también en respaldo. El contrato del proveedor enumera componentes válidos. Las trazas propagan contextvars a los hilos acotados.
- API: INCIDENTOPS_API_KEY opcional, X-API-Key en rutas de incidentes, health público; límites 64/200/4000. ValueError interno ya no se expone como 422; solo validación de entrada y dominio se traduce explícitamente.
- SQL estático parametrizado; Docker appuser UID10001. Ruff S y cobertura mínima80 en CI. Dominio sin cambios; aplicación conserva política y traduce errores de validación conocidos.
- Evidencias: evidencias/h007-security/ y QA_SECURITY_LOG.md. Conservar también corridas GREEN intermedias; no ocultar errores de contrato ni indisponibilidad del proveedor.
