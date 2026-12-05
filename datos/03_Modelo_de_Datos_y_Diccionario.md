# Modelo de datos propuesto - Issue #230

## Contexto observado en el repositorio
El README del fork identifica PostgreSQL, MongoDB, Neo4j y pruebas con `pytest`. El archivo `sql/seeds.sql` muestra las tablas base `products`, `materials`, `inventory` y `bill_of_materials`, además del producto `PC001` (Gaming PC) y seis materiales. Esta especificación no supone que las tablas adicionales ya existan.

## Responsabilidades tecnológicas propuestas

| Tecnología | Responsabilidad | Regla de diseño |
|---|---|---|
| PostgreSQL | Fuente de verdad transaccional para OC, OP, inventario, reservas, Kardex y bloqueos. | ACID, `CHECK`, claves únicas, `SELECT ... FOR UPDATE`, índices parciales. |
| Neo4j | Grafo de la BOM para recorrer dependencias multinivel y detectar ciclos. | Una arista dirigida producto/componente; validar que no haya camino de un nodo hacia sí mismo. |
| MongoDB | Proyección documental de eventos y contexto de trazabilidad para consumidores analíticos. | Guardar eventos publicados después del COMMIT; `eventId` único e idempotencia. |

## Entidades base observadas

- `products`: producto terminado; seed conocido `PC001 / Gaming PC`.
- `materials`: CPU001, MB001, RAM001, SSD001, PSU001 y GPU001.
- `inventory`: existencias por material; la semilla usa `material_id` y `stock`.
- `bill_of_materials`: relación producto-material; la semilla usa `product_id`, `material_id`, `quantity_required`.

Para una Gaming PC, la BOM de semilla requiere 1 CPU, 1 motherboard, 2 RAM, 1 SSD, 1 PSU y 1 GPU.

## Entidades de extensión propuestas

| Entidad | Campos relevantes | Propósito / restricciones |
|---|---|---|
| `suppliers` | `supplier_id`, `supplier_code`, `active`, `approved` | Catálogo de proveedores. Solo activos y homologados pueden surtir. |
| `supplier_material_terms` | `supplier_id`, `material_code`, `moq`, `mpq`, `lead_time_working_days`, `calendar_id` | Condiciones de compra por material y proveedor. `moq > 0`, `mpq > 0`, `lead_time >= 0`. |
| `mrp_execution_lock` | `lock_name`, `owner_run_id`, `acquired_at`, `expires_at` | Impide corridas MRP simultáneas para la misma planta/plan. |
| `mrp_runs` | `run_id`, `status`, `idempotency_key`, `started_at`, `finished_at` | Seguimiento de cada cálculo y prevención de duplicados. |
| `purchase_orders` / `purchase_order_items` | proveedor, estado, horizonte fijo, cantidades pedidas/recibidas | Control de ciclo de vida, recepciones parciales y cantidades pendientes. |
| `production_orders` | estado, producto, cantidad, snapshot IDs | Orden de fabricación y estado operativo. |
| `op_bom_snapshot` | `production_order_id`, `material_code`, `quantity_per`, `bom_version` | Congela la BOM que regía al crear la OP. |
| `op_route_snapshot` / `production_operations` | `sequence_no`, `operation_code`, `status`, `started_at`, `completed_at` | Congela ruta y controla precedencia entre operaciones. |
| `inventory_reservations` | `material_code`, `production_order_id`, `quantity`, `status` | Distingue stock físico de reservado; evitar reserva doble. |
| `kardex_movimientos` | `movement_id`, `material_code`, `quantity_delta`, `reference_type`, `reference_id`, `occurred_at` | Libro inmutable de movimientos. Correcciones mediante movimiento compensatorio. |
| `audit_log` | `audit_id`, `entity`, `entity_id`, `action`, `before`, `after`, `actor_id`, `timestamp` | Trazabilidad de cambios, incluidos Soft Delete. |

## Reglas de integridad de base de datos

1. `stock_fisico >= 0`.
2. `stock_reservado >= 0` y `stock_reservado <= stock_fisico`.
3. `moq > 0`, `mpq > 0`, `lead_time_working_days >= 0`.
4. `received_quantity <= ordered_quantity` salvo tolerancia documentada y aprobada.
5. No permitir dos corridas activas para el mismo `lock_name`.
6. `event_id`, `idempotency_key` y referencias externas deberán ser únicas dentro de su ámbito.
7. No eliminar documentos transaccionales: usar Soft Delete o movimientos compensatorios.
8. La conciliación requiere `saldo_actual = saldo_inicial + SUM(kardex.quantity_delta)` por material y almacén.

## Consulta lógica de requerimiento neto

`net_requirement = max(0, gross_requirement + safety_stock - (physical_stock - reserved_stock + confirmed_inbound))`

Las entradas confirmadas solo se descuentan si su fecha prometida cae dentro de la fecha de necesidad y su estado es válido. El motor debe evitar contar dos veces una recepción ya aplicada al inventario.

## Consultas requeridas

- Materiales cuyo requerimiento neto sea mayor que cero, agrupados por fecha de necesidad.
- OC pendientes por proveedor/material con saldo por recibir.
- OP con reservas que excedan el disponible o con operaciones fuera de secuencia.
- Materiales cuyo saldo actual no cuadre con la suma del Kardex.
- Historial de cambios de OC/OP por usuario y timestamp.
- Caminos circulares en el grafo BOM.

> Nota de integración: las claves foráneas hacia las tablas base deben añadirse después de confirmar sus PK, tipos y migraciones reales. El script SQL del paquete es una propuesta aditiva, no una migración verificada contra la base activa.
