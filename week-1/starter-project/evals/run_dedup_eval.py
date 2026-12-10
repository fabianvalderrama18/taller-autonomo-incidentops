"""Runner comparativo de deduplicación con MLflow 3 (Semana 4).

Ejecuta dos corridas sobre el mismo golden dataset y corpus aislado:
- ``dedup_heuristic_baseline`` con ``HeuristicDuplicateDetector``.
- ``dedup_langgraph_agent`` con ``LangGraphDuplicateDetector``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from typing import Any

import mlflow
from mlflow.genai import evaluate

from evals.scorers.dedup_scorers import (
    build_dedup_rationale_judge,
    duplicate_decision_exact,
    short_circuit_strategy,
)
from evals.seed_corpus import (
    EvalEnvironment,
    map_eval_strategy,
    normalize_eval_duplicate_group_key,
    prepare_eval_environment,
)
from src.adapters.outbound.langgraph_duplicate_detector import (
    HeuristicDuplicateDetector,
    LangGraphDuplicateDetector,
)

GOLDEN_PATH = Path(__file__).resolve().parent / "datasets" / "dedup_golden.json"
DEFAULT_EXPERIMENT = "incidentops-dedup-evals"
DEFAULT_TRACKING_URI = "http://localhost:5000"
JUDGE_ENV = "GEMINI_JUDGE_MODEL"
JUDGE_DEFAULT = "gemini-2.5-flash"
RUN_HEURISTIC = "dedup_heuristic_baseline"
RUN_LANGGRAPH = "dedup_langgraph_agent"

_ACTIVE_DETECTOR: Any | None = None


def load_dedup_dataset(path: str | Path | None = None) -> list[dict[str, Any]]:
    """Carga el golden como filas ``inputs``/``expectations`` para MLflow."""

    golden_path = Path(path) if path is not None else GOLDEN_PATH
    raw = json.loads(golden_path.read_text(encoding="utf-8"))
    dataset: list[dict[str, Any]] = []
    for case in raw:
        dataset.append(
            {
                "inputs": dict(case["inputs"]),
                "expectations": dict(case["expectations"]),
            }
        )
    return dataset


def set_active_detector(detector: Any | None) -> None:
    """Inyecta el detector que usará ``predict_fn`` durante una corrida."""

    global _ACTIVE_DETECTOR
    _ACTIVE_DETECTOR = detector


def predict_fn(
    incident_id: str,
    title: str,
    raw_text: str,
    duplicate_group_key: str,
) -> dict[str, Any]:
    """Predicción de exactamente los cuatro campos de ``inputs``.

    MLflow 3 desempaqueta la columna ``inputs`` como argumentos con nombre; por
    eso esta función no acepta un diccionario ni parámetros adicionales.
    """

    detector = _ACTIVE_DETECTOR
    if detector is None:
        raise RuntimeError("No hay detector activo para la evaluación")

    normalized_key = normalize_eval_duplicate_group_key(duplicate_group_key)
    result = detector.detect_open_duplicates(
        incident_id,
        title,
        raw_text,
        normalized_key,
    )
    raw_strategy = str(result.strategy)
    return {
        "incident_id": incident_id,
        "duplicate_group_key": normalized_key,
        "is_duplicate": bool(result.is_duplicate),
        "duplicate_of": sorted(result.duplicate_of),
        "candidate_ids": list(result.candidate_ids),
        # Diferencia solo de evals: producción conserva semantic_llm_verified.
        "strategy": map_eval_strategy(raw_strategy),
        "raw_strategy": raw_strategy,
        "rationale": result.rationale,
    }


def build_scorers(*, skip_judge: bool = False) -> list[Any]:
    """Devuelve graders deterministas y, opcionalmente, el juez LLM."""

    scorers: list[Any] = [duplicate_decision_exact, short_circuit_strategy]
    if not skip_judge:
        scorers.append(build_dedup_rationale_judge())
    return scorers


def _run_params(run_name: str, case_count: int, skip_judge: bool) -> dict[str, Any]:
    params: dict[str, Any] = {
        "detector": run_name,
        "dataset": "dedup_golden",
        "cases": case_count,
        "agent_model": os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite",
        "embedding_model": os.getenv("GEMINI_EMBEDDING_MODEL") or "gemini-embedding-001",
        "mlflow_version": mlflow.__version__,
        "eval_payment_key": "payments-gateway:http-502-outage",
        "strategy_mapping": "semantic_llm_verified->langgraph_semantic_agent",
        "grader_mode": "deterministic_only" if skip_judge else "deterministic_and_judge",
    }
    if not skip_judge:
        params["judge"] = os.getenv(JUDGE_ENV) or JUDGE_DEFAULT
    return params


def run_evals(
    *,
    skip_judge: bool = False,
    environment: EvalEnvironment | None = None,
    experiment_name: str = DEFAULT_EXPERIMENT,
    tracking_uri: str | None = None,
    dataset_path: str | Path | None = None,
) -> dict[str, dict[str, Any]]:
    """Prepara el entorno aislado y ejecuta las dos corridas comparables."""

    os.environ.setdefault("MLFLOW_GENAI_EVAL_MAX_WORKERS", "1")
    mlflow.set_tracking_uri(
        tracking_uri or os.getenv("MLFLOW_TRACKING_URI", DEFAULT_TRACKING_URI)
    )
    mlflow.set_experiment(experiment_name)

    eval_environment = environment or prepare_eval_environment()
    dataset = load_dedup_dataset(dataset_path)
    scorers = build_scorers(skip_judge=skip_judge)

    detectors = {
        RUN_HEURISTIC: HeuristicDuplicateDetector(eval_environment.repository),
        RUN_LANGGRAPH: LangGraphDuplicateDetector(
            eval_environment.repository,
            eval_environment.semantic_store,
        ),
    }

    results: dict[str, dict[str, Any]] = {}
    for run_name, detector in detectors.items():
        set_active_detector(detector)
        try:
            with mlflow.start_run(run_name=run_name):
                params = _run_params(run_name, len(dataset), skip_judge)
                params["dataset_sha256"] = hashlib.sha256(
                    json.dumps(dataset, ensure_ascii=False, sort_keys=True).encode()
                ).hexdigest()
                mlflow.log_params(params)
                evaluation = evaluate(
                    data=dataset,
                    scorers=scorers,
                    predict_fn=mlflow.trace(predict_fn, name="dedup_prediction"),
                )
            results[run_name] = dict(getattr(evaluation, "metrics", {}) or {})
        finally:
            set_active_detector(None)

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
            f"{run_name}={metrics.get(metric)}"
            for run_name, metrics in results.items()
        )
        print(f"- {metric}: {values}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Compara HeuristicDuplicateDetector vs LangGraphDuplicateDetector"
    )
    parser.add_argument(
        "--skip-judge",
        action="store_true",
        help="Ejecuta solo los graders deterministas (sin LLM-as-a-Judge)",
    )
    args = parser.parse_args(argv)
    run_evals(skip_judge=args.skip_judge)


if __name__ == "__main__":
    main()
