# Existencias, Órdenes y Disponibilidad ATP + Precio Final — 182843

- **Matrícula:** 182843
- **Módulo:** Inventario (secciones 5 y 6 del esquema `erp`, regla RN01, pruebas PU01 y PF01, precio final con descuento)

## Qué incluye esta parte

### `Inventario/stock_atp_182843.sql`: secciones 5-6 y ATP

| Objeto | Para qué sirve |
|---|---|
| `item_stock` | Existencia física por artículo, almacén y ubicación. `CHECK (on_hand >= 0)`. Es la fila que `sp_post_inventory_movement` bloquea con `FOR UPDATE` (ID02). |
| `batch_stock` | Existencia por lote y almacén. |
| `business_partner` | Clientes y proveedores; cada socio debe tener al menos un rol. |
| `purchase_order` / `purchase_order_line` | Órdenes de compra con cantidad pendiente (`qty_pending`) calculada. |
| `sales_order` / `sales_order_line` | Pedidos de venta con `qty_pending` e `is_backorder`. |
| `calcular_atp(item, almacén opcional)` | **RN01:** stock físico + pendiente de OC abiertas − pendiente de PV abiertos. |
| `v_atp` | Misma fórmula por artículo y almacén. |
| `trg_sales_line_atp` | **PF01:** si el ATP alcanza pero el stock físico no, guarda la línea con `is_backorder = TRUE` y emite `WARNING Backorder`. Si el ATP no alcanza, rechaza con `InsufficientATP`. |
| `trg_check_partner_role` | Una OC solo con proveedores y un PV solo con clientes (`InvalidPartnerRole`). |

Corrección respecto al schema completo del equipo: la versión original de `calcular_atp` sumaba los contadores `on_order` y `committed` de `item_stock`, que ningún proceso actualizaba. PU01 daba 10 en lugar de 12. Ahora la función y la vista calculan desde las órdenes abiertas, y los contadores se eliminaron.

### `Inventario/precio_final_182843.sql`: adaptado de la entrega original

- `fn_final_item_price(item, cliente, lista, fecha)`: precio de lista menos el **mejor descuento vigente** que aplique. Un grupo aplica si no restringe artículos o incluye el artículo, si no restringe clientes o incluye al cliente, y si está vigente en la fecha.
- `trg_item_price_cascade`: al capturar o cambiar un precio, se recalculan en automático todas las listas que derivan de esa lista, con `sp_recalc_price_list` de 181884. Una bandera de sesión evita que la cascada se dispare a sí misma.

La entrega original (`pricing_182843.sql` y `costing_182843.sql`) traía su propio esquema mínimo (`item_id`, `list_code`, `inventory_movement`), incompatible con el del equipo, y duplicaba la sección 9 y la valuación de 181884. En la integración final se conservaron estas dos funciones adaptadas al esquema del equipo, y el componente de existencias / ATP, que nadie había entregado, quedó asignado a esta matrícula.

## Pruebas

| Archivo | Pruebas |
|---|---|
| `Inventario/tests/test_inventory_182843.py` | ATP con los datos semilla (general y por almacén), stock no negativo, precio final con el mejor descuento vigente (incluye una promoción vencida), lista inexistente y cascada automática hasta la lista nieta |
| `Inventario/tests/test_requerimientos_inventario.py` | PU01 (10 + 5 − 3 = 12), orden cancelada que deja de contar, PF01 (backorder y `InsufficientATP`) y rol de socio |

```sql
SELECT erp.calcular_atp('ART-STD-01');                                  -- 16
SELECT * FROM erp.v_atp ORDER BY item_code;
SELECT erp.fn_final_item_price('ART-FIFO-01', 'CLI-001', 'Lista Base'); -- 13.50 (15 - 10 %)
```
