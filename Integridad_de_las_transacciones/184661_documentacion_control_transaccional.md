# Control Transaccional de Compras y Ventas (184661)

| | |
| --- | --- |
| **Matrícula** | 184661 |
| **Materia** | Bases de Datos |
| **Tema** | Proyecto Integrador ERP Inteligente – Integridad de las transacciones |
| **Issue** | #251 |
| **Rama** | `feature/184661` |

---

## 1. Resumen

Componente de base de datos que garantiza que cada confirmación o cancelación de una compra o venta **se guarde completa o se revierta**. Incluye:

- **PostgreSQL:** esquema relacional, vistas, índices, triggers de integridad y procedimientos almacenados transaccionales.
- **Neo4j:** Knowledge Graph de documentos y productos, consultado con Cypher.
- **MongoDB:** colección `integridad_de_las_transacciones` con los eventos de integridad del proyecto.

Todo usa las bases de datos que define `ci.yml` y se ejecuta con un workflow manual de GitHub Actions.

> El esquema está basado en el prototipo `sql/comercial_schema_sqlite.sql` / `src/erp_comercial_cristian.py`. En ese prototipo la lógica transaccional está en Python; en este componente se implementa **en la base de datos** como procedimientos almacenados de PostgreSQL.

---

## 2. Modelo entidad-relación

```mermaid
erDiagram
    commercial_users ||--o{ commercial_purchases : registra
    commercial_users ||--o{ commercial_sales : registra
    commercial_users ||--o{ commercial_movements : genera
    commercial_users ||--o{ commercial_audit : realiza
    commercial_suppliers ||--o{ commercial_purchases : surte
    commercial_customers ||--o{ commercial_sales : compra
    commercial_purchases ||--|{ commercial_purchase_lines : contiene
    commercial_sales ||--|{ commercial_sale_lines : contiene
    commercial_products ||--o{ commercial_purchase_lines : "se compra en"
    commercial_products ||--o{ commercial_sale_lines : "se vende en"
    commercial_products ||--o{ commercial_movements : afecta

    commercial_products {
        int id PK
        text sku UK
        text name
        int price_cents
        int cost_cents
        int stock "CHECK >= 0"
        int minimum_stock
        boolean active
    }
    commercial_purchases {
        int id PK
        int supplier_id FK
        int user_id FK
        text status "Borrador | Confirmada"
        timestamp confirmed_at
    }
    commercial_purchase_lines {
        int id PK
        int purchase_id FK
        int product_id FK
        int quantity "CHECK > 0"
        int unit_cost_cents
    }
    commercial_sales {
        int id PK
        int customer_id FK
        int user_id FK
        text status "Borrador | Confirmada | Cancelada"
        timestamp confirmed_at
        timestamp cancelled_at
        text cancellation_reason
    }
    commercial_sale_lines {
        int id PK
        int sale_id FK
        int product_id FK
        int quantity "CHECK > 0"
        int unit_price_cents
    }
    commercial_movements {
        int id PK
        int product_id FK
        int user_id FK
        text movement_type
        int quantity_delta "CHECK <> 0"
        text document_type
        int document_id
        text reason
    }
    commercial_audit {
        int id PK
        int user_id FK
        text action
        text entity
        int entity_id
        text details
    }
    commercial_users {
        int id PK
        text email UK
        text role
        boolean active
    }
    commercial_suppliers {
        int id PK
        text name
    }
    commercial_customers {
        int id PK
        text name
    }
```

---

## 3. Objetos implementados

Archivo: `Integridad_de_las_transacciones/184661_esquema_transaccional.sql`

### Tablas

| Tabla | Descripción |
| --- | --- |
| `commercial_users` | Usuarios y su rol |
| `commercial_products` | Catálogo de productos con existencias |
| `commercial_suppliers` / `commercial_customers` | Proveedores y clientes |
| `commercial_purchases` / `commercial_purchase_lines` | Compras y sus renglones |
| `commercial_sales` / `commercial_sale_lines` | Ventas y sus renglones |
| `commercial_movements` | Bitácora de movimientos de inventario |
| `commercial_audit` | Bitácora de operaciones |

**Restricciones:** `PRIMARY KEY`, `UNIQUE` (sku, email), `NOT NULL`, `CHECK` (stock ≥ 0, cantidades > 0, estados permitidos, roles) y `FOREIGN KEY ... ON DELETE RESTRICT`.

### Vistas

| Vista | Uso |
| --- | --- |
| `vw_stock_critico` | Productos con stock en o debajo del mínimo |
| `vw_documentos_pendientes` | Compras y ventas en Borrador con su total |

### Procedimientos almacenados

| Procedimiento | Qué hace dentro de una sola transacción |
| --- | --- |
| `sp_confirmar_compra(purchase_id, user_id)` | Bloquea la compra (`FOR UPDATE`), suma stock, registra movimientos `RECEPCION`, cambia a `Confirmada` y audita |
| `sp_confirmar_venta(sale_id, user_id)` | Bloquea la venta, descuenta stock **solo si alcanza** (`UPDATE ... WHERE stock >= cantidad`), registra movimientos `VENTA`, cambia a `Confirmada` y audita |
| `sp_cancelar_venta(sale_id, user_id, motivo)` | Bloquea la venta, reintegra stock, registra movimientos `CANCELACION`, cambia a `Cancelada` y audita |

Si cualquier paso lanza `RAISE EXCEPTION`, PostgreSQL **revierte todo lo que hizo el procedimiento** (ROLLBACK).

### Índices

`idx_movements_product`, `idx_movements_document`, `idx_sale_lines_sale`, `idx_purchase_lines_pur`, `idx_sales_status`, `idx_purchases_status`.

### Triggers

| Trigger | Regla de integridad |
| --- | --- |
| `trg_transicion_venta` / `trg_transicion_compra` | Solo permite Borrador → Confirmada (→ Cancelada en ventas) |
| `trg_movimientos_inmutables` | Los movimientos no se pueden modificar ni borrar |

---

## 4. Pruebas

Archivo: `Integridad_de_las_transacciones/184661_pruebas_transaccionales.sql`. Usa los datos de `tests/test_erp_comercial_cristian.py` (ERP-001 con stock 10, ERP-002 sin stock). Si alguna prueba falla, el script termina con error y el workflow sale en rojo.

Resultado obtenido al ejecutarlo en **PostgreSQL 16**:

```
 n  |                  prueba                   |   esperado    |   obtenido    | resultado
----+-------------------------------------------+---------------+---------------+-----------
  1 | P01 Confirmar compra suma stock           | 18 Confirmada | 18 Confirmada | OK
  2 | P02 Doble confirmación de compra          | RECHAZADA     | RECHAZADA     | OK
  3 | P03 Confirmar venta resta stock           | 15 Confirmada | 15 Confirmada | OK
  4 | P04 Venta multilínea sin stock (ROLLBACK) | 15 Borrador 0 | 15 Borrador 0 | OK
  5 | P05 Cancelar venta reintegra stock        | 18 Cancelada  | 18 Cancelada  | OK
  6 | P06 Doble cancelación                     | RECHAZADA 1   | RECHAZADA 1   | OK
  7 | P07 Trigger de transición de estado       | RECHAZADA     | RECHAZADA     | OK
  8 | P08 Trigger de movimientos inmutables     | RECHAZADA     | RECHAZADA     | OK
  9 | P09 CHECK stock no negativo               | RECHAZADA     | RECHAZADA     | OK
 10 | P10 FK producto inexistente               | RECHAZADA     | RECHAZADA     | OK
 11 | P11 Vista vw_stock_critico                | ERP-002       | ERP-002       | OK
 12 | P12 Vista vw_documentos_pendientes        | VENTA 2       | VENTA 2       | OK

NOTICE:  Todas las pruebas pasaron (12 de 12)
```

La prueba **P04** demuestra la atomicidad: la venta 2 tiene un renglón con stock (ERP-001) y otro sin stock (ERP-002). El procedimiento descuenta ERP-001, falla en ERP-002 y PostgreSQL revierte todo: ERP-001 se queda en 15, la venta sigue en Borrador y no queda ningún movimiento.

---

## 5. Consultas SQL

Archivo: `Integridad_de_las_transacciones/184661_consultas.sql`

| Consulta | Uso |
| --- | --- |
| C01. Stock crítico | Alerta de reabastecimiento |
| C02. Documentos pendientes | Órdenes por confirmar |
| C03. Movimientos por documento | Auditoría de cada operación |
| C04. Kardex de un producto | Saldo acumulado por movimiento (función de ventana) |
| C05. Ventas por producto y estado | Análisis de ventas |
| C06. Ventas que no se pueden surtir | Decisión de rechazo antes de confirmar |
| C07. Bitácora de auditoría | Quién hizo qué |
| C08. Conciliación stock vs. movimientos | Detectar diferencias en el inventario |

Ejemplo de resultado (C06):

```
 venta |   sku   | solicitado | disponible | faltante
-------+---------+------------+------------+----------
     2 | ERP-002 |          2 |          0 |        2
```

---

## 6. Knowledge Graph (Neo4j)

El agente `agente_transacciones_184661.py` confirma las mismas operaciones con transacciones explícitas de Neo4j (`begin_transaction` → `commit` / `rollback`) sobre este grafo:

```mermaid
graph LR
    C001["Documento C-001<br/>Confirmada"] -- "INCLUYE {8}" --> P1(("Producto ERP-001"))
    V001["Documento V-001<br/>Confirmada"] -- "INCLUYE {3}" --> P1
    V002["Documento V-002<br/>Borrador"] -- "INCLUYE {3}" --> P1
    V002 -- "INCLUYE {2}" --> P2(("Producto ERP-002"))
```

Consultas Cypher en `Integridad_de_las_transacciones/184661_consultas_integridad.cypher`:

| Consulta | Uso |
| --- | --- |
| K01. Estado de cada documento | Seguimiento de documentos |
| K02. Existencias por producto | Stock en el grafo |
| K03. Ventas en Borrador que no se pueden surtir | Alerta para el agente |
| K04. Unidades vendidas por producto | Análisis |
| K05. Productos compartidos entre documentos | Impacto de una falla |

---

## 7. MongoDB

`cargar_eventos_mongo_184661.py` lee los JSON de la carpeta que traen `event_sequence` (por ejemplo, `IntegridadTransacciones.json`) y los carga en la colección **`erpdb.integridad_de_las_transacciones`**. Usa `idempotency_key` como índice único: si se ejecuta dos veces, los eventos se actualizan y no se duplican.

```javascript
// Eventos de una saga en orden
db.integridad_de_las_transacciones.find({ "transaction_context.saga_id": "SAGA-PAY-2026-883019" }).sort({ step: 1 })

// Eventos que requieren aislamiento SERIALIZABLE
db.integridad_de_las_transacciones.find({ "transaction_context.isolation_level": "SERIALIZABLE" })
```

---

## 8. Relación con los agentes inteligentes

| Componente | Consulta | Decisión soportada |
| --- | --- | --- |
| Vista `vw_stock_critico` | `SELECT * FROM vw_stock_critico;` | Alerta de reabastecimiento antes de confirmar ventas |
| Procedimiento `sp_confirmar_venta` | `CALL sp_confirmar_venta(2, 1);` | Confirmar o rechazar la venta sin dejar cambios a medias |
| Consulta C06 / Cypher K03 | Ventas que no se pueden surtir | El agente deja la venta pendiente y recomienda reabastecer |
| Colección MongoDB | Eventos por `saga_id` | Revisar en qué fase quedó una saga y si aplica compensación |

Agentes que apoya: **Agente de Procedimientos Transaccionales** y **Agente de Pedidos, Stock y Picking** (184661).

---

## 9. Ejecución

El componente se ejecuta de forma manual en GitHub Actions con el workflow **Agente de procedimientos transaccionales (184661)**, o con **Flujo Integridad de las transacciones (184661)**, que además lanza `ci.yml`. Pasos del workflow:

1. SQL – Crear esquema, vistas, triggers y procedimientos
2. SQL – Pruebas de los procedimientos transaccionales
3. SQL – Consultas para los agentes
4. Agente transaccional en Neo4j
5. Consultas Cypher del Knowledge Graph
6. Cargar eventos JSON en MongoDB

---

## 10. Evidencias

Ejecución en GitHub Actions del workflow **Agente de procedimientos transaccionales (184661)**: creación del esquema, 12 pruebas en OK, resultados de las consultas SQL, transacciones del agente en Neo4j, resultados de las consultas Cypher y carga de eventos en MongoDB.
