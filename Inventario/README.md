# Módulo de Inventario — Base de Datos (ERP Inteligente)

Esquema PostgreSQL `erp` del módulo de Inventario. Cubre los requerimientos de `inventario_requerimientos.md`:

- maestro de artículos;
- almacenes y ubicaciones;
- unidades de medida;
- lotes y series;
- disponibilidad ATP;
- valuación FIFO / promedio móvil / estándar;
- listas de precios en cascada;
- reglas RN01–RN03 e integridad ID01–ID03.

## Integrantes y archivos

| Matrícula | Componente | Archivos |
|---|---|---|
| 182679 | Tipos ENUM, unidades de medida, maestro de artículos (secciones 0-2) | `tablas_item_182679.sql`, `funciones_uom_182679.sql`, `consultas_item_182679.sql`, `graph/consultas_cypher_182679.cypher` |
| 178823 | Almacenes, ubicaciones, lotes, series y trazabilidad (secciones 3-4, RN02) | `warehouse_locations_178823.sql`, `traceability_triggers_178823.sql`, `traceability_queries_178823.sql`, `graph/*_178823.*`, `tests/178823/` |
| 182843 | Existencias, socios, órdenes de compra/venta y ATP (secciones 5-6, RN01); precio final | `stock_atp_182843.sql`, `precio_final_182843.sql`, `tests/test_inventory_182843.py` |
| 182134 | Contabilidad, documentos inmutables y contabilización atómica (secciones 7-8, RN03, ID02, ID03) | `Documentos_Contabilidad_182134.sql`, `posting_procedures_182134.sql`, `consultas_182134.sql`, `tests/test_inventory_182134.py` |
| 181884 | Listas de precios, valuación de costos, roles e integración (sección 9) | `pricing_181884.sql`, `costing_181884.sql`, `roles_181884.sql`, `00_run_all.sql`, `99_seeds.sql`, `consultas_181884.sql`, `tests/test_inventory_181884.py`, workflow de CI |

La documentación de cada parte está en `docs/<matrícula>/`. Lo que se ajustó al juntar las entregas está en [`docs/CAMBIOS_INTEGRACION.md`](docs/CAMBIOS_INTEGRACION.md).

## Orden de ejecución (`00_run_all.sql`)

```
 1  tablas_item_182679.sql + funciones_uom_182679.sql      ENUMs, UoM, item
 2  warehouse_locations_178823.sql                         almacenes, ubicaciones, lotes, series
 3  stock_atp_182843.sql                                   stock, socios, OC, PV, ATP
 4  Documentos_Contabilidad_182134.sql                     asientos, documentos, RN03, ID03
 5  traceability_triggers_178823.sql                       RN02, series, Drop Ship, caducidad
 6  pricing_181884.sql + precio_final_182843.sql           listas de precios y descuentos
 7  costing_181884.sql                                     fn_receipt_cost / fn_issue_cost
 8  posting_procedures_182134.sql                          sp_post_inventory_movement, reversión, bitácora
 9  traceability_queries_178823.sql                        consultas para agentes
    (search_path fijo en todas las funciones)
10  roles_181884.sql                                       rol erp_app (RN03 a nivel de permisos)
11  99_seeds.sql                                           datos semilla
```

El script es re-ejecutable: correrlo dos veces no da error.

## Cómo se mueve el inventario

La única entrada para afectar existencias es el procedimiento de 182134:

```sql
CALL erp.sp_post_inventory_movement(
    'ENTRADA',
    '[{"item_code":"ART-PROM-01","warehouse_id":1,"qty":2,"uom_code":"CAJA","unit_cost":5}]',
    'Compra OC-15', NULL, NULL);            -- regresa doc_id y je_id

CALL erp.sp_reverse_inventory_doc(15, NULL, NULL, NULL);   -- cancela con documento de reversión
```

En una sola transacción, el procedimiento:
1. Convierte la cantidad a la unidad base (182679).
2. Valida lote y serie (178823).
3. Bloquea `item_stock` con `FOR UPDATE` (ID02).
4. Calcula el costo con el método del artículo (181884).
5. Crea el asiento cuadrado, el documento y sus líneas (ID03).
6. Actualiza existencias y capas FIFO.

Cualquier error deshace todo.

Los errores de negocio usan `ERRCODE P0001` y un nombre fijo al inicio del mensaje (`InvalidBatchNumber`, `SerialRequired`, `InsufficientStock`, `InsufficientATP`, `ImmutableDocument`, `InvalidUoM`…). El backend los traduce a HTTP 400.

## Cobertura de requerimientos

| Requerimiento | Implementación | Prueba |
|---|---|---|
| **RN01** fórmula ATP | `calcular_atp`, `v_atp` (182843) | `test_pu01_…`, `test_rn01_…` |
| **RN02** lote y caducidad obligatorios | `trg_check_inventory_item`, `batch.expiry_date NOT NULL` (178823) + validación en el procedimiento | `test_rn02_…`, SQL T02–T05 |
| **RN03** documentos inmutables | triggers `trg_block_modification` / `trg_doc_only_cancel`, `sp_reverse_inventory_doc` (182134), rol `erp_app` (181884) | `test_rn03_…`, `test_02_…` (182134), `test_07_…` (181884) |
| **PU01** ATP 10 + 5 − 3 = 12 | `calcular_atp` | `test_pu01_calcular_atp_stock_10_compras_5_ventas_3_es_12` |
| **PU02** lote inexistente → `InvalidBatchNumber` (HTTP 400) | procedimiento + trigger RN02 | `test_pu02_…`, SQL T01 |
| **PU03** 1 caja = N piezas sin perder decimales | `fn_convert_uom` (182679) | `test_pu03_…` (2) |
| **PF01** pedido sin stock con OC abierta → se guarda con backorder | `trg_sales_line_atp` (182843) | `test_pf01_…` |
| **PF02** serie en blanco → "Asignación de serie requerida" | `trg_check_serials` (178823) | `test_pf02_…`, SQL T08–T09 |
| **ID01** FK hacia el maestro | FK de todas las tablas con `item_code` | `test_id01_…` |
| **ID02** bloqueo de la última pieza | `SELECT … FOR UPDATE` en el procedimiento | `test_03_id02_dos_sesiones…` (182134), `test_id02_…` |
| **ID03** inventario y asiento juntos o nada | asiento diferido + procedimiento atómico | `test_04_id03_…` (182134), `test_id03_…` |
| Almacenes de tránsito, recepción y Drop Ship | `warehouse_type`, `trg_check_line_location` (178823) | SQL T18–T22 |
| Valuación FIFO / promedio / estándar | `costing_181884.sql` a través del procedimiento | `test_04/05/06` (181884), `test_salida_fifo/promedio/estandar` |
| Listas de precios en cascada y descuentos | `sp_recalc_price_list` (181884), cascada automática y precio final (182843) | `test_01–03` (181884), `test_inventory_182843.py` |

## Ejecutar localmente

```bash
createdb erp
psql -v ON_ERROR_STOP=1 -d erp -f Inventario/00_run_all.sql

pip install -r Inventario/requirements.txt
export PGHOST=localhost PGUSER=postgres PGPASSWORD=postgres PGDATABASE=erp
pytest -v Inventario/tests                         # 37 pruebas
bash Inventario/tests/178823/run_tests_178823.sh   # 34 pruebas SQL
```

Las pruebas no dejan datos: corren en transacciones que se descartan. Las de 182134 y 181884 usan registros con prefijo propio.

En GitHub Actions, `.github/workflows/ci_inventario_db_181884.yml` hace todo lo anterior con PostgreSQL 16 y Neo4j 5, y publica las evidencias en el artifact `evidencias-inventario`. Las evidencias locales están en `docs/evidencias/`.
