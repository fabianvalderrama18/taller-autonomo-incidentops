"""Detección de duplicados con LangGraph y respaldo determinista (ADR-007)."""

import json
import os
from dataclasses import asdict
from typing import Any, TypedDict

from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from src.application.ports import IncidentRepositoryPort, IncidentSemanticSearchPort
from src.adapters.outbound.observability import configure_mlflow_tracing
from src.domain.models import DuplicateDetectionResult, Incident, SimilarIncidentMatch

DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_REQUEST_TIMEOUT = 10.0
MIN_SIMILARITY = 0.50
CANDIDATE_LIMIT = 5
STRATEGY_HEURISTIC = "heuristic_duplicate_key"
STRATEGY_FALLBACK = "heuristic_fallback"
STRATEGY_SHORT_CIRCUIT = "semantic_short_circuit"
STRATEGY_SEMANTIC = "semantic_llm_verified"

NODE_RETRIEVE = "retrieve_candidates"
NODE_VERIFY = "verify_duplicates"
NODE_FALLBACK = "fallback_heuristic"


class DuplicateVerdict(BaseModel):
    """Salida estructurada del modelo; vive solo en el adaptador outbound."""

    duplicate_ids: list[str] = Field(
        default_factory=list,
        description="Identificadores de candidatos con la misma falla o causa raíz probable.",
    )
    rationale: str = Field(
        default="",
        description="Explicación breve en español de por qué se aceptan o descartan los candidatos.",
    )


class DuplicateDetectionState(TypedDict):
    """Estado del grafo: la entrada, los candidatos y el resultado final opcional."""

    incident_id: str
    title: str
    raw_text: str
    duplicate_group_key: str
    candidates: list[SimilarIncidentMatch]
    error: str | None
    result: DuplicateDetectionResult | None


def route_after_retrieval(state: DuplicateDetectionState) -> str:
    """Enruta tras la recuperación: error al fallback, sin candidatos a END, con candidatos a verificación."""
    if state["error"] is not None:
        return NODE_FALLBACK
    if state["result"] is not None:
        return END
    if len(state["candidates"]) == 0:
        return END
    return NODE_VERIFY


class HeuristicDuplicateDetector:
    """Fallback determinista: solo la clave canónica ya usada por el repositorio."""

    def __init__(self, repository: IncidentRepositoryPort) -> None:
        self.repository = repository

    def detect_open_duplicates(
        self,
        incident_id: str,
        title: str,
        raw_text: str,
        duplicate_group_key: str,
    ) -> DuplicateDetectionResult:
        """Busca incidentes abiertos por clave canónica, sin inferencia ni texto."""
        found: list[Incident] = self.repository.find_open_duplicates(
            duplicate_group_key, exclude_incident_id=incident_id
        )
        duplicate_ids = [incident.incident_id for incident in found]
        rationale = (
            f"Clave canónica '{duplicate_group_key}' compartida con {len(duplicate_ids)} "
            "incidente(s) abierto(s)."
            if duplicate_ids
            else f"Sin incidentes abiertos para la clave canónica '{duplicate_group_key}'."
        )
        return DuplicateDetectionResult(
            is_duplicate=bool(duplicate_ids),
            duplicate_of=duplicate_ids,
            strategy=STRATEGY_HEURISTIC,
            rationale=rationale,
            candidate_ids=list(duplicate_ids),
        )


class LangGraphDuplicateDetector:
    """Grafo de verificación semántica con respaldo determinista ante cualquier fallo."""

    def __init__(
        self,
        repository: IncidentRepositoryPort,
        semantic_search: IncidentSemanticSearchPort,
        *,
        model: str | None = None,
        verifier: Any | None = None,
        heuristic: HeuristicDuplicateDetector | None = None,
        request_timeout: float = DEFAULT_REQUEST_TIMEOUT,
    ) -> None:
        configure_mlflow_tracing()
        self.semantic_search = semantic_search
        self.model = model or os.getenv("GEMINI_MODEL") or DEFAULT_MODEL
        self.request_timeout = request_timeout
        self._verifier = verifier
        self.heuristic = heuristic or HeuristicDuplicateDetector(repository)
        self.graph = self._build_graph()

    def _build_graph(self):
        graph = StateGraph(DuplicateDetectionState)
        graph.add_node(NODE_RETRIEVE, self.retrieve_candidates)
        graph.add_node(NODE_VERIFY, self.verify_duplicates)
        graph.add_node(NODE_FALLBACK, self.fallback_heuristic)
        graph.add_edge(START, NODE_RETRIEVE)
        graph.add_conditional_edges(
            NODE_RETRIEVE,
            route_after_retrieval,
            {
                NODE_VERIFY: NODE_VERIFY,
                NODE_FALLBACK: NODE_FALLBACK,
                END: END,
            },
        )
        graph.add_edge(NODE_VERIFY, END)
        graph.add_edge(NODE_FALLBACK, END)
        return graph.compile()

    def detect_open_duplicates(
        self,
        incident_id: str,
        title: str,
        raw_text: str,
        duplicate_group_key: str,
    ) -> DuplicateDetectionResult:
        """Ejecuta el grafo y devuelve siempre un resultado explicable."""
        initial: DuplicateDetectionState = {
            "incident_id": incident_id,
            "title": title,
            "raw_text": raw_text,
            "duplicate_group_key": duplicate_group_key,
            "candidates": [],
            "error": None,
            "result": None,
        }
        final = self.graph.invoke(initial)
        result = final["result"]
        if result is None:
            raise RuntimeError("El grafo terminó sin producir un resultado de duplicados")
        return result

    def retrieve_candidates(self, state: DuplicateDetectionState) -> dict[str, Any]:
        """Recupera hasta cinco incidentes abiertos similares, excluyendo el nuevo."""
        try:
            candidates = self.semantic_search.search_similar(
                f"{state['title']}\n{state['raw_text']}",
                limit=CANDIDATE_LIMIT,
                only_open=True,
                exclude_incident_id=state["incident_id"],
                min_similarity=MIN_SIMILARITY,
            )
        except Exception as exc:
            return {"candidates": [], "error": f"Error en búsqueda semántica: {exc}", "result": None}

        if not candidates:
            return {
                "candidates": [],
                "error": None,
                "result": DuplicateDetectionResult(
                    is_duplicate=False,
                    duplicate_of=[],
                    strategy=STRATEGY_SHORT_CIRCUIT,
                    rationale="Sin candidatos semánticos abiertos: no se invocó al modelo.",
                    candidate_ids=[],
                ),
            }
        return {"candidates": candidates, "error": None, "result": None}

    def _build_verifier(self) -> Any:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY es obligatoria para verificar duplicados con Gemini")
        model = ChatGoogleGenerativeAI(
            model=self.model,
            api_key=api_key,
            temperature=0,
            request_timeout=self.request_timeout,
        )
        return model.with_structured_output(DuplicateVerdict)

    def _prompt(self, state: DuplicateDetectionState) -> str:
        candidates = [asdict(candidate) for candidate in state["candidates"]]
        return (
            "Decide cuáles incidentes abiertos son duplicados reales del nuevo incidente. "
            "Solo acepta candidatos con la misma falla o causa raíz probable; rechaza falsos "
            "positivos que solo compartan componente. Devuelve únicamente identificadores "
            "presentes en la lista de candidatos y explica el criterio en español.\n\n"
            f"Nuevo incidente: {state['incident_id']}\n"
            f"Título: {state['title']}\n"
            f"Reporte: {state['raw_text']}\n"
            f"Candidatos: {json.dumps(candidates, ensure_ascii=False)}"
        )

    def verify_duplicates(self, state: DuplicateDetectionState) -> dict[str, Any]:
        """Pide al modelo un veredicto estructurado; ante fallo ejecuta el fallback."""
        try:
            verifier = self._verifier or self._build_verifier()
            verdict = verifier.invoke(self._prompt(state))
        except Exception as exc:
            # El único enrutador condicional está tras la recuperación; se reutiliza
            # el nodo de fallback sin añadir un segundo enrutador al grafo.
            return self.fallback_heuristic({**state, "error": f"Fallo de verificación: {exc}"})

        known_ids = {candidate.incident_id for candidate in state["candidates"]}
        accepted = list(dict.fromkeys(id_ for id_ in verdict.duplicate_ids if id_ in known_ids))
        rationale = verdict.rationale.strip() or "El modelo no aportó una justificación."
        return {
            "error": None,
            "result": DuplicateDetectionResult(
                is_duplicate=bool(accepted),
                duplicate_of=accepted,
                strategy=STRATEGY_SEMANTIC,
                rationale=rationale,
                candidate_ids=[candidate.incident_id for candidate in state["candidates"]],
            ),
        }

    def fallback_heuristic(self, state: DuplicateDetectionState) -> dict[str, Any]:
        """Delega en el detector determinista y marca la estrategia de respaldo."""
        result = self.heuristic.detect_open_duplicates(
            state["incident_id"],
            state["title"],
            state["raw_text"],
            state["duplicate_group_key"],
        )
        return {
            "error": None,
            "result": DuplicateDetectionResult(
                is_duplicate=result.is_duplicate,
                duplicate_of=result.duplicate_of,
                strategy=STRATEGY_FALLBACK,
                rationale=result.rationale,
                candidate_ids=result.candidate_ids,
            ),
        }
