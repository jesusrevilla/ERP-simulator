# Entrega Final — Reglas de Órdenes de Compra (OC) y Órdenes de Producción (OP)

**Alumno:** Rafael Sánchez Saucedo — Matrícula `182712`  
**Proyecto:** Proyecto Integrador ERP Inteligente — Simulador ERP (`TechAssembly S.A.`, línea de ensamble `Gaming PC / PC001`)  
**Rama:** `feature/182712`  
**Issue asociado:** [Plan de Trabajo #229](https://github.com/jesusrevilla/ERP-simulator/issues/229)

---

## Proceso ERP Asignado

**Gestión Avanzada de Órdenes de Compra (OC) y Órdenes de Producción (OP) con Control de Lotes (FEFO), Cuarentena e Inspección de Calidad, Cálculo de Merma Técnica (Scrap), Balance de Masa y Trazabilidad Bidireccional (*Recall*).**

El diseño cubre el ciclo completo de aprovisionamiento y manufactura de `Gaming PC (PC001)` y sus seis componentes base (`CPU001`, `MB001`, `RAM001`, `SSD001`, `PSU001`, `GPU001`) bajo el estándar **ISA-95** (Niveles 3 MES/WMS y 4 ERP, equivalencias SAP `MD01/MD04`, `ME21N`, `MIGO/QA32`, `CO01/MB21`, `CO11N/CO15`).

---

## Documentos y Artefactos de la Entrega

| Entregable | Archivo | Descripción |
| :--- | :--- | :--- |
| **Diagramas BPMN y de Flujo** | [`entrega_182712/diagramas.md`](entrega_182712/diagramas.md) | Modelado *As-Is* y *To-Be* por carriles, cuarentena/calidad ($\pm 5\%$), despacho FEFO, paro de línea y cierre con balance de masa y *Recall*. |
| **Casos de Uso** | [`entrega_182712/casos_de_uso.md`](entrega_182712/casos_de_uso.md) | 7 casos de uso (`CU-01` a `CU-07`) y diagrama de interacción entre Planeación, Compras, Proveedor, Almacén, Calidad, Producción, Finanzas y Agentes IA. |
| **Reglas de Negocio e Integridad** | [`entrega_182712/reglas_de_negocio.md`](entrega_182712/reglas_de_negocio.md) | Reglas operativas, estados oficiales de OC/OP, fórmula de merma técnica y mapeo con los 9 eventos de integridad ISA-95 (`EVT-INT-001`..`009`). |
| **KPIs y Matriz de Pruebas** | [`entrega_182712/kpis_y_pruebas.md`](entrega_182712/kpis_y_pruebas.md) | 5 KPIs con fórmulas y metas, 7 casos de prueba unitarios (`UT-01`..`UT-07`) y 5 pruebas funcionales (`FT-01`..`FT-05`). |
| **Esquema SQL y Consultas Críticas** | [`esquemas_bd/esquema_postgresql_182712.sql`](esquemas_bd/esquema_postgresql_182712.sql) | DDL PostgreSQL aditivo compatible con `sql/init.sql` (`ordenes_compra`, `ordenes_compra_detalle`, `ordenes_produccion`, `lotes_inventario`, `op_lotes_consumidos`), triggers de inmutabilidad y 4 consultas críticas. |
| **Catálogo de Eventos ISA-95 (JSON)** | [`eventos_isa95/eventos_182712_rafael_sanchez_saucedo.json`](eventos_isa95/eventos_182712_rafael_sanchez_saucedo.json) | Secuencia operativa ISA-95 de 5 pasos y catálogo JSON de 9 eventos de integridad (`EVT-INT-001` a `EVT-INT-009`) para agentes de IA. |
| **Alineación y Auditoría Previa** | [`feedback_y_revisiones/team_feedback_182712.md`](feedback_y_revisiones/team_feedback_182712.md) | Validación documental frente a [`04_integridad_ordenes.md`](../Integridad_de_las_transacciones/documentacion/04_integridad_ordenes.md) y diagnóstico de brechas SQL. |

---

## Problema de Negocio y Propuesta de Mejora

En el flujo actual (*As-Is*), las recepciones de proveedor ingresan directamente a inventario utilizable sin pasar por `Inspección/Calidad`, la explosión BOM omite la merma nominal, no se aplica priorización por caducidad (**FEFO**), las degradaciones en línea carecen de protocolo de sustitución y el cierre de OP no verifica el balance de masa ni conserva genealogía de lotes.

La propuesta *To-Be* introduce controles deterministas en el ERP y soporte de agentes IA:

1. **Explosión BOM ajustada por merma técnica:** $\text{Cantidad Bruta} = \frac{\text{Cantidad Neta}}{1 - \%\text{Merma Nominal}}$ (redondeada al múltiplo operativo configurado).
2. **Cuarentena obligatoria y tolerancia $\pm 5\%$ en OC:** Todo ingreso entra primero al almacén lógico `Inspección/Calidad` (aislado del cálculo MRP). Variaciones $> \pm 5\%$ se bloquean hasta firma gerencial; las piezas rechazadas generan devolución/nota de crédito.
3. **Despacho por caducidad (FEFO):** Selección automática del lote aprobado con fecha de caducidad más próxima y bloqueo inmediato (`ExpiredBatchException`) para lotes vencidos o con fechas inconsistentes (`fecha_caducidad <= fecha_fabricacion`).
4. **Paro de línea y sustitución controlada:** Si un lote se degrada durante el ensamble, la OP pasa a `Paro de Línea`, se bloquea su cierre y se solicita un lote sustituto FEFO sin reiniciar la orden desde cero.
5. **Balance de masa, inmutabilidad y *Recall*:** Al cerrar una OP se exige cuadrar $\text{PT Producido} + \text{Scrap Real} = \text{Insumos Consumidos}$; desvíos $> \pm 3\%$ requieren justificación del supervisor. Cada `PC001` queda vinculado a los lotes de sus 6 componentes, y los lotes de OC/OP cerradas pasan a solo lectura.

---

## Relación con Bases de Datos

Partiendo de las tablas base existentes en [`sql/init.sql`](../sql/init.sql) (`products`, `materials`, `inventory`, `bill_of_materials`, `sales_orders`) y complementando [`esquema_mongodb.js`](esquemas_bd/esquema_mongodb.js) y [`esquema_neo4j.cypher`](esquemas_bd/esquema_neo4j.cypher), el archivo [`esquema_postgresql_182712.sql`](esquemas_bd/esquema_postgresql_182712.sql) define:

- **Tablas relacionales faltantes:** `proveedores`, `ordenes_compra`, `ordenes_compra_detalle`, `ordenes_produccion`, `lotes_inventario` y `op_lotes_consumidos`.
- **Restricciones de integridad:** `NOT NULL`, llaves foráneas hacia `products(id)` y `materials(id)`, validaciones `CHECK` de estados oficiales (`Enum`), cantidades no negativas, `stock_reservado <= stock_fisico`, `fecha_caducidad > fecha_fabricacion`, `fecha_entrega_prometida >= fecha_emision` y triggers de inmutabilidad en solo lectura para registros de OC `Cerrada Conforme` y OP `Cerrada`.
- **Consultas críticas SQL implementadas:**
  1. Stock disponible para MRP excluyendo la ubicación `Inspección/Calidad` y lotes vencidos/bloqueados.
  2. Selección ordenada de lotes vigentes bajo criterio **FEFO** (`ORDER BY fecha_caducidad ASC`).
  3. Auditoría de balance de masa y detección de OPs con desvío de scrap $> \pm 3\%$ sin justificación.
  4. Consulta de genealogía inversa (*Recall*) a partir de un `id_lote_mp` para listar OPs, lotes de `PC001` terminados y pedidos/clientes impactados.

---

## Relación con Inteligencia Artificial (Eventos ISA-95)

Los agentes de IA consumen los 9 eventos de integridad definidos en [`eventos_182712_rafael_sanchez_saucedo.json`](eventos_isa95/eventos_182712_rafael_sanchez_saucedo.json) bajo tópicos `"empresa/linea/maquina"` (`TechAssembly/...`) con autoridad de validación, alerta y recomendación bajo supervisión humana:

| Escenario de Decisión | Eventos ISA-95 | Acción del Agente IA | Control Humano |
| :--- | :--- | :--- | :--- |
| Error de esquema, referencia inexistente o estado inválido | `EVT-INT-001`, `EVT-INT-002`, `EVT-INT-003` | Bloquear la transacción y devolver diagnóstico al módulo emisor. | Corrección en catálogo u orden por Planeación/Compras. |
| Lote vencido, fecha inconsistente o sobredelivery $> \pm 5\%$ | `EVT-INT-004`, `EVT-INT-005` | Retener en `Inspección/Calidad`, emitir alerta y solicitar autorización o devolución. | Firma de Gerencia/Finanzas o dictamen de Inspector QA. |
| Riesgo de stock negativo o lote degradado en línea | `EVT-INT-006`, `EVT-INT-004` | Frenar liberación/cierre de OP, disparar alerta y proponer lote sustituto FEFO u OC. | Aprobación del Supervisor MES / Planeador MRP. |
| Desvío de merma $> \pm 3\%$ o genealogía incompleta al cerrar OP | `EVT-INT-007`, `EVT-INT-008` | Impedir cierre de OP hasta registrar justificación y completar IDs de lote de los 6 componentes. | Justificación firmada por Supervisor de Producción. |
| Intento de alteración en lote/orden cerrada o alerta de defecto de proveedor | `EVT-INT-009`, `EVT-INT-008` | Denegar `UPDATE/DELETE` directo, redirigir a ajuste contable y ejecutar consulta automática de *Recall* inverso. | Autorización de Finanzas / Gestión de Calidad. |

---

## Resumen de KPIs

| KPI | Fórmula | Meta |
| :--- | :--- | :---: |
| Tasa de Aceptación de Calidad en Recepción | `(Unidades Aceptadas en QA / Unidades Recibidas) × 100` | $\ge 97\%$ |
| Cumplimiento de Tolerancia de Entrega ($\pm 5\%$) | `(OCs dentro de ±5% sin bloqueo / Total OCs recibidas) × 100` | $\ge 95\%$ |
| Cumplimiento FEFO | `(Reservas OP surtidas por FEFO con 0 lotes vencidos / Total reservas) × 100` | $100\%$ |
| Desviación de Merma / Balance de Masa | `(OPs cerradas con desvío ≤ ±3% / Total OPs cerradas) × 100` | $\ge 96\%$ |
| Tiempo de Respuesta de *Recall* (Trazabilidad Inversa) | Tiempo entre alerta de lote defectuoso y reporte completo de OPs/`PC001`/clientes | $< 1\text{ min}$ |

*(Detalle completo de fuentes, periodicidad y matriz de pruebas en [`entrega_182712/kpis_y_pruebas.md`](entrega_182712/kpis_y_pruebas.md).)*

---

## Resultado Obtenido

Esta entrega consolida en una sola rama (`feature/182712`) la especificación funcional, diagramas BPMN/flujo, casos de uso, reglas de negocio, catálogo JSON ISA-95, KPIs, matriz de pruebas y esquema PostgreSQL con consultas críticas, dejando una base auditable y lista para su integración por los equipos de **Bases de Datos** e **Inteligencia Artificial**.
