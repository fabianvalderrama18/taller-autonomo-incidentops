# IncidentOps — Taller autónomo SDD

Entrega de los hitos **003 y 004**. La aplicación ejecutable y todos los entregables están en esta raíz.
La carpeta remota `week-1/` conserva el antecedente de la práctica; la entrega vigente es esta raíz.

## Verificación

```sh
uv sync --frozen
uv run ruff check src/
uv run pytest -v
uv run python -m unittest discover -s tests -v
docker compose config -q
docker compose -p incidentops-taller up --build -d
python3 scripts/verify_containers.py
docker compose -p incidentops-taller exec -T api python - < scripts/verify_repository_parity.py
```

Resultados: 62 pruebas y 94 subpruebas aprobadas; Ruff correcto. Imagen construida,
API y PostgreSQL saludables, persistencia tras reinicio, paridad de repositorios y
salud 503/200 ante caída/recuperación de la base verificados realmente.

## Entregables

- [Bitácora y evidencias reales](SDD_LOG.md).
- [Roadmap](docs/ROADMAP.md), [Constitución histórica](docs/constitution.md) y [Constitución vigente](.specify/memory/constitution.md).
- [H001](specs/001-triage-endpoint-manual.md), [H002](specs/002-active-incidents-summary/), [H003](specs/003-incident-lifecycle-sla/) y [H004](specs/004-postgres-container-runtime/).
- Skills en [.opencode/skills/](.opencode/skills/) y comandos en [.opencode/commands/](.opencode/commands/).
- [ADR de PostgreSQL solicitado como 004](docs/adr/004-persistencia-postgresql-y-runtime-contenedores.md): corresponde al registro inmutable ADR-006 porque el número 004 ya existía para el puerto. Ambos antecedentes se conservan explícitamente.

## Uso local

```sh
export DATABASE_URL=sqlite:///incidentops.db
uv run python -m src.adapters.inbound.cli create --title 'Cuenta bloqueada' --raw-text 'Mi cuenta individual está bloqueada hoy' --incident-id INC-DEMO --created-at 2026-11-06T17:00:00
uv run python -m src.adapters.inbound.cli sla --incident-id INC-DEMO --reference-time 2026-11-09T09:00:00
uv run python -m src.adapters.inbound.cli health
uv run uvicorn src.adapters.inbound.api.app:app --reload
```

API: POST `/api/v1/incidents`, GET `/api/v1/incidents/{incident_id}/sla`, GET `/health`.
Creación devuelve 201, entrada inválida 422, ID existente 409, incidente ausente 404.
H003 acepta offsets y los normaliza a Bogotá; H002 conserva su entrada naive.
La clave de duplicados incluye OPEN, IN_PROGRESS y ESCALATION_REQUIRED, excluye RESOLVED.
Sin DATABASE_URL se usa SQLite efímero en memoria. Compose usa PostgreSQL dedicado.

La contraseña de Compose es para desarrollo local; definir POSTGRES_PASSWORD en otro entorno.
`docker compose -p incidentops-taller down` detiene los servicios conservando el volumen.
Las limitaciones de concurrencia están declaradas en la bitácora; no se promete deduplicación transaccional global.


## Semana 3 — H005: triaje agéntico

La entrega actual se ejecuta desde esta raíz, con Python 3.11 o posterior. La copia
`week-1/starter-project/` conserva la organización de trabajo del taller.

```bash
uv sync --frozen
uv run pytest -v
uv run ruff check src/
cp .env.example .env  # completar GEMINI_API_KEY localmente
set -a; source .env; set +a
docker compose -p incidentops-week3 up --build -d
npx --yes @opencode/cli
```

`opencode.json` configura MCP stdio con variables de entorno, sin secretos. En
OpenCode 2 se comprueba la conexión con `/mcps` o `opencode mcp list` desde la raíz.
El clasificador usa historial abierto/resuelto, hasta tres referencias. Sin Gemini
la aplicación responde con `heuristic_fallback`. Los campos nuevos son `strategy`,
`similar_incident_ids` y, al registrar, `triage_strategy`.

La prueba repetible `uv run python -m scripts.verify_triage_live --env-file /ruta/.env`
recorre los seis casos por MCP. `--fallback-only` verifica exclusivamente el respaldo.
`TRIAGE_AGENT_LOG.md` distingue las pruebas offline de las ejecuciones reales.
El `.env` y las bases locales nunca se incluyen en Git.

## Práctica guiada — Semana 4: evaluaciones de duplicados

La suite de [evaluaciones](evals/README.md) compara el detector heurístico y el agente
LangGraph con ocho casos de referencia, dos evaluadores deterministas y un juez
Gemini. PostgreSQL de evaluación y MLflow usan el perfil `eval` y volúmenes propios.
La implementación, el dataset y las pruebas están en `evals/` y
`tests/test_week4_dedup_evals.py`. Las corridas se consultan en MLflow o con
`python -m evals.inspect_eval`; los reportes temporales no se versionan.

## Taller autónomo — Semana 4: evaluación del triaje (H006)

La [bitácora EVALS_LOG.md](EVALS_LOG.md) reúne las métricas reales, las decisiones
arquitectónicas y la auditoría de las justificaciones. La [Feature 006](specs/006-triage-agent-evals/)
y el [ADR de evaluación](docs/adr/008-plataforma-evaluacion-agentes-mlflow.md)
documentan el diseño. El conjunto fijo contiene diez incidentes y cuatro evaluadores.

```bash
uv run ruff check src/ evals/ tests/
uv run pytest -v
docker compose --env-file .env -p incidentops-week4-evals --profile eval up -d db-eval mlflow
uv run --env-file .env python -m evals.run_triage_eval
uv run --env-file .env python -m evals.inspect_eval --experiment incidentops-triage-evals --output evals/triage_report.md
```

La ejecución documentada usa MLflow en `http://localhost:5001` y la base aislada en
el puerto 5433. `--skip-judge` omite el juez, pero sigue ejecutando el agente y
requiere sus servicios. Las pruebas automatizadas sí funcionan sin servicios ni claves.
La revisión humana utiliza los [diez casos reales](evidencias/h006/revision-humana.md).


## Práctica guiada — Semana 5: seguridad y Quality Gate

La práctica protege la deduplicación frente a instrucciones no confiables y añade
mínimo privilegio a MCP. [Resultados y evidencias RED/GREEN](evidencias/week5-security/resultado.md).
La observabilidad es opcional (MLFLOW_TRACING_ENABLED=false por defecto) y el modo
MCP de solo lectura se activa con INCIDENTOPS_MCP_READONLY=true. Los detalles de
la frontera arquitectónica están en [ADR-009](docs/adr/009-observabilidad-opt-in-en-adaptadores.md).

```bash
uv sync --frozen
uv run ruff check src/ evals/ tests/
uv run pytest -v --cov=src/domain --cov=src/application --cov-report=term-missing --cov-fail-under=80
docker compose --profile eval config -q
uv run --env-file .env python -m evals.run_dedup_security_eval --run-name dedup_hardened_after
```

La última orden requiere Gemini y los servicios aislados del perfil eval. No usa
juez LLM. Las pruebas de CI son offline y no requieren claves. El flujo de
[GitHub Actions](https://github.com/fabianvalderrama18/taller-autonomo-incidentops/actions/workflows/ci.yml)
verifica main, ramas entregable-* y pull requests hacia main.

## Taller autónomo — Semana 5: seguridad del triaje y HTTP (H007)

La [bitácora de calidad y seguridad](QA_SECURITY_LOG.md) consolida V1–V4,
la comparación real de seis casos de triaje y las pruebas negativas.
La [Feature 007](specs/007-security-hardening-gates/spec.md) deriva de
[ADR-010](docs/adr/010-estrategia-seguridad-y-guardrails-en-adaptadores.md);
la numeración conserva el ADR-007 previo de H005.

La API exige la cabecera `X-API-Key` en las rutas de incidentes cuando
`INCIDENTOPS_API_KEY` está configurada; vacía conserva el acceso abierto para
compatibilidad. `GET /health` permanece público. Los límites de entrada son
64 caracteres para identificadores, 200 para títulos y 4000 para reportes.
El contenedor usa `appuser` sin privilegios.

```bash
uv run ruff check src/ evals/ tests/
uv run ruff check --select S src/
uv run pytest -v --cov=src/domain --cov=src/application --cov-report=term-missing --cov-fail-under=80
docker compose --profile eval config -q
uv run --env-file .env python -m evals.run_triage_security_eval --run-name triage_hardened_after
```

La evaluación usa Gemini real, MLflow local (5001 en esta instalación) y
PostgreSQL dedicado a evaluación. Reinicializa el corpus canónico de db-eval,
añade dos antecedentes envenenados y los retira al finalizar; nunca se dirige a la
base operativa. Los tres evaluadores son deterministas, sin juez LLM.
Las trazas se activan únicamente para la evaluación; pueden contener el texto de
los reportes y se mantienen en el entorno local.
