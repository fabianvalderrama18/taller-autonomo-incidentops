"""Inspector Markdown de experimentos de deduplicación y triaje en MLflow 3.

La recolección depende de MLflow; el render es una función pura que puede
probarse offline sin servidor ni credenciales.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

import mlflow

DEFAULT_EXPERIMENT = "incidentops-dedup-evals"
DEFAULT_TRACKING_URI = "http://localhost:5000"
EXPECTATION_NAMES = frozenset(
    {
        "is_duplicate",
        "duplicate_of",
        "expected_agent_strategy",
        "notes",
        "severity",
        "recommended_team",
    }
)


def _as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (ValueError, TypeError):
            return {}
    return dict(value) if isinstance(value, dict) else {}


def _format_value(value: Any) -> str:
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    if value is None:
        return "—"
    return str(value)


def _extract_trace(trace: Any) -> dict[str, Any]:
    """Normaliza una traza de MLflow a un diccionario testeable."""

    request = _as_dict(getattr(trace.data, "request", None))
    response = _as_dict(getattr(trace.data, "response", None))
    assessments = list(getattr(trace.info, "assessments", []) or [])

    expectations: dict[str, Any] = {}
    feedbacks: list[dict[str, Any]] = []
    for assessment in assessments:
        name = str(getattr(assessment, "name", "") or "")
        value = getattr(assessment, "value", None)
        if value is None:
            # Compatibilidad: algunos objetos exponen la expectativa en .expectation.
            value = getattr(assessment, "expectation", None)
        if name in EXPECTATION_NAMES:
            expectations[name] = value
        elif name:
            feedbacks.append(
                {
                    "name": name,
                    "value": value,
                    "rationale": getattr(assessment, "rationale", None),
                    "error": getattr(getattr(assessment, "error", None), "error_message", None),
                }
            )

    incident_id = (
        request.get("incident_id")
        or response.get("incident_id")
        or "sin-incident-id"
    )
    return {
        "incident_id": str(incident_id),
        "inputs": request,
        "outputs": response,
        "rationale": response.get("rationale"),
        "expectations": expectations,
        "feedbacks": feedbacks,
    }


def _latest_runs(experiment_id: str, run_name: str | None = None) -> list[Any]:
    filter_string = ""
    if run_name:
        escaped = run_name.replace("\\", "\\\\").replace("'", "\\'")
        filter_string = f"tags.mlflow.runName = '{escaped}'"

    runs = mlflow.search_runs(
        experiment_ids=[experiment_id],
        filter_string=filter_string,
        order_by=["attributes.start_time DESC"],
        output_format="list",
    )

    latest: dict[str, Any] = {}
    for run in runs:
        name = getattr(run.info, "run_name", None) or run.info.run_id
        latest.setdefault(name, run)
    return [latest[name] for name in sorted(latest)]


def collect_experiment_data(
    experiment_name: str = DEFAULT_EXPERIMENT,
    *,
    run_name: str | None = None,
    tracking_uri: str | None = None,
) -> dict[str, Any]:
    """Recoge la última corrida por nombre, sus métricas y sus trazas."""

    mlflow.set_tracking_uri(
        tracking_uri or os.getenv("MLFLOW_TRACKING_URI", DEFAULT_TRACKING_URI)
    )
    experiment = mlflow.get_experiment_by_name(experiment_name)
    if experiment is None:
        raise ValueError(f"El experimento '{experiment_name}' no existe")

    runs: list[dict[str, Any]] = []
    traces_by_run: dict[str, list[dict[str, Any]]] = {}
    for run in _latest_runs(experiment.experiment_id, run_name):
        current_name = getattr(run.info, "run_name", None) or run.info.run_id
        runs.append(
            {
                "run_name": current_name,
                "run_id": run.info.run_id,
                "metrics": dict(getattr(run.data, "metrics", {}) or {}),
            }
        )
        traces = mlflow.search_traces(
            locations=[experiment.experiment_id],
            run_id=run.info.run_id,
            return_type="list",
        )
        traces_by_run[current_name] = [_extract_trace(trace) for trace in traces]

    return {
        "experiment": experiment_name,
        "runs": runs,
        "traces_by_run": traces_by_run,
    }


def render_experiment_markdown(
    experiment_name: str,
    runs: list[dict[str, Any]],
    traces_by_run: dict[str, list[dict[str, Any]]],
) -> str:
    """Renderiza tabla comparativa y detalle caso por caso, sin MLflow."""

    lines = [f"# Evaluación `{experiment_name}`", ""]
    lines.extend(["## Métricas comparativas", ""])

    metric_names = sorted(
        {
            metric
            for run in runs
            for metric in run.get("metrics", {})
            if metric.endswith("/mean")
        }
    )
    if runs and metric_names:
        header = "| Métrica | " + " | ".join(
            str(run.get("run_name", "run")) for run in runs
        ) + " |"
        separator = "|---|" + "|".join("---" for _ in runs) + "|"
        lines.extend([header, separator])
        for metric in metric_names:
            values = [
                _format_value(run.get("metrics", {}).get(metric, "—"))
                for run in runs
            ]
            lines.append(
                f"| `{metric}` | " + " | ".join(values) + " |"
            )
    else:
        lines.append("Sin métricas */mean registradas.")
    lines.append("")

    lines.extend(["## Detalle por caso", ""])
    if not runs:
        lines.append("Sin corridas registradas.")
        return "\n".join(lines)

    for run in runs:
        current_name = str(run.get("run_name", "run"))
        lines.extend([f"### `{current_name}`", ""])
        traces = sorted(
            traces_by_run.get(current_name, []),
            key=lambda trace: str(trace.get("incident_id", "")),
        )
        if not traces:
            lines.extend(["Sin trazas registradas.", ""])
            continue

        for trace in traces:
            incident_id = trace.get("incident_id", "sin-incident-id")
            lines.extend([f"#### `{incident_id}`", ""])
            lines.extend([
                "**Salida estructurada**:", "", "```json",
                json.dumps(trace.get("outputs", {}), ensure_ascii=False, indent=2),
                "```", "",
            ])
            lines.append(
                "- **Expectativas**: "
                + f"`{_format_value(trace.get('expectations', {}))}`"
            )
            lines.append(
                "- **Rationale del sistema**: "
                + f"{_format_value(trace.get('rationale'))}"
            )
            feedbacks = trace.get("feedbacks", [])
            if feedbacks:
                lines.append("- **Feedback**:")
                for feedback in feedbacks:
                    lines.append(
                        "  - "
                        f"`{feedback.get('name')}`: "
                        f"`{_format_value(feedback.get('value'))}` — "
                        f"{_format_value(feedback.get('rationale'))}"
                        + (f" **Error**: {feedback['error']}" if feedback.get("error") else "")
                    )
            else:
                lines.append("- **Feedback**: sin assessments de scorers.")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Inspecciona corridas de deduplicación y exporta Markdown"
    )
    parser.add_argument("--experiment", default=DEFAULT_EXPERIMENT)
    parser.add_argument("--run-name", default=None)
    parser.add_argument(
        "--tracking-uri",
        default=os.getenv("MLFLOW_TRACKING_URI", DEFAULT_TRACKING_URI),
    )
    parser.add_argument("--output", default=None)
    args = parser.parse_args(argv)

    data = collect_experiment_data(
        args.experiment,
        run_name=args.run_name,
        tracking_uri=args.tracking_uri,
    )
    markdown = render_experiment_markdown(
        data["experiment"],
        data["runs"],
        data["traces_by_run"],
    )
    if args.output:
        Path(args.output).write_text(markdown, encoding="utf-8")
        print(f"Reporte escrito en {args.output}")
    else:
        print(markdown)


if __name__ == "__main__":
    main()
