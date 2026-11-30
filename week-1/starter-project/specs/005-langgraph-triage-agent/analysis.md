# Revisión previa a implementación — H005

- Gobernanza previa presente en main: Roadmap H005, ADR-007 aceptado y Constitución 2.1.0.
- Se conserva la numeración histórica: la ruta ADR-005 del enunciado remite al ADR-007.
- La factory existente compone semántica solo para MCP; REST y CLI aún instancian
  servicios deterministas. Deben compartir la composición para evitar falsa paridad.
- TeamName era str sin catálogo comprobable; se fijarán literales válidos de los equipos
  existentes sin alterar los valores de las reglas.
- Ruff de dominio/aplicación no bloqueaba todos los SDK de inferencia: ampliar prohibiciones.
- No se confunde una prueba con dobles con una llamada real a Gemini o sesión OpenCode.
- No se modifica el contenido histórico de evidencias ni SDD_LOG.md.
