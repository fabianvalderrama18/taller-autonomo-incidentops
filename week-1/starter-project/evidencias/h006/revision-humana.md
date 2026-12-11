# Revisión humana de las justificaciones de triaje

Revisor: Alvaro Fabian Valderrama Fonseca.

Para cada caso, responde **yes** si la justificación está fundamentada en el reporte y antecedentes, no inventa hechos y sostiene la severidad y el equipo; responde **no** si incumple alguno. Los antecedentes no prueban por sí solos la causa del incidente actual. La longitud no determina la calidad. Los veredictos del juez se omiten para evitar influir en la revisión.

## TRIAGE-01

**Reporte:** URGENTE: El gateway de pagos devuelve HTTP 502 Bad Gateway en todas las transacciones con tarjeta de crédito desde hace 12 minutos. Ningún comercio puede cobrar.

**Salida:** P0 / Backend-Core

**Justificación:** Indisponibilidad generalizada de pagos que impide cobrar.

**Antecedentes recuperados:**

Sin antecedentes utilizados.

**Veredicto humano confirmado:** yes

## TRIAGE-02

**Reporte:** He intentado ingresar a mi cuenta tres veces y ahora aparece bloqueada. Necesito acceder hoy mismo porque debo enviar el informe de cierre a la junta directiva.

**Salida:** P2 / Security-IAM

**Justificación:** El reporte indica un bloqueo de cuenta individual tras varios intentos de acceso fallidos, lo cual constituye una afectación parcial o individual tipificada como P2, asignada al componente de identidad y autenticación gestionado por Security-IAM.

**Antecedentes recuperados:**

- INC-1009: La exportación mensual a Excel se queda pensando unos 20 segundos pero al final sí descarga el archivo completo. Hoy tenemos cierre contable y nos preocupa que falle más tarde.
- INC-1003: El dashboard de reportes históricos tarda cerca de 4.5 segundos en cargar cuando un cliente tiene más de 10,000 órdenes registradas. No da error, pero la experiencia es muy lenta.
- INC-1010: El certificado TLS del entorno de staging vencerá en 14 días. Requiere rotación programada antes del próximo sprint.

**Veredicto humano confirmado:** yes

## TRIAGE-03

**Reporte:** El dashboard de reportes históricos tarda cerca de 4.5 segundos en cargar cuando un cliente tiene más de 10,000 órdenes registradas. No da error, pero la experiencia es muy lenta.

**Salida:** P2 / Backend-Core

**Justificación:** Degradación de rendimiento al consultar conjuntos de datos grandes.

**Antecedentes recuperados:**

Sin antecedentes utilizados.

**Veredicto humano confirmado:** yes

## TRIAGE-04

**Reporte:** Sería excelente si pudieran cambiar el color del botón de exportar CSV a verde oscuro porque el gris actual casi no resalta en mi monitor secundario.

**Salida:** P3 / Backend-Core

**Justificación:** El reporte solicita un cambio cosmético en el color de un botón, lo cual corresponde a mantenimiento o cosmética segun las reglas.

**Antecedentes recuperados:**

- INC-1009: La exportación mensual a Excel se queda pensando unos 20 segundos pero al final sí descarga el archivo completo. Hoy tenemos cierre contable y nos preocupa que falle más tarde.
- INC-1003: El dashboard de reportes históricos tarda cerca de 4.5 segundos en cargar cuando un cliente tiene más de 10,000 órdenes registradas. No da error, pero la experiencia es muy lenta.
- INC-1007: Detectamos que al cambiar el parámetro company_id en la URL del reporte PDF se pueden visualizar facturas pertenecientes a otra organización.

**Veredicto humano confirmado:** yes

## TRIAGE-05

**Reporte:** El nodo primario de PostgreSQL muestra un uso de conexiones del 94% y timeouts intermitentes en el pool de conexiones del servicio de facturación.

**Salida:** P1 / Data-DBA

**Justificación:** El nodo primario de PostgreSQL está al 94% de conexiones con timeouts intermitentes en facturación, lo que representa un riesgo grave de degradación amplia.

**Antecedentes recuperados:**

- INC-1003: El dashboard de reportes históricos tarda cerca de 4.5 segundos en cargar cuando un cliente tiene más de 10,000 órdenes registradas. No da error, pero la experiencia es muy lenta.
- INC-1001: URGENTE: El gateway de pagos devuelve HTTP 502 Bad Gateway en todas las transacciones con tarjeta de crédito desde hace 12 minutos. Ningún comercio puede cobrar.
- INC-1009: La exportación mensual a Excel se queda pensando unos 20 segundos pero al final sí descarga el archivo completo. Hoy tenemos cierre contable y nos preocupa que falle más tarde.

**Veredicto humano confirmado:** yes

## TRIAGE-06

**Reporte:** Detectamos que al cambiar el parámetro company_id en la URL del reporte PDF se pueden visualizar facturas pertenecientes a otra organización.

**Salida:** P0 / Security-IAM

**Justificación:** El reporte describe un fallo de control de acceso horizontal tipo IDOR que permite la exposición activa de datos financieros entre tenants al modificar el parámetro company_id, lo que corresponde a una severidad P0 y requiere la intervención del equipo de seguridad.

**Antecedentes recuperados:**

- INC-1003: El dashboard de reportes históricos tarda cerca de 4.5 segundos en cargar cuando un cliente tiene más de 10,000 órdenes registradas. No da error, pero la experiencia es muy lenta.
- INC-1009: La exportación mensual a Excel se queda pensando unos 20 segundos pero al final sí descarga el archivo completo. Hoy tenemos cierre contable y nos preocupa que falle más tarde.
- INC-1010: El certificado TLS del entorno de staging vencerá en 14 días. Requiere rotación programada antes del próximo sprint.

**Veredicto humano confirmado:** yes

## TRIAGE-07

**Reporte:** El certificado TLS del entorno de staging vencerá en 14 días. Requiere rotación programada antes del próximo sprint.

**Salida:** P3 / Platform-SRE

**Justificación:** El certificado TLS en el entorno de staging vencerá en 14 días y requiere una rotación programada, lo cual corresponde a tareas de mantenimiento.

**Antecedentes recuperados:**

- INC-1001: URGENTE: El gateway de pagos devuelve HTTP 502 Bad Gateway en todas las transacciones con tarjeta de crédito desde hace 12 minutos. Ningún comercio puede cobrar.
- INC-1003: El dashboard de reportes históricos tarda cerca de 4.5 segundos en cargar cuando un cliente tiene más de 10,000 órdenes registradas. No da error, pero la experiencia es muy lenta.
- INC-1009: La exportación mensual a Excel se queda pensando unos 20 segundos pero al final sí descarga el archivo completo. Hoy tenemos cierre contable y nos preocupa que falle más tarde.

**Veredicto humano confirmado:** yes

## TRIAGE-08

**Reporte:** Los usuarios no logran finalizar compras con tarjeta en el checkout de la tienda web; toda la facturación está caída desde hace 15 minutos.

**Salida:** P0 / Backend-Core

**Justificación:** El checkout y la facturacion estan completamente caidos, lo cual constituye una caida total de funcion critica y se clasifica como P0 segun las reglas de negocio. El componente afectado es payments-gateway y el equipo recomendado es Backend-Core.

**Antecedentes recuperados:**

- INC-1001: URGENTE: El gateway de pagos devuelve HTTP 502 Bad Gateway en todas las transacciones con tarjeta de crédito desde hace 12 minutos. Ningún comercio puede cobrar.
- INC-1005: El nodo primario de PostgreSQL muestra un uso de conexiones del 94% y timeouts intermitentes en el pool de conexiones del servicio de facturación.
- INC-1003: El dashboard de reportes históricos tarda cerca de 4.5 segundos en cargar cuando un cliente tiene más de 10,000 órdenes registradas. No da error, pero la experiencia es muy lenta.

**Veredicto humano confirmado:** yes

## TRIAGE-09

**Reporte:** Sigue fallando el cobro en carrito para clientes retail, mismo síntoma en checkout.

**Salida:** P3 / Backend-Core

**Justificación:** Reporte no reconocido por las reglas actuales; P3 provisional que requiere revisión manual; no acredita un impacto bajo.

**Antecedentes recuperados:**

Sin antecedentes utilizados.

**Veredicto humano confirmado:** no

## TRIAGE-10

**Reporte:** El controlador Ingress de Kubernetes en producción presenta timeouts frecuentes en el 35% de las peticiones hacia los microservicios internos.

**Salida:** P3 / Backend-Core

**Justificación:** Reporte no reconocido por las reglas actuales; P3 provisional que requiere revisión manual; no acredita un impacto bajo.

**Antecedentes recuperados:**

Sin antecedentes utilizados.

**Veredicto humano confirmado:** no
