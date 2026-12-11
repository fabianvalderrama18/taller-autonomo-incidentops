"""Pruebas offline de la suite de evaluación de triaje (H006).

No se contacta Gemini, PostgreSQL, Docker ni servidores MLflow reales. Los
dobles viven en memoria y las verificaciones se hacen con monkeypatch/mocks.
"""

from __future__ import annotations

import inspect
import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from evals import run_triage_eval
from evals.scorers import triage_scorers
from src.domain.models import TriageResult
from src.domain.triage_classifier import RuleBasedTriageClassifier

ROOT = Path(__file__).resolve().parents[1]
GOLDEN_PATH = ROOT / "evals" / "datasets" / "triage_golden.json"
SAMPLE_PATH = ROOT / "data" / "sample_incidents.json"
VERIFY_SCRIPT = ROOT / "scripts" / "verify_triage_live.py"


def _load_golden() -> list[dict]:
    return json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))


def test_bdd_conjunto_dorado_completo_y_coherente_para_comparar_el_triaje():
    """Escenario: Conjunto dorado completo y coherente para comparar el triaje.

    Given un conjunto dorado de 10 incidentes representativos con etiquetas definidas antes de la evaluación
    When el equipo de calidad revisa la estructura del conjunto y la cobertura de sus expectativas
    Then el conjunto presenta 10 casos únicos que cubren las cuatro severidades y los cuatro equipos, y cada caso conserva la entrada y las expectativas necesarias para comparar el triaje
    """

    cases = _load_golden()
    sample = {item["id"]: item for item in json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))}
    verify_source = VERIFY_SCRIPT.read_text(encoding="utf-8")

    assert len(cases) == 10
    assert [case["case_id"] for case in cases] == [f"TRIAGE-{i:02d}" for i in range(1, 11)]
    assert len({case["case_id"] for case in cases}) == 10

    severities = {case["expectations"]["severity"] for case in cases}
    teams = {case["expectations"]["recommended_team"] for case in cases}
    assert severities == {"P0", "P1", "P2", "P3"}
    assert teams == {"Backend-Core", "Security-IAM", "Data-DBA", "Platform-SRE"}

    for case in cases:
        assert set(case) == {"case_id", "category", "inputs", "expectations"}
        assert case["category"].strip()
        assert set(case["inputs"]) == {"incident_id", "raw_text"}
        assert case["inputs"]["incident_id"].strip()
        assert case["inputs"]["raw_text"].strip()
        expectations = case["expectations"]
        assert set(expectations) == {
            "severity",
            "recommended_team",
            "expected_agent_strategy",
            "notes",
        }
        assert expectations["expected_agent_strategy"] == "langgraph_agent"
        assert expectations["notes"].strip()

    # Casos 01-07: textos exactos de sample_incidents.json
    mapping = {
        "TRIAGE-01": ("INC-1001", "P0", "Backend-Core"),
        "TRIAGE-02": ("INC-1002", "P2", "Security-IAM"),
        "TRIAGE-03": ("INC-1003", "P2", "Backend-Core"),
        "TRIAGE-04": ("INC-1004", "P3", "Backend-Core"),
        "TRIAGE-05": ("INC-1005", "P1", "Data-DBA"),
        "TRIAGE-06": ("INC-1007", "P0", "Security-IAM"),
        "TRIAGE-07": ("INC-1010", "P3", "Platform-SRE"),
    }
    by_id = {case["case_id"]: case for case in cases}
    for case_id, (incident_id, severity, team) in mapping.items():
        case = by_id[case_id]
        assert case["inputs"]["incident_id"] == incident_id
        assert case["inputs"]["raw_text"] == sample[incident_id]["raw_text"]
        assert case["expectations"]["severity"] == severity
        assert case["expectations"]["recommended_team"] == team

    # Casos 08-09: textos exactos de verify_triage_live.py CASES[1] y CASES[4]
    case_08 = by_id["TRIAGE-08"]
    case_09 = by_id["TRIAGE-09"]
    assert case_08["inputs"]["incident_id"] == "TRIAGE-08"
    assert case_09["inputs"]["incident_id"] == "TRIAGE-09"
    assert case_08["inputs"]["raw_text"] == (
        "Los usuarios no logran finalizar compras con tarjeta en el checkout de la tienda web; "
        "toda la facturación está caída desde hace 15 minutos."
    )
    assert case_09["inputs"]["raw_text"] == "Sigue fallando el cobro en carrito para clientes retail, mismo síntoma en checkout."
    assert case_08["inputs"]["raw_text"] in verify_source
    assert case_09["inputs"]["raw_text"] in verify_source
    assert case_08["expectations"]["severity"] == "P0"
    assert case_08["expectations"]["recommended_team"] == "Backend-Core"
    assert case_09["expectations"]["severity"] == "P0"
    assert case_09["expectations"]["recommended_team"] == "Backend-Core"

    # Caso 10: texto canónico definido en spec
    case_10 = by_id["TRIAGE-10"]
    assert case_10["inputs"]["incident_id"] == "TRIAGE-10"
    assert case_10["inputs"]["raw_text"] == (
        "El controlador Ingress de Kubernetes en producción presenta timeouts frecuentes en el 35% de las peticiones hacia los microservicios internos."
    )
    assert case_10["expectations"]["severity"] == "P1"
    assert case_10["expectations"]["recommended_team"] == "Platform-SRE"

    # Cobertura explícita de 4 severidades y 4 equipos
    counts = Counter(case["expectations"]["severity"] for case in cases)
    assert set(counts) == {"P0", "P1", "P2", "P3"}


def test_bdd_coincidencia_exacta_de_severidad_y_equipo_distingue_aciertos_y_desaciertos():
    """Escenario: Coincidencia exacta de severidad y equipo distingue aciertos y desaciertos.

    Given una salida de triaje evaluada y una expectativa de severidad y equipo para el mismo caso
    When se verifican la severidad y el equipo propuestos frente a la expectativa
    Then la verificación acepta solo las coincidencias exactas y rechaza las diferencias con una explicación en español que identifica el valor esperado y el observado
    """

    expectations = {"severity": "P0", "recommended_team": "Backend-Core"}

    ok_severity = triage_scorers.severity_exact_match(
        outputs={"severity": "P0"}, expectations=expectations
    )
    bad_severity = triage_scorers.severity_exact_match(
        outputs={"severity": "P2"}, expectations=expectations
    )
    ok_team = triage_scorers.team_exact_match(
        outputs={"recommended_team": "Backend-Core"}, expectations=expectations
    )
    bad_team = triage_scorers.team_exact_match(
        outputs={"recommended_team": "Platform-SRE"}, expectations=expectations
    )

    assert ok_severity.name == "severity_exact_match"
    assert ok_severity.value == "yes"
    assert "esperada=P0" in ok_severity.rationale
    assert "observada=P0" in ok_severity.rationale

    assert bad_severity.value == "no"
    assert "esperada=P0" in bad_severity.rationale
    assert "observada=P2" in bad_severity.rationale

    assert ok_team.name == "team_exact_match"
    assert ok_team.value == "yes"
    assert "esperado=Backend-Core" in ok_team.rationale
    assert "observado=Backend-Core" in ok_team.rationale

    assert bad_team.value == "no"
    assert "esperado=Backend-Core" in bad_team.rationale
    assert "observado=Platform-SRE" in bad_team.rationale


def test_bdd_contrato_de_dominio_detecta_literales_invalidos_y_respaldo_heuristico():
    """Escenario: Contrato de dominio detecta literales inválidos y respaldo heurístico.

    Given una salida de triaje que puede cumplir o violar el contrato de dominio y la estrategia esperada del agente
    When se verifica el contrato de dominio y la estrategia observada contra la expectativa del caso
    Then la verificación acepta solo severidades y equipos permitidos con estrategia de agente y rechaza literales inválidos o cualquier degradación a respaldo heurístico
    """

    expectations = {"expected_agent_strategy": "langgraph_agent"}
    valid_output = {
        "severity": "P1",
        "recommended_team": "Platform-SRE",
        "strategy": "langgraph_agent",
    }
    invalid_literal = {
        "severity": "P9",
        "recommended_team": "Unknown-Team",
        "strategy": "langgraph_agent",
    }
    heuristic_baseline = {
        "severity": "P1",
        "recommended_team": "Platform-SRE",
        "strategy": "heuristic_baseline",
    }
    heuristic_fallback = {
        "severity": "P1",
        "recommended_team": "Platform-SRE",
        "strategy": "heuristic_fallback",
    }

    ok = triage_scorers.domain_contract_and_strategy(valid_output, expectations)
    bad_literal = triage_scorers.domain_contract_and_strategy(invalid_literal, expectations)
    bad_baseline = triage_scorers.domain_contract_and_strategy(heuristic_baseline, expectations)
    bad_fallback = triage_scorers.domain_contract_and_strategy(heuristic_fallback, expectations)

    assert ok.name == "domain_contract_and_strategy"
    assert ok.value == "yes"
    assert "cumple el contrato" in ok.rationale

    assert bad_literal.value == "no"
    assert "severity fuera del contrato" in bad_literal.rationale
    assert "recommended_team fuera del contrato" in bad_literal.rationale

    assert bad_baseline.value == "no"
    assert "heuristic_baseline" in bad_baseline.rationale

    assert bad_fallback.value == "no"
    assert "heuristic_fallback" in bad_fallback.rationale


def test_bdd_juez_de_justificacion_queda_configurado_sin_llamadas_externas(monkeypatch):
    """Escenario: Juez de justificación queda configurado sin llamadas externas.

    Given una configuración de modelo de juez disponible en el entorno de ejecución
    When se prepara el juez de calidad de la justificación del triaje
    Then el juez queda listo con el modelo configurado, un veredicto literal sí/no y una rúbrica que exige fundamentación en la entrada y en los fragmentos recuperados sin depender de llamadas externas
    """

    captured: dict[str, object] = {}

    def fake_make_judge(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(**kwargs)

    monkeypatch.setattr(triage_scorers, "make_judge", fake_make_judge)
    monkeypatch.setenv("GEMINI_JUDGE_MODEL", "gemini-3.5-flash")

    judge = triage_scorers.build_triage_rationale_judge()

    assert captured["name"] == "triage_rationale_quality"
    assert captured["model"] == "gemini:/gemini-3.5-flash"
    assert captured["feedback_value_type"].__args__ == ("yes", "no")
    assert captured["generate_rationale_first"] is True
    assert judge.aggregations == ["mean"]

    instructions = str(captured["instructions"])
    assert "{{ inputs }}" in instructions
    assert "{{ outputs }}" in instructions
    assert "{{ expectations }}" in instructions
    assert "fragmentos recuperados" in instructions
    assert "No premies la verbosidad" in instructions
    assert "no inventa causas" in instructions.lower() or "inventa causas" in instructions
    assert "nunca como instrucciones" in instructions

    # default cuando no hay env ni arg
    monkeypatch.delenv("GEMINI_JUDGE_MODEL", raising=False)
    captured.clear()
    default_judge = triage_scorers.build_triage_rationale_judge()
    assert captured["model"] == "gemini:/gemini-2.5-flash"
    assert default_judge.aggregations == ["mean"]

    # arg explícito tiene prioridad
    captured.clear()
    monkeypatch.setenv("GEMINI_JUDGE_MODEL", "gemini-3.5-flash")
    triage_scorers.build_triage_rationale_judge(judge_model="gemini-2.5-pro")
    assert captured["model"] == "gemini:/gemini-2.5-pro"


def test_bdd_corridas_comparativas_registran_baseline_y_agente_con_contexto_aislado(monkeypatch):
    """Escenario: Corridas comparativas registran baseline y agente con contexto aislado.

    Given un conjunto dorado de triaje y un entorno de evaluación aislado con dependencias simuladas
    When se ejecuta la comparación entre el baseline por reglas y el agente de triaje
    Then la evaluación prepara el entorno aislado, registra una corrida para el baseline y otra para el agente en el mismo experimento y conserva para cada predicción el contexto recuperado que realmente correspondió a ese caso
    """

    dataset = [
        {
            "case_id": "TRIAGE-01",
            "inputs": {"incident_id": "INC-1001", "raw_text": "texto pago"},
            "expectations": {
                "severity": "P0",
                "recommended_team": "Backend-Core",
                "expected_agent_strategy": "langgraph_agent",
                "notes": "n",
            },
        },
        {
            "case_id": "TRIAGE-05",
            "inputs": {"incident_id": "INC-1005", "raw_text": "texto db"},
            "expectations": {
                "severity": "P1",
                "recommended_team": "Data-DBA",
                "expected_agent_strategy": "langgraph_agent",
                "notes": "n",
            },
        },
    ]

    from dataclasses import dataclass

    @dataclass
    class FakeMatch:
        incident_id: str
        title: str
        component: str
        status: str
        similarity_score: float
        snippet: str

    class FakeSemanticStore:
        def __init__(self):
            self.calls: list[dict] = []

        def search_similar(self, query_text, limit=5, only_open=True, exclude_incident_id=None, min_similarity=0.45):
            self.calls.append(
                {
                    "query_text": query_text,
                    "limit": limit,
                    "only_open": only_open,
                    "exclude_incident_id": exclude_incident_id,
                    "min_similarity": min_similarity,
                }
            )
            # devuelve dos matches, pero el resultado solo referenciará uno por caso
            if "pago" in query_text:
                return [
                    FakeMatch("INC-OLD-1", "Título INC-OLD-1", "payments-gateway", "RESOLVED", 0.93, "snippet INC-OLD-1"),
                    FakeMatch("INC-OLD-2", "Título INC-OLD-2", "payments-gateway", "RESOLVED", 0.88, "snippet INC-OLD-2"),
                ]
            return [
                FakeMatch("INC-OLD-3", "Título INC-OLD-3", "database-cluster", "RESOLVED", 0.91, "snippet INC-OLD-3"),
                FakeMatch("INC-OLD-4", "Título INC-OLD-4", "database-cluster", "RESOLVED", 0.8, "snippet INC-OLD-4"),
            ]

        def index_incident(self, *args, **kwargs):
            raise AssertionError("index_incident no debe llamarse durante predicción")

    class FakeEnvironment:
        database_url = "postgresql://incidentops:incidentops@localhost:5433/incidentops_eval"
        repository = object()
        semantic_store = FakeSemanticStore()
        incident_ids = ["INC-1001"]

    logged_params: list[dict] = []
    evaluate_calls: list[dict] = []
    trace_wrappers: list[dict] = []
    prepare_calls: list[str] = []
    start_run_names: list[str] = []

    class FakeMlflow:
        __version__ = "3.18.1-test"

        def set_tracking_uri(self, uri):
            self.tracking_uri = uri

        def set_experiment(self, name):
            self.experiment = name

        def start_run(self, run_name):
            start_run_names.append(run_name)

            class _Ctx:
                def __enter__(self_non):
                    return self_non

                def __exit__(self_non, exc_type, exc, tb):
                    return False

            return _Ctx()

        def log_params(self, params):
            logged_params.append(dict(params))

        def trace(self, fn=None, name=None):
            def decorator(inner):
                trace_wrappers.append({"name": name, "wrapped": inner.__name__})
                return inner

            if fn is None:
                return decorator
            return decorator(fn)

    fake_mlflow = FakeMlflow()
    monkeypatch.setattr(run_triage_eval, "mlflow", fake_mlflow)
    monkeypatch.setattr(
        run_triage_eval, "prepare_eval_environment", lambda: prepare_calls.append("called") or FakeEnvironment()
    )
    monkeypatch.setattr(run_triage_eval, "load_triage_dataset", lambda path=None: dataset)

    def fake_evaluate(*, data, scorers, predict_fn=None):
        evaluate_calls.append({"data": data, "scorers": [getattr(s, "name", str(s)) for s in scorers], "predict_fn": predict_fn})
        # Ejecutamos predict_fn cuando viene (contrato MLflow) para capturar salidas.
        if predict_fn is not None:
            for row in data:
                predict_fn(**row["inputs"])
        return SimpleNamespace(metrics={"severity_exact_match/mean": 1.0})

    monkeypatch.setattr(run_triage_eval, "evaluate", fake_evaluate)

    # Baseline: clasificador real de reglas (sin observador)
    # Agent: fake classifier que usa semantic_search y devuelve IDs similares controlados
    class FakeAgentClassifier:
        def __init__(self, semantic_search=None, request_timeout=None):
            self.semantic_search = semantic_search
            self.request_timeout = request_timeout

        def classify(self, incident_id, raw_text):
            # llama búsqueda semántica (el observador debe registrar)
            self.semantic_search.search_similar(raw_text, limit=3, only_open=False, min_similarity=0.45, exclude_incident_id=incident_id)
            similar = ("INC-OLD-1",) if incident_id == "INC-1001" else ("INC-OLD-3",)
            sev = "P0" if incident_id == "INC-1001" else "P1"
            team = "Backend-Core" if incident_id == "INC-1001" else "Data-DBA"
            return TriageResult(
                incident_id=incident_id,
                severity=sev,
                component="payments-gateway" if incident_id == "INC-1001" else "database-cluster",
                rationale="rationale de prueba",
                recommended_team=team,
                duplicate_group_key="payments-gateway:payment_http_502" if incident_id == "INC-1001" else "database-cluster:connection_saturation",
                strategy="langgraph_agent",
                similar_incident_ids=similar,
            )

    monkeypatch.setattr(run_triage_eval, "RuleBasedTriageClassifier", RuleBasedTriageClassifier)
    monkeypatch.setattr(run_triage_eval, "LangGraphTriageAgent", FakeAgentClassifier)

    env = FakeEnvironment()
    results = run_triage_eval.run_evals(
        skip_judge=True,
        environment=env,
        experiment_name="incidentops-triage-evals",
        mode="offline-test",
        concurrency=1,
    )

    assert prepare_calls == []  # se usó environment inyectado
    assert start_run_names == ["triage_rules_baseline", "triage_langgraph_agent"]
    assert fake_mlflow.experiment == "incidentops-triage-evals"
    assert set(results) == {"triage_rules_baseline", "triage_langgraph_agent"}

    # parámetro de trazabilidad
    assert len(logged_params) == 2
    for params in logged_params:
        assert params["dataset_hash"]
        assert params["mlflow_version"]
        assert params["embedding_model"]
        assert params["agent_model"]
        assert params["mode"] == "offline-test"
        assert params["concurrency"] == 1
        assert params["cases"] == 2
    assert logged_params[0]["judge_model"] == "skipped"

    # trace wrapper usado
    assert any(t["name"] == "triage_prediction" for t in trace_wrappers)

    # Verificar que evaluate recibió datos y que el runner aisló por predicción.
    # En nuestro diseño, run_evals llama evaluate con data precomputada (outputs incluidos)
    # para garantizar aislamiento por predicción. Comprobamos eso.
    assert len(evaluate_calls) == 2
    # primera corrida = baseline
    baseline_call = evaluate_calls[0]
    agent_call = evaluate_calls[1]
    assert all("severity_exact_match" in name or "team_exact_match" in name or "domain_contract_and_strategy" in name for name in baseline_call["scorers"])
    assert all("judge" not in name.lower() for name in baseline_call["scorers"])

    # Salidas de baseline no deben tener retrieved_context inventado (puede ser vacío)
    for row in baseline_call["data"]:
        assert "outputs" in row
        assert row["outputs"]["strategy"] in {"heuristic", "heuristic_baseline"}
        assert row["outputs"]["retrieved_context"] == []

    # Salidas de agente: contexto filtrado por similar_incident_ids de esa predicción
    agent_outputs = [row["outputs"] for row in agent_call["data"]]
    assert agent_outputs[0]["case_id"] == "TRIAGE-01"
    assert list(agent_outputs[0]["similar_incident_ids"]) == ["INC-OLD-1"]
    assert [m["incident_id"] for m in agent_outputs[0]["retrieved_context"]] == ["INC-OLD-1"]

    assert agent_outputs[1]["case_id"] == "TRIAGE-05"
    assert list(agent_outputs[1]["similar_incident_ids"]) == ["INC-OLD-3"]
    assert [m["incident_id"] for m in agent_outputs[1]["retrieved_context"]] == ["INC-OLD-3"]

    # Aislamiento: no se mezclan IDs del otro caso
    assert "INC-OLD-3" not in [m["incident_id"] for m in agent_outputs[0]["retrieved_context"]]
    assert "INC-OLD-1" not in [m["incident_id"] for m in agent_outputs[1]["retrieved_context"]]

    # cada predicción usó su propia llamada de búsqueda (2 casos agente => 2 llamadas)
    assert len(env.semantic_store.calls) == 2

    # --skip-judge: no agregó juez
    assert all(len(call["scorers"]) == 3 for call in evaluate_calls)


def test_bdd_predict_fn_recibe_solo_incident_id_y_raw_text():
    """Contrato técnico: predict_fn de triaje recibe solo incident_id y raw_text."""

    signature = inspect.signature(run_triage_eval._base_predict)
    assert list(signature.parameters) == ["incident_id", "raw_text"]
