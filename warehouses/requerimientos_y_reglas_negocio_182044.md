# Especificación Funcional y Reglas de Negocio: Gestión Multi-Almacén y MRP

* **Empresa:** TechAssembly S.A.
* **Producto Base:** Gaming PC (CPU Ryzen 7, Motherboard B650, RAM 16GB DDR5, SSD 1TB NVMe, Power Supply 750W, Graphics Card RTX)
* **Almacenes Definidos:** `WH-PROD` (Ensamble), `WH-CENT` (Central), `WH-QUAR` (Cuarentena/RMA)

---

## 1. Requerimientos Funcionales (RF)

| ID | Requerimiento | Descripción Operativa |
| :--- | :--- | :--- |
| **RF-WH-01** | **Parametrización de Almacenes en MRP** | El sistema debe permitir activar o desactivar la bandera `include_in_mrp` por almacén para controlar si su inventario entra en el cálculo de planeación. |
| **RF-WH-02** | **Cálculo de Stock Disponible Neto** | El ERP debe calcular la disponibilidad real aplicando la fórmula: $\text{Disponible} = \text{Stock Físico} - \text{Comprometido} + \text{En Tránsito}$. |
| **RF-WH-03** | **Ejecución Aislada vs. Consolidada** | El motor MRP debe permitir corridas individuales por almacén (`Run by Warehouse`, ej. solo `WH-PROD`) o consolidadas (`Run by Company`, sumando `WH-PROD` + `WH-CENT`). |
| **RF-WH-04** | **Reserva Automática de Componentes** | Al aprobar una Orden de Venta o de Ensamble de *Gaming PC*, el sistema debe comprometer (*Committed*) los 6 componentes en el almacén asignado. |
| **RF-WH-05** | **Gestión de Traslados Internos** | El sistema debe permitir generar solicitudes de traslado desde `WH-CENT` hacia `WH-PROD` antes de disparar órdenes de compra externas. |

---

## 2. Reglas de Negocio (RN)

* **RN-WH-01 (Exclusión de Cuarentena):** Todo inventario ubicado en `WH-QUAR` tiene `include_in_mrp = False` por defecto. El motor MRP nunca debe contabilizar mercancía dañada o en inspección para cubrir demanda.
* **RN-WH-02 (Prohibición de Stock Negativo):** Ningún movimiento de salida o traslado puede ejecutarse si $\text{Cantidad Solicitada} > \text{Stock Disponible}$ en el almacén origen.
* **RN-WH-03 (Prioridad de Abastecimiento Interno):** Antes de sugerir una Orden de Compra a proveedor para `WH-PROD`, el sistema debe verificar si existe excedente libre en `WH-CENT` para cubrir el déficit mediante traslado.
* **RN-WH-04 (Aislamiento en Corrida Individual):** Si el MRP se ejecuta bajo modalidad *Por Almacén* (`WH-PROD`), el sistema tiene prohibido asumir disponibilidad de piezas almacenadas en `WH-CENT`.

---

## 3. Relación con Bases de Datos (Requerimientos de Información)

### PostgreSQL (Datos Transaccionales e Inventario)
* **Tablas requeridas:**
  * `warehouses(wh_code, wh_name, wh_type, include_in_mrp, is_active)`
  * `warehouse_inventory(wh_code, item_code, on_hand_qty, committed_qty, ordered_qty, reorder_point)`
  * `stock_transfers(transfer_id, source_wh, target_wh, item_code, qty, status, created_at)`
* **Consultas críticas requeridas:**
  1. *Disponibilidad neta por almacén activo:*
     ```sql
     SELECT wh_code, item_code, (on_hand_qty - committed_qty) AS available_qty
     FROM warehouse_inventory
     JOIN warehouses USING (wh_code)
     WHERE include_in_mrp = TRUE AND is_active = TRUE;
     ```
  2. *Detección de componentes bajo punto de reorden en producción:*
     ```sql
     SELECT item_code, on_hand_qty, reorder_point
     FROM warehouse_inventory
     WHERE wh_code = 'WH-PROD' AND (on_hand_qty - committed_qty) < reorder_point;
     ```

### Neo4j (Explosión de Materiales - BOM)
* **Nodos y Relaciones:** `(GamingPC)-[:REQUIRES {qty}]->(Component)`
* **Consulta requerida:** Obtener la explosión de los 6 componentes críticos multiplicados por la demanda de órdenes de ensamble para cruzarlos contra `WH-PROD`.

### MongoDB (Auditoría y Logs de Ejecución)
* **Colección:** `mrp_warehouse_logs`
* **Documento:** Almacena el JSON con la instantánea (*snapshot*) del stock inicial por almacén, el modo de ejecución (`by_warehouse` vs `consolidated`), las recomendaciones generadas y el usuario/agente que ejecutó la corrida.

---

## 4. Relación con Inteligencia Artificial (Reglas para Agentes)

Los agentes inteligentes del ERP automatizarán dos decisiones operativas clave:

1. **Agente de Reabastecimiento Interno (Traslado Automático):**
   * **Condición:** `Disponible(WH-PROD, Componente) < Punto_Reorden` **Y** `Disponible(WH-CENT, Componente) >= Cantidad_Faltante`.
   * **Acción Automatizada:** Crear una Solicitud de Traslado Interno de `WH-CENT` a `WH-PROD` y notificar al Jefe de Almacén.
2. **Agente Disparador de Compra MRP:**
   * **Condición:** `Disponible(WH-PROD) + Disponible(WH-CENT) < Demanda_Proyectada_GamingPC`.
   * **Acción Automatizada:** Ejecutar corrida MRP consolidada y emitir sugerencia de Orden de Compra dirigida a `WH-CENT` con el *Lead Time* del proveedor.
