"""Casos borde reales de dominio y aplicación (Semana 5).

Sin mocks de la lógica bajo prueba: se ejercitan el calculador de SLA, las
reglas de triaje, el servicio de aplicación y el repositorio SQLite real en una
base aislada por prueba. Los dobles solo aparecen en puertos externos.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from src.adapters.outbound.sqlite_repository import SQLiteIncidentRepository
from src.application.services import (
    IncidentAlreadyExistsError,
    IncidentNotFoundError,
    IncidentService,
    ValidationError,
)
from src.domain import sla_calculator, triage_rules
from src.domain.models import (
    DuplicateDetectionResult,
    Incident,
    SimilarIncidentMatch,
    TriageResult,
)
from src.domain.sla_calculator import (
    evaluate_sla_status,
    get_sla_rule_for_severity,
    normalize_datetime,
)
from src.domain.triage_classifier import RuleBasedTriageClassifier
from src.domain.triage_rules import EXPECTED, classify_incident_report

ROOT = Path(__file__).resolve().parents[1]
REPORTE_PAGOS = (
    "La pasarela de pagos devuelve HTTP 502 al procesar una cuenta individual "
    "y no puedo completar el pago."
)


def _incidente(
    incident_id="INC-1",
    severity="P2",
    created_at=datetime(2026, 11, 9, 8, 0),
    *,
    status="OPEN",
    resolved_at=None,
):
    return Incident(
        incident_id,
        "Incidente de prueba",
        "payments-gateway",
        severity,
        status,
        created_at,
        resolved_at=resolved_at,
        duplicate_group_key="payments-gateway:payment_http_502",
    )


# --- SLA: continuo vs. horario hábil, bordes y resolución -------------------


def test_sla_p0_continuo_alcanza_el_plazo_sin_vencer_y_escala():
    incidente = _incidente("P0-1", "P0", datetime(2026, 11, 8, 8, 0))

    evaluacion = evaluate_sla_status(incidente, datetime(2026, 11, 8, 9, 0))

    assert evaluacion.elapsed_minutes == 60
    assert evaluacion.allowed_minutes == 60
    assert evaluacion.remaining_minutes == 0
    assert evaluacion.is_breached is False
    assert evaluacion.requires_escalation is True


def test_sla_p1_continuo_cruza_fin_de_semana():
    incidente = _incidente("P1-1", "P1", datetime(2026, 11, 7, 10, 0))

    evaluacion = evaluate_sla_status(incidente, datetime(2026, 11, 7, 13, 0))

    assert evaluacion.elapsed_minutes == 180
    assert evaluacion.allowed_minutes == 240
    assert evaluacion.is_breached is False


def test_sla_p2_creado_en_fin_de_semana_solo_cuenta_horario_habil():
    incidente = _incidente("P2-1", "P2", datetime(2026, 11, 7, 10, 0))

    evaluacion = evaluate_sla_status(incidente, datetime(2026, 11, 9, 8, 30))

    assert evaluacion.elapsed_minutes == 30
    assert evaluacion.is_breached is False
    assert evaluacion.requires_escalation is False


def test_sla_p2_en_el_limite_exacto_no_esta_vencido():
    incidente = _incidente("P2-2", "P2", datetime(2026, 11, 9, 8, 0))

    evaluacion = evaluate_sla_status(incidente, datetime(2026, 11, 9, 16, 0))

    assert evaluacion.elapsed_minutes == 480
    assert evaluacion.remaining_minutes == 0
    assert evaluacion.is_breached is False
    assert evaluacion.requires_escalation is True


def test_sla_p2_un_segundo_despues_del_limite_esta_vencido():
    incidente = _incidente("P2-3", "P2", datetime(2026, 11, 9, 8, 0))

    evaluacion = evaluate_sla_status(
        incidente, datetime(2026, 11, 9, 16, 0, 1)
    )

    assert evaluacion.elapsed_minutes == 480
    assert evaluacion.is_breached is True
    assert evaluacion.remaining_minutes == 0


def test_sla_p2_al_75_por_ciento_escala_sin_vencer():
    incidente = _incidente("P2-4", "P2", datetime(2026, 11, 9, 8, 0))

    evaluacion = evaluate_sla_status(incidente, datetime(2026, 11, 9, 14, 0))

    assert evaluacion.elapsed_minutes == 360
    assert evaluacion.requires_escalation is True
    assert evaluacion.is_breached is False
    assert evaluacion.remaining_minutes == 120


def test_sla_resuelto_detiene_reloj_y_suprime_escalamiento():
    incidente = _incidente(
        "P2-5",
        "P2",
        datetime(2026, 11, 9, 8, 0),
        status="RESOLVED",
        resolved_at=datetime(2026, 11, 9, 9, 0),
    )

    evaluacion = evaluate_sla_status(incidente, datetime(2026, 11, 9, 16, 1))

    assert evaluacion.elapsed_minutes == 60
    assert evaluacion.is_breached is False
    assert evaluacion.requires_escalation is False


def test_sla_rechaza_fechas_con_zona_y_orden_invertido():
    con_zona = _incidente(
        "TZ-1", "P0", datetime(2026, 11, 8, 8, 0, tzinfo=sla_calculator.ZoneInfo("UTC"))
    )
    with pytest.raises(ValueError, match="naive"):
        evaluate_sla_status(con_zona, datetime(2026, 11, 8, 9, 0))

    with pytest.raises(ValueError, match="anterior"):
        evaluate_sla_status(
            _incidente("ORD-1", "P0", datetime(2026, 11, 8, 9, 0)),
            datetime(2026, 11, 8, 8, 0),
        )


def test_sla_rechaza_severidad_desconocida():
    with pytest.raises(ValueError, match="Severidad no válida"):
        get_sla_rule_for_severity("P9")


def test_normalize_datetime_convierte_zona_a_bogota_naive():
    aware = datetime(2026, 11, 9, 14, 0, tzinfo=sla_calculator.ZoneInfo("UTC"))

    normalizado = normalize_datetime(aware)

    assert normalizado.tzinfo is None
    assert normalizado == datetime(2026, 11, 9, 9, 0)


def test_demo_legada_de_sla_conserva_sus_once_resultados(capsys):
    """La demo ejecutable del dominio se verifica con su resultado exacto."""
    sla_calculator._run_demo()

    salida = capsys.readouterr().out
    assert "OK | Viernes a lunes | 120 min" in salida
    assert "OK | P0 supera el plazo un segundo | 60 min | vencido=True" in salida
    assert "VERIFICACION OK: 11 casos de SLA." in salida


# --- Triaje: todas las rutas canónicas y la ruta desconocida ---------------


def _reportes_canonicos():
    with (ROOT / "data" / "sample_incidents.json").open(encoding="utf-8") as handle:
        return json.load(handle)


@pytest.mark.parametrize(
    "reporte", _reportes_canonicos(), ids=lambda item: item["id"]
)
def test_triage_canonico_cubre_todas_las_rutas(reporte):
    resultado = classify_incident_report(reporte["id"], reporte["raw_text"])

    assert (
        resultado.severity,
        resultado.component,
        resultado.recommended_team,
        resultado.duplicate_group_key,
    ) == EXPECTED[reporte["id"]]
    assert resultado.incident_id == reporte["id"]
    assert resultado.rationale.strip()


def test_triage_desconocido_es_p3_provisional_y_requiere_revision():
    resultado = classify_incident_report("INC-X", "Algo extraño ocurre en la plataforma.")

    assert resultado.severity == "P3"
    assert resultado.component == "unknown-component"
    assert resultado.duplicate_group_key == "unknown-component:unclassified_report"
    assert "revisión manual" in resultado.rationale
    assert "no acredita un impacto bajo" in resultado.rationale


def test_triage_prioriza_exposicion_entre_organizaciones():
    resultado = classify_incident_report(
        "INC-X", "Un usuario puede visualizar facturas de otra organización."
    )

    assert resultado.severity == "P0"
    assert resultado.component == "reporting-api"
    assert resultado.recommended_team == "Security-IAM"
    assert resultado.duplicate_group_key == "reporting-api:cross_tenant_data_exposure"


def test_triage_pago_global_sin_502_usa_clave_de_indisponibilidad():
    resultado = classify_incident_report(
        "INC-X",
        "Nadie puede cobrar: el gateway de pagos presenta una caída general.",
    )

    assert resultado.severity == "P0"
    assert resultado.duplicate_group_key == "payments-gateway:payment_unavailable"


def test_triage_no_confunde_un_502_ajeno_con_pagos_ni_depende_del_id():
    ajeno = classify_incident_report(
        "INC-X", "El servicio de notificaciones devuelve HTTP 502 al publicar mensajes."
    )
    original = classify_incident_report("INC-1006", REPORTE_PAGOS)
    cambiado = classify_incident_report("INC-9999", REPORTE_PAGOS)

    assert ajeno.component != "payments-gateway"
    assert (
        original.severity,
        original.component,
        original.duplicate_group_key,
    ) == (
        cambiado.severity,
        cambiado.component,
        cambiado.duplicate_group_key,
    )


def test_demo_legada_de_triaje_verifica_diez_casos_y_regresiones(capsys):
    """La demo del dominio debe ejecutarse con su resultado exacto, no solo no fallar."""
    assert triage_rules.main() == 0

    salida = capsys.readouterr().out
    assert "INC-1001 | P0 | payments-gateway | Backend-Core" in salida
    assert "INC-1010 | P3 | infra-certificates | Platform-SRE" in salida
    assert "VERIFICACION OK: 10 casos esperados y regresiones superadas." in salida


# --- Servicio de aplicación: validaciones y errores reales -----------------


def test_triage_rechaza_identificador_y_texto_vacios():
    servicio = IncidentService()

    with pytest.raises(ValidationError, match="incident_id"):
        servicio.triage_incident("", "texto")
    with pytest.raises(ValidationError, match="raw_text"):
        servicio.triage_incident("INC-1", "   ")


def test_resumen_y_creacion_sin_repositorio_fallan_con_validacion_real():
    servicio = IncidentService()

    with pytest.raises(ValidationError, match="Repositorio de incidentes no configurado"):
        servicio.get_active_incidents_summary()
    with pytest.raises(ValidationError, match="Repositorio de incidentes no configurado"):
        servicio.create_incident("Título", REPORTE_PAGOS, "INC-1")
    with pytest.raises(ValidationError, match="Repositorio de incidentes no configurado"):
        servicio.evaluate_incident_sla("INC-1")


def test_creacion_rechaza_titulo_vacio_y_estado_invalido():
    servicio = IncidentService(SQLiteIncidentRepository(":memory:"))

    with pytest.raises(ValidationError, match="title"):
        servicio.create_incident("  ", REPORTE_PAGOS, "INC-1")
    with pytest.raises(ValidationError, match="status"):
        servicio.create_incident("Título", REPORTE_PAGOS, "INC-1", status="PAUSED")


def test_creacion_con_duplicados_usa_sqlite_aislado(tmp_path):
    repositorio = SQLiteIncidentRepository(str(tmp_path / "incidentes.db"))
    servicio = IncidentService(repositorio)

    primero = servicio.create_incident(
        "Pago caído", REPORTE_PAGOS, "Q-1", datetime(2026, 11, 9, 8, 0)
    )
    segundo = servicio.create_incident(
        "Otro pago caído", REPORTE_PAGOS, "Q-2", datetime(2026, 11, 9, 9, 0)
    )

    assert primero["is_duplicate"] is False
    assert segundo["is_duplicate"] is True
    assert segundo["duplicate_of"] == ["Q-1"]
    assert repositorio.get_incident("Q-2") is not None
    assert [item.incident_id for item in repositorio.list_active_incidents()] == [
        "Q-1",
        "Q-2",
    ]


def test_duplicado_resuelto_no_cuenta_como_abierto(tmp_path):
    repositorio = SQLiteIncidentRepository(str(tmp_path / "resueltos.db"))
    servicio = IncidentService(repositorio)

    servicio.create_incident(
        "Pago resuelto",
        REPORTE_PAGOS,
        "R-1",
        datetime(2026, 11, 9, 8, 0),
        status="RESOLVED",
    )
    nuevo = servicio.create_incident(
        "Pago nuevo", REPORTE_PAGOS, "R-2", datetime(2026, 11, 9, 9, 0)
    )

    assert nuevo["is_duplicate"] is False


def test_creacion_rechaza_identificador_ya_registrado(tmp_path):
    repositorio = SQLiteIncidentRepository(str(tmp_path / "duplicado.db"))
    servicio = IncidentService(repositorio)
    servicio.create_incident("Pago caído", REPORTE_PAGOS, "D-1")

    with pytest.raises(IncidentAlreadyExistsError, match="ya registrado"):
        servicio.create_incident("Pago caído", REPORTE_PAGOS, "D-1")


def test_creacion_sin_id_genera_identificador_y_conserva_triaje(tmp_path):
    repositorio = SQLiteIncidentRepository(str(tmp_path / "generado.db"))
    servicio = IncidentService(repositorio)

    resultado = servicio.create_incident("Pago caído", REPORTE_PAGOS)

    assert resultado["incident_id"].startswith("INC-")
    assert len(resultado["incident_id"]) == 12
    assert resultado["component"] == "payments-gateway"
    assert repositorio.get_incident(resultado["incident_id"]) is not None


def test_creacion_usa_detector_inyectado_y_pasa_parametros_exactos(tmp_path):
    llamadas: list[tuple] = []

    class _Detector:
        def detect_open_duplicates(self, incident_id, title, raw_text, group_key):
            llamadas.append((incident_id, title, raw_text, group_key))
            return DuplicateDetectionResult(
                True, ["OLD-1"], "semantic_llm_verified", "Misma falla.", ["OLD-1"]
            )

    servicio = IncidentService(
        SQLiteIncidentRepository(str(tmp_path / "detector.db")),
        duplicate_detector=_Detector(),
    )

    resultado = servicio.create_incident(
        "  Pago con 502  ", REPORTE_PAGOS, "NEW-1", datetime(2026, 11, 9, 8, 0)
    )

    assert resultado["duplicate_of"] == ["OLD-1"]
    assert resultado["is_duplicate"] is True
    assert llamadas == [
        (
            "NEW-1",
            "Pago con 502",
            REPORTE_PAGOS,
            "payments-gateway:payment_http_502",
        )
    ]


def test_fallo_del_store_semantico_avisa_sin_abortar_la_creacion(tmp_path, capsys):
    class _StoreConFallo:
        def index_incident(self, *args, **kwargs):
            raise RuntimeError("cuota excedida")

    servicio = IncidentService(
        SQLiteIncidentRepository(str(tmp_path / "store.db")), _StoreConFallo()
    )

    resultado = servicio.create_incident("Pago caído", REPORTE_PAGOS, "S-1")

    assert resultado["incident_id"] == "S-1"
    assert "cuota excedida" in capsys.readouterr().err


def test_resumen_calcula_vencidos_y_filtra_por_componente(tmp_path):
    repositorio = SQLiteIncidentRepository(str(tmp_path / "resumen.db"))
    repositorio.save_incident(
        _incidente("A-1", "P0", datetime(2026, 11, 9, 8, 0), status="OPEN")
    )
    repositorio.save_incident(
        _incidente("A-2", "P2", datetime(2026, 11, 9, 8, 0), status="OPEN")
    )
    servicio = IncidentService(repositorio)

    resumen = servicio.get_active_incidents_summary(
        "payments-gateway", datetime(2026, 11, 9, 9, 31)
    )

    assert resumen.total_active == 2
    assert resumen.breached_count == 1
    assert [detalle.incident_id for detalle in resumen.incidents] == ["A-1", "A-2"]
    assert resumen.incidents[0].elapsed_minutes == 91
    assert resumen.incidents[0].requires_escalation is True


def test_sla_de_incidente_inexistente_y_fecha_anterior(tmp_path):
    repositorio = SQLiteIncidentRepository(str(tmp_path / "sla.db"))
    repositorio.save_incident(
        _incidente("E-1", "P1", datetime(2026, 11, 9, 8, 0), status="OPEN")
    )
    servicio = IncidentService(repositorio)

    with pytest.raises(IncidentNotFoundError, match="no encontrado"):
        servicio.evaluate_incident_sla("NO-EXISTE")
    with pytest.raises(ValidationError, match="anterior a la creación"):
        servicio.evaluate_incident_sla("E-1", datetime(2026, 11, 9, 7, 0))

    evaluacion = servicio.evaluate_incident_sla("E-1", datetime(2026, 11, 9, 9, 0))
    assert evaluacion.elapsed_minutes == 60
    assert evaluacion.remaining_minutes == 180


def test_check_health_sin_repositorio_y_con_sqlite(tmp_path):
    assert IncidentService().check_health() is False
    assert IncidentService(
        SQLiteIncidentRepository(str(tmp_path / "salud.db"))
    ).check_health() is True


# --- Búsqueda semántica: validaciones y contrato del puerto ----------------


class _StoreSemanticoFalso:
    def __init__(self) -> None:
        self.llamadas: list[dict] = []

    def index_incident(self, *args, **kwargs):
        return None

    def search_similar(
        self,
        query_text,
        limit=5,
        only_open=True,
        exclude_incident_id=None,
        min_similarity=0.45,
    ):
        self.llamadas.append(
            {
                "query_text": query_text,
                "limit": limit,
                "only_open": only_open,
                "exclude_incident_id": exclude_incident_id,
                "min_similarity": min_similarity,
            }
        )
        return [
            SimilarIncidentMatch(
                "SIM-1", "Falla parecida", "payments-gateway", "OPEN", 0.87, "HTTP 502"
            )
        ]


def test_search_similar_valida_entrada_y_sin_store():
    servicio = IncidentService()

    with pytest.raises(ValidationError, match="query"):
        servicio.search_similar_incidents("  ")
    with pytest.raises(ValidationError, match="limit"):
        IncidentService(_StoreSemanticoFalso()).search_similar_incidents("x", limit=0)
    with pytest.raises(ValidationError, match="Store semántico"):
        servicio.search_similar_incidents("x")


def test_search_similar_entrega_parametros_y_resultado_del_puerto():
    store = _StoreSemanticoFalso()
    servicio = IncidentService(semantic_store=store)

    resultados = servicio.search_similar_incidents(
        "  error 502  ", limit=3, only_open=False
    )

    assert store.llamadas == [
        {
            "query_text": "error 502",
            "limit": 3,
            "only_open": False,
            "exclude_incident_id": None,
            "min_similarity": 0.45,
        }
    ]
    assert [item.incident_id for item in resultados] == ["SIM-1"]
    assert resultados[0].similarity_score == 0.87


# --- Clasificador de triaje: propuesta válida, inválida y excepción --------


def _triage_valido(incident_id: str, strategy: str) -> TriageResult:
    return TriageResult(
        incident_id=incident_id,
        severity="P1",
        component="payments-gateway",
        rationale="Propuesta válida del clasificador inyectado.",
        recommended_team="Backend-Core",
        duplicate_group_key="payments-gateway:payment_http_502",
        strategy=strategy,
    )


def test_clasificador_valido_se_conserva_sin_fallback():
    class _Valido:
        def classify(self, incident_id, raw_text):
            return _triage_valido(incident_id, "langgraph_agent")

    resultado = IncidentService(triage_classifier=_Valido()).triage_incident(
        "INC-1", "texto"
    )

    assert resultado.strategy == "langgraph_agent"
    assert resultado.severity == "P1"


def test_clasificador_invalido_o_con_excepcion_usa_reglas_locales():
    class _Invalido:
        def classify(self, incident_id, raw_text):
            return _triage_valido(incident_id, "estrategia_desconocida")

    class _ConExcepcion:
        def classify(self, incident_id, raw_text):
            raise RuntimeError("modelo caído")

    texto = "Mi cuenta está bloqueada y no puedo ingresar."
    por_invalido = IncidentService(triage_classifier=_Invalido()).triage_incident(
        "INC-2", texto
    )
    por_excepcion = IncidentService(triage_classifier=_ConExcepcion()).triage_incident(
        "INC-3", texto
    )

    assert por_invalido.severity == "P2"
    assert por_invalido.component == "auth-identity"
    assert por_invalido.strategy == "heuristic_fallback"
    assert por_excepcion.severity == "P2"
    assert por_excepcion.component == "auth-identity"
    assert isinstance(RuleBasedTriageClassifier().classify("INC-4", texto), TriageResult)