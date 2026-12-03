# Evidencias de Pruebas — 182134

**Alumno:** Ian Arturo Cruz López (182134)
**Archivo de pruebas:** `tests/test_inventory_182134.py`

Las pruebas usan artículos y un almacén propios (`TST182134-*`) sin borrar el esquema `erp`, así se pueden correr junto con las pruebas del resto del equipo en el CI.

## Casos probados

| Prueba | Qué valida | Qué se espera |
| :--- | :--- | :--- |
| `test_01_entrada_10_piezas_actualiza_item_stock` | Entrada normal por SP | `item_stock.on_hand` sube en 10, el asiento cuadra (500 / 500) y se registra `POSTED` en `inventory_audit_log`. |
| `test_02_rn03_update_delete_linea_lanza_immutable_document` | Regla **RN03** | Hacer `UPDATE` o `DELETE` a `inventory_doc_line`, o pasar `inventory_doc` a `CANCELADO` sin reversión, lanza `ImmutableDocument`. |
| `test_03_id02_dos_sesiones_compiten_por_ultima_pieza` | Regla **ID02** | Con stock = 1, dos hilos con conexiones separadas y `threading.Barrier(2)` intentan sacar 1 pieza a la vez. Solo 1 hace `COMMIT`, el otro falla con `InsufficientStock` y el stock queda en 0. |
| `test_04_id03_asiento_descuadrado_hace_rollback_total` | Regla **ID03** | Al intentar guardar un asiento descuadrado (250 vs 200) junto con documento y cambio de stock, `trg_je_balanced` falla al `COMMIT` y revierte todo. |
| `test_05_reversion_restablece_stock_y_contabilidad` | Reversión automática | Después de una salida de 4 piezas, `sp_reverse_inventory_doc` marca el original `CANCELADO`, crea el `REVERSION` y el asiento espejo, y regresa stock y cuenta `1150` a como estaban. Un segundo intento falla con `AlreadyCancelled`. |
| `test_06_verificacion_integridad_cero_huerfanos` | Integridad | La consulta de documentos sin asiento o asientos sin documento regresa 0 filas. |

## Cómo correrlas

```bash
pytest -v tests/test_inventory_182134.py
```

Salida esperada:

```text
tests/test_inventory_182134.py::test_01_entrada_10_piezas_actualiza_item_stock PASSED              [ 16%]
tests/test_inventory_182134.py::test_02_rn03_update_delete_linea_lanza_immutable_document PASSED   [ 33%]
tests/test_inventory_182134.py::test_03_id02_dos_sesiones_compiten_por_ultima_pieza PASSED         [ 50%]
tests/test_inventory_182134.py::test_04_id03_asiento_descuadrado_hace_rollback_total PASSED        [ 66%]
tests/test_inventory_182134.py::test_05_reversion_restablece_stock_y_contabilidad PASSED           [ 83%]
tests/test_inventory_182134.py::test_06_verificacion_integridad_cero_huerfanos PASSED              [100%]
```
