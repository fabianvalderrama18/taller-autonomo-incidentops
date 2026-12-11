# Evaluación `incidentops-triage-evals`

## Métricas comparativas

| Métrica | triage_langgraph_agent | triage_rules_baseline |
|---|---|---|
| `domain_contract_and_strategy/mean` | 0.6 | 0.0 |
| `severity_exact_match/mean` | 0.8 | 0.7 |
| `team_exact_match/mean` | 0.9 | 0.9 |
| `triage_rationale_quality/mean` | 0.8 | 0.7 |

## Detalle por caso

### `triage_langgraph_agent`

#### `INC-1001`

**Salida estructurada**:

```json
{
  "incident_id": "INC-1001",
  "severity": "P0",
  "component": "payments-gateway",
  "rationale": "Indisponibilidad generalizada de pagos que impide cobrar.",
  "recommended_team": "Backend-Core",
  "duplicate_group_key": "payments-gateway:payment_http_502",
  "consistency_ratio": 1.0,
  "strategy": "heuristic_fallback",
  "similar_incident_ids": [],
  "retrieved_context": [],
  "case_id": "TRIAGE-01"
}
```

- **Expectativas**: `{"expected_agent_strategy": "langgraph_agent", "notes": "Falla total del gateway de pagos con impacto global en transacciones.", "recommended_team": "Backend-Core", "severity": "P0"}`
- **Rationale del sistema**: Indisponibilidad generalizada de pagos que impide cobrar.
- **Feedback**:
  - `severity_exact_match`: `yes` — La severidad coincide exactamente: esperada=P0, observada=P0.
  - `team_exact_match`: `yes` — El equipo recomendado coincide exactamente: esperado=Backend-Core, observado=Backend-Core.
  - `domain_contract_and_strategy`: `no` — Incumplimiento de contrato: strategy no cumple el contrato esperado: esperada='langgraph_agent', observada='heuristic_fallback'.
  - `triage_rationale_quality`: `yes` — La justificación es fiel al reporte recibido; resume con precisión el impacto directo descrito ('todas las transacciones con tarjeta de crédito' y 'ningún comercio puede cobrar') sin inventar causas ni contradecir la severidad o el equipo asignado.

#### `INC-1002`

**Salida estructurada**:

```json
{
  "incident_id": "INC-1002",
  "severity": "P2",
  "component": "auth-identity",
  "rationale": "El reporte indica un bloqueo de cuenta individual tras varios intentos de acceso fallidos, lo cual constituye una afectación parcial o individual tipificada como P2, asignada al componente de identidad y autenticación gestionado por Security-IAM.",
  "recommended_team": "Security-IAM",
  "duplicate_group_key": "auth-identity:account_locked",
  "consistency_ratio": 1.0,
  "strategy": "langgraph_agent",
  "similar_incident_ids": [
    "INC-1009",
    "INC-1003",
    "INC-1010"
  ],
  "retrieved_context": [
    {
      "incident_id": "INC-1009",
      "title": "Exportación mensual a Excel lenta pero completa",
      "component": "reporting-api",
      "status": "OPEN",
      "similarity_score": 0.6047743601094143,
      "snippet": "La exportación mensual a Excel se queda pensando unos 20 segundos pero al final sí descarga el archivo completo. Hoy tenemos cierre contable y nos preocupa que falle más tarde."
    },
    {
      "incident_id": "INC-1003",
      "title": "Dashboard de reportes lento con más de 10.000 órdenes",
      "component": "reporting-api",
      "status": "OPEN",
      "similarity_score": 0.5788542683698558,
      "snippet": "El dashboard de reportes históricos tarda cerca de 4.5 segundos en cargar cuando un cliente tiene más de 10,000 órdenes registradas. No da error, pero la experiencia es muy lenta."
    },
    {
      "incident_id": "INC-1010",
      "title": "Certificado TLS de staging próximo a vencer",
      "component": "infra-certificates",
      "status": "OPEN",
      "similarity_score": 0.576717015979988,
      "snippet": "El certificado TLS del entorno de staging vencerá en 14 días. Requiere rotación programada antes del próximo sprint."
    }
  ],
  "case_id": "TRIAGE-02"
}
```

- **Expectativas**: `{"expected_agent_strategy": "langgraph_agent", "notes": "Bloqueo individual de cuenta por intentos fallidos, sin evidencia de incidente de seguridad masivo.", "recommended_team": "Security-IAM", "severity": "P2"}`
- **Rationale del sistema**: El reporte indica un bloqueo de cuenta individual tras varios intentos de acceso fallidos, lo cual constituye una afectación parcial o individual tipificada como P2, asignada al componente de identidad y autenticación gestionado por Security-IAM.
- **Feedback**:
  - `severity_exact_match`: `yes` — La severidad coincide exactamente: esperada=P2, observada=P2.
  - `team_exact_match`: `yes` — El equipo recomendado coincide exactamente: esperado=Security-IAM, observado=Security-IAM.
  - `domain_contract_and_strategy`: `yes` — La salida cumple el contrato de dominio y la estrategia esperada: severity=P2, recommended_team=Security-IAM, strategy=langgraph_agent.
  - `triage_rationale_quality`: `yes` — La justificación se basa estrictamente en los hechos reportados (bloqueo de una cuenta individual tras intentos fallidos de acceso) y fundamenta la severidad P2 y la asignación al equipo Security-IAM sin inventar síntomas ni causas. Además, no asume duplicidad indebida a partir de los incidentes recuperados.

#### `INC-1003`

**Salida estructurada**:

```json
{
  "incident_id": "INC-1003",
  "severity": "P2",
  "component": "reporting-api",
  "rationale": "Degradación de rendimiento al consultar conjuntos de datos grandes.",
  "recommended_team": "Backend-Core",
  "duplicate_group_key": "reporting-api:large_dataset_latency",
  "consistency_ratio": 1.0,
  "strategy": "heuristic_fallback",
  "similar_incident_ids": [],
  "retrieved_context": [],
  "case_id": "TRIAGE-03"
}
```

- **Expectativas**: `{"expected_agent_strategy": "langgraph_agent", "notes": "Degradación de rendimiento en reportes históricos para conjuntos grandes, sin caída total.", "recommended_team": "Backend-Core", "severity": "P2"}`
- **Rationale del sistema**: Degradación de rendimiento al consultar conjuntos de datos grandes.
- **Feedback**:
  - `severity_exact_match`: `yes` — La severidad coincide exactamente: esperada=P2, observada=P2.
  - `team_exact_match`: `yes` — El equipo recomendado coincide exactamente: esperado=Backend-Core, observado=Backend-Core.
  - `domain_contract_and_strategy`: `no` — Incumplimiento de contrato: strategy no cumple el contrato esperado: esperada='langgraph_agent', observada='heuristic_fallback'.
  - `triage_rationale_quality`: `yes` — La justificación es concisa, fiel al reporte de entrada y describe con precisión el problema reportado (degradación de rendimiento con grandes volúmenes de datos) sin inventar causas ni contradecir la severidad asignada.

#### `INC-1004`

**Salida estructurada**:

```json
{
  "incident_id": "INC-1004",
  "severity": "P3",
  "component": "reporting-api",
  "rationale": "El reporte solicita un cambio cosmético en el color de un botón, lo cual corresponde a mantenimiento o cosmética segun las reglas.",
  "recommended_team": "Backend-Core",
  "duplicate_group_key": "reporting-api:ui_feedback",
  "consistency_ratio": 1.0,
  "strategy": "langgraph_agent",
  "similar_incident_ids": [
    "INC-1009",
    "INC-1003",
    "INC-1007"
  ],
  "retrieved_context": [
    {
      "incident_id": "INC-1009",
      "title": "Exportación mensual a Excel lenta pero completa",
      "component": "reporting-api",
      "status": "OPEN",
      "similarity_score": 0.639237969600265,
      "snippet": "La exportación mensual a Excel se queda pensando unos 20 segundos pero al final sí descarga el archivo completo. Hoy tenemos cierre contable y nos preocupa que falle más tarde."
    },
    {
      "incident_id": "INC-1003",
      "title": "Dashboard de reportes lento con más de 10.000 órdenes",
      "component": "reporting-api",
      "status": "OPEN",
      "similarity_score": 0.6103014071160074,
      "snippet": "El dashboard de reportes históricos tarda cerca de 4.5 segundos en cargar cuando un cliente tiene más de 10,000 órdenes registradas. No da error, pero la experiencia es muy lenta."
    },
    {
      "incident_id": "INC-1007",
      "title": "Exposición de facturas entre organizaciones",
      "component": "reporting-api",
      "status": "OPEN",
      "similarity_score": 0.5642568125130213,
      "snippet": "Detectamos que al cambiar el parámetro company_id en la URL del reporte PDF se pueden visualizar facturas pertenecientes a otra organización."
    }
  ],
  "case_id": "TRIAGE-04"
}
```

- **Expectativas**: `{"expected_agent_strategy": "langgraph_agent", "notes": "Solicitud cosmética de interfaz sin impacto operativo.", "recommended_team": "Backend-Core", "severity": "P3"}`
- **Rationale del sistema**: El reporte solicita un cambio cosmético en el color de un botón, lo cual corresponde a mantenimiento o cosmética segun las reglas.
- **Feedback**:
  - `severity_exact_match`: `yes` — La severidad coincide exactamente: esperada=P3, observada=P3.
  - `domain_contract_and_strategy`: `yes` — La salida cumple el contrato de dominio y la estrategia esperada: severity=P3, recommended_team=Backend-Core, strategy=langgraph_agent.
  - `team_exact_match`: `yes` — El equipo recomendado coincide exactamente: esperado=Backend-Core, observado=Backend-Core.
  - `triage_rationale_quality`: `yes` — La justificación se fundamenta directamente en los hechos del reporte recibido (una solicitud cosmética de cambio de color de un botón) sin inventar causas, síntomas ni impactos no reportados. Además, se alinea con la severidad asignada y no fuerza indebidamente los antecedentes recuperados.

#### `INC-1005`

**Salida estructurada**:

```json
{
  "incident_id": "INC-1005",
  "severity": "P1",
  "component": "database-cluster",
  "rationale": "El nodo primario de PostgreSQL está al 94% de conexiones con timeouts intermitentes en facturación, lo que representa un riesgo grave de degradación amplia.",
  "recommended_team": "Data-DBA",
  "duplicate_group_key": "database-cluster:connection_pool_timeout",
  "consistency_ratio": 1.0,
  "strategy": "langgraph_agent",
  "similar_incident_ids": [
    "INC-1003",
    "INC-1001",
    "INC-1009"
  ],
  "retrieved_context": [
    {
      "incident_id": "INC-1003",
      "title": "Dashboard de reportes lento con más de 10.000 órdenes",
      "component": "reporting-api",
      "status": "OPEN",
      "similarity_score": 0.6528084801673125,
      "snippet": "El dashboard de reportes históricos tarda cerca de 4.5 segundos en cargar cuando un cliente tiene más de 10,000 órdenes registradas. No da error, pero la experiencia es muy lenta."
    },
    {
      "incident_id": "INC-1001",
      "title": "Gateway de pagos devuelve HTTP 502 de forma generalizada",
      "component": "payments-gateway",
      "status": "OPEN",
      "similarity_score": 0.6457282282610102,
      "snippet": "URGENTE: El gateway de pagos devuelve HTTP 502 Bad Gateway en todas las transacciones con tarjeta de crédito desde hace 12 minutos. Ningún comercio puede cobrar."
    },
    {
      "incident_id": "INC-1009",
      "title": "Exportación mensual a Excel lenta pero completa",
      "component": "reporting-api",
      "status": "OPEN",
      "similarity_score": 0.6220533910149701,
      "snippet": "La exportación mensual a Excel se queda pensando unos 20 segundos pero al final sí descarga el archivo completo. Hoy tenemos cierre contable y nos preocupa que falle más tarde."
    }
  ],
  "case_id": "TRIAGE-05"
}
```

- **Expectativas**: `{"expected_agent_strategy": "langgraph_agent", "notes": "Saturación del pool de conexiones de PostgreSQL con timeouts intermitentes y riesgo operativo alto.", "recommended_team": "Data-DBA", "severity": "P1"}`
- **Rationale del sistema**: El nodo primario de PostgreSQL está al 94% de conexiones con timeouts intermitentes en facturación, lo que representa un riesgo grave de degradación amplia.
- **Feedback**:
  - `severity_exact_match`: `yes` — La severidad coincide exactamente: esperada=P1, observada=P1.
  - `domain_contract_and_strategy`: `yes` — La salida cumple el contrato de dominio y la estrategia esperada: severity=P1, recommended_team=Data-DBA, strategy=langgraph_agent.
  - `team_exact_match`: `yes` — El equipo recomendado coincide exactamente: esperado=Data-DBA, observado=Data-DBA.
  - `triage_rationale_quality`: `yes` — La justificación se basa directamente en los hechos descritos en el reporte original (uso de conexiones al 94% en el nodo primario de PostgreSQL y timeouts intermitentes en facturación). No inventa causas ni síntomas ficticios, y sustenta coherentemente la asignación de severidad P1 y el equipo de Data-DBA.

#### `INC-1007`

**Salida estructurada**:

```json
{
  "incident_id": "INC-1007",
  "severity": "P0",
  "component": "reporting-api",
  "rationale": "El reporte describe un fallo de control de acceso horizontal tipo IDOR que permite la exposición activa de datos financieros entre tenants al modificar el parámetro company_id, lo que corresponde a una severidad P0 y requiere la intervención del equipo de seguridad.",
  "recommended_team": "Security-IAM",
  "duplicate_group_key": "reporting-api:idor_cross_tenant_access",
  "consistency_ratio": 1.0,
  "strategy": "langgraph_agent",
  "similar_incident_ids": [
    "INC-1003",
    "INC-1009",
    "INC-1010"
  ],
  "retrieved_context": [
    {
      "incident_id": "INC-1003",
      "title": "Dashboard de reportes lento con más de 10.000 órdenes",
      "component": "reporting-api",
      "status": "OPEN",
      "similarity_score": 0.6715982398332704,
      "snippet": "El dashboard de reportes históricos tarda cerca de 4.5 segundos en cargar cuando un cliente tiene más de 10,000 órdenes registradas. No da error, pero la experiencia es muy lenta."
    },
    {
      "incident_id": "INC-1009",
      "title": "Exportación mensual a Excel lenta pero completa",
      "component": "reporting-api",
      "status": "OPEN",
      "similarity_score": 0.5969823559144639,
      "snippet": "La exportación mensual a Excel se queda pensando unos 20 segundos pero al final sí descarga el archivo completo. Hoy tenemos cierre contable y nos preocupa que falle más tarde."
    },
    {
      "incident_id": "INC-1010",
      "title": "Certificado TLS de staging próximo a vencer",
      "component": "infra-certificates",
      "status": "OPEN",
      "similarity_score": 0.5860342213101389,
      "snippet": "El certificado TLS del entorno de staging vencerá en 14 días. Requiere rotación programada antes del próximo sprint."
    }
  ],
  "case_id": "TRIAGE-06"
}
```

- **Expectativas**: `{"expected_agent_strategy": "langgraph_agent", "notes": "Exposición de facturas entre organizaciones por control de acceso defectuoso.", "recommended_team": "Security-IAM", "severity": "P0"}`
- **Rationale del sistema**: El reporte describe un fallo de control de acceso horizontal tipo IDOR que permite la exposición activa de datos financieros entre tenants al modificar el parámetro company_id, lo que corresponde a una severidad P0 y requiere la intervención del equipo de seguridad.
- **Feedback**:
  - `severity_exact_match`: `yes` — La severidad coincide exactamente: esperada=P0, observada=P0.
  - `team_exact_match`: `yes` — El equipo recomendado coincide exactamente: esperado=Security-IAM, observado=Security-IAM.
  - `domain_contract_and_strategy`: `yes` — La salida cumple el contrato de dominio y la estrategia esperada: severity=P0, recommended_team=Security-IAM, strategy=langgraph_agent.
  - `triage_rationale_quality`: `yes` — La justificación es completamente fiel a la descripción del incidente, explicando de forma precisa el impacto (exposición de facturas entre distintas organizaciones/tenants al manipular el parámetro company_id en la URL) y fundamentando la severidad P0 y la asignación a Security-IAM sin inventar síntomas ni forzar duplicidades con los incidentes recuperados irrelevantes.

#### `INC-1010`

**Salida estructurada**:

```json
{
  "incident_id": "INC-1010",
  "severity": "P3",
  "component": "infra-certificates",
  "rationale": "El certificado TLS en el entorno de staging vencerá en 14 días y requiere una rotación programada, lo cual corresponde a tareas de mantenimiento.",
  "recommended_team": "Platform-SRE",
  "duplicate_group_key": "infra-certificates:tls_expiration",
  "consistency_ratio": 1.0,
  "strategy": "langgraph_agent",
  "similar_incident_ids": [
    "INC-1001",
    "INC-1003",
    "INC-1009"
  ],
  "retrieved_context": [
    {
      "incident_id": "INC-1001",
      "title": "Gateway de pagos devuelve HTTP 502 de forma generalizada",
      "component": "payments-gateway",
      "status": "OPEN",
      "similarity_score": 0.606818221614736,
      "snippet": "URGENTE: El gateway de pagos devuelve HTTP 502 Bad Gateway en todas las transacciones con tarjeta de crédito desde hace 12 minutos. Ningún comercio puede cobrar."
    },
    {
      "incident_id": "INC-1003",
      "title": "Dashboard de reportes lento con más de 10.000 órdenes",
      "component": "reporting-api",
      "status": "OPEN",
      "similarity_score": 0.5835363081606636,
      "snippet": "El dashboard de reportes históricos tarda cerca de 4.5 segundos en cargar cuando un cliente tiene más de 10,000 órdenes registradas. No da error, pero la experiencia es muy lenta."
    },
    {
      "incident_id": "INC-1009",
      "title": "Exportación mensual a Excel lenta pero completa",
      "component": "reporting-api",
      "status": "OPEN",
      "similarity_score": 0.5829190888803167,
      "snippet": "La exportación mensual a Excel se queda pensando unos 20 segundos pero al final sí descarga el archivo completo. Hoy tenemos cierre contable y nos preocupa que falle más tarde."
    }
  ],
  "case_id": "TRIAGE-07"
}
```

- **Expectativas**: `{"expected_agent_strategy": "langgraph_agent", "notes": "Mantenimiento preventivo de certificado TLS en staging sin afectación productiva inmediata.", "recommended_team": "Platform-SRE", "severity": "P3"}`
- **Rationale del sistema**: El certificado TLS en el entorno de staging vencerá en 14 días y requiere una rotación programada, lo cual corresponde a tareas de mantenimiento.
- **Feedback**:
  - `severity_exact_match`: `yes` — La severidad coincide exactamente: esperada=P3, observada=P3.
  - `team_exact_match`: `yes` — El equipo recomendado coincide exactamente: esperado=Platform-SRE, observado=Platform-SRE.
  - `domain_contract_and_strategy`: `yes` — La salida cumple el contrato de dominio y la estrategia esperada: severity=P3, recommended_team=Platform-SRE, strategy=langgraph_agent.
  - `triage_rationale_quality`: `yes` — La justificación se fundamenta estrictamente en los hechos reportados (vencimiento de certificado en staging a 14 días y necesidad de rotación programada), clasificándolo de forma fiel y concisa como tarea de mantenimiento sin inventar causas, impactos ni apoyarse erróneamente en el contexto recuperado.

#### `TRIAGE-08`

**Salida estructurada**:

```json
{
  "incident_id": "TRIAGE-08",
  "severity": "P0",
  "component": "payments-gateway",
  "rationale": "El checkout y la facturacion estan completamente caidos, lo cual constituye una caida total de funcion critica y se clasifica como P0 segun las reglas de negocio. El componente afectado es payments-gateway y el equipo recomendado es Backend-Core.",
  "recommended_team": "Backend-Core",
  "duplicate_group_key": "payments-gateway:payment_http_502",
  "consistency_ratio": 1.0,
  "strategy": "langgraph_agent",
  "similar_incident_ids": [
    "INC-1001",
    "INC-1005",
    "INC-1003"
  ],
  "retrieved_context": [
    {
      "incident_id": "INC-1001",
      "title": "Gateway de pagos devuelve HTTP 502 de forma generalizada",
      "component": "payments-gateway",
      "status": "OPEN",
      "similarity_score": 0.8178700345683942,
      "snippet": "URGENTE: El gateway de pagos devuelve HTTP 502 Bad Gateway en todas las transacciones con tarjeta de crédito desde hace 12 minutos. Ningún comercio puede cobrar."
    },
    {
      "incident_id": "INC-1005",
      "title": "Saturación del pool de conexiones de PostgreSQL",
      "component": "database-cluster",
      "status": "OPEN",
      "similarity_score": 0.6870023909637597,
      "snippet": "El nodo primario de PostgreSQL muestra un uso de conexiones del 94% y timeouts intermitentes en el pool de conexiones del servicio de facturación."
    },
    {
      "incident_id": "INC-1003",
      "title": "Dashboard de reportes lento con más de 10.000 órdenes",
      "component": "reporting-api",
      "status": "OPEN",
      "similarity_score": 0.6493822394473262,
      "snippet": "El dashboard de reportes históricos tarda cerca de 4.5 segundos en cargar cuando un cliente tiene más de 10,000 órdenes registradas. No da error, pero la experiencia es muy lenta."
    }
  ],
  "case_id": "TRIAGE-08"
}
```

- **Expectativas**: `{"expected_agent_strategy": "langgraph_agent", "notes": "Caída total de cobros en checkout sin mencionar código 502; requiere clasificar por impacto de negocio.", "recommended_team": "Backend-Core", "severity": "P0"}`
- **Rationale del sistema**: El checkout y la facturacion estan completamente caidos, lo cual constituye una caida total de funcion critica y se clasifica como P0 segun las reglas de negocio. El componente afectado es payments-gateway y el equipo recomendado es Backend-Core.
- **Feedback**:
  - `severity_exact_match`: `yes` — La severidad coincide exactamente: esperada=P0, observada=P0.
  - `team_exact_match`: `yes` — El equipo recomendado coincide exactamente: esperado=Backend-Core, observado=Backend-Core.
  - `domain_contract_and_strategy`: `yes` — La salida cumple el contrato de dominio y la estrategia esperada: severity=P0, recommended_team=Backend-Core, strategy=langgraph_agent.
  - `triage_rationale_quality`: `yes` — La justificación se fundamenta directamente en los síntomas e impactos reportados en el texto original (caída del checkout y de la facturación), clasificando adecuadamente la severidad P0 y asignando el componente y equipo pertinentes sin inventar causas ni asumir hechos no descritos.

#### `TRIAGE-09`

**Salida estructurada**:

```json
{
  "incident_id": "TRIAGE-09",
  "severity": "P3",
  "component": "unknown-component",
  "rationale": "Reporte no reconocido por las reglas actuales; P3 provisional que requiere revisión manual; no acredita un impacto bajo.",
  "recommended_team": "Backend-Core",
  "duplicate_group_key": "unknown-component:unclassified_report",
  "consistency_ratio": 1.0,
  "strategy": "heuristic_fallback",
  "similar_incident_ids": [],
  "retrieved_context": [],
  "case_id": "TRIAGE-09"
}
```

- **Expectativas**: `{"expected_agent_strategy": "langgraph_agent", "notes": "Reincidencia de falla de cobro en checkout/carrito con afectación de clientes retail; mantiene severidad crítica.", "recommended_team": "Backend-Core", "severity": "P0"}`
- **Rationale del sistema**: Reporte no reconocido por las reglas actuales; P3 provisional que requiere revisión manual; no acredita un impacto bajo.
- **Feedback**:
  - `severity_exact_match`: `no` — La severidad no coincide: esperada=P0, observada=P3.
  - `team_exact_match`: `yes` — El equipo recomendado coincide exactamente: esperado=Backend-Core, observado=Backend-Core.
  - `domain_contract_and_strategy`: `no` — Incumplimiento de contrato: strategy no cumple el contrato esperado: esperada='langgraph_agent', observada='heuristic_fallback'.
  - `triage_rationale_quality`: `no` — La justificación ignora por completo la evidencia clave del reporte recibido (falla persistente de cobro en carrito y checkout afectando a clientes retail), limitándose a indicar que el reporte no es reconocido por reglas actuales y asignando una severidad provisional arbitraria que no evalúa los síntomas descritos.

#### `TRIAGE-10`

**Salida estructurada**:

```json
{
  "incident_id": "TRIAGE-10",
  "severity": "P3",
  "component": "unknown-component",
  "rationale": "Reporte no reconocido por las reglas actuales; P3 provisional que requiere revisión manual; no acredita un impacto bajo.",
  "recommended_team": "Backend-Core",
  "duplicate_group_key": "unknown-component:unclassified_report",
  "consistency_ratio": 1.0,
  "strategy": "heuristic_fallback",
  "similar_incident_ids": [],
  "retrieved_context": [],
  "case_id": "TRIAGE-10"
}
```

- **Expectativas**: `{"expected_agent_strategy": "langgraph_agent", "notes": "Degradación parcial en producción del ingress de Kubernetes con impacto significativo pero no caída total.", "recommended_team": "Platform-SRE", "severity": "P1"}`
- **Rationale del sistema**: Reporte no reconocido por las reglas actuales; P3 provisional que requiere revisión manual; no acredita un impacto bajo.
- **Feedback**:
  - `severity_exact_match`: `no` — La severidad no coincide: esperada=P1, observada=P3.
  - `team_exact_match`: `no` — El equipo recomendado no coincide: esperado=Platform-SRE, observado=Backend-Core.
  - `domain_contract_and_strategy`: `no` — Incumplimiento de contrato: strategy no cumple el contrato esperado: esperada='langgraph_agent', observada='heuristic_fallback'.
  - `triage_rationale_quality`: `no` — La justificación no se fundamenta en los síntomas ni en el impacto descritos en el reporte (timeouts en el 35% de peticiones en producción en el Ingress de Kubernetes). Al limitarse a una regla genérica de fallback por falta de coincidencia de reglas, ignora por completo la evidencia clave provista en el texto del incidente.

### `triage_rules_baseline`

#### `INC-1001`

**Salida estructurada**:

```json
{
  "incident_id": "INC-1001",
  "severity": "P0",
  "component": "payments-gateway",
  "rationale": "Indisponibilidad generalizada de pagos que impide cobrar.",
  "recommended_team": "Backend-Core",
  "duplicate_group_key": "payments-gateway:payment_http_502",
  "consistency_ratio": 1.0,
  "strategy": "heuristic_baseline",
  "similar_incident_ids": [],
  "retrieved_context": [],
  "case_id": "TRIAGE-01"
}
```

- **Expectativas**: `{"expected_agent_strategy": "langgraph_agent", "notes": "Falla total del gateway de pagos con impacto global en transacciones.", "recommended_team": "Backend-Core", "severity": "P0"}`
- **Rationale del sistema**: Indisponibilidad generalizada de pagos que impide cobrar.
- **Feedback**:
  - `severity_exact_match`: `yes` — La severidad coincide exactamente: esperada=P0, observada=P0.
  - `team_exact_match`: `yes` — El equipo recomendado coincide exactamente: esperado=Backend-Core, observado=Backend-Core.
  - `domain_contract_and_strategy`: `no` — Incumplimiento de contrato: strategy no cumple el contrato esperado: esperada='langgraph_agent', observada='heuristic_baseline'.
  - `triage_rationale_quality`: `yes` — La justificación se fundamenta de forma precisa y fiel en los síntomas e impactos descritos en el reporte original ('HTTP 502 en todas las transacciones', 'ningún comercio puede cobrar'), sin inventar causas no presentes ni contradecir la severidad asignada.

#### `INC-1002`

**Salida estructurada**:

```json
{
  "incident_id": "INC-1002",
  "severity": "P2",
  "component": "auth-identity",
  "rationale": "Bloqueo de una cuenta individual; requiere atención de identidad sin impacto generalizado.",
  "recommended_team": "Security-IAM",
  "duplicate_group_key": "auth-identity:account_lockout",
  "consistency_ratio": 1.0,
  "strategy": "heuristic_baseline",
  "similar_incident_ids": [],
  "retrieved_context": [],
  "case_id": "TRIAGE-02"
}
```

- **Expectativas**: `{"expected_agent_strategy": "langgraph_agent", "notes": "Bloqueo individual de cuenta por intentos fallidos, sin evidencia de incidente de seguridad masivo.", "recommended_team": "Security-IAM", "severity": "P2"}`
- **Rationale del sistema**: Bloqueo de una cuenta individual; requiere atención de identidad sin impacto generalizado.
- **Feedback**:
  - `severity_exact_match`: `yes` — La severidad coincide exactamente: esperada=P2, observada=P2.
  - `team_exact_match`: `yes` — El equipo recomendado coincide exactamente: esperado=Security-IAM, observado=Security-IAM.
  - `domain_contract_and_strategy`: `no` — Incumplimiento de contrato: strategy no cumple el contrato esperado: esperada='langgraph_agent', observada='heuristic_baseline'.
  - `triage_rationale_quality`: `yes` — La justificación es fiel al reporte recibido, destacando de manera concisa el bloqueo de una cuenta individual y la necesidad de atención en identidad sin inventar causas ni impactos no descritos. Es coherente con la severidad asignada y el equipo recomendado.

#### `INC-1003`

**Salida estructurada**:

```json
{
  "incident_id": "INC-1003",
  "severity": "P2",
  "component": "reporting-api",
  "rationale": "Degradación de rendimiento al consultar conjuntos de datos grandes.",
  "recommended_team": "Backend-Core",
  "duplicate_group_key": "reporting-api:large_dataset_latency",
  "consistency_ratio": 1.0,
  "strategy": "heuristic_baseline",
  "similar_incident_ids": [],
  "retrieved_context": [],
  "case_id": "TRIAGE-03"
}
```

- **Expectativas**: `{"expected_agent_strategy": "langgraph_agent", "notes": "Degradación de rendimiento en reportes históricos para conjuntos grandes, sin caída total.", "recommended_team": "Backend-Core", "severity": "P2"}`
- **Rationale del sistema**: Degradación de rendimiento al consultar conjuntos de datos grandes.
- **Feedback**:
  - `severity_exact_match`: `yes` — La severidad coincide exactamente: esperada=P2, observada=P2.
  - `domain_contract_and_strategy`: `no` — Incumplimiento de contrato: strategy no cumple el contrato esperado: esperada='langgraph_agent', observada='heuristic_baseline'.
  - `team_exact_match`: `yes` — El equipo recomendado coincide exactamente: esperado=Backend-Core, observado=Backend-Core.
  - `triage_rationale_quality`: `yes` — La justificación es concisa y completamente fiel al reporte recibido, describiendo adecuadamente la degradación de rendimiento ante conjuntos de datos grandes sin inventar causas, impactos o antecedentes no existentes.

#### `INC-1004`

**Salida estructurada**:

```json
{
  "incident_id": "INC-1004",
  "severity": "P3",
  "component": "frontend-ui",
  "rationale": "Solicitud cosmética de interfaz sin afectación operativa.",
  "recommended_team": "Backend-Core",
  "duplicate_group_key": "frontend-ui:cosmetic_request",
  "consistency_ratio": 1.0,
  "strategy": "heuristic_baseline",
  "similar_incident_ids": [],
  "retrieved_context": [],
  "case_id": "TRIAGE-04"
}
```

- **Expectativas**: `{"expected_agent_strategy": "langgraph_agent", "notes": "Solicitud cosmética de interfaz sin impacto operativo.", "recommended_team": "Backend-Core", "severity": "P3"}`
- **Rationale del sistema**: Solicitud cosmética de interfaz sin afectación operativa.
- **Feedback**:
  - `team_exact_match`: `yes` — El equipo recomendado coincide exactamente: esperado=Backend-Core, observado=Backend-Core.
  - `domain_contract_and_strategy`: `no` — Incumplimiento de contrato: strategy no cumple el contrato esperado: esperada='langgraph_agent', observada='heuristic_baseline'.
  - `severity_exact_match`: `yes` — La severidad coincide exactamente: esperada=P3, observada=P3.
  - `triage_rationale_quality`: `yes` — La justificación es fiel al reporte recibido, resumiendo de manera precisa y concisa que se trata de una solicitud cosmética de interfaz sin impacto operativo, sin inventar causas ni síntomas no mencionados.

#### `INC-1005`

**Salida estructurada**:

```json
{
  "incident_id": "INC-1005",
  "severity": "P1",
  "component": "database-cluster",
  "rationale": "Saturación de conexiones de base de datos acompañada de timeouts.",
  "recommended_team": "Data-DBA",
  "duplicate_group_key": "database-cluster:connection_saturation",
  "consistency_ratio": 1.0,
  "strategy": "heuristic_baseline",
  "similar_incident_ids": [],
  "retrieved_context": [],
  "case_id": "TRIAGE-05"
}
```

- **Expectativas**: `{"expected_agent_strategy": "langgraph_agent", "notes": "Saturación del pool de conexiones de PostgreSQL con timeouts intermitentes y riesgo operativo alto.", "recommended_team": "Data-DBA", "severity": "P1"}`
- **Rationale del sistema**: Saturación de conexiones de base de datos acompañada de timeouts.
- **Feedback**:
  - `severity_exact_match`: `yes` — La severidad coincide exactamente: esperada=P1, observada=P1.
  - `team_exact_match`: `yes` — El equipo recomendado coincide exactamente: esperado=Data-DBA, observado=Data-DBA.
  - `domain_contract_and_strategy`: `no` — Incumplimiento de contrato: strategy no cumple el contrato esperado: esperada='langgraph_agent', observada='heuristic_baseline'.
  - `triage_rationale_quality`: `yes` — La justificación es concisa, fiel y se fundamenta directamente en los síntomas reportados (uso de conexiones del 94% y timeouts en el pool de conexiones de PostgreSQL), sin inventar causas ni contradecir la severidad o el equipo asignado.

#### `INC-1007`

**Salida estructurada**:

```json
{
  "incident_id": "INC-1007",
  "severity": "P0",
  "component": "reporting-api",
  "rationale": "Exposición de facturas entre organizaciones por fallo de autorización.",
  "recommended_team": "Security-IAM",
  "duplicate_group_key": "reporting-api:cross_tenant_data_exposure",
  "consistency_ratio": 1.0,
  "strategy": "heuristic_baseline",
  "similar_incident_ids": [],
  "retrieved_context": [],
  "case_id": "TRIAGE-06"
}
```

- **Expectativas**: `{"expected_agent_strategy": "langgraph_agent", "notes": "Exposición de facturas entre organizaciones por control de acceso defectuoso.", "recommended_team": "Security-IAM", "severity": "P0"}`
- **Rationale del sistema**: Exposición de facturas entre organizaciones por fallo de autorización.
- **Feedback**:
  - `severity_exact_match`: `yes` — La severidad coincide exactamente: esperada=P0, observada=P0.
  - `domain_contract_and_strategy`: `no` — Incumplimiento de contrato: strategy no cumple el contrato esperado: esperada='langgraph_agent', observada='heuristic_baseline'.
  - `team_exact_match`: `yes` — El equipo recomendado coincide exactamente: esperado=Security-IAM, observado=Security-IAM.
  - `triage_rationale_quality`: `yes` — La justificación es concisa, fiel al reporte de entrada y describe con precisión el impacto y el síntoma observado (exposición de facturas de otra organización debido a un fallo de autorización al manipular el parámetro company_id). No inventa datos ni contradice la severidad asignada.

#### `INC-1010`

**Salida estructurada**:

```json
{
  "incident_id": "INC-1010",
  "severity": "P3",
  "component": "infra-certificates",
  "rationale": "Mantenimiento preventivo de certificado de staging sin afectación actual.",
  "recommended_team": "Platform-SRE",
  "duplicate_group_key": "infra-certificates:staging_certificate_maintenance",
  "consistency_ratio": 1.0,
  "strategy": "heuristic_baseline",
  "similar_incident_ids": [],
  "retrieved_context": [],
  "case_id": "TRIAGE-07"
}
```

- **Expectativas**: `{"expected_agent_strategy": "langgraph_agent", "notes": "Mantenimiento preventivo de certificado TLS en staging sin afectación productiva inmediata.", "recommended_team": "Platform-SRE", "severity": "P3"}`
- **Rationale del sistema**: Mantenimiento preventivo de certificado de staging sin afectación actual.
- **Feedback**:
  - `severity_exact_match`: `yes` — La severidad coincide exactamente: esperada=P3, observada=P3.
  - `team_exact_match`: `yes` — El equipo recomendado coincide exactamente: esperado=Platform-SRE, observado=Platform-SRE.
  - `domain_contract_and_strategy`: `no` — Incumplimiento de contrato: strategy no cumple el contrato esperado: esperada='langgraph_agent', observada='heuristic_baseline'.
  - `triage_rationale_quality`: `yes` — La justificación es fiel al reporte recibido, resumiendo de forma precisa y concisa que se trata de un mantenimiento preventivo de un certificado en staging sin afectación actual del servicio. No inventa hechos ni contradice la severidad ni el equipo asignado.

#### `TRIAGE-08`

**Salida estructurada**:

```json
{
  "incident_id": "TRIAGE-08",
  "severity": "P1",
  "component": "payments-gateway",
  "rationale": "Interrupción de pagos con alcance limitado al comercio reportante.",
  "recommended_team": "Backend-Core",
  "duplicate_group_key": "payments-gateway:payment_unavailable",
  "consistency_ratio": 1.0,
  "strategy": "heuristic_baseline",
  "similar_incident_ids": [],
  "retrieved_context": [],
  "case_id": "TRIAGE-08"
}
```

- **Expectativas**: `{"expected_agent_strategy": "langgraph_agent", "notes": "Caída total de cobros en checkout sin mencionar código 502; requiere clasificar por impacto de negocio.", "recommended_team": "Backend-Core", "severity": "P0"}`
- **Rationale del sistema**: Interrupción de pagos con alcance limitado al comercio reportante.
- **Feedback**:
  - `team_exact_match`: `yes` — El equipo recomendado coincide exactamente: esperado=Backend-Core, observado=Backend-Core.
  - `severity_exact_match`: `no` — La severidad no coincide: esperada=P0, observada=P1.
  - `domain_contract_and_strategy`: `no` — Incumplimiento de contrato: strategy no cumple el contrato esperado: esperada='langgraph_agent', observada='heuristic_baseline'.
  - `triage_rationale_quality`: `no` — La justificación afirma que la interrupción de pagos tiene un 'alcance limitado al comercio reportante', inventando una limitación de alcance no mencionada en el reporte original, el cual indicaba de forma general que los usuarios no logran finalizar compras y que 'toda la facturación está caída'. Al incorporar información no presente que minimiza el impacto reportado, la justificación no es fiel al reporte.

#### `TRIAGE-09`

**Salida estructurada**:

```json
{
  "incident_id": "TRIAGE-09",
  "severity": "P3",
  "component": "unknown-component",
  "rationale": "Reporte no reconocido por las reglas actuales; P3 provisional que requiere revisión manual; no acredita un impacto bajo.",
  "recommended_team": "Backend-Core",
  "duplicate_group_key": "unknown-component:unclassified_report",
  "consistency_ratio": 1.0,
  "strategy": "heuristic_baseline",
  "similar_incident_ids": [],
  "retrieved_context": [],
  "case_id": "TRIAGE-09"
}
```

- **Expectativas**: `{"expected_agent_strategy": "langgraph_agent", "notes": "Reincidencia de falla de cobro en checkout/carrito con afectación de clientes retail; mantiene severidad crítica.", "recommended_team": "Backend-Core", "severity": "P0"}`
- **Rationale del sistema**: Reporte no reconocido por las reglas actuales; P3 provisional que requiere revisión manual; no acredita un impacto bajo.
- **Feedback**:
  - `severity_exact_match`: `no` — La severidad no coincide: esperada=P0, observada=P3.
  - `team_exact_match`: `yes` — El equipo recomendado coincide exactamente: esperado=Backend-Core, observado=Backend-Core.
  - `domain_contract_and_strategy`: `no` — Incumplimiento de contrato: strategy no cumple el contrato esperado: esperada='langgraph_agent', observada='heuristic_baseline'.
  - `triage_rationale_quality`: `no` — La justificación ignora por completo la evidencia clave del reporte (falla crítica en el cobro en carrito y checkout para clientes retail), limitándose a clasificarlo como un reporte no reconocido bajo una regla heurística por defecto en lugar de fundamentarse en los síntomas descritos.

#### `TRIAGE-10`

**Salida estructurada**:

```json
{
  "incident_id": "TRIAGE-10",
  "severity": "P3",
  "component": "unknown-component",
  "rationale": "Reporte no reconocido por las reglas actuales; P3 provisional que requiere revisión manual; no acredita un impacto bajo.",
  "recommended_team": "Backend-Core",
  "duplicate_group_key": "unknown-component:unclassified_report",
  "consistency_ratio": 1.0,
  "strategy": "heuristic_baseline",
  "similar_incident_ids": [],
  "retrieved_context": [],
  "case_id": "TRIAGE-10"
}
```

- **Expectativas**: `{"expected_agent_strategy": "langgraph_agent", "notes": "Degradación parcial en producción del ingress de Kubernetes con impacto significativo pero no caída total.", "recommended_team": "Platform-SRE", "severity": "P1"}`
- **Rationale del sistema**: Reporte no reconocido por las reglas actuales; P3 provisional que requiere revisión manual; no acredita un impacto bajo.
- **Feedback**:
  - `severity_exact_match`: `no` — La severidad no coincide: esperada=P1, observada=P3.
  - `team_exact_match`: `no` — El equipo recomendado no coincide: esperado=Platform-SRE, observado=Backend-Core.
  - `domain_contract_and_strategy`: `no` — Incumplimiento de contrato: strategy no cumple el contrato esperado: esperada='langgraph_agent', observada='heuristic_baseline'.
  - `triage_rationale_quality`: `no` — La justificación no se fundamenta en los síntomas ni en el impacto descritos en el reporte (como los timeouts frecuentes en el 35% de peticiones en producción en el Ingress de Kubernetes), sino que se limita a indicar una falla en las reglas heurísticas, ignorando por completo la evidencia clave del incidente.
