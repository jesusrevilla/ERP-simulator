# Reglas de negocio y KPIs — Recibos y Entregas

**Alumno:** Daniel Alejandro Venegas Rivera  
**Matrícula:** 177603  
**Módulo:** Sistemas Virtuales — Recibos y Entregas

Cada regla se evalúa antes de confirmar el movimiento. Si no se cumple, no hay movimiento y el stock no cambia.

---

## Recibos

### RN-REC-01. Orden de compra aprobada

No se puede recibir mercancía si no existe una orden de compra previa en estado aprobado.

- **Condición:** la orden existe, es de tipo compra y su estatus es aprobado.
- **Si no se cumple:** el recibo se rechaza.

### RN-REC-02. Proveedor activo

Un recibo solo se acepta si la orden de compra pertenece a un proveedor activo.

- **Condición:** el proveedor ligado a la orden tiene estatus activo.
- **Si no se cumple:** el recibo se rechaza. No se crea movimiento ni se modifica el stock.

### RN-REC-03. Tope de la orden de compra

La cantidad útil aceptada de cada producto, sumada a lo ya aceptado para la misma línea de la orden de compra (OC), no puede superar la cantidad solicitada.

- **Condición:** `cantidad_util_aceptada_acumulada <= cantidad_solicitada_en_OC`.
- **Si la recepción excede el saldo:** se acepta como útil únicamente la cantidad que cabe en el saldo pendiente. El excedente queda como incidencia de exceso, no aumenta el stock y requiere resolución con Compras/proveedor.
- **Estado de la línea:** se actualiza con la cantidad útil aceptada; un excedente no convierte la OC en recibida por una cantidad superior a la autorizada.

### RN-REC-04. Producto dañado o faltante

El conteo diferencia unidades recibidas físicamente útiles y dañadas, unidades faltantes respecto de la OC y cualquier excedente recibido.

- **Condición:** `cantidad_fisica_recibida = cantidad_util + cantidad_danada`. El faltante se calcula contra el saldo de la línea de la OC y no forma parte de la cantidad física recibida.
- **Efecto:** el stock disponible aumenta únicamente en la cantidad útil aceptada bajo RN-REC-03. Daños, faltantes y excedentes se guardan como incidencias ligadas al recibo y a la línea correspondiente.

---

## Entregas

### RN-ENT-01. Pedido pagado o aprobado

Una entrega solo se confirma si el pedido está aprobado o si Finanzas registra que está pagado. Basta cumplir una de esas dos condiciones; un pedido pendiente y no pagado no se surte.

- **Condición:** `estado_pedido = APROBADO` o `estado_pago = PAGADO`.
- **Si no se cumple:** la salida no se registra y el stock no cambia.

### RN-ENT-02. Stock suficiente

No se puede confirmar una entrega si el inventario actual es menor que la cantidad solicitada.

- **Condición:** `stock_actual >= cantidad_a_entregar`.
- **Si no se cumple:** la entrega se rechaza. Ejemplo: hay 5 piezas y se intentan entregar 50.

### RN-ENT-03. Descuento inmediato

Al confirmar la entrega, el inventario se descuenta en el mismo paso en que se genera el comprobante de salida.

---

## Integridad

### RN-INT-01. Cuadre de inventario

Para cada producto, después de cada confirmación:

`stock_actual = suma de cantidades utiles de recibos cerrados - suma de cantidades de entregas cerradas`

La diferencia de cuadre debe ser 0. Una incidencia de daño o faltante no cuenta como entrada útil.

### RN-INT-02. Registros cerrados inmutables

Un recibo o una entrega en estado cerrado no se actualiza ni se borra. Corregir exige un movimiento compensatorio, cancelación o nota de crédito, que también pasa por las reglas y por una transacción.

### RN-INT-03. Transacción completa o revertida

Recibo y entrega confirman juntos el movimiento, la incidencia, el comprobante y el stock. Si el proceso se corta por un error de red o de sistema, la base revierte todo. No puede quedar inventario descontado sin comprobante, ni un recibo aplicado sin movimiento.

### RN-INT-04. Respaldo

Los movimientos cerrados, sus comprobantes, incidencias, auditoría y saldos de inventario se incluyen en respaldos periódicos. Se prueba la restauración en un entorno controlado.

- **Criterio de aceptación:** después de restaurar, se vuelven a ejecutar RN-INT-01 para cada producto y RN-INT-02 para los registros cerrados; el cuadre debe ser cero y los registros deben seguir protegidos contra cambios.
- **Evidencia:** fecha e identificación del respaldo, resultado de restauración, conciliación antes/después y diferencia de cuadre.

### RN-INT-05. Valores y relaciones

Las cantidades de recibos, entregas e inventario no pueden ser negativas. Todo recibo o entrega está ligado a una orden de compra o de venta existente.

---

## KPIs

| ID | Indicador | Cálculo | Meta |
| --- | --- | --- | --- |
| KPI-01 | Diferencia de cuadre | Entradas útiles − salidas − stock actual, por producto | 0 |
| KPI-02 | Rechazos por regla | Movimientos rechazados / movimientos intentados, por RN-REC-02, RN-REC-03, RN-ENT-01 y RN-ENT-02 | Visibles y explicados por regla |
| KPI-03 | Incidencias de recibo | Piezas dañadas + faltantes, y piezas útiles / piezas contadas | Toda incidencia ligada a un recibo |
| KPI-04 | Registros cerrados alterados | Intentos de modificar o borrar un movimiento cerrado que sí se aplicaron | 0 |
| KPI-05 | Recuperación del respaldo | Tiempo de restaurar movimientos y stock, y diferencia de cuadre después de restaurar | Cuadre en 0 |
| KPI-06 | Transacciones a medias | Confirmaciones que movieron stock sin comprobante, o al revés | 0 |
