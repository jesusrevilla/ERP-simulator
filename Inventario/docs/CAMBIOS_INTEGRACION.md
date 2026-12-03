# Cambios hechos al integrar el módulo de Inventario

Este documento registra qué se ajustó en cada entrega para que las cinco partes funcionen juntas sobre un solo esquema `erp`. Cada cambio en el código lleva el comentario `(integración final)`.

## Esquema de referencia

Se tomó como referencia el schema completo del equipo (`Schema_secciones`): nombres en inglés (`item_code`, `uom_group`, `item_stock`…) y valores de ENUM (`NORMAL`, `PUBLICADO`, `EN_STOCK`…). Ese esquema ya lo usaban 178823, 181884 y 182134.

## 182679: tipos, unidades de medida y maestro de artículos

| Problema | Cambio |
|---|---|
| Nombres en español (`codigo`, `udm`, `udm_conversiones`, `metodo_contable`, `es_por_lotes`…) que no coincidían con las FK de los demás | Alineados al esquema de referencia, conservando todas sus reglas y funciones |
| ENUMs con valores distintos (`FISICO`, `CONTABILIZADO`, `DISPONIBLE`, `TRASPASO`…) | Valores del esquema de referencia |
| `udm_conversiones.udm_codigo UNIQUE` impedía usar `CAJA` en dos grupos | Se quitó; la PK compuesta (grupo, unidad) es suficiente |
| `@@LINE_UOM@@` en `fn_trg_validate_line_uom` (marcador sin reemplazar) | Reemplazado por `NEW.uom_code` |
| `fn_item_has_movements` buscaba tablas `stock`, `lote`, `serial` | Ahora busca `item_stock`, `batch`, `serial_number`, `inventory_doc_line` y `cost_layer` |
| Sin pruebas | Se agregaron PU03 y las reglas del maestro en `test_requerimientos_inventario.py` |

## 182134: documentos, contabilidad y contabilización

Cuatro errores que aparecieron al probar el procedimiento junto con la valuación y la trazabilidad:

| Problema | Efecto | Cambio |
|---|---|---|
| El costo de salida solo se dividía entre la cantidad en FIFO; `fn_issue_cost` (181884) regresa el **total** en los tres métodos | Una salida de 4 piezas a costo promedio $5 se registraba a $20 c/u y $80 de costo de ventas | Siempre `costo_total / cantidad` |
| `CREATE TEMP TABLE … ON COMMIT DROP` | No se podían registrar dos movimientos en la misma transacción ("already exists") | `DROP TABLE IF EXISTS` antes de crearla |
| `SET CONSTRAINTS ALL IMMEDIATE` al final dura toda la transacción | El segundo movimiento validaba el asiento antes de tener líneas (`JournalEntryUnbalanced`) | `SET CONSTRAINTS ALL DEFERRED` al inicio de ambos procedimientos |
| Validación de lote después de buscar existencias | PU02 respondía `InsufficientStock` en vez de `InvalidBatchNumber` | RN02 se valida antes de tocar existencias |
| Transferencia de artículos seriados | Las series solo se ligaban a la línea de salida; la línea destino quedaba sin series y PF02 la rechazaba | Las series se ligan también a la línea destino |

## 178823: almacenes, lotes, series y trazabilidad

- Scripts re-ejecutables (`CREATE TABLE / INDEX IF NOT EXISTS`).
- Las pruebas SQL ya no usan copias del esquema: corren sobre la base de `00_run_all.sql` dentro de una transacción con ROLLBACK, y sus datos ya no dependen de IDs fijos.

## 181884: precios, valuación, integración

- `00_run_all.sql` apuntaba a archivos que no existían (`catalogos_182679.sql`, `trazabilidad_178823.sql`, `stock_atp_integrante4.sql`). Ahora usa los nombres definitivos.
- Se agregó la validación de UoM por línea (182679), la trazabilidad (178823), el precio final (182843) y un paso que fija `search_path = erp, public` en todas las funciones. Sin ese paso, las funciones fallaban al llamarse desde una sesión sin `erp` en su ruta, como el backend o las pruebas.
- El workflow corre las pruebas de los cinco integrantes desde `Inventario/tests` (antes `tests/` en la raíz, donde están las pruebas de otros módulos) y agrega Neo4j para el grafo de 178823.

## 182843: existencias / ATP y precio final

- Su entrega duplicaba la sección 9 y la valuación de 181884 con un esquema propio incompatible (`item_id`, `list_code`, `inventory_movement`).
- Por acuerdo del equipo se le asignó el componente que faltaba, `stock_atp_182843.sql` (secciones 5-6, RN01, PU01, PF01), y se conservaron sus funciones únicas adaptadas al esquema (`precio_final_182843.sql`):
  - precio final con el mejor descuento vigente;
  - cascada automática de precios.
- `calcular_atp` del schema completo leía contadores que nada actualizaba (PU01 = 10). Ahora calcula desde las órdenes abiertas.

## Resultado

| Verificación | Resultado |
|---|---|
| `00_run_all.sql` en base limpia | Sin errores |
| `00_run_all.sql` por segunda vez (re-ejecutable) | Sin errores |
| `pytest Inventario/tests` | 37 pasan |
| Pruebas SQL de 178823 | 34 pasan |
| Consultas de 182679, 182134 y 181884 | Se ejecutan sin error |
