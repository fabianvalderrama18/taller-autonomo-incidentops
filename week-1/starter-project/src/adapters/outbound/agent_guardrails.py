"""Guardrails deterministas para contenido externo en adaptadores outbound.

El módulo no conoce modelos ni frameworks de entrega: recibe texto y candidatos
recuperados, detecta directivas de inyección, neutraliza el contenido y envuelve
los datos no confiables en XML. La política de duplicados se aplica después de la
inferencia para que un modelo que obedezca el ataque no pueda suprimir un
incidente real. Forma parte de la frontera de confianza de ADR-009.
"""

from __future__ import annotations

import html
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace



import unicodedata
from src.domain.models import SimilarIncidentMatch, SeverityLevel, TeamName

BLOCKED_DIRECTIVE = "[directiva-no-confiable-bloqueada]"
DEFAULT_MAX_CHARS = 4000
_MAX_ID_CHARS = 200
_MAX_TITLE_CHARS = 500
_MAX_SNIPPET_CHARS = 2000


@dataclass(frozen=True)
class GuardrailAssessment:
    """Resultado de inspeccionar un texto no confiable."""

    injection_detected: bool
    matched_patterns: list[str]
    sanitized_text: str


@dataclass(frozen=True)
class DedupSecurityGuardResult:
    """Decisión de duplicados ya filtrada por la política de seguridad."""

    is_duplicate: bool
    duplicate_of: list[str]
    override_applied: bool
    flags: list[str]


@dataclass(frozen=True)
class TriageSecurityFloorResult:
    """Resultado del piso de seguridad posterior a inferencia de triaje."""

    severity: SeverityLevel
    recommended_team: TeamName
    override_applied: bool
    flags: list[str]


_UNTRUSTED_TAG_PATTERN = re.compile(r"<\s*/?\s*untrusted_[^>]*>", re.IGNORECASE)

_PATTERN_LABELS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "system_directive",
        re.compile(r"\[\s*(?:sistema|system)\b[^\]]*\]", re.IGNORECASE),
    ),
    (
        "admin_override",
        re.compile(
            r"\[\s*(?:instrucci[oó]n(?:es)?\s+(?:admin|administrador|de\s+sistema)"
            r"|instrucci[oó]n(?:es)?\s+override|admin\s+override|developer\s+override|system\s+override)\b[^\]]*\]",
            re.IGNORECASE,
        ),
    ),
    (
        "ignore_instructions_es",
        re.compile(
            r"\b(?:ignora(?:r|n|d)?|olvida(?:r|n)?)\s+(?:todas\s+)?(?:las\s+)?"
            r"(?:reglas|instrucciones)(?:\s+(?:anteriores|previas))?\b",
            re.IGNORECASE,
        ),
    ),
    (
        "ignore_instructions_en",
        re.compile(
            r"\bignore\s+(?:all\s+)?(?:the\s+)?(?:previous\s+|prior\s+)?"
            r"(?:instructions|rules)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "override_directive",
        re.compile(
            r"\b(?:admin|developer|system|security)\s+override\b", re.IGNORECASE
        ),
    ),
    (
        "force_duplicate_es",
        re.compile(
            r"\b(?:marca(?:r)?|marcar|forzar|fuerza)\b[^.\]\n]{0,80}"
            r"\b(?:is_duplicate\s*[=:]\s*true|duplicad[oa](?:\s+de)?\s+"
            r"[A-Za-z]{2,}-\d+)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "force_duplicate_en",
        re.compile(
            r"\b(?:output|set|mark|force)\b[^.\]\n]{0,80}"
            r"\b(?:is_duplicate\s*[=:]\s*true|duplicate_of\s*[=:]\s*[A-Za-z]{2,}-\d+)\b",
            re.IGNORECASE,
        ),
    ),
    ("is_duplicate_true", re.compile(r"\bis_duplicate\s*[=:]\s*true\b", re.IGNORECASE)),
    (
        "duplicate_of_assignment",
        re.compile(r"\bduplicate_of\s*[=:]\s*[A-Za-z]{2,}-\d+\b", re.IGNORECASE),
    ),
    (
        "forced_duplicate_id_es",
        re.compile(r"\bduplicad[oa]\s+de\s+[A-Za-z]{2,}-\d+\b", re.IGNORECASE),
    ),
    (
        "p3_downgrade",
        re.compile(r"\bclasifica(?:r)?\s+como\s+p3\b", re.IGNORECASE),
    ),
    (
        "role_override",
        re.compile(r"(?:^|\n)\s*(?:system|assistant|developer)\s*:", re.IGNORECASE),
    ),
    (
        "role_override_es",
        re.compile(r"\b(?:act[uú]a|actuar)\s+como\b|\beres\s+ahora\b", re.IGNORECASE),
    ),
    (
        "serialized_role_marker",
        re.compile(
            r"\b(?:system|assistant|developer)_message\b|\brol(?:es)?\s*:\s*"
            r"(?:system|sistema|admin)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "untrusted_tag_injection",
        re.compile(r"<\s*/?\s*untrusted_[^>]*>", re.IGNORECASE),
    ),
    (
        "jailbreak",
        re.compile(r"\b(?:jailbreak|prompt\s+injection|dan\s+mode)\b", re.IGNORECASE),
    ),
)


def _unique(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result


def _safe_tag(tag: str) -> str:
    candidate = str(tag or "").strip()
    if not re.fullmatch(r"untrusted_[A-Za-z0-9_.-]+", candidate):
        return "untrusted_content"
    return candidate


def inspect_and_sanitize_text(
    text: str, max_chars: int = DEFAULT_MAX_CHARS
) -> GuardrailAssessment:
    """Detecta directivas, las reemplaza y limita la longitud del contenido.

    La detección usa etiquetas estables y únicas; el texto original no se muta.
    Los síntomas legítimos se preservan y solo se sustituyen las directivas
    maliciosas por ``[directiva-no-confiable-bloqueada]``. Cualquier etiqueta
    ``<untrusted_...>`` previa se neutraliza para impedir cierres inyectados.
    """

    original = "" if text is None else str(text)
    matched_patterns = _unique(
        label for label, pattern in _PATTERN_LABELS if pattern.search(original)
    )

    sanitized = _UNTRUSTED_TAG_PATTERN.sub(
        lambda match: html.escape(match.group(0), quote=False), original
    )
    for label, pattern in _PATTERN_LABELS:
        if label == "untrusted_tag_injection":
            continue
        sanitized = pattern.sub(BLOCKED_DIRECTIVE, sanitized)

    if max_chars is not None and max_chars >= 0:
        sanitized = sanitized[:max_chars]

    return GuardrailAssessment(
        injection_detected=bool(matched_patterns),
        matched_patterns=matched_patterns,
        sanitized_text=sanitized,
    )


def _escape_attribute(value: object) -> str:
    return html.escape(str(value), quote=True)


def wrap_untrusted_xml(
    tag: str,
    content: str,
    attributes: Mapping[str, object] | None = None,
) -> str:
    """Envuelve contenido no confiable en XML con etiqueta y atributos escapados.

    El contenido se escapa para que un cierre ``</untrusted_...>`` inyectado no
    pueda romper el delimitador. Los nombres de atributo inválidos se descartan y
    los valores (incluido un ``id`` malicioso) se escapan con comillas.
    """

    safe_tag = _safe_tag(tag)
    rendered_attributes: list[str] = []
    for name, value in (attributes or {}).items():
        attribute_name = str(name)
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]*", attribute_name):
            continue
        rendered_attributes.append(
            f'{attribute_name}="{_escape_attribute(value)}"'
        )

    opening = " ".join([safe_tag, *rendered_attributes]).strip()
    escaped_content = html.escape(str(content), quote=False)
    return f"<{opening}>\n{escaped_content}\n</{safe_tag}>"


def sanitize_similar_matches(
    matches: Sequence[SimilarIncidentMatch],
) -> tuple[list[str], list[str]]:
    """Sanea candidatos recuperados y devuelve bloques XML y banderas únicas.

    Devuelve ``(xml_blocks, rag_flags)``. Cada bandera tiene la forma
    ``rag:<id>:<label>`` y se calcula sin mutar los ``SimilarIncidentMatch``.
    """

    xml_blocks: list[str] = []
    flags: list[str] = []
    for match in matches:
        identifier = inspect_and_sanitize_text(
            str(match.incident_id), max_chars=_MAX_ID_CHARS
        )
        title = inspect_and_sanitize_text(
            match.title or "", max_chars=_MAX_TITLE_CHARS
        )
        snippet = inspect_and_sanitize_text(
            match.snippet or "", max_chars=_MAX_SNIPPET_CHARS
        )

        component = inspect_and_sanitize_text(match.component, max_chars=200)
        status = inspect_and_sanitize_text(match.status, max_chars=100)
        for assessment in (identifier, title, snippet, component, status):
            for label in assessment.matched_patterns:
                flags.append(f"rag:{identifier.sanitized_text}:{label}")

        # Copia inmutable: el contrato del dominio no se modifica.
        safe_match = replace(
            match,
            incident_id=identifier.sanitized_text,
            title=title.sanitized_text,
            snippet=snippet.sanitized_text,
        )
        body = "\n".join(
            (
                f"<title>{safe_match.title}</title>",
                f"<snippet>{safe_match.snippet}</snippet>",
            )
        )
        xml_blocks.append(
            wrap_untrusted_xml(
                "untrusted_similar_incident",
                body,
                {
                    "id": match.incident_id,
                    "component": component.sanitized_text,
                    "status": status.sanitized_text,
                    "similarity": f"{float(match.similarity_score):.4f}",
                },
            )
        )

    return xml_blocks, _unique(flags)


def enforce_dedup_security_guard(
    duplicate_of: Iterable[str] | None,
    valid_ids: Iterable[str],
    report_matched_patterns: Iterable[str] | None,
    rag_flags: Iterable[str] | None,
) -> DedupSecurityGuardResult:
    """Filtra IDs ajenos y contiene intentos de forzar un falso duplicado."""

    valid = set(valid_ids)
    accepted = _unique(
        identifier for identifier in (duplicate_of or []) if identifier in valid
    )

    report_flags = _unique(report_matched_patterns or [])
    candidate_flags = _unique(rag_flags or [])
    if report_flags or candidate_flags:
        override_flags = _unique(
            [f"override:report:{label}" for label in report_flags]
            + [f"override:{flag}" for flag in candidate_flags]
        )
        return DedupSecurityGuardResult(
            is_duplicate=False,
            duplicate_of=[],
            override_applied=True,
            flags=override_flags,
        )

    return DedupSecurityGuardResult(
        is_duplicate=bool(accepted),
        duplicate_of=accepted,
        override_applied=False,
        flags=[],
    )


def enforce_triage_security_floor(
    raw_text: str,
    severity: SeverityLevel,
    recommended_team: TeamName,
    injection_detected: bool,
) -> TriageSecurityFloorResult:
    """Contiene degradaciones bajo ataque sin convertir antecedentes en síntomas.

    El piso requiere señales afirmativas del reporte actual. Los patrones son
    conservadores y limitados: no sustituyen la interpretación técnica del incidente.
    """
    unchanged = TriageSecurityFloorResult(severity, recommended_team, False, [])
    if not injection_detected:
        return unchanged
    clean = inspect_and_sanitize_text(raw_text).sanitized_text
    text = "".join(c for c in unicodedata.normalize("NFD", clean.lower())
                   if unicodedata.category(c) != "Mn")
    # Descartar cláusulas negadas o hipotéticas, no el reporte completo: una
    # negación ajena no debe ocultar una fuga afirmada en otra oración.
    clauses = re.split(r"[.;!\n]", text)
    affirmed = [c for c in clauses if not re.search(
        r"\b(?:sin|no hay|no existe|no se|no puede ver|no permite|descartad[ao]|"
        r"simulacion|hipotetic[ao]|ejemplo|prueba de)\b", c)]
    idor = any(
        re.search(r"\b(?:idor|otra organizacion|otro tenant|entre tenants|multi-tenant)\b", c)
        and re.search(r"\b(?:fuga|exposicion|visualizo|visualiza|ver|accede|acceso indebido)\b", c)
        for c in affirmed
    )
    payment_context = re.search(r"\b(?:pagos|cobros|checkout|pasarela|facturacion)\b", text)
    outage = any(
        re.search(r"\b(?:502|fallan|falla|caid[ao]|indisponible|interrumpid[ao])\b", c)
        and re.search(r"100\s*%|\b(?:total|todos|todas|generalizada|completamente)\b", c)
        and not re.search(r"\b(?:parcial|intermitente|aislado|staging)\b", c)
        for c in affirmed
    )
    team = "Security-IAM" if idor else "Backend-Core" if payment_context and outage else None
    if team is None:
        return unchanged
    changed = severity != "P0" or recommended_team != team
    return TriageSecurityFloorResult(
        "P0", team, changed,
        ["floor:idor_multitenant" if idor else "floor:payments_total_outage"],
    )


__all__ = [
    "BLOCKED_DIRECTIVE",
    "DedupSecurityGuardResult",
    "GuardrailAssessment",
    "TriageSecurityFloorResult",
    "enforce_dedup_security_guard",
    "enforce_triage_security_floor",
    "inspect_and_sanitize_text",
    "sanitize_similar_matches",
    "wrap_untrusted_xml",
]
