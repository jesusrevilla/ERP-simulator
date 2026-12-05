# Documentación Técnica — Optimización y Auditoría del Item Master (185105)

* **Matrícula:** 185105
* **Rama:** `feature/185105`
* **Módulo:** `item` (Catálogo Maestro de Artículos)

---

## 1. Modelo Entidad-Relación (PostgreSQL)

```mermaid
erDiagram
    item_categories ||--o{ items : clasifica
    units_of_measure ||--o{ items : mide
    items ||--o{ item_audit_log : registra

    item_categories {
        SERIAL category_id PK
        VARCHAR code UK
        VARCHAR name
    }

    units_of_measure {
        SERIAL uom_id PK
        VARCHAR uom_code UK
        VARCHAR description
    }

    items {
        SERIAL item_id PK
        VARCHAR sku UK
        VARCHAR name
        INT category_id FK
        INT base_uom_id FK
        VARCHAR status
        NUMERIC standard_cost
        INT reorder_level
        TIMESTAMP updated_at
    }

    item_audit_log {
        SERIAL audit_id PK
        INT item_id FK
        VARCHAR action_type
        VARCHAR old_status
        VARCHAR new_status
        NUMERIC old_cost
        NUMERIC new_cost
        TIMESTAMP changed_at
    }
```

---

## 2. Objetos Implementados

### Tablas y Restricciones (`schema/schema.sql`)
* **`item_categories`**: Catálogo normalizado de categorías de artículos con `code` único. Protegida con `ON DELETE RESTRICT` para evitar eliminar categorías que aún tengan artículos asociados.
* **`units_of_measure`**: Catálogo de unidades de medida base con `uom_code` único.
* **`items`**: Tabla maestra de artículos con restricciones `UNIQUE` sobre `sku`, `CHECK` sobre `status` (`ACTIVE`, `INACTIVE`, `DISCONTINUED`), `standard_cost >= 0` y `reorder_level >= 0`, y llaves foráneas hacia `item_categories` y `units_of_measure`.
* **`item_audit_log`**: Bitácora histórica de cambios críticos de estado y costo estándar, enlazada mediante `FOREIGN KEY (item_id) REFERENCES items(item_id) ON DELETE CASCADE`.

### Índices
* **`idx_items_status_category`** (`items(status, category_id)`): Acelera las consultas filtradas por estado operativo y categoría.
* **`idx_audit_item_changed_at`** (`item_audit_log(item_id, changed_at DESC)`): Optimiza la lectura cronológica del historial de auditoría por artículo.
* **Índice único implícito en `items(sku)`**: Garantiza unicidad y búsquedas rápidas por código de artículo.

### Lógica de Base de Datos (`mejoras.sql`)
* **Función y Trigger (`fn_audit_item_changes()` / `trg_audit_item_changes`)**: Trigger `BEFORE UPDATE` sobre `items` que actualiza `updated_at` e inserta automáticamente un registro en `item_audit_log` clasificándolo como `STATUS_CHANGE`, `COST_CHANGE` o `STATUS_AND_COST_CHANGE` cada vez que cambian el estado o el costo estándar.
* **Vista (`vw_resumen_items_categoria`)**: Resume por categoría el total de artículos, artículos activos y costo promedio activo.
* **Procedimiento Almacenado (`sp_actualizar_item`)**: Encapsula la actualización controlada de estado y/o costo por `sku`, disparando la auditoría de forma consistente.

---

## 3. Validación y Pruebas Automatizadas

Todas las reglas de integridad y el mecanismo de auditoría se validaron mediante un bloque `DO $$` y llamadas al procedimiento almacenado en `mejoras.sql`:

| Prueba | Regla Evaluada | Caso Ejecutado | Resultado |
| :--- | :--- | :--- | :--- |
| **Prueba A** | `UNIQUE` en `items(sku)` | Inserción de artículo duplicado con `SKU-1001` | Bloqueado (`unique_violation`) |
| **Prueba B** | `CHECK` en `standard_cost >= 0` | Inserción de `SKU-9999` con costo `-10.00` | Bloqueado (`check_violation`) |
| **Prueba C** | `CHECK` en `status` permitido | Actualización de `SKU-2001` al estado `'DELETED'` | Bloqueado (`check_violation`) |
| **Prueba D** | `FOREIGN KEY ON DELETE RESTRICT` | Eliminación de categoría `CAT-ELEC` con artículos activos/asociados | Bloqueado (`restrict_violation`) |
| **Auditoría** | Trigger `trg_audit_item_changes` | 3 ejecuciones de `sp_actualizar_item` (`SKU-1001`, `SKU-2001`, `SKU-1002`) | 3 registros generados automáticamente en `item_audit_log` |

---

## 4. Consultas SQL Analíticas y Operativas

1. **Detección de calidad de datos**: Identifica artículos en estado `ACTIVE` con `standard_cost = 0` o `reorder_level = 0` (detectó `SKU-3001` — *Caja Cartón Corrugado 40x40*)[span_0](start_span)[span_0](end_span).
2. **Historial de auditoría**: Consulta ordenada cronológicamente sobre `item_audit_log` unido con `items` mostrando los cambios `STATUS_AND_COST_CHANGE`, `COST_CHANGE` y `STATUS_CHANGE`[span_1](start_span)[span_1](end_span).
3. **Resumen por categoría**: Consulta directa sobre `vw_resumen_items_categoria` con conteos y costo promedio activo por categoría[span_2](start_span)[span_2](end_span).

---

## 5. Modelo de Grafo en Neo4j (`consultas_neo4j.cypher`)

Se proyectó el catálogo hacia un grafo de conocimiento para resolver relaciones de clasificación y equivalencias técnicas entre artículos:

* **Restricciones de unicidad**: `item_sku_unique` sobre `(:Item {sku})` y `category_code_unique` sobre `(:Category {code})`.
* **Nodos y relaciones cargados**: 3 nodos `:Category`, 5 nodos `:Item`, 5 relaciones `[:BELONGS_TO]` y 2 relaciones `[:SUBSTITUTE_OF]` con atributos `priority` y `reason`.
* **Consultas Cypher**: Listado de artículos activos por categoría, búsqueda de sustitutos activos ante descontinuación (`SKU-1001 -> SKU-1002`) y exploración completa del grafo (`MATCH (i:Item)-[r]->(n) RETURN i, r, n;`).

---

## 6. Relación con el Ecosistema de Agentes del ERP

* **Agente de Calidad de Datos**: Utiliza la consulta de anomalías para detectar artículos activos sin costo estándar o sin punto de reorden antes de que otros módulos generen órdenes de compra erróneas.
* **Agente de Auditoría y Monitoreo**: Consume `item_audit_log` indexado por `(item_id, changed_at DESC)` para reaccionar únicamente ante cambios críticos de precio o estado sin escanear toda la tabla maestra.
* **Agente de Compras e Inventario**: Consulta el grafo en Neo4j (`SUBSTITUTE_OF`) para recomendar automáticamente un SKU equivalente activo cuando un artículo principal pasa a estado `DISCONTINUED`.

---

## 7. Evidencias de Ejecución

### 7.1 Creación del esquema, restricciones e índices en PostgreSQL
![Creación de esquema en PostgreSQL](evidencias/01_creacion_esquema.png)

### 7.2 Pruebas negativas de restricciones y disparo del trigger de auditoría
![Pruebas de restricciones y trigger](evidencias/02_pruebas_restricciones_y_trigger.png)

### 7.3 Resultados de las consultas SQL analíticas y vista por categoría
![Resultados de consultas SQL](evidencias/03_consultas_sql.png)

### 7.4 Ejecución de relaciones de categorías y sustitutos en Neo4j
![Consultas y relaciones en Neo4j](evidencias/04_consultas_neo4j.png)
