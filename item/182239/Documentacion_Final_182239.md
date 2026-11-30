# Documentación Final: Gobernanza de Alta de SKUs y Ciclo de Vida (PLM) en Item Master Data

* **Matrícula:** `182239`
* **Rama:** `feature/182239`
* **Proyecto:** Proyecto Integrador ERP Inteligente — TechAssembly S.A.
* **Módulo:** Item Master Data (`Item_Master`)

---

## 1. Resumen Ejecutivo
El Maestro de Artículos (`Item_Master`) es el núcleo de datos del ERP/MRP de TechAssembly S.A. Este documento formaliza el análisis funcional, las reglas de negocio, el modelado de procesos y los requerimientos de integración con Bases de Datos e Inteligencia Artificial para gobernar dos eventos críticos del estándar ISA-95:
1. **`EVT-401-CREATE`:** Creación inicial del artículo (SKU) con validación previa de calidad y deduplicación.
2. **`EVT-402-PLM`:** Gestión del ciclo de vida del producto (`IN_DEVELOPMENT`, `ACTIVE`, `SUSPENDED`, `OBSOLETE`) con bloqueo operativo automático y auditoría completa.

---

## 2. Actores y Responsabilidades

| Actor / Área | Responsabilidad Principal | Permisos sobre `Item_Master` |
| :--- | :--- | :--- |
| **Ingeniería de Producto** | Capturar nuevos SKUs y normalizar sus atributos técnicos (`JSONB`). | Crear borradores (`IN_DEVELOPMENT`), editar atributos técnicos. |
| **Control de Calidad (QA)** | Aprobar liberación a `ACTIVE` y gestionar suspensiones u obsolescencias (`EVT-402-PLM`). | Cambiar `LifecycleStatus`, consultar auditoría. |
| **Finanzas / Costos** | Validar coherencia entre `StandardCost` y `ListPrice`. | Aprobar y actualizar parámetros financieros. |
| **Compras / Almacén / MRP** | Consumir artículos vigentes para compras, movimientos de inventario y ensamble de Gaming PC. | Solo lectura (bloqueado en estados no activos). |
| **Agente *SKU Sentinel*** | Ejecutar `ItemDataQualityCheckEvent` (deduplicación y reglas de integridad). | Pre-validación y retención de altas anómalas. |
| **Agente *ItemMaster Guardian*** | Verificar dependencias BOM (DFS) y bloquear transacciones en artículos obsoletos. | Validación lógica y emisión de alertas/bloqueos. |

---

## 3. Análisis del Proceso: Situación Actual (*As-Is*) vs. Propuesta (*To-Be*)

### Flujo Actual (*As-Is*)
1. Alta manual con campos de texto libre (`Description`), sin validar equivalencia técnica contra el catálogo existente.
2. Ausencia de validaciones financieras (`ListPrice >= StandardCost`) y de stock de seguridad mínimo en componentes críticos.
3. Cambios de estado manuales sin analizar si el componente está activo en algún BOM o tiene stock disponible.
4. Movimientos de almacén y órdenes de compra/producción no validan el `LifecycleStatus` del artículo.
5. Sobrescritura sin control de concurrencia (`RowVersion`) ni bitácora histórica de cambios.

### Flujo Optimizado (*To-Be*)
1. Toda solicitud de creación dispara `ItemDataQualityCheckEvent`, evaluado por *SKU Sentinel* (CSP/AC-3 + Naive Bayes/k-NN) para bloquear duplicados y datos incoherentes antes de llegar a base de datos.
2. Tras la aprobación de Calidad (`QA-01`), se persiste el SKU con `RowVersion = 1` y se emite `ItemCreatedEvent`.
3. Ante cualquier solicitud de cambio a `OBSOLETE` o `SUSPENDED`, *ItemMaster Guardian* valida dependencias en el BOM mediante DFS.
4. Al confirmarse `ItemObsoletedEvent`, el ERP bloquea automáticamente nuevas órdenes de compra, producción y movimientos de inventario para ese SKU.
5. Toda modificación crítica exige coincidencia de `RowVersion` y se registra automáticamente en `Item_Master_Audit_Log` (PostgreSQL / MongoDB).

---

## 4. Catálogo Formal de Reglas de Negocio

* **RN-01 (Unicidad Estructural):** No se permite dar de alta un nuevo SKU si existe otro artículo con la misma combinación normalizada en `atributosTecnicos` (marca, modelo, capacidad, tipo), independientemente de diferencias en la redacción de `Description`.
* **RN-02 (Integridad Financiera):** Todo artículo comercializable debe cumplir `ListPrice >= StandardCost` y ambos valores deben ser `>= 0`.
* **RN-03 (Inmutabilidad de Unidad de Medida Base):** No se permite modificar `BaseUoMID` si el artículo cuenta con stock físico (`QuantityAvailable > 0`) o transacciones históricas registradas.
* **RN-04 (Prohibición de Borrado Físico):** Ningún artículo en `Item_Master` puede eliminarse físicamente (`ON DELETE RESTRICT`); su baja operativa debe gestionarse únicamente mediante transición a estado `OBSOLETE`.
* **RN-05 (Transiciones de Estado Válidas):** Un artículo nace en `IN_DEVELOPMENT`, pasa a `ACTIVE` solo con aprobación de QA, puede alternar con `SUSPENDED` y al pasar a `OBSOLETE` queda bloqueado de forma definitiva para nuevas transacciones.
* **RN-06 (Bloqueo Operativo por Estado):** Solo los artículos en estado `ACTIVE` pueden participar en nuevas órdenes de compra, órdenes de producción y movimientos de salida/entrada de almacén.
* **RN-07 (Control de Concurrencia Optimista):** Toda actualización sobre `Item_Master` debe validar que el `RowVersion` enviado coincida con el almacenado, incrementándolo en `+1` tras confirmar la transacción.
* **RN-08 (Auditoría Obligatoria):** Todo cambio en `LifecycleStatus`, `StandardCost`, `ListPrice`, `BaseUoMID` o `SafetyStock` debe generar un registro inmutable en `Item_Master_Audit_Log` con usuario, fecha (`TIMESTAMPTZ`), valor anterior y valor nuevo.
