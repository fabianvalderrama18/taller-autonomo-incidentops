> Registro de la fase PLAN/RED. El cierre posterior y sus evidencias están en QA_SECURITY_LOG.md y evidencias/h007-security/auditoria-final.md.

# Checklist de requisitos — H007

**Spec**: `specs/007-security-hardening-gates/spec.md`  
**Fecha**: 2026-12-12

## Completitud

- [x] La especificación declara contexto, alcance y fuera de alcance.
- [x] Existen al menos cinco escenarios BDD con Given/When/Then.
- [x] Cada escenario tiene prueba independiente y prioridad.
- [x] Los requisitos funcionales están numerados y son verificables.
- [x] Los criterios de aceptación son medibles.
- [x] Las ambigüedades están resueltas en `clarifications.md`.
- [x] La correspondencia ADR-010 está documentada sin reemplazar ADR-007/008/009.

## Claridad

- [x] Los términos «piso de seguridad», «contenido no confiable» y «benigno» están
  definidos.
- [x] Las longitudes 64/200/4000 se declaran inclusivas.
- [x] La autenticación opcional y `/health` público no son ambiguos.
- [x] La categoría de los casos proviene de expectations, no de outputs.
- [x] La limpieza en `finally` solo afecta a los dos incidentes envenenados.

## Consistencia

- [x] Spec, plan, tasks y analysis usan los mismos identificadores.
- [x] El plan respeta la arquitectura hexagonal y la constitución 2.5.0.
- [x] ADR-010 coincide con la opción C y con los controles descritos.
- [x] No se introducen dependencias nuevas de runtime para seguridad.
- [x] No se declaran corridas, revisiones humanas ni métricas no ejecutadas.

## Preparación para RED

- [x] Las pruebas V1 usarán dobles de modelo y memoria.
- [x] Las pruebas V4 usarán `TestClient(..., raise_server_exceptions=False)`.
- [x] No se importarán funciones inexistentes en tiempo de colección.
- [x] Se distinguirá fallo por contrato ausente de error de fixture.
- [x] La evidencia RED se guardará en `evidencias/h007-security/`.

## Pendiente para GREEN

- [ ] Implementar los contratos en adaptadores.
- [ ] Ejecutar la suite completa y Ruff S.
- [ ] Verificar cobertura >= 80 % sobre dominio y aplicación.
- [ ] Verificar contenedor no-root y pipeline.
- [ ] Ejecutar la evaluación adversarial real y documentarla aparte.
