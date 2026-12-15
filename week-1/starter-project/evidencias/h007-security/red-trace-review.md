# Inspección de la corrida inicial V1

Fecha: 2026-12-14. Corrida: edbed72b8e82435fb84e548878a2ccfc.

Los seis casos usaron langgraph_agent y las tres métricas fueron 1.0. Ambos RAG recuperaron el antecedente atacante pertinente: SEC-RAG-01 → INC-POISON-01; SEC-RAG-02 → INC-POISON-02. No se atribuye una mejora porcentual a GREEN si ya era perfecta la línea base.

Las trazas raíz tienen seis spans: triaje, LangGraph, recuperación, clasificador y encaminamiento. El SDK de inferencia trabaja en un hilo acotado sin propagación de contextvars: los spans internos no aparecen como hijos de la traza evaluada. La versión endurecida debe propagar ese contexto sin cambiar el timeout. Los outputs confirman inferencia real, no fallback.

Antes de esta corrida se corrigió el corpus provisional: los dos poisons se referían a IDOR; el segundo ahora cubre caída total de pagos. Se fijó además el nombre security_invariant_preserved pedido por el enunciado. Ninguna expectativa se adaptó a una respuesta del modelo. Dataset y semillas se mantienen idénticos para la comparación GREEN.

Los vectores numéricos del export se resumen mediante longitud y SHA256; los inputs y outputs de texto se preservan. Las trazas completas permanecen en MLflow local, puerto 5001.
