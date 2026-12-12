"""Observabilidad opt-in para trazas MLflow (solo adaptadores outbound).

La importación de ``mlflow`` es perezosa y ocurre únicamente cuando
``MLFLOW_TRACING_ENABLED`` está activo. Con el flag apagado (default) este
módulo no importa MLflow ni realiza llamadas de red.
"""

from __future__ import annotations

import logging
import os
import threading
from typing import Any

logger = logging.getLogger(__name__)

_TRUE_VALUES = {"1", "true", "yes", "on"}
_FALSE_VALUES = {"0", "false", "no", "off", ""}

_lock = threading.Lock()
_autolog_configured = False


def _parse_bool(value: str | None) -> bool:
    normalized = (value or "").strip().lower()
    if normalized in _TRUE_VALUES:
        return True
    if normalized in _FALSE_VALUES:
        return False
    return False


def is_mlflow_tracing_enabled() -> bool:
    """Devuelve True solo cuando el flag opt-in está explícitamente activo."""

    return _parse_bool(os.getenv("MLFLOW_TRACING_ENABLED"))


def configure_mlflow_tracing(
    tracking_uri: str | None = None,
    experiment_name: str | None = None,
) -> None:
    """Configura tracing MLflow de forma idempotente y segura.

    - No-op cuando ``MLFLOW_TRACING_ENABLED`` está apagado.
    - Solo aplica ``tracking_uri``/``experiment_name`` cuando se pasan
      explícitamente como valores no vacíos; nunca resetea configuración previa
      en llamadas sin argumentos.
    - Activa ``mlflow.langchain.autolog`` una sola vez por proceso.
    - Cualquier error se registra y se silencia para no afectar el servicio.
    """

    global _autolog_configured
    if not is_mlflow_tracing_enabled():
        return

    try:
        import mlflow  # pylint: disable=import-outside-toplevel
    except Exception:
        logger.warning("MLflow tracing habilitado pero mlflow no está disponible")
        return

    try:
        with _lock:
            if tracking_uri:
                mlflow.set_tracking_uri(tracking_uri)
            if experiment_name:
                mlflow.set_experiment(experiment_name)
            if not _autolog_configured:
                mlflow.langchain.autolog(log_traces=True, silent=True)
                _autolog_configured = True
    except Exception:
        logger.warning("No se pudo configurar MLflow tracing; se continúa sin trazas")


def record_trace_attributes(attributes: dict[str, Any]) -> None:
    """Adjunta atributos al span activo si existe; seguro ante cualquier fallo.

    No-op cuando tracing está apagado, no hay span activo, o MLflow falla.
    Nunca propaga excepciones.
    """

    if not is_mlflow_tracing_enabled():
        return
    try:
        import mlflow  # pylint: disable=import-outside-toplevel
    except Exception:
        return

    try:
        get_span = getattr(mlflow, "get_current_active_span", None)
        if get_span is None:
            return
        span = get_span()
        if span is None:
            return
        set_attributes = getattr(span, "set_attributes", None)
        if callable(set_attributes):
            serializable = {str(k): v for k, v in (attributes or {}).items()}
            set_attributes(serializable)
    except Exception:
        logger.debug("No se pudieron registrar atributos de traza MLflow", exc_info=True)
        return
