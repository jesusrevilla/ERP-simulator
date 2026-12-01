# Documentación Funcional y Técnica: Item Master Data (182068)

**Alumno:** 182068  
**Proceso ERP:** Administración y Gobernanza del Maestro de Artículos (`Item Master Data`) integrado con BOM Recursivo, MRP y Grafo de Sustitutos.  
**Caso de Aplicación:** Ensamble de producto configurable (`GAMING-PC-001`).

---

## 1. Resumen Ejecutivo y Problema de Negocio

Actualmente, el catálogo de artículos (`Item_Master`) funciona como un repositorio pasivo sin validaciones topológicas ni reglas de ciclo de vida frente a las listas de materiales (`bill_of_materials`) y la explosión MRP. Esto expone la operación a dos riesgos críticos:
1. **Corrupción estructural:** Vinculación de artículos obsoletos, creación de ciclos infinitos en subensambles multinivel o baja de componentes que aún tienen dependencias activas en producción.
2. **Paros por desabasto sin alternativas:** Ante la falta de un componente crítico (ej. `MB-B650` o `RAM-16GB-DDR5`), el ERP detiene la planificación sin ofrecer reemplazos compatibles con inventario disponible.

**Objetivo:** Transformar el `Item Master Data` en un núcleo activo gobernado por el agente inteligente **ItemMaster Guardian**, garantizando integridad referencial, prevención de ciclos mediante recorridos en profundidad (**DFS**), alertas tempranas de compra vinculadas al `LeadTimeDays` y recomendación automática de sustitutos en Neo4j mediante búsqueda en anchura (**BFS**).

---

## 2. Comparativa: Flujo Actual vs. Flujo Optimizado

| Etapa del Proceso | Flujo Actual (As-Is) | Flujo Optimizado (To-Be) |
| :--- | :--- | :--- |
| **Alta y Mantenimiento de SKU** | Captura básica sin grupos de compatibilidad ni umbrales preventivos. | Registro estandarizado con `Category`, `SubstituteGroup`, `LifecycleStatus` y `EarlyWarningThreshold`. |
| **Baja / Obsolescencia de SKU** | Se permite desactivar artículos aunque formen parte de ensambles vigentes. | El agente bloquea cualquier baja si existen dependencias activas en `bill_of_materials`. |
| **Estructuración de BOM** | Vinculación manual sin validar ciclos indirectos de nivel $N$. | Validación SQL (`chk_no_self_reference`) + recorrido **DFS** previo a confirmar cada vínculo. |
| **Abastecimiento** | Solo existe un `SafetyStock` estático; se reacciona cuando ya hay déficit. | Alerta preventiva automática cuando `Stock <= EarlyWarningThreshold` considerando el `LeadTimeDays`. |
| **Resolución de Faltantes MRP** | Búsqueda manual de piezas compatibles en hojas de cálculo. | Consulta automática **BFS** en Neo4j filtrada contra inventario real en PostgreSQL. |

---

## 3. Catálogo Formal de Reglas de Negocio

* **RN-01 (Integridad de Auto-referencia):** Ningún artículo puede registrarse como componente de sí mismo (`ParentItemID <> ComponentItemID`).
* **RN-02 (Prevención de Ciclos Multinivel - DFS):** Antes de insertar una relación en `bill_of_materials`, **ItemMaster Guardian** ejecutará un recorrido DFS desde el `ComponentItemID`; si alcanza al `ParentItemID` en cualquier nivel, la operación será rechazada.
* **RN-03 (Vigencia de Componentes en BOM):** Solo los artículos con `LifecycleStatus = 'Activo'` pueden ser agregados a una lista de materiales.
* **RN-04 (Bloqueo de Bajas con Dependencias):** No se permite cambiar el `LifecycleStatus` a `Obsoleto` o `Bloqueado` si el `ItemID` figura como componente activo en al menos un BOM vigente.
* **RN-05 (Disparo de Alerta Temprana):** Si `QuantityOnHand <= EarlyWarningThreshold` y existe un proveedor con `IsApproved = TRUE` en `item_suppliers`, el sistema emitirá una solicitud preventiva de reabastecimiento antes de invadir el `SafetyStock`.
* **RN-06 (Sustitución Automatizada - BFS):** Ante un déficit en MRP, solo se sugerirán artículos conectados en Neo4j mediante `[:SUBSTITUTE_FOR]` o `[:COMPATIBLE_WITH]` que compartan el mismo `SubstituteGroup`, tengan estado `Activo` y cuenten con stock físico suficiente.
* **RN-07 (Integridad de Movimientos de Inventario):** Toda transacción en `Inventory_Transaction` debe vincular un `ItemID` y un `WarehouseID` normalizado, validando `Quantity > 0`.

---

## 4. Especificación de Casos de Uso

### UC-01 / UC-02: Gestión y Gobernanza de Ciclo de Vida del SKU
* **Actores:** Ingeniero de Datos Maestros (`Item Master Steward`), `ItemMaster Guardian` (IA).
* **Flujo Principal:** El ingeniero registra o actualiza los atributos maestros del SKU en `Item_Master`. Si el cambio implica dar de baja el artículo (`Obsoleto`), el agente consulta `bill_of_materials`. Al no encontrar dependencias activas, confirma el estado y sincroniza el nodo `(:Item)` en Neo4j .
* **Flujo Alterno:** Si el artículo forma parte de un subensamble activo, el agente bloquea la transacción y notifica los productos padre dependientes.

### UC-03 / UC-04: Vinculación de BOM y Validación Topológica (DFS)
* **Actores:** Ingeniero de Manufactura, `ItemMaster Guardian` (IA).
* **Flujo Principal:** Producción solicita asociar un componente (ej. `CPU-RYZEN-7`) a un producto padre (`GAMING-PC-001`). El sistema verifica que el componente esté `Activo`, valida la restricción `chk_no_self_reference` y ejecuta el recorrido DFS . Sin ciclos detectados, se guarda la relación .
* **Flujo Alterno:** Si el DFS detecta una ruta de regreso al nodo padre, se aborta la inserción para evitar bucles infinitos en el MRP.

### UC-05 / UC-06: Parametrización de Proveedores y Alertas Preventivas
* **Actores:** Comprador (`Sourcing`), Almacén, Sistema ERP.
* **Flujo Principal:** Compras registra el `LeadTimeDays` en `item_suppliers` y define el `EarlyWarningThreshold`. Al registrarse salidas en Almacén que reducen el inventario hasta alcanzar dicho umbral, el ERP dispara una alerta preventiva hacia Compras con el proveedor aprobado de menor tiempo de entrega .

### UC-07 / UC-08: Explosión MRP y Recomendación de Sustitutos (BFS)
* **Actores:** Planificador MRP, Almacén, `ItemMaster Guardian` (IA).
* **Flujo Principal:** El planificador ejecuta la corrida MRP para `GAMING-PC-001`. Si todos los componentes tienen existencia en `Inventory_Stock`, se libera la orden.
* **Flujo Alterno (Déficit):** Si falta un componente (ej. `MB-B650`), el agente ejecuta una búsqueda BFS en Neo4j dentro del grupo `AM5-MOBO`, verifica existencias reales en PostgreSQL y presenta al planificador las opciones compatibles con stock disponible .

---

## 5. Artefactos Relacionados en este Repositorio (`item/182068/`)
* **Diagrama BPMN:** `bpmn_item_master_182068.mmd` 
* **Diagrama de Casos de Uso:** `Caso_de_Uso-182068.mmd` 
* **Especificación de Bases de Datos (SQL / Neo4j):** `Requisitos_DB.md` 
* **Especificación de Agente Inteligente (IA):** `Requisitos_AI.md` 
* **Ficha Técnica de Indicadores:** `KPIs_Item_Master_Data-182068.md` 
* **Evidencias de Ejecución y Auditoría:** `Item_Master_Data_182068.json` y `feedback_182068.txt` 
