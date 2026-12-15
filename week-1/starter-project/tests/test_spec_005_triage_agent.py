"""Aceptación H005: inferencia y memoria mediante dobles sin red ni Docker."""

import json
import time
from dataclasses import asdict, replace
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner
from mcp.server.mcpserver.exceptions import ToolError

from src.adapters.inbound import cli, mcp_server
from src.adapters.inbound.api import app as http
from src.adapters.outbound import factory
from src.adapters.outbound.langgraph_triage_agent import (
    LangGraphTriageAgent,
    TriageProposal,
)
from src.adapters.outbound.sqlite_repository import SQLiteIncidentRepository
from src.application.services import IncidentService, ValidationError
from src.domain.models import SimilarIncidentMatch
from src.domain.triage_rules import classify_incident_report

REPORT = "Los clientes no logran completar compras con tarjeta; toda la facturación está caída."
PAYLOAD = dict(
    severity="P0",
    component="payments-gateway",
    recommended_team="Backend-Core",
    duplicate_group_key="payments-gateway:checkout_unavailable",
    rationale="Caída total de cobros.",
)


class FakeModel:
    def __init__(self, output=None, error=None):
        self.output = output if output is not None else TriageProposal(**PAYLOAD)
        self.error = error
        self.prompts = []

    def invoke(self, prompt):
        self.prompts.append(prompt)
        if self.error:
            raise self.error
        return self.output


class MemorySearch:
    def __init__(self, matches=(), error=None):
        self.matches = list(matches)
        self.error = error
        self.calls = []

    def search_similar(self, text, **kwargs):
        self.calls.append((text, kwargs))
        if self.error:
            raise self.error
        return self.matches

    def index_incident(self, *args):
        pass


def match(identifier="HIST-1", status="RESOLVED", score=0.9):
    return SimilarIncidentMatch(
        identifier, "Caída pagos", "payments-gateway", status, score, "Sin cobros"
    )


def service(model=None, store=None):
    repo = SQLiteIncidentRepository(":memory:")
    agent = LangGraphTriageAgent(store, model=model or FakeModel())
    return IncidentService(repo, triage_classifier=agent)


def test_bdd_reporte_parafraseado_de_caida_de_cobros():
    """Given facturación caída sin códigos / When triaje / Then P0, pagos, Backend-Core y agente."""
    result = service().triage_incident("NEW", REPORT)
    assert (
        result.severity,
        result.component,
        result.recommended_team,
        result.strategy,
    ) == ("P0", "payments-gateway", "Backend-Core", "langgraph_agent")


def test_bdd_referencias_historicas_recuperadas():
    """Given antecedentes abiertos y resueltos / When triaje / Then hasta tres referencias del historial."""
    result = service(
        store=MemorySearch(
            [match(), match("HIST-2", "OPEN"), match("HIST-3"), match("HIST-4")]
        )
    ).triage_incident("NEW", REPORT)
    assert result.similar_incident_ids == ("HIST-1", "HIST-2", "HIST-3")


@pytest.mark.parametrize("failure", ["sin_clave", "error", "timeout"])
def test_bdd_continuidad_ante_indisponibilidad_de_inferencia(failure, monkeypatch):
    """Given error, timeout o falta de clave / When triaje / Then reglas y respaldo determinista."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    model = (
        None
        if failure == "sin_clave"
        else FakeModel(
            error=(TimeoutError() if failure == "timeout" else RuntimeError())
        )
    )
    result = LangGraphTriageAgent(model=model).classify("NEW", REPORT)
    expected = replace(
        classify_incident_report("NEW", REPORT), strategy="heuristic_fallback"
    )
    assert result == expected


@pytest.mark.parametrize(
    "field,value",
    [("incident_id", ""), ("incident_id", "  "), ("raw_text", ""), ("raw_text", "  ")],
)
def test_bdd_rechazo_de_entradas_vacias(field, value):
    """Given ID o reporte vacío / When triaje o registro / Then rechazo sin clasificar ni guardar."""
    model = FakeModel()
    subject = service(model)
    args = dict(incident_id="NEW", raw_text=REPORT)
    args[field] = value
    with pytest.raises(ValidationError):
        subject.triage_incident(**args)
    with pytest.raises(ValidationError):
        subject.create_incident(title="Cobros", **args)
    assert model.prompts == []
    assert subject._repository.list_active_incidents() == []


def test_bdd_paridad_entre_canales_de_atencion(monkeypatch):
    """Given mismo reporte y política / When triaje y registro en tres canales / Then misma clasificación y referencias."""
    subject = service(store=MemorySearch([match()]))
    monkeypatch.setattr(http, "create_triage_service", lambda: subject)
    monkeypatch.setattr(cli, "create_triage_service", lambda: subject)
    monkeypatch.setattr(mcp_server, "create_triage_service", lambda: subject)
    monkeypatch.setattr(http, "create_incident_service", lambda repo: subject)
    monkeypatch.setattr(mcp_server, "_database_service", lambda: subject)

    @contextmanager
    def scope():
        yield subject

    monkeypatch.setattr(cli, "incident_service_scope", scope)
    with TestClient(http.create_app()) as client:
        web = client.post(
            "/api/v1/incidents/triage", json=dict(incident_id="X", raw_text=REPORT)
        )
        terminal = CliRunner().invoke(
            cli.app, ["triage", "--incident-id", "X", "--raw-text", REPORT]
        )
        assert terminal.exit_code == 0, terminal.output
        assert (
            web.json()
            == json.loads(terminal.stdout)
            == mcp_server.triage_incident("X", REPORT)
        )
        created_web = client.post(
            "/api/v1/incidents",
            json=dict(title="Cobros", raw_text=REPORT, incident_id="A"),
        ).json()
        terminal = CliRunner().invoke(
            cli.app,
            ["create", "--title", "Cobros", "--raw-text", REPORT, "--incident-id", "B"],
        )
        assert terminal.exit_code == 0, terminal.output
        created_cli = json.loads(terminal.stdout)
        created_mcp = mcp_server.create_incident("Cobros", REPORT, "C")
        fields = [
            "severity",
            "component",
            "recommended_team",
            "duplicate_group_key",
            "triage_strategy",
            "similar_incident_ids",
        ]
        assert (
            {f: created_web[f] for f in fields}
            == {f: created_cli[f] for f in fields}
            == {f: created_mcp[f] for f in fields}
        )
        assert created_web["triage_strategy"] == "langgraph_agent"
        assert (
            client.post(
                "/api/v1/incidents/triage", json=dict(incident_id=" ", raw_text=REPORT)
            ).status_code
            == 422
        )
        assert (
            CliRunner()
            .invoke(cli.app, ["triage", "--incident-id", " ", "--raw-text", REPORT])
            .exit_code
            == 1
        )
        with pytest.raises(ToolError):
            mcp_server.triage_incident(" ", REPORT)


@pytest.mark.parametrize(
    "field,value",
    [
        ("severity", "P5"),
        ("recommended_team", "Inventado"),
        ("component", "otro"),
        ("duplicate_group_key", "incorrecta"),
        ("rationale", " "),
    ],
)
def test_invalid_model_output_falls_back(field, value):
    output = {**PAYLOAD, field: value}
    assert (
        service(FakeModel(output)).triage_incident("X", REPORT).strategy
        == "heuristic_fallback"
    )


@pytest.mark.parametrize("store", [MemorySearch(), MemorySearch(error=RuntimeError())])
def test_missing_memory_still_classifies(store):
    result = service(store=store).triage_incident("X", REPORT)
    assert result.strategy == "langgraph_agent"
    assert result.similar_incident_ids == ()


def test_retrieval_contract_and_id_independence():
    store = MemorySearch([match(), match(), match("X"), match("LOW", score=0.1)])
    model = FakeModel()
    result = service(model, store).triage_incident("X", REPORT)
    assert store.calls == [
        (
            REPORT,
            dict(
                limit=3, only_open=False, min_similarity=0.45, exclude_incident_id="X"
            ),
        )
    ]
    assert result.similar_incident_ids == ("HIST-1",)
    other = service(model).triage_incident("OTHER-ID", REPORT)
    assert result.severity == other.severity
    # H007 QA: con mensajes (System/Human), el ID no debe aparecer en ningún content.
    joined = "".join(
        getattr(msg, "content", str(msg)) for msg in model.prompts[-1]
    )
    assert "OTHER-ID" not in joined


def test_blocking_provider_has_bounded_wait():
    class Slow:
        def invoke(self, prompt):
            time.sleep(0.2)
            return PAYLOAD

    start = time.monotonic()
    result = LangGraphTriageAgent(model=Slow(), request_timeout=0.01).classify(
        "X", REPORT
    )
    assert time.monotonic() - start < 0.15
    assert result.strategy == "heuristic_fallback"


def test_service_rejects_invalid_custom_classifier():
    class Invalid:
        def classify(self, *args):
            return replace(classify_incident_report(*args), severity="P9")

    assert (
        IncidentService(triage_classifier=Invalid())
        .triage_incident("X", REPORT)
        .strategy
        == "heuristic_fallback"
    )


def test_factory_uses_agent_with_key_without_database_dependency(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    subject = factory.create_triage_service()
    assert isinstance(subject._triage_classifier, LangGraphTriageAgent)
    assert subject._repository is None


def test_legacy_default_is_preserved():
    result = IncidentService().triage_incident("X", REPORT)
    assert result.strategy == "heuristic"
    assert asdict(result)["similar_incident_ids"] == ()
