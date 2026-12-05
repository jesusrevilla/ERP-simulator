# Resumen

Documentación completa del proceso ERP Hojas de Ruta (Rutas) del módulo MRP: requerimientos, reglas de negocio, modelado BPMN, KPIs y requisitos para los equipos de Bases de Datos e Inteligencia Artificial.

Closes #226

---

# Actividades Realizadas

- Análisis del proceso de hojas de ruta (operaciones, centros de trabajo y tiempos estándar)
- Levantamiento de requisitos: 16 requerimientos funcionales (RF-01 a RF-16) con prioridad
- Identificación de KPIs
- Definición de reglas de negocio (RN-01 a RN-18) y estatus permitidos
- Definición de pruebas unitarias (PU-01 a PU-18), pruebas funcionales (PF-01 a PF-16) y controles de integridad (DI-01 a DI-12)
- Documentación

---

# Diagramas Generados

- BPMN: `hojas_de_ruta_bpmn.mmd`, `hojas_de_ruta_bpmn.svg` y `hojas_de_ruta_bpmn.png`
- Casos de uso: `172122_casos_de_uso.md`
- Diagramas de flujo: `172122_diagramas_de_flujo.md`

---

# Reglas de Negocio Definidas

| ID | Regla |
|---|---|
| RN-01 | Número único de hoja asignado por el sistema |
| RN-02 a RN-05 | Datos obligatorios, cantidad base mayor que cero, lote mínimo no mayor al máximo y vigencia coherente |
| RN-06 a RN-08 | Operación sin número repetido, centro de trabajo activo y tiempos no negativos |
| RN-09 y RN-10 | Solo materiales de fabricación propia y sin cruce de rangos de lote vigentes |
| RN-11 y RN-12 | Al menos una operación para enviar a revisión; quien crea o modifica la hoja no puede liberarla |
| RN-13 y RN-15 | Una hoja liberada no se edita (nueva versión) y las órdenes conservan su copia de la hoja |
| RN-14 | Solo hojas liberadas y vigentes se usan en planeación y órdenes |
| RN-16 y RN-17 | Sin borrado de hojas con historial u órdenes (solo obsoleta) y motivo obligatorio al bloquear |
| RN-18 | Preparación se cuenta una vez por orden; el tiempo de proceso crece con la cantidad |

Estatus: Borrador → En revisión → Liberada → Bloqueada u Obsoleta.

---

# KPIs Propuestos

- Tiempo de ciclo de liberación (de Borrador a Liberada)
- Exactitud del cálculo de tiempo total (Meta: 100 %)
- Porcentaje de órdenes con selección automática de hoja
- Hojas liberadas con rangos de lote cruzados o centros bloqueados (Meta: 0)
- Hojas liberadas por su propio creador (Meta: 0)
- Materiales de fabricación propia sin hoja liberada
- Cobertura de pruebas unitarias y funcionales de prioridad Alta (Meta: 100 %)

---

# Relación con IA

Los agentes podrán apoyar con alertas y recomendaciones:

- Material de fabricación propia con órdenes planeadas y sin hoja liberada: recomendar crear la hoja.
- Hoja en revisión por demasiado tiempo con órdenes dependientes: recordar al aprobador.
- Hoja liberada que usa un centro de trabajo bloqueado: alertar y recomendar nueva versión o ruta alternativa.
- Tiempo real distinto al estándar: recomendar ajustar los tiempos.
- Hoja en Borrador sin operaciones o sin tiempos: avisar antes del envío a revisión.

La liberación, el bloqueo y el versionado se mantienen como decisiones humanas (RN-12).

---

# Relación con Base de Datos

- Datos necesarios: materiales, centros de trabajo, hojas de ruta, operaciones, componentes por operación, historial de cambios, órdenes de producción (con copia de la hoja), usuarios y roles.
- Restricciones en PostgreSQL: `CHECK`, `UNIQUE`, `FOREIGN KEY`, exclusión de rangos de lote cruzados, historial inmutable y sin borrado físico.
- Consultas necesarias: hoja liberada por material y lote, tiempo total de fabricación, búsqueda por material, centro o estatus, materiales sin hoja, hojas con centros bloqueados, hojas en revisión pendientes, historial de una hoja y órdenes por versión.

---

# Evidencias

- Diagramas BPMN (Mermaid, SVG y PNG)
- Documento de requerimientos de hojas de ruta
- JSON de ejemplo basado en ISA-95 con la secuencia de eventos de la ruta

---

# Resultado Obtenido

El proceso de Hojas de Ruta queda documentado y modelado como base funcional del ERP Inteligente: el equipo de Bases de Datos cuenta con las entidades, restricciones y consultas necesarias, el equipo de Inteligencia Artificial con reglas claras y decisiones delimitadas, y el negocio con hojas correctas, trazables y tiempos de fabricación consistentes.
