"""Runner comparativo de triaje con MLflow 3 (H006).

Ejecuta dos corridas sobre el mismo golden dataset y el mismo entorno aislado:
- ``triage_rules_baseline`` con ``RuleBasedTriageClassifier``.
- ``triage_langgraph_agent`` con ``LangGraphTriageAgent``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from dataclasses import asdict
from pathlib import Path
from typing import Any

import mlflow
from mlflow.genai import evaluate

from evals.scorers.triage_scorers import (
    build_triage_rationale_judge,
    domain_contract_and_strategy,
    severity_exact_match,
    team_exact_match,
)
from evals.seed_corpus import EvalEnvironment, prepare_eval_environment
from src.adapters.outbound.langgraph_triage_agent import LangGraphTriageAgent
from src.domain.triage_classifier import RuleBasedTriageClassifier

GOLDEN_PATH = Path(__file__).resolve().parent / "datasets" / "triage_golden.json"
DEFAULT_EXPERIMENT = "incidentops-triage-evals"
DEFAULT_TRACKING_URI = "http://localhost:5000"
JUDGE_ENV = "GEMINI_JUDGE_MODEL"
JUDGE_DEFAULT = "gemini-2.5-flash"
RUN_BASELINE = "triage_rules_baseline"
RUN_AGENT = "triage_langgraph_agent"

_ACTIVE_CLASSIFIER: Any | None = None


def load_triage_dataset(path: str | Path | None = None) -> list[dict[str, Any]]:
    """Carga el golden como filas ``inputs``/``expectations`` para MLflow."""

    golden_path = Path(path) if path is not None else GOLDEN_PATH
    raw = json.loads(golden_path.read_text(encoding="utf-8"))
    dataset: list[dict[str, Any]] = []
    for case in raw:
        dataset.append(
            {
                "case_id": case["case_id"],
                "inputs": dict(case["inputs"]),
                "expectations": dict(case["expectations"]),
            }
        )
    return dataset


def compute_dataset_hash(dataset: list[dict[str, Any]]) -> str:
    """Calcula una huella estable del dataset para registrar en la corrida."""

    payload = json.dumps(dataset, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def set_active_classifier(classifier: Any | None) -> None:
    """Inyecta el clasificador que usará ``predict_fn`` durante una corrida."""

    global _ACTIVE_CLASSIFIER
    _ACTIVE_CLASSIFIER = classifier


class ObservedSemanticSearch:
    """Observador eval-only: captura contexto real por predicción."""

    def __init__(self, semantic_search: Any) -> None:
        self._semantic_search = semantic_search
        self._matches: list[dict[str, Any]] = []

    @property
    def matches(self) -> list[dict[str, Any]]:
        return list(self._matches)

    def search_similar(self, *args: Any, **kwargs: Any) -> list[Any]:
        matches = self._semantic_search.search_similar(*args, **kwargs)
        self._matches = [asdict(match) for match in matches]
        return matches

    def index_incident(self, *args: Any, **kwargs: Any) -> Any:
        # El puerto declara indexación; en predicción no se usa, pero se preserva.
        return self._semantic_search.index_incident(*args, **kwargs)

    def retrieved_context_for(self, similar_incident_ids: list[str] | tuple[str, ...]) -> list[dict[str, Any]]:
        allowed = {str(identifier) for identifier in similar_incident_ids}
        return [match for match in self._matches if str(match.get("incident_id")) in allowed]


def _base_predict(incident_id: str, raw_text: str) -> dict[str, Any]:
    """Predicción de exactamente los dos campos de ``inputs``."""

    classifier = _ACTIVE_CLASSIFIER
    if classifier is None:
        raise RuntimeError("No hay clasificador activo para la evaluación")

    result = classifier.classify(incident_id, raw_text)
    observer = getattr(classifier, "semantic_search", None)
    retrieved_context: list[dict[str, Any]] = []
    if isinstance(observer, ObservedSemanticSearch):
        retrieved_context = observer.retrieved_context_for(result.similar_incident_ids)

    output = asdict(result)
    output["retrieved_context"] = retrieved_context
    return output


def make_predict_fn(case_id: str | None = None):
    """Crea un ``predict_fn`` con traza explícita y metadatos de caso."""

    @mlflow.trace(name="triage_prediction")
    def predict_fn(incident_id: str, raw_text: str) -> dict[str, Any]:
        output = _base_predict(incident_id, raw_text)
        if case_id is not None:
            output["case_id"] = case_id
        return output

    return predict_fn


def build_scorers(*, skip_judge: bool = False) -> list[Any]:
    """Devuelve graders deterministas y, opcionalmente, el juez LLM."""

    scorers: list[Any] = [severity_exact_match, team_exact_match, domain_contract_and_strategy]
    if not skip_judge:
        scorers.append(build_triage_rationale_judge())
    return scorers


def _run_params(
    run_name: str,
    case_count: int,
    skip_judge: bool,
    *,
    dataset_hash: str,
    mode: str,
    concurrency: int,
) -> dict[str, Any]:
    params: dict[str, Any] = {
        "run_kind": run_name,
        "dataset": "triage_golden",
        "cases": case_count,
        "dataset_hash": dataset_hash,
        "agent_model": os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite",
        "embedding_model": os.getenv("GEMINI_EMBEDDING_MODEL") or "gemini-embedding-001",
        "mlflow_version": mlflow.__version__,
        "mode": mode,
        "concurrency": concurrency,
        "grader_mode": "deterministic_only" if skip_judge else "deterministic_and_judge",
    }
    if not skip_judge:
        params["judge_model"] = os.getenv(JUDGE_ENV) or JUDGE_DEFAULT
    else:
        params["judge_model"] = "skipped"
    return params


def _build_baseline_classifier(environment: EvalEnvironment) -> Any:
    # El baseline no usa búsqueda semántica ni contexto recuperado.
    return RuleBasedTriageClassifier(strategy="heuristic_baseline")


def _build_agent_classifier(environment: EvalEnvironment, *, observer: ObservedSemanticSearch) -> Any:
    # El timeout por defecto del agente se mantiene (10s) para no ocultar degradaciones.
    return LangGraphTriageAgent(semantic_search=observer, request_timeout=10.0)


def _make_row_predictor(factory: Any, case_id: str):
    def predictor(incident_id: str, raw_text: str) -> dict[str, Any]:
        classifier = factory()
        set_active_classifier(classifier)
        try:
            return make_predict_fn(case_id)(incident_id=incident_id, raw_text=raw_text)
        finally:
            set_active_classifier(None)

    return predictor


def run_evals(
    *,
    skip_judge: bool = False,
    environment: EvalEnvironment | None = None,
    experiment_name: str = DEFAULT_EXPERIMENT,
    tracking_uri: str | None = None,
    dataset_path: str | Path | None = None,
    mode: str = "live",
    concurrency: int = 1,
) -> dict[str, dict[str, Any]]:
    """Prepara el entorno aislado y ejecuta las dos corridas comparables."""

    os.environ.setdefault("MLFLOW_GENAI_EVAL_MAX_WORKERS", str(concurrency))
    mlflow.set_tracking_uri(
        tracking_uri or os.getenv("MLFLOW_TRACKING_URI", DEFAULT_TRACKING_URI)
    )
    mlflow.set_experiment(experiment_name)

    eval_environment = environment or prepare_eval_environment()
    dataset = load_triage_dataset(dataset_path)
    dataset_hash = compute_dataset_hash(dataset)
    scorers = build_scorers(skip_judge=skip_judge)

    run_specs = {
        RUN_BASELINE: lambda: _build_baseline_classifier(eval_environment),
        RUN_AGENT: lambda: _build_agent_classifier(
            eval_environment,
            observer=ObservedSemanticSearch(eval_environment.semantic_store),
        ),
    }

    results: dict[str, dict[str, Any]] = {}
    for run_name, factory in run_specs.items():
        with mlflow.start_run(run_name=run_name):
            params = _run_params(
                run_name,
                len(dataset),
                skip_judge,
                dataset_hash=dataset_hash,
                mode=mode,
                concurrency=concurrency,
            )
            mlflow.log_params(params)
            # Un clasificador/observador por predicción evita mezcla de contexto.
            per_row_dataset = []
            per_row_predict_fns = []
            for row in dataset:
                case_id = row["case_id"]
                per_row_dataset.append(
                    {"inputs": dict(row["inputs"]), "expectations": dict(row["expectations"])}
                )
                per_row_predict_fns.append(_make_row_predictor(factory, case_id))

            # mlflow.genai.evaluate acepta un predict_fn; ejecutamos por fila para
            # garantizar aislamiento estricto (observador/agente por predicción).
            # Agrupamos resultados manualmente en una sola corrida.
            all_outputs: list[dict[str, Any]] = []
            for row, predictor in zip(per_row_dataset, per_row_predict_fns, strict=False):
                output = predictor(**row["inputs"])
                all_outputs.append(
                    {
                        "inputs": row["inputs"],
                        "expectations": row["expectations"],
                        "outputs": output,
                    }
                )
            evaluation = evaluate(data=all_outputs, scorers=scorers)
        results[run_name] = dict(getattr(evaluation, "metrics", {}) or {})

    _print_summary(results)
    return results


def _print_summary(results: dict[str, dict[str, Any]]) -> None:
    print("\nResumen comparativo de métricas */mean:")
    metric_names = sorted(
        {
            metric
            for metrics in results.values()
            for metric in metrics
            if metric.endswith("/mean")
        }
    )
    if not metric_names:
        print("- La evaluación no devolvió métricas agregadas.")
        return
    for metric in metric_names:
        values = ", ".join(
            f"{run_name}={metrics.get(metric)}" for run_name, metrics in results.items()
        )
        print(f"- {metric}: {values}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Compara RuleBasedTriageClassifier vs LangGraphTriageAgent"
    )
    parser.add_argument(
        "--skip-judge",
        action="store_true",
        help="Ejecuta solo los graders deterministas (sin LLM-as-a-Judge)",
    )
    args = parser.parse_args(argv)

    # --skip-judge omite únicamente el juez; el agente y la siembra siguen
    # requiriendo servicios y credenciales reales. Las pruebas usan dobles.
    if not args.skip_judge:
        _require_live_judge_config()

    run_evals(skip_judge=args.skip_judge)


def _require_live_judge_config() -> None:
    if not (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")):
        raise ValueError(
            "Falta GEMINI_API_KEY/GOOGLE_API_KEY para ejecutar el juez en modo real. "
            "Use --skip-judge para omitir el juez sin simular resultados."
        )


if __name__ == "__main__":
    main()
