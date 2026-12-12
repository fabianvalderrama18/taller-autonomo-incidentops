---
name: qa-test-auditor
description: Diseña y audita pruebas con TDD guiado por contratos, detecta pruebas engañosas y exige cobertura real sobre lógica de negocio.
---

# QA Test Auditor (general, reutilizable)

Usa esta skill para crear o revisar suites de pruebas, especialmente cuando hay riesgo de "pruebas engañosas" o cobertura inflada.

## Objetivo
Producir pruebas que fallen por comportamiento incorrecto real y pasen solo cuando el contrato/negocio se cumple, priorizando dominio y casos borde.

## Proceso
1. **Partir del contrato**: especificación, reglas de negocio, tipos/errores esperados. Escribe primero casos RED antes de cambiar implementación.
2. **Cubrir caminos significativos**: valores límite, entradas inválidas, ramas de error, idempotencia/estado, y no-regresión de casos benignos.
3. **Aislar correctamente**: dobles/mocks solo en fronteras externas; no reemplazar la lógica bajo prueba.
4. **Medir cobertura con criterio**: usar cobertura como señal (ej. `--cov`), pero validar que las aserciones observen resultados de negocio.

## Auditoría anti "prueba engañosa" (obligatorio)
Rechaza o corrige pruebas con estas señales:
- **Aserciones vacías/triviales**: `assert x is not None`, solo comprobar que "no lanzó" sin validar salida/efecto.
- **Mocks excesivos**: mockear la función/clase bajo prueba o afirmar solo interacciones internas sin contrato observable.
- **Sin casos límite/inválidos**: solo happy path.
- **No detecta regresión**: la prueba seguiría pasando si se invierte una condición/valor clave del negocio.

## Reglas de calidad
- Cada test debe tener un motivo de negocio/contrato claro.
- Aserciones específicas sobre estado, valor, error y efectos secundarios permitidos.
- Deterministas y offline cuando sea posible; sin depender de red/secretos.
- Nombres descriptivos y datos mínimos necesarios.
- Reporta brechas: qué contrato no está cubierto y qué prueba RED lo cubriría.
