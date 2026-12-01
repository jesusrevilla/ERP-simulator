# Documentación: Agente de Integridad Transaccional (Compras y Cancelaciones)

**Matrícula:** 179804  
**Materia:** Inteligencia Artificial  
**Proyecto:** ERP Simulator — Integridad de las Transacciones  

## 1. Descripción General
La clase `AgenteIntegridadTransaccional` (`agente_179804.py`) se encarga de ejecutar de forma segura y atómica las operaciones de **confirmación de compras** y **cancelación de ventas** dentro del esquema comercial SQLite (`commercial_*`) del *ERP Simulator*.

Su función es asegurar que cada operación cumpla con las reglas de integridad ACID (todo o nada): si algún paso falla, se ejecuta un `ROLLBACK` automático para evitar inventarios desfasados, movimientos huérfanos o bitácoras incompletas.

## 2. Cómo complementa el trabajo del equipo
- **`GestorTransaccionalERP`:** Se enfoca en registrar ventas nuevas.
- **`AgenteIntegridadTransaccional` (179804):** Ejecuta compras y cancelaciones de venta sobre el esquema comercial SQLite, aplicando control de concurrencia, idempotencia y validación de invariantes antes del `COMMIT`.
- **`AgenteGuardian`:** Audita posteriormente que no existan inconsistencias residuales en la base de datos.

## 3. Reglas de Seguridad e Integridad Implementadas
- **Atomicidad (`BEGIN IMMEDIATE` / `COMMIT` / `ROLLBACK`):** Bloquea la escritura durante la operación y revierte todos los cambios ante cualquier fallo (RF-02 / RN-01).
- **Verificación de invariantes antes de guardar:** Comprueba que ningún producto quede con stock negativo (RN-03) y que los movimientos generados coincidan exactamente con las líneas del documento.
- **Idempotencia (Prevención de duplicados):** Si se intenta confirmar una compra ya confirmada o cancelar una venta ya cancelada, omite la operación para no alterar el inventario dos veces.
- **Reintentos con Backoff Exponencial:** Si la base de datos SQLite está bloqueada por otro proceso simultáneo, reintenta automáticamente con espera incremental (RF-06).
- **Trazabilidad y Auditoría:** Registra cada operación confirmada en `commercial_audit` (RF-07 / RN-11).

## 4. Métodos Principales

### `AgenteIntegridadTransaccional(base_datos, max_reintentos=3)`
Recibe la ruta al archivo SQLite (o una conexión abierta) y el número máximo de reintentos ante bloqueos de concurrencia.

### `confirmar_compra(purchase_id)`
1. Verifica que la compra exista y esté en estado `'Borrador'`.
2. Suma las cantidades al `stock` en `commercial_products`.
3. Crea los registros `'RECEPCION'` en `commercial_movements`.
4. Cambia el estado de la compra a `'Confirmada'` y registra `'CONFIRMAR_COMPRA'` en `commercial_audit`.
5. Valida que los números cuadren y aplica `COMMIT`.

### `cancelar_venta(sale_id)`
1. Verifica que la venta esté en estado `'Confirmada'` y tenga su movimiento de salida previo.
2. Devuelve las unidades al `stock` de cada producto.
3. Registra el movimiento inverso `'CANCELACION'` en `commercial_movements`.
4. Cambia el estado de la venta a `'Cancelada'` y registra `'CANCELAR_VENTA'` en `commercial_audit`.
5. Comprueba que la suma entre la salida original y la devolución sea `0` antes de hacer `COMMIT`.

## 5. Evidencia de Ejecución
Salida obtenida al ejecutar `python agente_179804.py`:

~~~text
{'status': 'exito', 'operacion': 'CONFIRMAR_COMPRA', 'documento_id': 101, 'mensaje': 'Compra #101 confirmada (+15 unidades).'}
{'status': 'omitida', 'operacion': 'CONFIRMAR_COMPRA', 'documento_id': 101, 'mensaje': 'La compra #101 ya estaba confirmada.'}
{'status': 'exito', 'operacion': 'CANCELAR_VENTA', 'documento_id': 201, 'mensaje': 'Venta #201 cancelada y stock devuelto.'}
{'status': 'error', 'operacion': 'CANCELAR_VENTA', 'documento_id': 999, 'mensaje': 'Operación cancelada (ROLLBACK): La venta #999 no existe.'}
Stock final (10 + 15 + 4): 29
~~~
