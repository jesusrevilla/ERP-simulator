# Reglas de negocio – Generación y aprobación de órdenes de compra

**Matrícula:** 181779

## 1. Generación del borrador

| ID | Si… | Entonces… |
|---|---|---|
| RN-01 | Se intenta crear una OC y no tiene recomendación MRP pendiente asociada | Se rechaza la creación. Una compra sin recomendación solo procede como `EXCEPCION`, con motivo y visible en el KPI-01 |
| RN-02 | Un proveedor está inactivo o su estatus de aprobación no es `aprobado` | No se considera para ninguna OC |
| RN-03 | No existe condición de compra activa y vigente para el proveedor y artículo | El proveedor no es elegible |
| RN-04 | Se crea la línea de una OC | El precio es el **precio pactado**; el comprador no puede modificarlo. Para cambiarlo se actualiza la condición de compra |
| RN-05 | La necesidad neta es menor al lote mínimo, o no es múltiplo del múltiplo de compra | La cantidad se redondea hacia arriba: `lote_min + CEIL((MAX(neta, lote_min) - lote_min) / múltiplo) × múltiplo` |
| RN-06 | Hay varias condiciones elegibles y `hoy + lead_time <= fecha_requerida` | Se elige la de menor precio pactado; desempate por menor lead time. Si ninguna cumple, **no se crea OC** y se notifica al comprador |
| RN-07 | El actor es el agente inteligente | Solo puede **crear borradores**. No aprueba, no envía al proveedor y no paga |
| RN-20 | La recomendación MRP ya tiene una OC que no está rechazada ni cancelada | No se crea otra OC para la misma recomendación |

## 2. Aprobación y envío

| ID | Si… | Entonces… |
|---|---|---|
| RN-08 | `aprobada_por` es igual a `creada_por` | Se bloquea la aprobación (y el rechazo) |
| RN-09 | El usuario no tiene rol `APROBADOR` | No puede aprobar |
| RN-10 | La OC no está en el estado requerido por la transición | Se rechaza la operación. Flujo: `borrador → pendiente_aprobacion → aprobada → enviada → recibida_parcial → cerrada`; `rechazada` y `cancelada` son finales |
| RN-11 | Se rechaza una OC sin motivo | Error: el motivo es obligatorio. Al rechazar, la recomendación regresa a `pendiente` |
| RN-12 | La OC no está `aprobada` | No puede enviarse al proveedor |
| RN-19 | La OC está `aprobada` o más avanzada | No se pueden editar sus líneas, cantidades ni precios; un cambio requiere cancelar y generar otra |

## 3. Compromiso de pago, recepción, factura y pago

| ID | Si… | Entonces… |
|---|---|---|
| RN-13 | Se aprueba una OC | Se crea el compromiso de pago: `monto = Σ cantidad × precio pactado`; `fecha_entrega = aprobación + lead time`; `fecha_estimada_pago = fecha_entrega + días de crédito` |
| RN-14 | Almacén registra una recepción | Solo sobre OC `enviada`; no puede exceder lo ordenado. Una recepción parcial mantiene el compromiso por el saldo |
| RN-15 | El precio facturado es distinto al pactado | Se registra la variación (`(facturado − pactado) × cantidad`), se ajusta el costo del inventario y, si supera la tolerancia (5 %, parámetro), se marca para revisión |
| RN-16 | El usuario que paga creó o aprobó la OC, o no tiene rol `TESORERO` | Se bloquea el pago |
| RN-17 | Se cancela una OC (no recibida ni cerrada) | Exige motivo, libera el compromiso de pago y regresa la recomendación a `pendiente` |
| RN-18 | Ocurre cualquier acción sobre la OC | Se registra usuario, acción y fecha |

## 4. Reglas para el agente inteligente (resumen)

| El agente puede… | El agente no puede… |
|---|---|
| Leer recomendaciones del MRP y condiciones de compra | Aprobar, rechazar o cancelar una OC |
| Elegir proveedor, aplicar precio pactado y redondear | Modificar un precio pactado |
| Crear una OC en `borrador` | Enviar una OC al proveedor |
| Notificar al comprador cuando no hay proveedor elegible | Registrar pagos |
| Alertar sobre variaciones de precio | Crear una OC sin recomendación del MRP |

## 5. Parámetros configurables

| Parámetro | Valor | Regla |
|---|---|---|
| Tolerancia de variación de precio | 5 % | RN-15 |
| Rol que aprueba | `APROBADOR` | RN-09 |
| Rol que paga | `TESORERO` | RN-16 |
| Días de crédito | Por proveedor (`proveedores.dias_credito`) | RN-13 |
