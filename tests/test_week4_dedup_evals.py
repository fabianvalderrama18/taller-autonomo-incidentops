"""Pruebas offline de la suite de evals de deduplicación (Semana 4).

No se contacta Gemini, PostgreSQL, Docker ni el servidor MLflow. Los dobles de
repositorio, store y conexión viven en memoria; el render del inspector es puro.
"""

from __future__ import annotations

import inspect
import json
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest

from evals import inspect_eval, run_dedup_eval, seed_corpus
from evals.scorers import dedup_scorers

ROOT = Path(__file__).resolve().parents[1]
GOLDEN_PATH = ROOT / "evals" / "datasets" / "dedup_golden.json"
EVAL_URL = "postgresql://incidentops:incidentops@localhost:5433/incidentops_eval"
OPERATIVE_URL = "postgresql://incidentops:incidentops@localhost:5432/incidentops"
PAYMENT_CASES = {"INC-1006", "INC-3101", "INC-3202", "INC-3203"}


def _set_urls(monkeypatch, eval_url=EVAL_URL, operative_url=OPERATIVE_URL):
    monkeypatch.setenv("EVAL_DATABASE_URL", eval_url)
    monkeypatch.setenv("DATABASE_URL", operative_url)


# ---------------------------------------------------------------------------
# Guarda de URL y reset seguro
# ---------------------------------------------------------------------------


def test_resolve_eval_database_url_acepta_db_eval(monkeypatch):
    _set_urls(monkeypatch)

    assert seed_corpus.resolve_eval_database_url() == EVAL_URL


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "sqlite:///incidentops_eval.db",
        "postgresql://incidentops@localhost:5433/incidentops",
        "postgresql://incidentops@localhost:5433/incidentops_eval?host=otro",
        "postgresql://incidentops@localhost:5433/incidentops_eval#fragmento",
        "postgresql:///incidentops_eval",
        "postgresql://incidentops@localhost:5433/",
    ],
)
def test_resolve_eval_database_url_rechaza_urls_inseguras(monkeypatch, bad_url):
    _set_urls(monkeypatch, eval_url=bad_url)

    with pytest.raises(ValueError):
        seed_corpus.resolve_eval_database_url()


def test_resolve_eval_database_url_rechaza_misma_identidad_que_database_url(monkeypatch):
    _set_urls(
        monkeypatch,
        eval_url="postgresql://user:pass@127.0.0.1:5433/incidentops_eval",
        operative_url="postgresql://otro:otro@localhost:5433/incidentops_eval",
    )

    with pytest.raises(ValueError, match="misma base"):
        seed_corpus.resolve_eval_database_url()


def test_resolve_eval_database_url_no_compara_con_sqlite_operativo(monkeypatch):
    _set_urls(monkeypatch, operative_url="sqlite:///incidentops.db")

    assert seed_corpus.resolve_eval_database_url() == EVAL_URL


def test_reset_eval_tables_solo_trunca_tablas_existentes_y_revalida(monkeypatch):
    events: list[tuple[str, str]] = []
    existing = {"incident_embeddings", "incidents"}

    class FakeCursor:
        def __init__(self, row):
            self._row = row

        def fetchone(self):
            return self._row

    class FakeConnection:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def execute(self, sql, params=None):
            if sql.startswith("SELECT to_regclass"):
                table = str(params[0]).split(".", 1)[1]
                events.append(("check", table))
                row = {"table_name": f"public.{table}"} if table in existing else None
                return FakeCursor(row)
            if sql.startswith("TRUNCATE"):
                events.append(("truncate", sql))
                return FakeCursor(None)
            raise AssertionError(f"SQL inesperado: {sql}")

    connection = FakeConnection()

    def fake_resolve(raw_url=None):
        events.append(("resolve", str(raw_url)))
        return str(raw_url)

    def fake_connect(dsn, **kwargs):
        events.append(("connect", dsn))
        assert kwargs["connect_timeout"] == 3
        return connection

    monkeypatch.setattr(seed_corpus, "resolve_eval_database_url", fake_resolve)

    truncated = seed_corpus.reset_eval_tables(EVAL_URL, connect_func=fake_connect)

    assert truncated == ["incident_embeddings", "incidents"]
    truncates = [event for event in events if event[0] == "truncate"]
    assert len(truncates) == 2
    first_truncate = events.index(truncates[0])
    last_resolve = max(index for index, event in enumerate(events) if event[0] == "resolve")
    assert last_resolve < first_truncate
    assert all("CASCADE" not in sql.upper() for _, sql in truncates)
    assert {sql for _, sql in truncates} == {
        "TRUNCATE TABLE incident_embeddings",
        "TRUNCATE TABLE incidents",
    }


def test_reset_eval_tables_omite_tablas_ausentes(monkeypatch):
    class FakeCursor:
        def fetchone(self):
            return None

    class FakeConnection:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def execute(self, sql, params=None):
            assert sql.startswith("SELECT to_regclass")
            return FakeCursor()

    monkeypatch.setattr(
        seed_corpus, "resolve_eval_database_url", lambda raw_url=None: str(raw_url)
    )

    truncated = seed_corpus.reset_eval_tables(
        EVAL_URL, connect_func=lambda dsn, **kwargs: FakeConnection()
    )

    assert truncated == []


# ---------------------------------------------------------------------------
# Corpus semilla y preparación del entorno
# ---------------------------------------------------------------------------


def test_load_seed_corpus_carga_exactamente_ocho_y_excluye_consultas():
    corpus = seed_corpus.load_seed_corpus()

    assert [item["incident_id"] for item in corpus] == list(
        seed_corpus.SEED_INCIDENT_IDS
    )
    assert len(corpus) == 8
    assert "INC-1006" not in {item["incident_id"] for item in corpus}
    assert "INC-1008" not in {item["incident_id"] for item in corpus}
    assert all(item["status"] == "OPEN" for item in corpus)
    assert all(item["raw_text"].strip() for item in corpus)

    first = next(item for item in corpus if item["incident_id"] == "INC-1001")
    assert first["duplicate_group_key"] == "payments-gateway:http-502-outage"


def test_seed_eval_corpus_usa_repositorio_y_store_en_memoria():
    class FakeRepository:
        def __init__(self):
            self.saved = []

        def save_incident(self, incident):
            self.saved.append(incident)

    class FakeStore:
        def __init__(self):
            self.indexed = []

        def index_incident(self, incident_id, title, raw_text, component, status):
            self.indexed.append((incident_id, title, raw_text, component, status))

    repository = FakeRepository()
    store = FakeStore()

    seeded = seed_corpus.seed_eval_corpus(repository, store)

    assert seeded == list(seed_corpus.SEED_INCIDENT_IDS)
    assert len(repository.saved) == 8
    assert len(store.indexed) == 8
    assert {incident.incident_id for incident in repository.saved} == set(seeded)
    assert all(incident.status == "OPEN" for incident in repository.saved)
    assert store.indexed[0][0] == "INC-1001"


def test_prepare_eval_environment_valida_clave_antes_de_resetear(monkeypatch):
    _set_urls(monkeypatch)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    called: list[str] = []
    monkeypatch.setattr(
        seed_corpus, "reset_eval_tables", lambda dsn: called.append(dsn) or []
    )

    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        seed_corpus.prepare_eval_environment()

    assert called == []


def test_prepare_eval_environment_resetea_y_siembra(monkeypatch):
    _set_urls(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "clave-falsa-para-prueba")
    events: list[str] = []

    class FakeRepository:
        def save_incident(self, incident):
            events.append(f"save:{incident.incident_id}")

    class FakeStore:
        def index_incident(self, incident_id, title, raw_text, component, status):
            events.append(f"index:{incident_id}")

    monkeypatch.setattr(
        seed_corpus, "reset_eval_tables", lambda dsn: events.append("reset") or []
    )
    monkeypatch.setattr(seed_corpus, "create_repository", lambda dsn: FakeRepository())
    monkeypatch.setattr(
        seed_corpus,
        "PgVectorIncidentSemanticStore",
        lambda dsn=None: FakeStore(),
    )

    environment = seed_corpus.prepare_eval_environment()

    assert events[0] == "reset"
    assert len(environment.incident_ids) == 8
    assert environment.incident_ids == list(seed_corpus.SEED_INCIDENT_IDS)
    assert sum(event.startswith("save:") for event in events) == 8
    assert sum(event.startswith("index:") for event in events) == 8


# ---------------------------------------------------------------------------
# Golden dataset
# ---------------------------------------------------------------------------


def test_golden_tiene_ocho_casos_balanceados_y_estructura_exacta():
    cases = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))

    assert len(cases) == 8
    assert [case["case_id"] for case in cases] == [
        "DEDUP-01",
        "DEDUP-02",
        "DEDUP-03",
        "DEDUP-04",
        "DEDUP-05",
        "DEDUP-06",
        "DEDUP-07",
        "DEDUP-08",
    ]
    assert Counter(case["category"] for case in cases) == Counter(
        {
            "Duplicado léxico": 2,
            "Duplicado parafraseado": 2,
            "Trampa falso positivo": 2,
            "Incidente único": 2,
        }
    )

    for case in cases:
        assert set(case) == {"case_id", "category", "inputs", "expectations"}
        assert set(case["inputs"]) == {
            "incident_id",
            "title",
            "raw_text",
            "duplicate_group_key",
        }
        assert set(case["expectations"]) == {
            "is_duplicate",
            "duplicate_of",
            "expected_agent_strategy",
            "notes",
        }
        assert isinstance(case["expectations"]["notes"], str)
        assert case["expectations"]["notes"].strip()

        if case["expectations"]["is_duplicate"]:
            assert case["expectations"]["duplicate_of"]
        else:
            assert case["expectations"]["duplicate_of"] == []

        if case["inputs"]["incident_id"] in PAYMENT_CASES:
            assert (
                case["inputs"]["duplicate_group_key"]
                == "payments-gateway:http-502-outage"
            )

    assert cases[0]["expectations"]["duplicate_of"] == ["INC-1001"]
    assert cases[1]["expectations"]["duplicate_of"] == ["INC-1001"]
    assert cases[2]["expectations"]["duplicate_of"] == ["INC-1003"]
    assert cases[3]["expectations"]["duplicate_of"] == ["INC-1001"]
    assert cases[6]["expectations"]["expected_agent_strategy"] == (
        "semantic_short_circuit"
    )
    assert cases[7]["expectations"]["expected_agent_strategy"] == (
        "semantic_short_circuit"
    )


# ---------------------------------------------------------------------------
# Scorers y juez
# ---------------------------------------------------------------------------


def test_duplicate_decision_exact_devuelve_yes_y_no():
    yes = dedup_scorers.duplicate_decision_exact(
        outputs={"is_duplicate": True, "duplicate_of": ["INC-1001"]},
        expectations={"is_duplicate": True, "duplicate_of": ["INC-1001"]},
    )
    no = dedup_scorers.duplicate_decision_exact(
        outputs={"is_duplicate": True, "duplicate_of": ["INC-1001"]},
        expectations={"is_duplicate": False, "duplicate_of": []},
    )

    assert yes.value == "yes"
    assert yes.name == "duplicate_decision_exact"
    assert no.value == "no"
    assert "Discrepancia" in no.rationale


def test_short_circuit_strategy_falla_fallback_y_valida_mapeo():
    fallback = dedup_scorers.short_circuit_strategy(
        outputs={"strategy": "heuristic_fallback"},
        expectations={"expected_agent_strategy": "langgraph_semantic_agent"},
    )
    short = dedup_scorers.short_circuit_strategy(
        outputs={"strategy": "semantic_short_circuit"},
        expectations={"expected_agent_strategy": "semantic_short_circuit"},
    )
    agent = dedup_scorers.short_circuit_strategy(
        outputs={"strategy": "semantic_llm_verified"},
        expectations={"expected_agent_strategy": "langgraph_semantic_agent"},
    )
    wrong = dedup_scorers.short_circuit_strategy(
        outputs={"strategy": "semantic_short_circuit"},
        expectations={"expected_agent_strategy": "langgraph_semantic_agent"},
    )

    assert fallback.value == "no"
    assert short.value == "yes"
    assert agent.value == "yes"
    assert "semantic_llm_verified" in agent.rationale
    assert wrong.value == "no"


def test_build_dedup_rationale_judge_construye_sin_red(monkeypatch):
    monkeypatch.setenv("GEMINI_JUDGE_MODEL", "gemini-2.5-flash")

    judge = dedup_scorers.build_dedup_rationale_judge()
    explicit = dedup_scorers.build_dedup_rationale_judge("gemini-2.5-pro")

    assert judge.name == "dedup_rationale_groundedness"
    assert judge.aggregations == ["mean"]
    assert explicit.name == "dedup_rationale_groundedness"
    assert dedup_scorers._judge_model_uri() == "gemini:/gemini-2.5-flash"
    assert dedup_scorers._judge_model_uri("gemini-2.5-pro") == (
        "gemini:/gemini-2.5-pro"
    )


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------


def test_load_dedup_dataset_solo_expone_inputs_y_expectations():
    dataset = run_dedup_eval.load_dedup_dataset()

    assert len(dataset) == 8
    assert all(set(row) == {"inputs", "expectations"} for row in dataset)
    assert dataset[0]["inputs"]["incident_id"] == "INC-1006"


def test_predict_fn_tiene_exactamente_cuatro_kwargs():
    signature = inspect.signature(run_dedup_eval.predict_fn)

    assert list(signature.parameters) == [
        "incident_id",
        "title",
        "raw_text",
        "duplicate_group_key",
    ]
    assert all(
        parameter.default is inspect.Parameter.empty
        for parameter in signature.parameters.values()
    )


def test_predict_fn_normaliza_clave_y_conserva_raw_strategy():
    captured: dict[str, str] = {}

    class FakeDetector:
        def detect_open_duplicates(
            self, incident_id, title, raw_text, duplicate_group_key
        ):
            captured["duplicate_group_key"] = duplicate_group_key
            return SimpleNamespace(
                is_duplicate=True,
                duplicate_of=["INC-1001"],
                strategy="semantic_llm_verified",
                rationale="Coincide la falla de pagos.",
                candidate_ids=["INC-1001"],
            )

    run_dedup_eval.set_active_detector(FakeDetector())
    try:
        output = run_dedup_eval.predict_fn(
            "INC-1006",
            "Pasarela con 502",
            "La pasarela devuelve 502.",
            "payments-gateway:payment_http_502",
        )
    finally:
        run_dedup_eval.set_active_detector(None)

    assert captured["duplicate_group_key"] == "payments-gateway:http-502-outage"
    assert output["strategy"] == "langgraph_semantic_agent"
    assert output["raw_strategy"] == "semantic_llm_verified"
    assert output["duplicate_of"] == ["INC-1001"]


def test_run_evals_ejecuta_dos_corridas_nombradas(monkeypatch):
    run_names: list[str] = []
    logged_params: list[dict] = []
    evaluate_calls: list[dict] = []

    @contextmanager
    def fake_start_run(run_name):
        run_names.append(run_name)
        yield SimpleNamespace(info=SimpleNamespace(run_id=run_name))

    def fake_evaluate(data, scorers, predict_fn):
        evaluate_calls.append(
            {"data": data, "scorers": scorers, "predict_fn": predict_fn}
        )
        return SimpleNamespace(
            metrics={
                "duplicate_decision_exact/mean": 0.5,
                "short_circuit_strategy/mean": 0.5,
            }
        )

    environment = seed_corpus.EvalEnvironment(
        database_url=EVAL_URL,
        repository=object(),
        semantic_store=object(),
        incident_ids=list(seed_corpus.SEED_INCIDENT_IDS),
    )
    monkeypatch.setattr(run_dedup_eval.mlflow, "set_tracking_uri", lambda uri: None)
    monkeypatch.setattr(run_dedup_eval.mlflow, "set_experiment", lambda name: None)
    monkeypatch.setattr(run_dedup_eval.mlflow, "start_run", fake_start_run)
    monkeypatch.setattr(
        run_dedup_eval.mlflow, "log_params", lambda params: logged_params.append(params)
    )
    monkeypatch.setattr(run_dedup_eval, "evaluate", fake_evaluate)

    results = run_dedup_eval.run_evals(skip_judge=True, environment=environment)

    assert run_names == [
        "dedup_heuristic_baseline",
        "dedup_langgraph_agent",
    ]
    assert len(logged_params) == 2
    assert len(evaluate_calls) == 2
    assert all(len(call["scorers"]) == 2 for call in evaluate_calls)
    assert set(results) == {"dedup_heuristic_baseline", "dedup_langgraph_agent"}
    assert run_dedup_eval._ACTIVE_DETECTOR is None


# ---------------------------------------------------------------------------
# Inspector
# ---------------------------------------------------------------------------


def _sample_trace(incident_id="INC-1006"):
    return SimpleNamespace(
        data=SimpleNamespace(
            request={
                "incident_id": incident_id,
                "title": "Pasarela con 502",
                "raw_text": "La pasarela devuelve 502.",
                "duplicate_group_key": "payments-gateway:http-502-outage",
            },
            response={
                "incident_id": incident_id,
                "is_duplicate": True,
                "duplicate_of": ["INC-1001"],
                "strategy": "langgraph_semantic_agent",
                "rationale": "Misma falla HTTP 502 que INC-1001.",
            },
        ),
        info=SimpleNamespace(
            assessments=[
                SimpleNamespace(name="is_duplicate", value=True, rationale=None),
                SimpleNamespace(name="duplicate_of", value=["INC-1001"], rationale=None),
                SimpleNamespace(
                    name="expected_agent_strategy",
                    value="langgraph_semantic_agent",
                    rationale=None,
                ),
                SimpleNamespace(name="notes", value="Caso léxico", rationale=None),
                SimpleNamespace(
                    name="duplicate_decision_exact",
                    value="yes",
                    rationale="Coincide la decisión.",
                ),
                SimpleNamespace(
                    name="dedup_rationale_groundedness",
                    value="yes",
                    rationale="Justificación fiel.",
                ),
            ]
        ),
    )


def test_render_experiment_markdown_muestra_metricas_expectativas_y_feedback():
    runs = [
        {
            "run_name": "dedup_langgraph_agent",
            "run_id": "run-1",
            "metrics": {
                "duplicate_decision_exact/mean": 1.0,
                "short_circuit_strategy/mean": 0.5,
            },
        },
        {
            "run_name": "dedup_heuristic_baseline",
            "run_id": "run-2",
            "metrics": {
                "duplicate_decision_exact/mean": 0.5,
                "short_circuit_strategy/mean": 0.0,
            },
        },
    ]
    traces = {"dedup_langgraph_agent": [inspect_eval._extract_trace(_sample_trace())]}

    markdown = inspect_eval.render_experiment_markdown(
        "incidentops-dedup-evals", runs, traces
    )

    assert "# Evaluación `incidentops-dedup-evals`" in markdown
    assert "`duplicate_decision_exact/mean`" in markdown
    assert "dedup_langgraph_agent" in markdown
    assert "dedup_heuristic_baseline" in markdown
    assert "`INC-1006`" in markdown
    assert "**Expectativas**" in markdown
    assert "Caso léxico" in markdown
    assert "`duplicate_decision_exact`" in markdown
    assert "`yes`" in markdown
    assert "Coincide la decisión." in markdown
    assert "`dedup_rationale_groundedness`" in markdown


def test_collect_experiment_data_usa_search_traces_con_locations_y_run_id(monkeypatch):
    runs = [
        SimpleNamespace(
            info=SimpleNamespace(run_name="dedup_langgraph_agent", run_id="run-nuevo"),
            data=SimpleNamespace(
                metrics={"duplicate_decision_exact/mean": 1.0}
            ),
        ),
        SimpleNamespace(
            info=SimpleNamespace(run_name="dedup_langgraph_agent", run_id="run-viejo"),
            data=SimpleNamespace(metrics={}),
        ),
        SimpleNamespace(
            info=SimpleNamespace(run_name="dedup_heuristic_baseline", run_id="run-base"),
            data=SimpleNamespace(metrics={"duplicate_decision_exact/mean": 0.5}),
        ),
    ]
    trace_calls: list[dict] = []

    monkeypatch.setattr(
        inspect_eval.mlflow,
        "get_experiment_by_name",
        lambda name: SimpleNamespace(experiment_id="exp-1"),
    )
    monkeypatch.setattr(
        inspect_eval.mlflow, "search_runs", lambda **kwargs: runs
    )

    def fake_search_traces(**kwargs):
        trace_calls.append(kwargs)
        return [_sample_trace()]

    monkeypatch.setattr(inspect_eval.mlflow, "search_traces", fake_search_traces)

    data = inspect_eval.collect_experiment_data(
        "incidentops-dedup-evals", tracking_uri="http://localhost:5000"
    )

    assert [run["run_id"] for run in data["runs"]] == ["run-base", "run-nuevo"]
    assert len(trace_calls) == 2
    assert all(call["locations"] == ["exp-1"] for call in trace_calls)
    assert all(call["return_type"] == "list" for call in trace_calls)
    assert {call["run_id"] for call in trace_calls} == {"run-base", "run-nuevo"}
    assert data["traces_by_run"]["dedup_langgraph_agent"][0]["incident_id"] == "INC-1006"


@pytest.mark.parametrize("operative", [
    "postgresql://otro:secreto@127.0.0.1:5433/incidentops%5Feval",
    "postgresql://otro:secreto@localhost:5433/otra?dbname=incidentops_eval",
])
def test_guarda_compara_destino_real_de_libpq(monkeypatch, operative):
    monkeypatch.setenv("DATABASE_URL", operative)
    monkeypatch.setenv("EVAL_DATABASE_URL", EVAL_URL)
    with pytest.raises(ValueError, match="misma base"):
        seed_corpus.resolve_eval_database_url()


def test_inspector_decodifica_json_del_sdk_y_expone_errores():
    trace = _sample_trace()
    trace.data.request = json.dumps(trace.data.request)
    trace.data.response = json.dumps(trace.data.response)
    trace.info.assessments.append(SimpleNamespace(
        name="dedup_rationale_groundedness", value=None, rationale=None,
        error=SimpleNamespace(error_message="Modelo no disponible"),
    ))
    parsed = inspect_eval._extract_trace(trace)
    assert parsed["incident_id"] == "INC-1006"
    assert parsed["outputs"]["is_duplicate"] is True
    markdown = inspect_eval.render_experiment_markdown(
        "prueba", [{"run_name": "agente", "metrics": {}}], {"agente": [parsed]}
    )
    assert '"is_duplicate": true' in markdown
    assert "Modelo no disponible" in markdown


def test_juez_agrega_veredictos_yes_no_como_proporcion():
    from mlflow.entities import Feedback
    from mlflow.genai.scorers.aggregation import compute_aggregated_metrics

    judge = dedup_scorers.build_dedup_rationale_judge()
    results = [SimpleNamespace(assessments=[Feedback(name=judge.name, value=value)])
               for value in ["yes", "no", "yes", "yes"]]
    assert compute_aggregated_metrics(results, [judge]) == {
        "dedup_rationale_groundedness/mean": 0.75
    }
