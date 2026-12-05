# Casos de uso

| Caso y responsable | Precondiciones y flujo normal | Excepción | Resultado |
|---|---|---|---|
| CU-01 · Proponer compra · Almacén/MRP | Material con política vigente. Leer existencias, reservas y tránsito, calcular posición y cantidad. | Si excede máximo, registrar excepción para Planeación. Si quedó sobre el punto de reorden, no emitir propuesta automática. | Propuesta trazable al material y la señal. |
| CU-02 · Emitir OC · Compras/Finanzas | Requisición con origen válido. Verificar proveedor, monto, centro de costos y autorización. | Datos inválidos, firma rechazada o saldo insuficiente devuelven la solicitud con motivo. | OC emitida con firma y presupuesto comprometido. |
| CU-03 · Recibir material · Almacén | OC emitida. Identificar partida y registrar unidades aceptadas. | Diferencias o rechazos se documentan y solo lo aceptado incrementa stock disponible. | Recepción trazable y estado actualizado en la misma transacción. |
| CU-04 · Autorizar pago · Finanzas | Factura identificada. Comparar con OC y recepciones aceptadas. | Cantidad superior a lo recibido, importe distinto o factura duplicada bloquean el pago. | Decisión registrada y evidencia de conciliación disponible. |
| CU-05 · Liberar OP · Producción | Demanda y versión BOM vigentes. Ajustar el lote, validar y reservar cantidad y capacidad. | Faltante bloquea y evalúa reabastecimiento. Saturación requiere reprogramación o recurso alterno. | OP liberada con insumos y horario reservados. |
| CU-06 · Cerrar OP · Producción/Finanzas | OP ejecutada y registros de consumos y horas disponibles. Registrar entrada y comparar costo real con estándar. | Diferencias de cantidades, consumos u horas mantienen el cierre pendiente. | Producto terminado en inventario y costo cerrado con trazabilidad. |

[Volver a la documentación](../entrega_final_182483.md)
