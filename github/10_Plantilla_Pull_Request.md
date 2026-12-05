# Resumen

Se incorpora la documentación funcional del proceso MRP del Issue #230 para TechAssembly S.A., con foco en reglas de órdenes de compra y producción, dimensionamiento MOQ/MPQ, Lead Time hábil, control de concurrencia, Backflush, trazabilidad y cierre ACID.

Closes #230

---

# Actividades realizadas
- Análisis del flujo MRP, OC, almacén y OP.
- Formalización RF-01 a RF-13.
- Catálogo RN-OC-01 a RN-OC-05 y RN-OP-01 a RN-OP-06.
- Definición de actores, casos de uso, KPIs y matriz de 9 pruebas unitarias + 5 funcionales.
- Definición de requisitos para PostgreSQL, MongoDB, Neo4j e IA.

# Diagramas generados
- BPMN MRP / OC / Almacén / OP.
- Flujo de cálculo MRP.
- Flujo de órdenes de compra.
- Flujo de órdenes de producción, Backflush y cierre ACID.
- Diagrama de casos de uso.
- Arquitectura de integración.

# Reglas de negocio
Consultar `datos/requisitos_y_reglas_negocio.md`.

# KPIs propuestos
- Exactitud MRP: 100%.
- Cumplimiento de fechas de liberación: >= 96%.
- Incidentes de concurrencia / stock negativo: 0.
- Integridad del Kardex: 100%.
- OP cerradas sin inconsistencia de secuencia/Backflush: >= 98%.

# Relación con IA
Recomendaciones de proveedor alternativo homologado, alertas de exceso por caída de demanda dentro del horizonte fijo y priorización explicable de OP que compiten por inventario. Toda decisión que afecte OC/OP requiere validación y autorización humana.

# Relación con Base de Datos
PostgreSQL como fuente transaccional; MongoDB como proyección de eventos/trazabilidad; Neo4j para detección de ciclos BOM. Se incluye modelo lógico, contrato de eventos y DDL propuesto no destructivo pendiente de validación contra migraciones reales.

# Evidencias
Adjuntar resultados reales de `pytest`, capturas del modelo/diagramas y cualquier ejecución en ambiente. La matriz incluida describe casos propuestos, no resultados ejecutados.

# Resultado obtenido
Especificación funcional y artefactos de análisis listos para revisión técnica e integración con los equipos de IA y Bases de Datos.
