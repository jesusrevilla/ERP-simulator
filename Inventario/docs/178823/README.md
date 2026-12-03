# Trazabilidad de Lotes y Series — 178823

Componente de Base de Datos del módulo de Inventario del ERP Inteligente. Incluye almacenes, ubicaciones, lotes y series (secciones 3 y 4 del esquema `erp`), las reglas de trazabilidad RN02 y sus extensiones, consultas para el agente de caducidades y retiro de producto, y un grafo de trazabilidad en Neo4j.

## Archivos

| Archivo | Contenido |
|---|---|
| `Inventario/warehouse_locations_178823.sql` | Tablas `warehouse`, `bin_location`, `batch`, `serial_number` |
| `Inventario/traceability_triggers_178823.sql` | Tabla `inventory_doc_origin` y triggers RN02, Drop Ship, caducidad, ubicaciones y ciclo de vida de series |
| `Inventario/traceability_queries_178823.sql` | Vistas y funciones de consulta (caducidades, FEFO, trazabilidad, historial de series) |
| `Inventario/graph/trazabilidad_178823.cypher` | Modelo del grafo, restricciones y consultas Cypher |
| `Inventario/graph/load_trazabilidad_178823.py` | Carga PostgreSQL → Neo4j y verificación |
| `Inventario/tests/178823/` | Datos de prueba, 34 pruebas SQL (dentro de una transacción con ROLLBACK) y script de ejecución |
| `.github/workflows/ci_inventario_db_181884.yml` | CI del módulo completo (PostgreSQL 16 + Neo4j 5) |

Todo se ejecuta desde `Inventario/00_run_all.sql`. Las secciones 3 y 4 van en el paso 2 y las reglas de trazabilidad en el paso 5, después de las secciones 5 a 8 de las que dependen.

## Modelo entidad-relación

```mermaid
erDiagram
    item ||--o{ batch : "tiene lotes"
    item ||--o{ serial_number : "tiene series"
    warehouse ||--o{ bin_location : "contiene"
    warehouse ||--o{ serial_number : "guarda"
    bin_location ||--o{ serial_number : "ubica"
    batch ||--o{ batch_stock : "existencia"
    warehouse ||--o{ batch_stock : "existencia"
    inventory_doc ||--o{ inventory_doc_line : "líneas"
    inventory_doc ||--o| inventory_doc_origin : "origen"
    business_partner ||--o{ inventory_doc_origin : "proveedor / cliente"
    batch ||--o{ inventory_doc_line : "se mueve en"
    inventory_doc_line ||--o{ inventory_doc_line_serial : "series"
    serial_number ||--o{ inventory_doc_line_serial : "se mueve en"

    warehouse {
        int warehouse_id PK
        varchar code UK
        warehouse_type type "NORMAL, TRANSITO, RECEPCION, DROP_SHIP"
        boolean active
    }
    bin_location {
        int bin_id PK
        int warehouse_id FK
        varchar code
    }
    batch {
        bigint batch_id PK
        varchar item_code FK
        varchar batch_number
        date manufacture_date
        date expiry_date "obligatoria (RN02)"
    }
    serial_number {
        bigint serial_id PK
        varchar item_code FK
        varchar serial
        serial_status status "EN_STOCK, VENDIDO, EN_TRANSITO"
        int warehouse_id FK
        int bin_id FK
    }
    inventory_doc_origin {
        bigint doc_id PK
        varchar partner_code FK
        bigint po_id FK
        bigint so_id FK
    }
```

## Reglas implementadas

| Regla | Dónde | Error |
|---|---|---|
| RN02 · lote obligatorio, existente y del mismo artículo (PU02) | `trg_check_inventory_item` | `InvalidBatchNumber` |
| RN02 · caducidad obligatoria | `batch.expiry_date NOT NULL` | not-null |
| PF02 · nº de series = cantidad, al COMMIT | `trg_check_serials` (diferido) | `SerialRequired: Asignación de serie requerida` |
| Serie del mismo artículo | `trg_serial_movement` | `SerialItemMismatch` |
| No recibir una serie que ya está en stock | `trg_serial_movement` | `SerialAlreadyInStock` |
| Solo sale una serie que está en ese almacén | `trg_serial_movement` | `SerialNotAvailable` |
| Estado y ubicación de la serie se actualizan solos | `trg_serial_movement` | — |
| Drop Ship sin stock físico | `trg_check_line_location`, `trg_check_stock_warehouse`, `trg_check_warehouse_type` | `DropShipNoPhysicalStock` |
| Ubicación del mismo almacén | trigger + FK compuesta en series | `InvalidBinLocation` |
| No mover en almacén inactivo (salvo reversión) | `trg_check_line_location` | `InactiveWarehouse` |
| No surtir lotes caducados (salvo devolución a proveedor o reversión) | `trg_check_line_location` | `ExpiredBatch` |
| Origen del documento inmutable (RN03) | `trg_origin_immutable` | `ImmutableDocument` |

Todos los errores usan `ERRCODE P0001`, que el backend debe traducir a HTTP 400.

## Consultas para el agente

| Consulta | Uso |
|---|---|
| `v_batch_expiry` | Existencia por lote con estado `CADUCADO` / `POR_VENCER` / `VIGENTE` |
| `fn_batches_expiring(dias)` | Lotes que vencen en los próximos N días |
| `fn_suggest_batches_fefo(item, almacén, cantidad)` | Qué lotes surtir primero y cuánto de cada uno |
| `v_serials_by_status` | Series en stock, en tránsito y vendidas por artículo |
| `v_stock_transit_receiving` | Mercancía en tránsito o en recepción |
| `fn_trace_batch(item, lote)` | Todos los movimientos de un lote con proveedor o cliente |
| `fn_batch_customers(item, lote)` | Clientes que recibieron un lote (recall) |
| `fn_serial_history(item, serie)` | Historial de un número de serie |

Ejemplo:

```sql
SELECT * FROM erp.fn_suggest_batches_fefo('MED-001', 1, 60);
--  batch_number | expiry_date | available | qty_to_take
--  L-2026-01    | hoy + 20    | 50        | 50
--  L-2026-02    | hoy + 200   | 50        | 10
```

## Grafo de trazabilidad (Neo4j)

```
(:Partner)-[:SUPPLIED]->(:Document)-[:MOVED {qty}]->(:Batch)-[:OF_ITEM]->(:Item)
(:Document)-[:SHIPPED_TO]->(:Partner)
(:Document)-[:MOVED {qty}]->(:Serial)
(:Document)-[:AT]->(:Warehouse)
```

`trazabilidad_178823.cypher` trae las consultas de trazabilidad hacia adelante y hacia atrás, recall por proveedor, clientes expuestos a lotes por vencer e historial de una serie.

## Cómo ejecutarlo

```bash
# esquema completo del módulo (una sola vez)
psql -v ON_ERROR_STOP=1 -d erp -f Inventario/00_run_all.sql

# pruebas de trazabilidad (no dejan datos)
PGDATABASE=erp bash Inventario/tests/178823/run_tests_178823.sh

# grafo (requiere Neo4j en bolt://localhost:7687): base aparte con datos de ejemplo
createdb erp_grafo
psql -v ON_ERROR_STOP=1 -d erp_grafo -f Inventario/00_run_all.sql
psql -v ON_ERROR_STOP=1 -d erp_grafo -f Inventario/tests/178823/10_seed_178823.sql
pip install -r Inventario/requirements.txt
PG_DSN="host=localhost user=postgres dbname=erp_grafo" NEO4J_PASSWORD=... \
python Inventario/graph/load_trazabilidad_178823.py --verify
```

## Evidencias

- `evidencia_pruebas_178823.txt`: salida de las 34 pruebas sobre el esquema integrado (PostgreSQL 16). Pasan 34 y fallan 0.
- `evidencia_extraccion_grafo_178823.txt`: extracción de PostgreSQL para el grafo (modo `--dry-run`).
- La carga a Neo4j y su verificación (`--verify`) se ejecutan en el workflow del módulo. Adjuntar al PR la captura del job en verde y una captura de Neo4j Browser con la consulta 7.

## Limitaciones conocidas

- `serial_status` (de 182679) no tiene un estado para una serie devuelta a proveedor; hoy queda como `VENDIDO`. Se propone agregar `DEVUELTO` al ENUM.
- `qa178823.post_doc` (en los datos de prueba) inserta documentos directamente para probar cada trigger por separado; el camino oficial para mover inventario es `sp_post_inventory_movement` (182134), probado en `tests/test_requerimientos_inventario.py`.
