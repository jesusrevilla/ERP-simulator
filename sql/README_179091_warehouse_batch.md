# Componente de Bases de Datos: Gestión de Almacenes y Lotes (Warehouse & Item_Batch)

* **Alumno:** César Yahir Benites Rangel
* **Matrícula:** 179091
* **Rama:** `feature/179091`
* **Tecnologías:** PostgreSQL, Neo4j (Cypher), Python, GitHub Actions

---

## 1. Descripción y Objetivo
Este componente proporciona la infraestructura de datos relacional y de grafos para administrar almacenes (`Warehouse`) y el control de lotes (`Item_Batch`) dentro del simulador ERP. Permite mantener trazabilidad por lote, control de fechas de caducidad y distribución de inventario por ubicación para alimentar a los agentes inteligentes.

---

## 2. Modelo Entidad-Relación (PostgreSQL)

```mermaid
erDiagram
    WAREHOUSE ||--o{ ITEM_BATCH : almacena
    ITEM ||--o{ ITEM_BATCH : tiene

    WAREHOUSE {
        int warehouse_id PK
        varchar name
        varchar location
        int capacity
    }
    ITEM {
        int item_id PK
        varchar name
        varchar category
    }
    ITEM_BATCH {
        int batch_id PK
        varchar batch_code UK
        int item_id FK
        int warehouse_id FK
        int quantity
        date manufacturing_date
        date expiration_date
        varchar status
    }
