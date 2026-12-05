# Especificación Técnica: Casos de Uso, KPIs, Datos/IA y Pruebas — Warehouses (179862)
* **Empresa:** TechAssembly S.A. (Ensamble de Gaming PC)
* **Módulo:** Gestión de Almacenes — Kitting, RMA y Conteo Cíclico

---

## 1. Casos de Uso (CU)

### CU-179862-01: Armado y Validación Atómica de Kit de Ensamble (Kitting)
* **Actor Principal:** Operador de Surtido (*Picker*) / Agente de Wave Picking.
* **Precondiciones:** Orden de producción de *Gaming PC* liberada por MRP; ubicaciones destino sin conteo cíclico activo.
* **Flujo Principal:**
  1. El Agente de Wave Picking agrupa las órdenes pendientes y genera la ruta FIFO por ubicación.
  2. El operador escanea los 6 componentes (*CPU Ryzen 7, Motherboard B650, RAM 16GB DDR5, SSD 1TB NVMe, Power Supply 750W, Graphics Card RTX*).
  3. El sistema verifica que el set esté completo (`6/6` piezas) según la regla **RN-179862-01**.
  4. Se consolida el contenedor `KIT-ID`, se descuenta el inventario en PostgreSQL y se registra el evento en MongoDB.
* **Flujo Alterno (Faltante de componente):** Si falta 1 componente, el kit queda en estado `RESERVADO_INCOMPLETO` sin descontar inventario físico y se notifica al planeador MRP.

### CU-179862-02: Ejecución de Conteo Cíclico con Congelamiento de Ubicación
* **Actor Principal:** Auditor de Almacén / Agente de Auditoría Cíclica.
* **Precondiciones:** Ubicación (`bin_id`) programada para auditoría periódica.
* **Flujo Principal:**
  1. El sistema cambia el estado de la ubicación a `CONTEO_EN_PROCESO` (**RN-179862-02**), bloqueando temporalmente entradas y salidas en esa celda.
  2. El auditor registra el conteo físico ciego de los componentes almacenados.
  3. El sistema compara el conteo físico contra el saldo lógico en PostgreSQL.
  4. Si existe coincidencia exacta, se libera la ubicación inmediatamente.
* **Flujo Alterno (Discrepancia en pieza crítica):** Si hay diferencia en *Graphics Card RTX* o *CPU Ryzen 7* (**RN-179862-05**), la ubicación permanece bloqueada hasta la aprobación del Jefe de Almacén.

### CU-179862-03: Recepción y Clasificación de Devolución Interna o Cliente (RMA)
* **Actor Principal:** Técnico de Calidad / Operador de Devoluciones.
* **Precondiciones:** Solicitud de devolución (RMA) asociada a una orden de ensamble o garantía.
* **Flujo Principal:**
  1. Se registra el ingreso del componente en la zona de recepción RMA (no computable para MRP según **RN-179862-03**).
  2. Calidad ejecuta pruebas diagnósticas y asigna dictamen (`APROBADO`, `REACONDICIONAMIENTO` o `SCRAP`).
  3. Si es `APROBADO`, el sistema reintegra la pieza a una ubicación activa y actualiza su disponibilidad en Neo4j y PostgreSQL.

---

## 2. Indicadores Clave de Desempeño (KPIs)

| Código | Nombre del KPI | Fórmula de Cálculo | Meta |
| :--- | :--- | :--- | :--- |
| **KPI-WH-01** | **Tasa de Kits Completos a Tiempo (OTIF Kitting)** | $(\text{Kits completos entregados en tiempo} / \text{Total de kits solicitados}) \times 100$ | $\ge 98.5\%$ |
| **KPI-WH-02** | **Exactitud de Conteo Cíclico (IRA Cíclico)** | $(\text{Ubicaciones sin desviación} / \text{Total de ubicaciones auditadas}) \times 100$ | $\ge 99.5\%$ |
| **KPI-WH-03** | **Tiempo de Resolución RMA** | $\text{Promedio de horas desde recepción RMA hasta dictamen técnico}$ | $\le 24\text{ hrs}$ |
| **KPI-WH-04** | **Cumplimiento de Rotación FIFO** | $(\text{Extracciones del lote más antiguo} / \text{Total de extracciones}) \times 100$ | $100\%$ |
| **KPI-WH-05** | **Efectividad de Pruebas CI/CD (`pytest`)** | $(\text{Pruebas unitarias aprobadas} / \text{Total de pruebas del módulo}) \times 100$ | $100\%$ |

---

## 3. Integración con Bases de Datos y Agentes Inteligentes

### Arquitectura Multi-Base de Datos
* **PostgreSQL (Transaccional):**
  * Tablas: `kit_orders`, `kit_items`, `cycle_counts`, `rma_requests` y actualización de `bin_locations` (campo `is_frozen_audit BOOLEAN`).
  * Control de transacciones ACID para garantizar la atomicidad del armado de kits y el bloqueo de ubicaciones congeladas.
* **Neo4j (Grafos de Dependencia):**
  * Relación `(:BinLocation)-[:STORES {fifo_date}]->(:Component)-[:BELONGS_TO_KIT]->(:AssemblyOrder)`.
  * Permite calcular rutas óptimas de *Wave Picking* y verificar qué órdenes de *Gaming PC* se ven afectadas si una ubicación entra en conteo cíclico o recibe piezas RMA.
* **MongoDB (Bitácora de Eventos ISA-95):**
  * Colección `warehouse_kitting_rma_events` para almacenar trazabilidad JSON de creación de kits, congelamiento de celdas por auditoría y dictámenes técnicos de RMA.

### Agentes Inteligentes (IA)
1. **Agente de Kitting Dinámico (Wave Picking Optimizer):** Analiza las órdenes de producción de *Gaming PC* del día, ordena la recolección por proximidad física y aplica estrictamente el criterio FIFO sobre lotes de componentes electrónicos.
2. **Agente de Auditoría Cíclica Predictiva:** Identifica componentes con alta rotación o historial de ajustes (como *RAM 16GB DDR5* o *SSD 1TB NVMe*) y programa automáticamente conteos cíclicos en horarios valle para minimizar interrupciones.

---

## 4. Matriz de Pruebas Automatizadas (`pytest` + GitHub Actions)

| ID Prueba | Tipo | Escenario de Prueba | Resultado Esperado |
| :--- | :--- | :--- | :--- |
| **PU-179862-01** | Unitaria | Intentar liberar un `Kit-ID` con solo 5 de los 6 componentes de la *Gaming PC*. | El sistema lanza excepción de integridad (**RN-01**) y mantiene `stock_actual` intacto. |
| **PU-179862-02** | Unitaria | Registrar una salida de picking en una ubicación con `is_frozen_audit = TRUE`. | Operación rechazada automáticamente por conteo cíclico activo (**RN-02**). |
| **PU-179862-03** | Unitaria | Registrar recepción RMA sin dictamen técnico y consultar disponibilidad MRP. | El artículo permanece excluido de `available_for_mrp` (**RN-03**). |
| **PF-179862-01** | Funcional | Ejecutar flujo completo: Wave Picking FIFO $\rightarrow$ Consolidación Kit 6/6 $\rightarrow$ Registro JSON en MongoDB. | Kit marcado como `ENTREGADO` y evento `EVT-KIT-04` persistido correctamente. |
