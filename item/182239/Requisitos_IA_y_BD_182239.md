# Requisitos de Integración con Inteligencia Artificial y Bases de Datos (182239)

**Proceso:** Gobernanza de Alta de SKUs y Gestión del Ciclo de Vida (PLM)  
**Módulo:** `Item_Master` — TechAssembly S.A.

---

## 1. Relación con Inteligencia Artificial (Decisiones Automatizables)

Los agentes inteligentes operan sobre eventos del estándar ISA-95 para automatizar validaciones preventivas y bloqueos operativos.

### A. Agente 1: *SKU Sentinel & Data Steward* (Pre-validación en `EVT-401-CREATE`)
* **Algoritmos sugeridos:** Satisfacción de Restricciones (CSP con Consistencia de Nodo y AC-3) + Clasificación Naive Bayes y similitud de texto k-NN.
* **Reglas de Negocio Automatizadas:**
  1. **Detección de Duplicados:**
     * **SI** una solicitud de alta presenta coincidencia estructural en `atributosTecnicos` (marca, modelo, capacidad, tipo) o alta similitud textual con un SKU vigente en `Item_Master`
     * **ENTONCES** bloquear el alta, retener el registro para revisión y sugerir el `SKU` existente.
  2. **Coherencia Financiera y Stock de Seguridad:**
     * **SI** `ListPrice < StandardCost` **O** (`ItemType = 'CRITICAL_COMPONENT'` **Y** `SafetyStock <= 0`)
     * **ENTONCES** rechazar el `ItemDataQualityCheckEvent` y notificar a Finanzas e Ingeniería de Producto.
  3. **Clasificación Asistida:**
     * **SI** `ItemType` o `BaseUoMID` no fueron especificados o muestran inconsistencia con `Description`
     * **ENTONCES** predecir la clasificación correcta con Naive Bayes y solicitar confirmación al usuario antes de emitir `ItemCreatedEvent`.

### B. Agente 2: *ItemMaster Guardian* (Control PLM en `EVT-402-PLM`)
* **Algoritmos sugeridos:** Lógica Proposicional (*Model Checking*) y Búsqueda en Profundidad (DFS) sobre estructuras BOM.
* **Reglas de Negocio Automatizadas:**
  1. **Verificación de Dependencias antes de Obsolescencia:**
     * **SI** Calidad solicita cambiar un SKU a estado `OBSOLETE` **Y** el recorrido DFS detecta que el artículo pertenece a un BOM activo (`Gaming PC` u otro subensamble) sin sustituto asignado
     * **ENTONCES** emitir alerta de impacto en producción y exigir asignación de sustituto antes de confirmar la baja.
  2. **Bloqueo Operativo Automático:**
     * **SI** `Item_Master.LifecycleStatus IN ('OBSOLETE', 'SUSPENDED', 'IN_DEVELOPMENT')`
     * **ENTONCES** rechazar automáticamente cualquier orden de compra, orden de producción (`production_orders`) o movimiento de inventario (`Inventory_Movements`).

---

## 2. Relación con Bases de Datos (PostgreSQL y MongoDB)

### A. Información Necesaria (Evolución de Esquema)
1. **Tabla `Item_Master` (PostgreSQL):**
   * `ItemID` (PK), `SKU VARCHAR(50) UNIQUE NOT NULL`, `Description TEXT NOT NULL`.
   * `ItemType VARCHAR(30) NOT NULL` (`RAW_MATERIAL`, `FINISHED_GOOD`, `SUBASSEMBLY`, `SERVICE`).
   * `LifecycleStatus VARCHAR(20) NOT NULL` (`IN_DEVELOPMENT`, `ACTIVE`, `SUSPENDED`, `OBSOLETE`).
   * `BaseUoMID INT NOT NULL` (inmutable si existe stock > 0).
   * `StandardCost NUMERIC(14,4) CHECK (StandardCost >= 0)` y `ListPrice NUMERIC(14,4) CHECK (ListPrice >= StandardCost)`.
   * `SafetyStock NUMERIC(14,4) DEFAULT 0 CHECK (SafetyStock >= 0)`.
   * `Category VARCHAR(50)`, `SubstituteGroup VARCHAR(50)`.
   * `atributosTecnicos JSONB` (ej. `{"marca": "Kingston", "capacidad": "16GB", "tipo": "DDR5"}`).
   * `RowVersion INT DEFAULT 1 NOT NULL` (bloqueo optimista ante edición concurrente).
   * Restricción `ON DELETE RESTRICT` en todas las llaves foráneas que apunten a `Item_Master(ItemID)`.
2. **Bitácora `Item_Master_Audit_Log` (PostgreSQL / Colección MongoDB):**
   * `AuditID`, `ItemID`, `FieldChanged`, `OldValue`, `NewValue`, `ChangedBy`, `ChangedAt TIMESTAMPTZ`, `EventRef` (`ItemCreatedEvent`, `ItemObsoletedEvent`).

### B. Consultas Requeridas
1. **Validación de duplicidad técnica:** Consultar artículos en `Item_Master` cuyo JSONB `atributosTecnicos` coincida en marca, capacidad y tipo.
2. **Detección de artículos con riesgo financiero o de datos:** Listar SKUs activos donde `ListPrice < StandardCost` o `atributosTecnicos IS NULL`.
3. **Verificación de uso activo antes de obsolescencia:** Consultar `bill_of_materials` e `Inventory_Stock` para verificar si un `ItemID` tiene existencias (`QuantityAvailable > 0`) o forma parte de un producto activo.
4. **Auditoría histórica por SKU:** Recuperar la línea de tiempo completa de cambios de estado y precios de un `SKU` específico ordenados por `ChangedAt DESC`.
