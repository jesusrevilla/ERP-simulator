# Requerimientos y reglas

| Regla | Condición y resultado |
|---|---|
| OC_REG_01 · Origen | Registrar la requisición autorizada o la señal MRP como origen. El reabastecimiento automático se propone si la posición de inventario es menor o igual al punto de reorden. La requisición manual requiere autorización explícita y pasa por los mismos controles de proveedor, presupuesto y máximo. |
| OC_REG_02 · Proveedor | Antes de emitir, validar proveedor registrado y activo, con situación fiscal vigente. Si falla, devolver a Compras para corrección. |
| OC_REG_03 · Presupuesto | Verificar saldo por centro de costos. Si es suficiente, reservar presupuesto al aprobar y enrutar al nivel de firma digital configurado según el monto. Revalidar saldo de forma atómica antes de emitir. Una modificación de monto o proveedor devuelve la orden a aprobación. |
| OC_REG_04 · Pago | Liberar el pago solo cuando la factura coincida con la OC autorizada y la recepción aceptada. Cualquier incoherencia o documento faltante bloquea el pago y genera una alerta para Finanzas. |
| OP_REG_01 · Lote y materiales | Redondear demanda hacia arriba al múltiplo de lote y calcular la BOM vigente sobre la cantidad ajustada. Si falta material, bloquear liberación y evaluar requisición de compra según política de reorden. |
| OP_REG_02 · Capacidad | Validar capacidad por línea, máquina y horario, por ejemplo Línea de Ensamble A / Corte CNC 01. Liberar solo con materiales y capacidad reservados. Si la máquina está saturada, proponer horario o recurso alterno habilitado para aprobación del planeador. |
| OP_REG_03 · Consumo | Registrar insumos consumidos una sola vez por movimiento, mediante salida manual o backflush. Registrar horas efectivas de máquina y mano de obra con su tarifa aplicable. |
| OP_REG_04 · Cierre | Confirmar entrada de producto terminado, conciliar consumos y horas, liberar el sobrante de reservas y congelar el costo real y el estado de la OP al cerrar. |

## Parámetros operativos propuestos

- Por material y almacén, configurar `0 ≤ mínimo ≤ punto de reorden ≤ óptimo ≤ máximo`. El mínimo señala riesgo de desabasto y el punto de reorden dispara reposición. La posición para reposición es físico utilizable menos reservado más recepciones confirmadas en tránsito. Para liberar una OP solo cuentan existencias utilizables disponibles en piso o almacén, sin tránsito.
- Bajo el punto de reorden o justo en él, la propuesta en unidades es el mayor valor entre cero, la diferencia entre óptimo y posición, y el faltante neto del MRP. El faltante neto descuenta el suministro confirmado elegible. Si la cantidad propuesta excede el espacio hasta el máximo, registrar la excepción para Planeación sin emitir una OC automática. Si la cantidad calculada es cero, no se crea propuesta. Sobre el umbral, un faltante de BOM bloquea la OP y se envía a revisión.
- Cantidad OP = redondeo hacia arriba de demanda / lote × lote. Por ejemplo, 11 unidades con lote de 5 producen una OP de 15. Con 2 RAM por unidad, se validan 30 RAM antes de reservar.
- Conciliar por proveedor, moneda, folio y partida de OC, material, unidad de medida, cantidad recibida aceptada y pendiente de facturar, precio unitario e importes aplicables. Una recepción parcial permite facturar solo la cantidad aceptada y aún no facturada. Validar duplicados por proveedor y folio de factura.
- Costo real = suma de materiales consumidos valorizados, horas efectivas de mano de obra × tarifa y horas efectivas de máquina × tarifa. Registrar costo estándar para la cantidad terminada con la misma base de comparación. Después del cierre, cualquier ajuste se tramita con un movimiento autorizado y trazable.

[Volver a la documentación](../entrega_final_182483.md)
