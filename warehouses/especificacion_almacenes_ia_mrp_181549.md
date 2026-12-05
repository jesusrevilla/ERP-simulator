# Especificación Integral: Módulo de Almacenes (Warehouses), IA y MRP - TechAssembly S.A.

**Alumno:** Juan Pablo Moreno Rivera - 181549  
**Materia:** Sistemas ERP  
**Empresa / Producto:** TechAssembly S.A. — Ensamble de Gaming PC  

---

## 1. Casos de Uso Funcionales (TechAssembly S.A.)

### CU-WH-01: Recepción y Asignación Inteligente de Ubicaciones (Put-Away / Slotting)
* **Actor Principal:** Operador de Almacén / Agente Inteligente de Almacén
* **Actores Secundarios:** Motor ERP (PostgreSQL / MongoDB)
* **Precondiciones:** Orden de Compra (PO) activa de componentes (`CPU Ryzen 7`, `Motherboard B650`, `RAM 16GB DDR5`, `SSD 1TB NVMe`, `Power Supply 750W`, `Graphics Card RTX`).
* **Flujo Principal:**
  1. Llega el lote de componentes a `WC_WAREHOUSE_01`.
  2. El operador registra la Entrada de Mercancías (Goods Receipt PO) verificando cantidades y números de serie/lote.
  3. El **Agente de Asignación y Priorización** evalúa criticidad, valor, fragilidad y rotación de cada pieza.
  4. El sistema asigna automáticamente ubicaciones óptimas (`Bin-A1` para alto valor como `Graphics Card RTX` y `CPU Ryzen 7`, `Bin-A2` / `Bin-A3` para el resto).
  5. Se actualiza el stock disponible en PostgreSQL y se registra el evento ISA-95 en MongoDB.
* **Postcondiciones:** Stock disponible para consulta del motor MRP con trazabilidad por ubicación exacta.

### CU-WH-02: Control Preventivo de Mermas y Cuarentena (Inspección)
* **Actor Principal:** Jefe de Almacén / Agente de Detección de Mermas
* **Precondiciones:** Detección de daño físico o discrepancia de inventario en algún componente de Gaming PC.
* **Flujo Principal:**
  1. Se detecta una anomalía o daño (ej. `Graphics Card RTX` con empaque dañado).
  2. Se ejecuta una Transferencia de Inventario hacia la estación/almacén de calidad (`WC_TESTING_01` / ubicación bloqueada `05-A1-S1-L2`).
  3. El sistema marca el stock con bandera `include_in_mrp = FALSE` y bloquea su reserva para órdenes de ensamble.
  4. El **Agente de Detección de Mermas** alerta a Planeación MRP y Finanzas sobre la reducción de disponibilidad neta.
* **Postcondiciones:** El motor MRP excluye las piezas dañadas y recalcula requerimientos netos sin detener la línea de ensamble.

### CU-WH-03: Validación de Disponibilidad MRP y Transferencia a Ensamble
* **Actor Principal:** Planeador MRP / Pipeline Automatizado (`pytest`)
* **Precondiciones:** Demanda planificada de ensamblar *N* unidades de `Gaming PC` en `WC_ASSEMBLY_01`.
* **Flujo Principal:**
  1. El motor MRP consulta en Neo4j la lista de materiales (BOM) de la `Gaming PC` (6 componentes base).
  2. Consulta en PostgreSQL el stock neto (`En Stock + Solicitado - Comprometido`) excluyendo ubicaciones de inspección/merma.
  3. Si el stock es suficiente (`Stock_Sufficient_Validated`), genera la transferencia interna de `WC_WAREHOUSE_01` hacia `WC_ASSEMBLY_01`.
  4. Si hay faltantes, genera solicitudes de compra sugeridas según el *Lead Time* del proveedor.
* **Postcondiciones:** Componentes reservados y transferidos a línea de ensamble; bitácora validada mediante pruebas unitarias `pytest`.

---

## 2. Catálogo de Indicadores de Desempeño (KPIs)

| KPI | Fórmula / Criterio de Medición | Meta Objetivo |
|---|---|---|
| **Precisión de Inventario (IRA)** | `(Stock Físico Contado / Stock Registrado en ERP) × 100` por cada uno de los 6 componentes. | $\ge 99.0\%$ |
| **Tasa de Merma por Componente** | `(Unidades Dañadas o Descartadas / Total Unidades Recibidas) × 100` | $< 1.0\%$ |
| **Tiempo de Ciclo de Recepción y Acomodo** | Tiempo promedio desde llegada a andén hasta asignación confirmada en *Bin Location*. | Reducción del $35\%$ |
| **Disponibilidad Efectiva para MRP** | `(Corridas MRP sin discrepancias de stock / Total corridas MRP) × 100` | $\ge 98.0\%$ |
| **Tasa de Aprobación en Pipeline (`pytest`)** | `(Pruebas de inventario y MRP aprobadas / Total pruebas ejecutadas en GitHub Actions) × 100` | $100\%$ |

---

## 3. Arquitectura de Integración: IA, Bases de Datos y GitHub Actions

* **Agentes Inteligentes (IA):**
  * *Agente de Put-Away / Slotting:* Prioriza ubicación y revisión de componentes críticos (`Graphics Card RTX`, `CPU Ryzen 7`, `Motherboard B650`) según demanda del plan de ensamble.
  * *Agente de Detección de Mermas y Anomalías:* Cruza movimientos físicos contra registros del ERP para disparar alertas tempranas antes de correr el MRP.
* **Persistencia Políglota (Bases de Datos):**
  * **PostgreSQL:** Control transaccional de almacenes (`OWHS`), datos maestros (`OITM`), ubicaciones (*Bin Locations*), stock comprometido y cálculo de disponibilidad neta.
  * **Neo4j:** Grafo de dependencias BOM que conecta el producto terminado `Gaming PC` con sus 6 componentes y centros de trabajo (`WC_WAREHOUSE_01` $\rightarrow$ `WC_ASSEMBLY_01` $\rightarrow$ `WC_TESTING_01`).
  * **MongoDB:** Registro histórico de eventos operativos bajo estándar ISA-95 (`EVT-001` a `EVT-006`), auditoría de mermas y logs de ejecución MRP.
* **Validación Automatizada (CI/CD):**
  * Integración continua mediante **GitHub Actions** levantando contenedores de PostgreSQL, MongoDB y Neo4j para ejecutar carga de datos semilla, validación MRP y pruebas unitarias con `pytest`.
