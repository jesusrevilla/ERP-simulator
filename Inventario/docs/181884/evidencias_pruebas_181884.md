# Evidencias de Pruebas y CI — 181884

**Matrícula:** 181884
**Pruebas:** `tests/test_inventory_181884.py`
**Workflow CI:** `.github/workflows/ci_inventario_db_181884.yml`

Las pruebas usan códigos propios (`TST181884-*`) para no pisar los seeds ni chocar con las pruebas de los demás integrantes cuando corran juntas en CI.

## Casos probados

| Prueba | Qué valida | Resultado esperado |
| :--- | :--- | :--- |
| `test_01_cascada_precios_y_respeto_is_manual` | Cascada de listas | Cambiar la lista base (`100 -> 200`) actualiza hija (`0.80`: `80 -> 160`) y nieta (`0.90`: `72 -> 144`). El artículo con `is_manual = TRUE` se queda en `77`. |
| `test_02_bloqueo_ciclos_en_price_list` | Trigger `WITH RECURSIVE` | Cerrar `A -> B -> A` o `A -> B -> C -> A` lanza `PriceListCycle`. |
| `test_03_validacion_fechas_discount_group` | Vigencia de descuentos | Insertar `valid_to < valid_from` falla por `CHECK`. |
| `test_04_fifo_entradas_10x5_y_10x7_salida_15_es_85` | Costeo **FIFO** | Entradas `10 @ $5` y `10 @ $7`, salida de `15` devuelve **`$85`** y deja `5 @ $7` en `cost_layer`. |
| `test_05_promedio_movil_avg_6_y_salida_15_es_90` | **Promedio móvil** | Mismas entradas dejan `item.avg_cost = $6`; salida de `15` devuelve **`$90`**. |
| `test_06_costo_estandar` | **Costo estándar** | `standard_cost = $12.50`, salida de `10` devuelve **`$125`**. |
| `test_07_permisos_rol_erp_app_rn03` | Roles **RN03** | `erp_app` no tiene `UPDATE`/`DELETE` en líneas ni asientos, no tiene `DELETE` en `inventory_doc` y solo tiene `UPDATE(status)` en `inventory_doc`. |

## Ejecución local / en GitHub Actions

```bash
psql -v ON_ERROR_STOP=1 -f Inventario/00_run_all.sql
pytest -v tests/test_inventory_181884.py
```

Salida esperada:

```text
tests/test_inventory_181884.py::test_01_cascada_precios_y_respeto_is_manual PASSED          [ 14%]
tests/test_inventory_181884.py::test_02_bloqueo_ciclos_en_price_list PASSED                 [ 28%]
tests/test_inventory_181884.py::test_03_validacion_fechas_discount_group PASSED             [ 42%]
tests/test_inventory_181884.py::test_04_fifo_entradas_10x5_y_10x7_salida_15_es_85 PASSED    [ 57%]
tests/test_inventory_181884.py::test_05_promedio_movil_avg_6_y_salida_15_es_90 PASSED       [ 71%]
tests/test_inventory_181884.py::test_06_costo_estandar PASSED                               [ 85%]
tests/test_inventory_181884.py::test_07_permisos_rol_erp_app_rn03 PASSED                    [100%]
```
