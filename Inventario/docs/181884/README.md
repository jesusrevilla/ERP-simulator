# Listas de Precios en Cascada, Valuación de Costos e Integración — 181884

- **Matrícula:** 181884
- **Módulo:** Inventario (Sección 9 del esquema `erp`, costeo FIFO / Promedio Móvil / Estándar, orquestador `00_run_all.sql`, `99_seeds.sql`, roles RN03 y CI en GitHub Actions)

## Qué incluye esta parte

- `Inventario/pricing_181884.sql`: tablas de la sección 9 (`price_list`, `item_price` con `is_manual`, `discount_group` con `valid_from`/`valid_to`, `discount_group_item`, `discount_group_partner`), trigger `WITH RECURSIVE` que bloquea ciclos entre listas y procedimiento `erp.sp_recalc_price_list(p_price_list_id)` para propagar precios respetando `is_manual`.
- `Inventario/costing_181884.sql`:
  - `erp.fn_receipt_cost(p_item_code, p_warehouse_id, p_source_line_id, p_qty, p_unit_cost)`: crea la capa FIFO en `cost_layer` y recalcula `item.avg_cost = (q0*c0 + q1*c1) / (q0 + q1)`.
  - `erp.fn_issue_cost(p_item_code, p_warehouse_id, p_qty)`: regresa el costo total de salida según `item.costing_method`.
- `Inventario/consultas_181884.sql`: las 5 consultas pedidas (precio final con descuento vigente, margen por artículo, valor del inventario por almacén y método, más vendidos con margen y alerta de artículos con precio abajo del costo).
- `Inventario/roles_181884.sql`: rol `erp_app` con los `REVOKE` de RN03 (sin `UPDATE`/`DELETE` en líneas y asientos, solo `UPDATE(status)` en `inventory_doc`).
- `Inventario/00_run_all.sql` y `Inventario/99_seeds.sql`: script que levanta todo el esquema en orden y datos semilla para probar todo el módulo.
- `.github/workflows/ci_inventario_db_181884.yml`: pipeline en GitHub Actions con PostgreSQL 16 y Neo4j que corre `00_run_all.sql` (dos veces, para comprobar que es re-ejecutable) y luego las pruebas de los cinco integrantes (`pytest -v Inventario/tests` y las pruebas SQL de 178823).
- `Inventario/tests/test_inventory_181884.py`: pruebas de cascada, `is_manual`, ciclos, vigencia de descuentos, FIFO ($85), promedio móvil ($6 / $90), costo estándar y permisos de `erp_app`.

## Explicación de los métodos de costeo

1. **FIFO (`costing_method = 'FIFO'`):**
   - Cada entrada crea una capa en `erp.cost_layer` con `qty_initial = qty_remaining = p_qty` y su `unit_cost`.
   - Cada salida consume las capas más viejas (`ORDER BY received_at ASC, layer_id ASC FOR UPDATE`).
   - *Ejemplo:* entran `10 @ $5` y `10 @ $7`. Al sacar `15`, se consumen `10 * $5 = $50` de la primera capa y `5 * $7 = $35` de la segunda → **costo total = `$85`** (quedan `5 @ $7`).
2. **Promedio móvil (`costing_method = 'PROMEDIO_MOVIL'`):**
   - En cada entrada se recalcula `avg_cost = (q0 * c0 + q1 * c1) / (q0 + q1)`.
   - *Ejemplo:* entran `10 @ $5` (`avg_cost = $5`) y luego `10 @ $7` (`(10*5 + 10*7) / 20 = $6`). Al sacar `15` → `15 * $6` = **`$90`**.
3. **Estándar (`costing_method = 'ESTANDAR'`):**
   - Usa directamente `item.standard_cost` multiplicado por la cantidad que sale (`p_qty * standard_cost`).

## Cómo ejecutar el esquema completo

```bash
# 1. Crear BD limpia en PostgreSQL
createdb -U postgres erp

# 2. Correr el orquestador (levanta secciones 0-9, procedimientos, roles y seeds)
psql -U postgres -d erp -v ON_ERROR_STOP=1 -f Inventario/00_run_all.sql

# 3. Correr pruebas
pip install -r Inventario/requirements.txt
pytest -v Inventario/tests
bash Inventario/tests/178823/run_tests_178823.sh
```

*(Nota para integración: `erp.fn_issue_cost` devuelve el costo total de las `p_qty` unidades que salen en los 3 métodos; al llamarla desde `sp_post_inventory_movement` de 182134, el costo unitario de la línea es `fn_issue_cost / qty_base`.)*

## Diagrama Entidad-Relación (Sección 9 y Costeo)

![Diagrama ER](diagrama_er_181884.png)
