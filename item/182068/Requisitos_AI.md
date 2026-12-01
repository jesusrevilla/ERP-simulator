# Especificación de Requisitos de Inteligencia Artificial - Item Master (182068)

## Agente Inteligente: `ItemMaster Guardian`

El agente autónomo **ItemMaster Guardian** supervisa la integridad estructural del catálogo maestro, previene anomalías topológicas en las listas de materiales y asiste en la toma de decisiones operativas durante la corrida MRP.

---

## Decisiones Automatizadas y Reglas de Negocio

### 1. Prevención de Ciclos Circulares en BOM (Recorrido DFS)
* **Proceso:** Ingeniería de Manufactura / Estructuración de BOM.
* **Regla de Negocio:**
  * **SI** un usuario intenta registrar una relación padre-hijo `(ParentItemID -> ComponentItemID)` en la tabla `bill_of_materials`
  * **Y** el agente ejecuta un algoritmo de búsqueda en profundidad (**DFS - Depth-First Search**) partiendo desde `ComponentItemID` a través de sus subensambles existentes
  * **Y** el recorrido alcanza nuevamente al nodo `ParentItemID` en cualquier nivel $N$
  * **ENTONCES** bloquear inmediatamente la inserción en la base de datos y emitir una alerta de referencia circular detectada.

### 2. Gobernanza de Ciclo de Vida y Bloqueo de Bajas
* **Proceso:** Administración del Maestro de Artículos (`Item_Master`).
* **Regla de Negocio:**
  * **SI** el Ingeniero de Datos Maestros solicita cambiar el `LifecycleStatus` de un artículo a `Obsoleto` o `Bloqueado`
  * **Y** el agente verifica que el `ItemID` forma parte de al menos un BOM activo en producción
  * **ENTONCES** rechazar automáticamente el cambio de estado, mantener el SKU como `Activo` y notificar las órdenes o ensambles dependientes que impiden la baja.

### 3. Recomendación Autónoma de Sustitutos ante Quiebre de Stock (Recorrido BFS)
* **Proceso:** Planificación de Requerimientos de Materiales (MRP).
* **Regla de Negocio:**
  * **SI** durante la explosión MRP se detecta que un componente crítico (ej. `MB-B650` o `RAM-16GB-DDR5`) presenta un inventario insuficiente (`QuantityOnHand < QuantityRequired`)
  * **ENTONCES** el agente ejecuta una búsqueda en anchura (**BFS - Breadth-First Search**) en el grafo de Neo4j sobre las relaciones `[:SUBSTITUTE_FOR]` y `[:COMPATIBLE_WITH]` dentro del mismo `SubstituteGroup`
  * **Y** filtra en PostgreSQL los candidatos con `LifecycleStatus = 'Activo'` y stock físico suficiente
  * **ENTONCES** generar una recomendación ordenada al Planificador MRP sugiriendo el componente sustituto de menor impacto operativo y mayor disponibilidad.

### 4. Disparo de Alertas Preventivas de Reabastecimiento
* **Proceso:** Compras y Abastecimiento (`Sourcing`).
* **Regla de Negocio:**
  * **SI** el inventario disponible de un SKU cae por debajo o igual a su umbral preventivo (`QuantityOnHand <= EarlyWarningThreshold`)
  * **Y** aún no ha invadido su reserva crítica (`QuantityOnHand > SafetyStock`)
  * **Y** existe un proveedor con `IsApproved = TRUE` en `item_suppliers`
  * **ENTONCES** calcular la fecha límite de pedido considerando el `LeadTimeDays` del proveedor y generar una solicitud preventiva de compra para el Comprador antes de que ocurra un paro de línea.
