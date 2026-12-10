> Correspondencia de entrega: el enunciado identifica esta decisión como ADR-006.
> El número 006 ya pertenece a la persistencia PostgreSQL y el 007 al agente de
> triaje; el registro canónico nuevo e inmutable es ADR-008 en
> `docs/adr/008-plataforma-evaluacion-agentes-mlflow.md`.
> Este archivo remite a él, conserva el identificador solicitado y no modifica los
> ADR-006 ni ADR-007 previos.

# ADR-008: Plataforma autohospedada de evaluación de agentes con MLflow

La decisión vigente está registrada en
[`docs/adr/008-plataforma-evaluacion-agentes-mlflow.md`](008-plataforma-evaluacion-agentes-mlflow.md):
MLflow 3 autohospedado con backend SQLite y perfil `eval` aislado junto a `db-eval`,
frente a LangSmith autohospedado, Phoenix y Langfuse. Este archivo es solo el alias de
consulta del identificador solicitado; el contenido normativo, la comparación de
opciones y las consecuencias son los del ADR-008.
