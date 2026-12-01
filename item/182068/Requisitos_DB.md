# Especificación de Requisitos de Bases de Datos - Item Master (182068)

## 1. Información Necesaria (Estructura de Almacenamiento)

Para soportar la gobernanza del Maestro de Artículos, la explosión multinivel MRP y la recomendación de sustitutos, se requiere almacenar la siguiente información distribuida en un modelo híbrido (Relacional + Grafos):

### A. Base de Datos Relacional (PostgreSQL)
* **Tabla `Item_Master`:**
  * `ItemID` (PK): Identificador único del SKU.
  * `Description`: Descripción técnica estandarizada del componente.
  * `Category`: Clasificación funcional.
  * `SubstituteGroup`: Clave de agrupación técnica para compatibilidad directa.
  * `LifecycleStatus`: Estado operativo del artículo (`Activo`, `En Revisión`, `Obsoleto`, `Bloqueado`).
  * `SafetyStock`: Cantidad mínima de inventario de reserva.
  * `EarlyWarningThreshold`: Umbral preventivo de inventario calculado para disparar alertas antes de tocar el stock de seguridad.
* **Tabla `bill_of_materials` (BOM Recursivo):**
  * `ParentItemID` (FK -> `Item_Master.ItemID`): SKU del producto terminado o subensamble.
  * `ComponentItemID` (FK -> `Item_Master.ItemID`): SKU del componente hijo requerido.
  * `QuantityRequired`: Cantidad necesaria del componente por cada unidad del padre.
  * *Restricción de integridad:* `CONSTRAINT chk_no_self_reference CHECK (ParentItemID <> ComponentItemID)` para impedir auto-referencias directas.
* **Tabla `item_suppliers`:**
  * `ItemID` (FK -> `Item_Master.ItemID`): Artículo abastecido.
  * `SupplierID` (FK): Proveedor asociado.
  * `LeadTimeDays`: Tiempo de entrega en días naturales del proveedor para ese SKU.
  * `IsApproved`: Bandera booleana que valida si el proveedor está autorizado para órdenes automáticas.
* **Tabla `Warehouse` & `Inventory_Stock` (Normalización sugerida):**
  * Catálogo normalizado de almacenes (`WarehouseID`, `WarehouseName`) para evitar duplicidad por errores de captura.
  * Existencias físicas por ubicación (`ItemID`, `WarehouseID`, `QuantityOnHand` con restricción `CHECK (QuantityOnHand >= 0)`).
* **Tabla `Inventory_Transaction`:**
  * Registro de movimientos (Kardex) vinculando obligatoriamente `ItemID`, `WarehouseID`, `Effect` (`ADD`/`SUBTRACT`) y `Quantity` con restricción `CHECK (Quantity > 0)`.

### B. Base de Datos Orientada a Grafos (Neo4j)
* **Nodos `(:Item)`:** Sincronizados desde `Item_Master` con propiedades `itemId`, `category`, `substituteGroup` y `lifecycleStatus`.
* **Relaciones Dirigidas:**
  * `(:Item)-[:COMPATIBLE_WITH]->(:Item)`: Compatibilidad técnica verificada entre componentes.
  * `(:Item)-[:SUBSTITUTE_FOR {priority: INT}]->(:Item)`: Reemplazo funcional autorizado dentro del mismo `SubstituteGroup`.

---

## 2. Consultas Requeridas

1. **Productos con riesgo de desabasto preventivo:**
   * Obtener todos los artículos con `LifecycleStatus = 'Activo'` cuya suma de `QuantityOnHand` sea menor o igual a su `EarlyWarningThreshold`, cruzando con `item_suppliers` para obtener el proveedor aprobado con el menor `LeadTimeDays`.
2. **Validación de dependencias activas antes de baja:**
   * Consultar en `bill_of_materials` si un `ItemID` existe como `ComponentItemID` dentro de alguna estructura cuyo `ParentItemID` tenga `LifecycleStatus = 'Activo'`, antes de permitir su transición a `Obsoleto`.
3. **Explosión de materiales multinivel (BOM):**
   * Consulta recursiva (`WITH RECURSIVE`) que devuelva todos los componentes hijos de nivel $1$ a $N$ para un producto terminado (ej. `GAMING-PC-001`) junto con su disponibilidad actual en almacén.
4. **Búsqueda de sustitutos compatibles con stock disponible:**
   * Consulta Cypher en Neo4j para recuperar los nodos conectados mediante `-[:SUBSTITUTE_FOR]->` dentro del mismo `substituteGroup` y estado `Activo`, filtrando contra PostgreSQL aquellos cuyo `QuantityOnHand` cubra el déficit detectado por el MRP.
