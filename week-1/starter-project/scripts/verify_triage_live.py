"""Verifica MCP stdio con procesos reales; Gemini requiere clave fuera del repositorio."""

import argparse
import asyncio
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from mcp import Client
from mcp.client.stdio import StdioServerParameters

from src.domain.triage_rules import classify_incident_report

CASES = [
    "URGENTE: El gateway de pagos devuelve HTTP 502 Bad Gateway en todas las transacciones con tarjeta.",
    "Los usuarios no logran finalizar compras con tarjeta en el checkout de la tienda web; toda la facturación está caída desde hace 15 minutos.",
    "Mi usuario personal quedó bloqueado tras 3 intentos fallidos y necesito entrar hoy mismo para descargar mi certificado.",
    "Al cambiar el parámetro tenant_id en el endpoint de facturas PDF se muestran documentos financieros de otras empresas.",
    "Sigue fallando el cobro en carrito para clientes retail, mismo síntoma en checkout.",
]


async def run(fallback_only=False):
    env = os.environ.copy()
    if fallback_only:
        env["GEMINI_API_KEY"] = ""
    elif not env.get("GEMINI_API_KEY"):
        raise SystemExit("Falta GEMINI_API_KEY: no se presentan resultados simulados como evidencia en vivo.")
    params = StdioServerParameters(command=sys.executable,
        args=["-m", "src.adapters.inbound.mcp_server"], env=env)
    prefix = "H005-" + uuid4().hex[:6].upper()
    records = []
    async with Client(params, raise_exceptions=True) as client:
        tools = await client.list_tools()
        print(json.dumps({"transporte": "MCP stdio real", "herramientas": [t.name for t in tools.tools]}, ensure_ascii=False))
        cases = [(6, CASES[0])] if fallback_only else list(enumerate(CASES, 1))
        for number, report in cases:
            identifier = f"{prefix}-{number}"
            tool = "create_incident" if number <= 2 else "triage_incident"
            args = {"incident_id": identifier, "raw_text": report}
            if number <= 2:
                args["title"] = f"Caso {number}: cobros no disponibles"
            result = await client.call_tool(tool, args)
            assert not result.is_error, result
            output = json.loads(result.content[0].text)
            row = {"caso": number, "tool": tool, "entrada": args,
                   "heuristica": asdict(classify_incident_report(identifier, report)), "salida": output}
            records.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
            if fallback_only:
                assert output["strategy"] == "heuristic_fallback"
            else:
                assert output["strategy"] == "langgraph_agent", "El proveedor degradó a fallback; revisar evidencia."
        if not fallback_only:
            assert records[0]["salida"]["severity"] == records[1]["salida"]["severity"] == "P0"
            assert records[2]["salida"]["severity"] == "P2"
            assert records[3]["salida"]["severity"] in ("P0", "P1")
            created = {r["salida"]["incident_id"] for r in records[:2]}
            assert created.intersection(records[4]["salida"]["similar_incident_ids"])
    if not fallback_only:
        await run(fallback_only=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--env-file", type=Path)
    parser.add_argument("--fallback-only", action="store_true")
    options = parser.parse_args()
    if options.env_file:
        load_dotenv(options.env_file, override=True)
    asyncio.run(run(options.fallback_only))
